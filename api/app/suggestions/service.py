"""Suggestions: the author asks for a change, the system proposes, the author decides (M10).

    request_suggestions ──► pending rows + one `suggest` Job
    run_suggest_job     ──► per target: evidence → rewrite (engine) → ready / failed / stale
    accept              ──► one `suggestion` commit through versions.apply_changes
    reject              ──► the row only; the document is not touched

Rules this file keeps: org from the session user (rule 1); only the draft's author asks,
accepts or rejects; nothing is written to the document until Accept (rule 9); a proposal
is checked like generated text (rules 3, 4); logs carry ids, counts and times only (rule 8).
"""

import json
import logging
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.auth.models import Role
from app.auth.session import SessionUser
from app.documents import git_store, layout
from app.errors import Conflict, Forbidden, InvalidInput, NotFound
from app.generation import sources as generation_sources
from app.jobs import service as jobs
from app.jobs.models import Job
from app.llm import LlmNotConfigured, get_llm
from app.suggestions.models import Suggestion
from app.suggestions.schemas import AcceptOut, PassageIn, SuggestIn, SuggestionOut, SuggestOut
from app.versions import service as versions
from app.versions.models import DocumentVersion
from app.versions.schemas import VersionOut
from app.versions.workflow import VersionState
from quorum_engine import format_check
from quorum_engine.drafting import assemble
from quorum_engine.drafting.loop import ClaimChecker, SectionResult
from quorum_engine.drafting.rewrite import RewriteResult, rewrite_text
from quorum_engine.drafting.splice import SpliceError, body_of, splice
from quorum_engine.drafting.types import Evidence, SectionDraft
from quorum_engine.llm import LLM, ModelRefused, ModelTimeout, ModelUnavailable

logger = logging.getLogger(__name__)

JOB_KIND = "suggest"
MAX_SECTION_CHARS = 20_000  # a whole-section rewrite: about 3,000 words
_DECIDABLE = {"ready", "failed", "stale"}  # states the author may still reject
_MODEL_ERRORS = {
    ModelTimeout: "model_timeout",
    ModelRefused: "model_refused",
    ModelUnavailable: "model_unavailable",
}


# --- the request (API) -------------------------------------------------------------------


def request_suggestions(
    db: Session, repos_dir: Path, user: SessionUser, version_id: uuid.UUID, body: SuggestIn
) -> SuggestOut:
    _require_author_role(user)
    version = versions.get_version(db, repos_dir, user, version_id)
    _require_own_draft(version, user)
    if version.head_sha != body.head_sha:
        raise Conflict("head_moved: The draft changed since you loaded it. Reload and try again.")
    _lock_version(db, user, version.id)  # two requests at once can't both pass _running
    settings = config.get_settings()
    if len(body.targets) > settings.suggestion_max_sections:
        raise InvalidInput(f"Ask about {settings.suggestion_max_sections} sections at most.")
    if len({t.section_key for t in body.targets}) != len(body.targets):
        raise InvalidInput("A section appears twice.")
    if _running(db, user, version.id):
        raise Conflict("suggestion_running: Wait for the current suggestion to finish.")

    sources = {section.key: section.source for section in version.sections}
    request_id = uuid.uuid4()
    job = jobs.enqueue(db, user, JOB_KIND, {"version_id": str(version.id)})
    for target in body.targets:
        section = sources.get(target.section_key)
        if section is None:
            raise InvalidInput("There is no such section in this draft.")
        scope, original = _original(section, target.passage)
        db.add(
            Suggestion(
                org_id=user.org_id,
                version_id=version.id,
                request_id=request_id,
                job_id=job.id,
                section_key=target.section_key,
                scope=scope,
                instruction=body.instruction,
                original=original,
                state="pending",
                created_by=user.id,
            )
        )
    db.commit()
    logger.info(
        "suggest request %s: version %s, %d targets", request_id, version.id, len(body.targets)
    )
    return SuggestOut(job=jobs.to_out(job), request_id=request_id)


def _original(section: str, passage: PassageIn | None) -> tuple[str, str]:
    """(scope, the text to rewrite) for one target. A passage is found by its text, which
    must appear exactly once below the heading: browser positions count UTF-16 units and
    Python's count characters, so positions alone could pick the wrong text."""
    # The whole section goes to the model as context, so its size is capped either way.
    if len(section) > MAX_SECTION_CHARS:
        raise InvalidInput("This section is too long for a suggestion. Split it first.")
    if passage is None:
        original = body_of(section)
        if not original:
            raise InvalidInput("This section is empty: write something first.")
        return "section", original
    try:
        splice(section, passage.text, passage.text)
    except SpliceError:
        raise InvalidInput(
            "The selected text must appear exactly once in the saved section, below its "
            "heading. Save, then select a longer passage."
        ) from None
    return "passage", passage.text


