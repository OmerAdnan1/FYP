"""Export a version to Word or PDF as a background Job, and serve the finished file.

`request_render` answers at once with a Job. If the same commit, template, format and state
was rendered before, the Job is already finished and points at that file (the cache).
Otherwise the worker runs `run_render_job`, which renders with Quarto and stores the file
under `{RENDER_DIR}/{org_id}/{output_id}.{ext}`.
"""

import re
import time
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import config
from app.auth.session import SessionUser
from app.documents import git_store, layout
from app.documents.models import Document
from app.errors import NotFound
from app.export import quarto, runner, templates
from app.export.models import RenderOutput
from app.jobs import service as jobs
from app.jobs.models import Job
from app.jobs.schemas import JobOut
from app.versions import service as versions
from app.versions.models import DocumentVersion
from quorum_engine import format_check

JOB_KIND = "render"
RETRYABLE = {"render_failed", "render_timeout"}
MEDIA_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


def request_render(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID, *, to: str
) -> JobOut:
    content = versions.content_of(db, repos_dir, user, version_id)  # 404 for other orgs
    payload = {"version_id": str(version_id), "format": to}
    try:
        renderer = _renderer_version(runner.from_settings(config.get_settings()))
        cached = _cached(db, content, to, renderer)
    except runner.RenderFailed:
        cached = None  # Quarto is missing here: the worker will say so on the Job
    if cached is not None:
        job = jobs.done(db, user, JOB_KIND, payload, _result(cached, cached=True))
    else:
        job = jobs.enqueue(db, user, JOB_KIND, payload)
    db.commit()
    return jobs.to_out(job)


def run_render_job(db: Session, job: Job, user: SessionUser) -> dict:
    """The worker's handler. Safe to run again: it checks the cache first."""
    to = job.payload["format"]
    try:
        content = versions.content_of(db, repos_dir(), user, uuid.UUID(job.payload["version_id"]))
    except NotFound as error:
        raise jobs.JobError("version_not_found", retry=False) from error
    settings = config.get_settings()
    try:
        render_runner = runner.from_settings(settings)
        renderer = _renderer_version(render_runner)
    except runner.RenderFailed as error:
        raise jobs.JobError(error.code, retry=False) from error  # quarto_missing
    cached = _cached(db, content, to, renderer)
    if cached is not None:
        return _result(cached, cached=True)

    try:
        template = templates.load(settings.templates_dir, content.document.template_ref)
    except templates.TemplateNotFound as error:
        raise jobs.JobError("template_missing", retry=False) from error
    if not template.usable_by(content.document.org_id):
        # The server sets template_ref, so this only guards against a wrong row.
        raise jobs.JobError("template_not_allowed", retry=False)
    files = git_store.read_files(content.path, content.sha)
    _check_safe_to_render(files)
    version = content.version
    stamp = quarto.Stamp(
        state=version.state,
        version=f"draft v{version.number}" if version.state == "draft" else f"v{version.number}",
        version_id=str(version.id),
        sha=content.sha,
    )
    template_files = templates.files(template)
    # Everything the render needs is read. End the transaction (nothing was written) so the
    # connection goes back to the pool for the minutes Quarto may take. The rows reload in
    # a new, short transaction afterwards.
    db.commit()
    started = time.monotonic()
    try:
        data = quarto.render(
            files,
            to=to,
            stamp=stamp,
            template_files=template_files,
            extensions_dir=settings.templates_dir / "_extensions",
            runner=render_runner,
            limits=runner.Limits(
                timeout_seconds=settings.render_timeout_seconds,
                max_output_mb=settings.render_max_output_mb,
            ),
        )
    except runner.RenderFailed as error:
        # A timeout or a crash may pass on a second try; a bad or huge file would not.
        raise jobs.JobError(error.code, retry=error.code in RETRYABLE) from error
    duration_ms = int((time.monotonic() - started) * 1000)

    output = RenderOutput(
        id=uuid.uuid4(),
        org_id=version.org_id,
        document_id=content.document.id,
        version_id=version.id,
        commit_sha=content.sha,
        template_ref=content.document.template_ref,
        format=to,
        state=version.state,
        size_bytes=len(data),
        renderer_version=renderer,
        duration_ms=duration_ms,
    )
    _write_file(file_path(output), data)
    try:
        with db.begin_nested():  # a savepoint, so a clash undoes only this insert
            db.add(output)
    except IntegrityError:
        # Another Job stored the same file while this one rendered: keep theirs.
        file_path(output).unlink(missing_ok=True)
        existing = _row_with_key(db, output)
        return _result(existing, cached=True)
    return _result(output, cached=False)


