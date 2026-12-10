"""Generate: draft a whole empty document from requirements and company evidence (M7).

`request_generate` checks the draft and queues a `generate` Job. The worker runs
`run_generate_job`: outline → evidence per section → parallel writers (engine) → one `ai`
commit through `versions.apply_changes` → a `generation_runs` row with coverage.

Rules this file keeps: org from the session user (rule 1); only an empty draft of the
user's own is filled, never a person's work (plan D10); a failed run commits nothing; a
retried Job returns its earlier result instead of drafting twice; logs carry ids, counts
and times only (rule 8).
"""

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.auth.models import Role
from app.auth.session import SessionUser
from app.documents import git_store, layout
from app.documents.models import Document
from app.errors import Conflict, Forbidden, FormatProblems, NotFound
from app.generation import sources as generation_sources
from app.generation.models import GenerationRun
from app.generation.schemas import CoverageOut
from app.jobs import service as jobs
from app.jobs.models import Job
from app.jobs.schemas import JobOut
from app.llm import LlmNotConfigured, get_llm
from app.versions import service as versions
from app.versions.models import DocumentVersion
from app.versions.schemas import VersionOut
from app.versions.workflow import VersionState
from quorum_engine import format_check
from quorum_engine.drafting import assemble
from quorum_engine.drafting.loop import ClaimChecker, SectionResult, draft_section
from quorum_engine.drafting.outline import (
    NoRequirements,
    OutlineNotFound,
    build_outline,
    pick_outline,
)
from quorum_engine.drafting.types import Evidence, OutlineSection, Requirement, SectionDraft
from quorum_engine.drafting.writer import prompt_version
from quorum_engine.llm import LLM, ModelRefused, ModelTimeout, ModelUnavailable

logger = logging.getLogger(__name__)

JOB_KIND = "generate"


# --- the request (API) -------------------------------------------------------------------


def request_generate(
    db: Session, repos_dir: Path, user: SessionUser, document_id: uuid.UUID
) -> JobOut:
    if user.role != Role.AUTHOR:
        raise Forbidden("Only an author can generate a draft.")
    draft = _draft_of(db, user, document_id)
    version = versions.get_version(db, repos_dir, user, draft.id)
    if version.author_id != user.id:
        raise Forbidden("Only the author of this draft can generate it.")
    if not _is_empty(version):
        raise Conflict("draft_not_empty: Generate only fills an empty draft.")

    pending = db.scalars(
        select(Job).where(
            Job.org_id == user.org_id,
            Job.kind == JOB_KIND,
            Job.state.in_(("queued", "running")),
            Job.payload["version_id"].astext == str(draft.id),
        )
    ).first()
    job = pending or jobs.enqueue(db, user, JOB_KIND, {"version_id": str(draft.id)})
    db.commit()
    return jobs.to_out(job)


def get_coverage(db: Session, user: SessionUser, document_id: uuid.UUID) -> CoverageOut:
    """The latest run's coverage for the document."""
    run = db.scalars(
        select(GenerationRun)
        .where(GenerationRun.org_id == user.org_id, GenerationRun.document_id == document_id)
        .order_by(GenerationRun.created_at.desc())
        .limit(1)
    ).first()
    if run is None:
        raise NotFound("No generated draft for this document.")
    return CoverageOut(
        version_id=run.version_id,
        head_sha=run.head_sha,
        counts=run.coverage_counts,
        requirements=run.coverage,
    )


# --- the Job (worker) --------------------------------------------------------------------