def _lock_version(db: Session, user: SessionUser, version_id: uuid.UUID) -> None:
    db.scalars(
        select(DocumentVersion.id)
        .where(DocumentVersion.id == version_id, DocumentVersion.org_id == user.org_id)
        .with_for_update()
    ).first()


def _running(db: Session, user: SessionUser, version_id: uuid.UUID) -> bool:
    """A request for this version whose Job hasn't finished. Rows whose Job failed as a
    whole stay `pending`, so the Job's state decides, not the row's."""
    return (
        db.scalars(
            select(Suggestion.id)
            .join(Job, Job.id == Suggestion.job_id)
            .where(
                Suggestion.org_id == user.org_id,
                Suggestion.version_id == version_id,
                Suggestion.state == "pending",
                Job.state.in_(("queued", "running")),
            )
            .limit(1)
        ).first()
        is not None
    )


def list_suggestions(
    db: Session, user: SessionUser, version_id: uuid.UUID, request_id: uuid.UUID | None
) -> list[SuggestionOut]:
    """Newest first. Any user of the organization may read them (a reviewer sees what was
    proposed); only the author decides."""
    version = db.scalars(
        select(DocumentVersion.id).where(
            DocumentVersion.id == version_id, DocumentVersion.org_id == user.org_id
        )
    ).first()
    if version is None:
        raise NotFound("Version not found.")
    query = (
        select(Suggestion, Job)
        .join(Job, Job.id == Suggestion.job_id)
        .where(Suggestion.org_id == user.org_id, Suggestion.version_id == version_id)
        .order_by(Suggestion.created_at.desc(), Suggestion.section_key)
    )
    if request_id is not None:
        query = query.where(Suggestion.request_id == request_id)
    return [_out(row, job) for row, job in db.execute(query).all()]


# --- the author's decision ---------------------------------------------------------------


def accept(db: Session, repos_dir: Path, user: SessionUser, suggestion_id: uuid.UUID) -> AcceptOut:
    """One `suggestion` commit (contract §4.3). The proposal applies only if the text it
    rewrites is still there unchanged; edits elsewhere in the draft don't matter."""
    _require_author_role(user)
    row = _own_row(db, user, suggestion_id)
    if row.state != "ready":
        raise Conflict(f"suggestion_not_ready: This suggestion is {row.state}.")
    version = versions.get_version(db, repos_dir, user, row.version_id)
    _require_own_draft(version, user)

    section = {s.key: s.source for s in version.sections}.get(row.section_key)
    if section is None or not _still_there(section, row.original, row.scope):
        row.state = "stale"
        db.commit()
        raise Conflict(
            "suggestion_stale: The text this suggestion rewrites has changed. Ask again."
        )
    new_section = splice(section, row.original, row.proposed or "")

    files: dict[str, bytes | None] = {layout.section_path(row.section_key): new_section.encode()}
    files.update(_claims_change(db, repos_dir, user, row, new_section))
    # Marked before apply_changes, which commits it in the same transaction as the edit
    # event: the row is never "ready" after its commit exists. If apply_changes fails,
    # nothing is committed and the request rolls the row back to "ready". The commit sha is
    # only known afterwards, so it is saved in a second, small commit.
    row.state = "accepted"
    row.decided_by = user.id
    row.decided_at = datetime.now(UTC)
    try:
        head = versions.apply_changes(
            db,
            repos_dir,
            user,
            row.version_id,
            files=files,
            order=None,
            expected_head=version.head_sha or "",
            message=f"suggestion accepted: {row.id}",
            kind="suggestion",
        )
    except Exception:
        # Nothing was committed: undo the "accepted" state so the proposal
        # stays "ready" and the author can try again.
        db.rollback()
        raise
    row.commit_sha = head
    db.commit()
    logger.info("suggestion %s accepted: version %s, commit %s", row.id, row.version_id, head)
    return AcceptOut(suggestion=_out(row, None), head_sha=head)


def reject(db: Session, user: SessionUser, suggestion_id: uuid.UUID) -> SuggestionOut:
    """Writes nothing to the document (rule 9)."""
    _require_author_role(user)
    row = _own_row(db, user, suggestion_id)
    job = db.get(Job, row.job_id)
    shown = _out(row, job).state  # a pending row whose Job failed is shown as failed
    if shown not in _DECIDABLE:
        raise Conflict(f"This suggestion is {shown}.")
    row.state = "rejected"
    row.decided_by = user.id
    row.decided_at = datetime.now(UTC)
    db.commit()
    logger.info("suggestion %s rejected", row.id)
    return _out(row, None)