def get_output_file(db: Session, user: SessionUser, output_id: uuid.UUID) -> tuple[Path, str, str]:
    """The file's path, a download name and its media type. 404 for other organizations."""
    row = db.execute(
        select(RenderOutput, DocumentVersion.number, Document.title)
        .join(DocumentVersion, DocumentVersion.id == RenderOutput.version_id)
        .join(Document, Document.id == RenderOutput.document_id)
        .where(RenderOutput.id == output_id, RenderOutput.org_id == user.org_id)
    ).first()
    if row is None:
        raise NotFound("Export not found.")
    output, number, title = row
    path = file_path(output)
    if not path.is_file():
        raise NotFound("Export not found.")
    name = f"{_safe_name(title)}-v{number}-{output.state}.{output.format}"
    media_type = MEDIA_TYPES[output.format]
    output.last_served_at = func.now()  # retention keeps what people still download
    db.commit()
    return path, name, media_type


def repos_dir() -> Path:
    return config.get_repos_dir()


def render_dir() -> Path:
    return config.get_settings().render_dir


def file_path(output: RenderOutput) -> Path:
    return render_dir() / str(output.org_id) / f"{output.id}.{output.format}"


def _check_safe_to_render(files: dict[str, bytes]) -> None:
    """Check the version again before Quarto sees it (report rule 6). Saves are already
    checked, but a version could reach the repo another way, and a render must never run
    code or read outside files. Only the error code is kept: problems quote document text."""
    try:
        unsafe = bool(
            layout.document_problems(files[layout.DOCUMENT_FILE]) or versions.format_problems(files)
        )
    except format_check.PandocUnavailable as error:
        raise jobs.JobError("pandoc_missing", retry=False) from error
    except (KeyError, UnicodeDecodeError) as error:  # no document.qmd, or not UTF-8 text
        raise jobs.JobError("format_check_failed", retry=False) from error
    if unsafe:
        raise jobs.JobError("format_check_failed", retry=False)


def _renderer_version(render_runner: runner.Runner) -> str:
    extensions = config.get_settings().templates_dir / "_extensions"
    return quarto.renderer_version(render_runner.version(), extensions)


def _cached(db: Session, content: versions.Content, to: str, renderer: str) -> RenderOutput | None:
    """The stored render for this key, if its file is still there. A row whose file is
    gone (disk cleaned, restored backup) is deleted, so the version renders again instead
    of giving 404 forever."""
    output = db.scalars(
        select(RenderOutput).where(
            RenderOutput.org_id == content.version.org_id,
            RenderOutput.commit_sha == content.sha,
            RenderOutput.template_ref == content.document.template_ref,
            RenderOutput.format == to,
            RenderOutput.state == content.version.state,
            RenderOutput.renderer_version == renderer,
        )
    ).first()
    if output is not None and not file_path(output).is_file():
        db.delete(output)
        db.flush()
        return None
    return output


def _row_with_key(db: Session, output: RenderOutput) -> RenderOutput:
    """The stored row with the same cache key as `output`."""
    return db.scalars(
        select(RenderOutput).where(
            RenderOutput.org_id == output.org_id,
            RenderOutput.commit_sha == output.commit_sha,
            RenderOutput.template_ref == output.template_ref,
            RenderOutput.format == output.format,
            RenderOutput.state == output.state,
            RenderOutput.renderer_version == output.renderer_version,
        )
    ).one()


def _result(output: RenderOutput, *, cached: bool) -> dict:
    return {"render_output_id": str(output.id), "cached": cached}


def _write_file(path: Path, data: bytes) -> None:
    # Write then rename, so a reader never sees half a file.
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(path.suffix + ".partial")
    partial.write_bytes(data)
    partial.replace(path)


def _safe_name(title: str) -> str:
    """A file name from a title: letters, digits and dashes only."""
    return re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:60] or "document"