def run_generate_job(db: Session, job: Job, user: SessionUser) -> dict:
    """The worker's handler. Safe to run again: a run already recorded for this Job is
    returned as it is."""
    earlier = db.scalars(select(GenerationRun).where(GenerationRun.job_id == job.id)).first()
    if earlier is not None:
        return _result(earlier)

    version = _load_empty_draft(db, user, uuid.UUID(job.payload["version_id"]))
    settings = config.get_settings()
    sources = generation_sources.get_sources(settings)
    try:
        llm = get_llm()
        outline = pick_outline(
            settings.templates_dir / "_outlines", user.org_id, version.document_type
        )
        requirements = (
            sources.requirements.requirements(user, version.document_id)
            if any(entry.from_requirements for entry in outline.sections)
            else []  # a proposal answers no RFP
        )
        sections, _ = build_outline(outline, requirements)
        evidence = _evidence(sources.evidence, user, sections, requirements, settings)
    except LlmNotConfigured as error:
        raise jobs.JobError("model_not_configured", retry=False) from error
    except OutlineNotFound as error:
        raise jobs.JobError("outline_missing", retry=False) from error
    except NoRequirements as error:
        raise jobs.JobError("no_requirements", retry=False) from error
    except generation_sources.SourceUnavailable as error:
        raise jobs.JobError(error.code, retry=False) from error

    # Nothing is written until the commit: end the transaction so the connection isn't
    # held for the minutes the model calls may take (as the render Job does).
    db.commit()
    started = time.monotonic()
    results = _draft_all(llm, sources.checker, sections, requirements, evidence, settings)
    duration_ms = int((time.monotonic() - started) * 1000)

    return _commit(
        db,
        user,
        job,
        version,
        outline.ref,
        sections,
        requirements,
        evidence,
        results,
        llm,
        duration_ms,
    )


def _load_empty_draft(db: Session, user: SessionUser, version_id: uuid.UUID) -> VersionOut:
    try:
        version = versions.get_version(db, _repos_dir(), user, version_id)
    except NotFound as error:
        raise jobs.JobError("version_not_found", retry=False) from error
    if version.state != VersionState.DRAFT:
        raise jobs.JobError("not_a_draft", retry=False)
    if version.author_id != user.id:
        raise jobs.JobError("not_author", retry=False)
    if not _is_empty(version):
        raise jobs.JobError("draft_not_empty", retry=False)
    return version


def _evidence(
    evidence_source: generation_sources.EvidenceSource,
    user: SessionUser,
    sections: list[OutlineSection],
    requirements: list[Requirement],
    settings: config.Settings,
) -> dict[str, list[Evidence]]:
    """Company evidence per section: searched with its requirement texts, or its title and
    guidance for fixed sections. Never the RFP itself (provenance rule)."""
    text_of = {r.id: r.text for r in requirements}
    found = {}
    for section in sections:
        texts = [text_of[rid] for rid in section.requirement_ids]
        query = " ".join(texts) if texts else f"{section.title}. {section.guidance}"
        hits = evidence_source.search(user, query, top_k=settings.generation_evidence_per_section)
        found[section.key] = list(
            {item.evidence_id: item for item in hits}.values()
        )  # no duplicates
    return found


def _draft_all(
    llm: LLM,
    checker: ClaimChecker,
    sections: list[OutlineSection],
    requirements: list[Requirement],
    evidence: dict[str, list[Evidence]],
    settings: config.Settings,
) -> dict[str, SectionResult]:
    """Every section, up to `generation_parallel_sections` at a time (plan D9)."""
    try:
        pandoc = format_check.find_pandoc(settings.pandoc_path)
    except format_check.PandocUnavailable as error:
        raise jobs.JobError("pandoc_missing", retry=False) from error

    def one(section: OutlineSection) -> SectionResult:
        def format_problems(draft: SectionDraft) -> list[str]:
            only_this = [format_check.Section(section.key, draft.markdown)]
            problems = format_check.check(
                only_this, assets=set(), pandoc=pandoc, only={section.key}
            )
            return [problem.message for problem in problems]

        mine = [r for r in requirements if r.id in set(section.requirement_ids)]
        return draft_section(
            llm, checker, section, mine, evidence[section.key], extra_check=format_problems
        )

    try:
        with ThreadPoolExecutor(max_workers=settings.generation_parallel_sections) as pool:
            results = list(pool.map(one, sections))
    except ModelTimeout as error:
        raise jobs.JobError("model_timeout") from error
    except ModelRefused as error:
        raise jobs.JobError("model_refused") from error
    except ModelUnavailable as error:
        raise jobs.JobError("model_unavailable") from error
    except generation_sources.SourceUnavailable as error:
        raise jobs.JobError(error.code, retry=False) from error
    return {section.key: result for section, result in zip(sections, results, strict=True)}