def _claims_change(
    db: Session, repos_dir: Path, user: SessionUser, row: Suggestion, new_section: str
) -> dict[str, bytes | None]:
    """The section's claims after the change: earlier claims whose sentence is still in the
    text, plus the proposal's. Nothing changes when there were none and are none."""
    content = versions.content_of(db, repos_dir, user, row.version_id)
    name = f"claims/{row.section_key}.json"
    existing = git_store.read_files(content.path, content.sha).get(name)
    claims = merged_claims(existing, row.claims or [], body_of(new_section))
    if claims:
        data = json.dumps({"claims": claims}, indent=2, ensure_ascii=False) + "\n"
        return {name: data.encode()}
    return {name: None} if existing is not None else {}


def merged_claims(existing: bytes | None, new: list[dict], body: str) -> list[dict]:
    """Earlier claims whose sentence is still in the body, then the proposal's claims (a
    proposal's claim replaces an earlier one with the same sentence). A claims file that
    can't be read counts as empty: its claims no longer match the text anyway."""
    try:
        earlier = json.loads(existing).get("claims", []) if existing is not None else []
    except (ValueError, AttributeError):
        earlier = []
    new_sentences = {claim.get("sentence") for claim in new}
    kept = [
        claim
        for claim in earlier
        if isinstance(claim, dict)
        and isinstance(claim.get("sentence"), str)
        and claim["sentence"] in body
        and claim["sentence"] not in new_sentences
    ]
    return kept + new


# --- the Job (worker) --------------------------------------------------------------------


@dataclass(frozen=True)
class _Work:
    """One target, as plain values: the worker threads never touch database objects."""

    row_id: uuid.UUID
    key: str
    section: str
    original: str
    instruction: str


def run_suggest_job(db: Session, job: Job, user: SessionUser) -> dict:
    """The worker's handler. Safe to run again: only rows still `pending` are worked on."""
    rows = db.scalars(
        select(Suggestion).where(Suggestion.org_id == user.org_id, Suggestion.job_id == job.id)
    ).all()
    pending = [row for row in rows if row.state == "pending"]
    if pending:
        _work_on(db, user, uuid.UUID(job.payload["version_id"]), pending)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row.state] = counts.get(row.state, 0) + 1
    logger.info("suggest %s: %s", job.id, counts)
    return {"request_id": str(rows[0].request_id) if rows else None, "counts": counts}


def _work_on(db: Session, user: SessionUser, version_id: uuid.UUID, rows: list[Suggestion]):
    work = _mark_stale(_load_draft(db, user, version_id), rows)
    if not work:  # nothing needs the model
        db.commit()
        return

    settings = config.get_settings()
    found = generation_sources.get_sources(settings)
    try:
        llm = get_llm()
        evidence = {item.row_id: _evidence(found.evidence, user, item, settings) for item in work}
    except LlmNotConfigured as error:
        raise jobs.JobError("model_not_configured", retry=False) from error
    except generation_sources.SourceUnavailable as error:
        raise jobs.JobError(error.code, retry=False) from error

    # End the transaction so the connection isn't held during the model calls.
    db.commit()
    outcomes = _rewrite_all(llm, found.checker, work, evidence, settings)

    now = datetime.now(UTC)
    by_id = {row.id: row for row in rows}
    for item in work:
        row = by_id[item.row_id]
        result, code = outcomes[item.row_id]
        if result is None or result.failed:
            row.state = "failed"
            row.failure_code = code or "no_valid_text"
            continue
        row.state = "ready"
        row.proposed = result.proposed
        row.claims = _claims(result, evidence[item.row_id], now)
    db.commit()


def _mark_stale(version: VersionOut, rows: list[Suggestion]) -> list[_Work]:
    """Rows whose text the author changed while the Job waited become `stale`; the rest
    are returned as work."""
    sources = {section.key: section.source for section in version.sections}
    work = []
    for row in rows:
        section = sources.get(row.section_key)
        if section is None or not _still_there(section, row.original, row.scope):
            row.state = "stale"
            continue
        work.append(_Work(row.id, row.section_key, section, row.original, row.instruction))
    return work


def _load_draft(db: Session, user: SessionUser, version_id: uuid.UUID) -> VersionOut:
    try:
        version = versions.get_version(db, _repos_dir(), user, version_id)
    except NotFound as error:
        raise jobs.JobError("version_not_found", retry=False) from error
    if version.state != VersionState.DRAFT:
        raise jobs.JobError("not_a_draft", retry=False)
    if version.author_id != user.id:
        raise jobs.JobError("not_author", retry=False)
    return version