def _commit(
    db: Session,
    user: SessionUser,
    job: Job,
    version: VersionOut,
    outline_ref: str,
    sections: list[OutlineSection],
    requirements: list[Requirement],
    evidence: dict[str, list[Evidence]],
    results: dict[str, SectionResult],
    llm: LLM,
    duration_ms: int,
) -> dict:
    """One `ai` commit, and the run row in the same database transaction."""
    now = datetime.now(UTC)
    files: dict[str, bytes | None] = {}
    for section in sections:
        result = results[section.key]
        files[layout.section_path(section.key)] = result.markdown.encode()
        claims = assemble.claims_file(result, evidence[section.key], now)
        if claims is not None:
            files[f"claims/{section.key}.json"] = claims

    rows = assemble.coverage(sections, results, requirements)
    tokens = getattr(llm, "tokens", {})
    run = GenerationRun(
        org_id=user.org_id,
        document_id=version.document_id,
        version_id=version.id,
        job_id=job.id,
        model=getattr(llm, "model", "fake"),
        prompt_version=prompt_version(),
        outline_ref=outline_ref,
        sections=len(sections),
        stubbed_sections=sum(r.stubbed for r in results.values()),
        regenerations=sum(r.regenerations for r in results.values()),
        model_calls=sum(r.model_calls for r in results.values()),
        prompt_tokens=tokens.get("prompt", 0),
        completion_tokens=tokens.get("completion", 0),
        duration_ms=duration_ms,
        evidence_ids=sorted({e.evidence_id for items in evidence.values() for e in items}),
        coverage=rows,
        coverage_counts=assemble.count_states(rows),
        created_by=user.id,
    )
    db.add(run)  # committed by apply_changes together with the edit event
    try:
        run.head_sha = versions.apply_changes(
            db,
            _repos_dir(),
            user,
            version.id,
            files=files,
            order=[section.key for section in sections],
            expected_head=version.head_sha or "",
            message=f"ai: first draft ({len(sections)} sections)",
        )
    except git_store.StaleHead as error:
        raise jobs.JobError("head_moved", retry=False) from error
    except FormatProblems as error:
        # The same text would fail again: retrying would only repeat every model call.
        raise jobs.JobError("format_problems", retry=False) from error
    db.commit()
    logger.info(
        "generate %s: version %s, %d sections, %d stubbed, %d calls, %d ms",
        job.id,
        version.id,
        run.sections,
        run.stubbed_sections,
        run.model_calls,
        duration_ms,
    )
    return _result(run)


def _result(run: GenerationRun) -> dict:
    return {
        "version_id": str(run.version_id),
        "head_sha": run.head_sha,
        "generation_run_id": str(run.id),
        "coverage_counts": run.coverage_counts,
    }


# --- helpers -----------------------------------------------------------------------------


def _draft_of(db: Session, user: SessionUser, document_id: uuid.UUID) -> DocumentVersion:
    document = db.scalars(
        select(Document).where(Document.id == document_id, Document.org_id == user.org_id)
    ).first()
    if document is None:
        raise NotFound("Document not found.")
    draft = db.scalars(
        select(DocumentVersion).where(
            DocumentVersion.org_id == user.org_id,
            DocumentVersion.document_id == document.id,
            DocumentVersion.state == VersionState.DRAFT,
        )
    ).first()
    if draft is None:
        raise Conflict("This document has no draft to generate into.")
    return draft


def _is_empty(version: VersionOut) -> bool:
    """True when no section has anything but its heading (a new document's start)."""
    for section in version.sections:
        for line in section.source.splitlines():
            if line.strip() and not line.lstrip().startswith("#"):
                return False
    return True


def _repos_dir() -> Path:
    return config.get_repos_dir()