def _still_there(section: str, original: str, scope: str) -> bool:
    """A whole-section proposal needs the section exactly as it was; a passage proposal
    needs its passage, unchanged and once, wherever the author edited around it."""
    if scope == "section":
        return body_of(section) == original
    try:
        splice(section, original, original)
    except SpliceError:
        return False
    return True


def _evidence(
    source: generation_sources.EvidenceSource,
    user: SessionUser,
    item: _Work,
    settings: config.Settings,
) -> list[Evidence]:
    """Company evidence for the request and the text it is about (never the draft itself:
    rule 5)."""
    query = f"{item.instruction} {item.original}"[:2_000]
    hits = source.search(user, query, top_k=settings.generation_evidence_per_section)
    return list({hit.evidence_id: hit for hit in hits}.values())  # no duplicates


def _rewrite_all(
    llm: LLM,
    checker: ClaimChecker,
    work: list[_Work],
    evidence: dict[uuid.UUID, list[Evidence]],
    settings: config.Settings,
) -> dict[uuid.UUID, tuple[RewriteResult | None, str | None]]:
    """Every target, up to `generation_parallel_sections` at a time. A model failure on one
    target fails that target only."""
    try:
        pandoc = format_check.find_pandoc(settings.pandoc_path)
    except format_check.PandocUnavailable as error:
        raise jobs.JobError("pandoc_missing", retry=False) from error

    def one(item: _Work) -> tuple[RewriteResult | None, str | None]:
        def format_problems(draft: SectionDraft) -> list[str]:
            only_this = [format_check.Section(item.key, draft.markdown)]
            problems = format_check.check(only_this, assets=set(), pandoc=pandoc, only={item.key})
            return [problem.message for problem in problems]

        try:
            result = rewrite_text(
                llm,
                checker,
                key=item.key,
                section=item.section,
                original=item.original,
                instruction=item.instruction,
                evidence=evidence[item.row_id],
                extra_check=format_problems,
            )
        except (ModelTimeout, ModelRefused, ModelUnavailable) as error:
            return None, _MODEL_ERRORS[type(error)]
        except generation_sources.SourceUnavailable:
            raise  # every target would fail the same way: the Job fails (below)
        except Exception as error:  # noqa: BLE001 - one target's failure stays its own
            # The type only: a message may quote document text (rule 8). Retrying the
            # Job would re-bill every other target's model calls.
            logger.error("suggest target %s raised %s", item.row_id, type(error).__name__)
            return None, "internal_error"
        return result, None

    try:
        with ThreadPoolExecutor(max_workers=settings.generation_parallel_sections) as pool:
            results = list(pool.map(one, work))
    except generation_sources.SourceUnavailable as error:
        raise jobs.JobError(error.code, retry=False) from error
    return {item.row_id: result for item, result in zip(work, results, strict=True)}


def _claims(result: RewriteResult, evidence: list[Evidence], now: datetime) -> list[dict]:
    """Contract §4.5 claim objects, with evidence snapshots."""
    as_section = SectionResult(
        markdown=result.section or "", claims=result.claims, regenerations=result.regenerations
    )
    data = assemble.claims_file(as_section, evidence, now)
    return json.loads(data)["claims"] if data else []


# --- helpers -----------------------------------------------------------------------------


def _require_author_role(user: SessionUser) -> None:
    if user.role != Role.AUTHOR:
        raise Forbidden("Only an author can ask for or decide on suggestions.")


def _require_own_draft(version: VersionOut, user: SessionUser) -> None:
    if version.state != VersionState.DRAFT:
        raise Conflict("Only a draft can be changed. Start a new draft to edit this version.")
    if version.author_id != user.id:
        raise Forbidden("Only the author of this draft can change it.")


def _own_row(db: Session, user: SessionUser, suggestion_id: uuid.UUID) -> Suggestion:
    row = db.scalars(
        select(Suggestion)
        .where(Suggestion.id == suggestion_id, Suggestion.org_id == user.org_id)
        .with_for_update()
    ).first()
    if row is None:
        raise NotFound("Suggestion not found.")
    if row.created_by != user.id:
        raise Forbidden("Only the author who asked can decide on this suggestion.")
    return row


def _out(row: Suggestion, job: Job | None) -> SuggestionOut:
    state, code = row.state, row.failure_code
    if state == "pending" and job is not None and job.state == "failed":
        state, code = "failed", job.error_code  # the whole Job failed
    return SuggestionOut(
        id=row.id,
        request_id=row.request_id,
        section_key=row.section_key,
        scope=row.scope,
        instruction=row.instruction,
        original=row.original,
        proposed=row.proposed,
        claims=row.claims or [],
        state=state,
        failure_code=code,
    )


def _repos_dir() -> Path:
    return config.get_repos_dir()
