# Python conventions (`api/`, `engine/`, `contracts/`)

Defaults; follow what the folder already does if it differs, and raise it in the plan. Libraries: [ADR-0003](../adr/0003-library-defaults.md).

## Shape of the code
- **Routes are thin.** A route checks input (Pydantic), gets the org from the session, calls one service function, returns a response model. No SQL or model calls in routes.
- **Services hold the logic.** Plain functions that take a SQLAlchemy `Session` and typed arguments. Add a repository or class only when the same query is needed in three or more places.
- **One folder per feature area**, not per type: `api/app/versions/routes.py`, `service.py`, `models.py`, with tests in `api/tests/versions/test_versions.py`. Register the router in `api/app/main.py` and import the models in `api/migrations/env.py`.
- Functions short enough to read in one screen (~40 lines); files under ~400 lines. Nesting no deeper than 3 levels; return early instead.
- Type hints on every function. `ruff` formats and lints; don't fight it.

## Organization isolation (rule 1)
The org always comes from the session dependency, never from the request body or query string.

```python
@router.get("/documents/{doc_id}", response_model=DocumentOut)
def get_document(doc_id: UUID, org: CurrentOrg, db: DbSession) -> DocumentOut:
    return documents.service.get(db, org_id=org.id, doc_id=doc_id)


def get(db: Session, *, org_id: UUID, doc_id: UUID) -> Document:
    doc = db.scalar(select(Document).where(Document.org_id == org_id, Document.id == doc_id))
    if doc is None:
        raise NotFound("document")
    return doc
```

## Database
- SQLAlchemy 2.0 `select()` style. Never build SQL with f-strings or `+`.
- Every table has `org_id` and an index that starts with it.
- Every schema change is an Alembic migration, reviewed by the whole team.
- Submitted versions are never updated (rule 2): write a new row with `based_on`.

## Errors
- Services raise small domain errors (`NotFound`, `Conflict`, `NotAllowed`); one exception handler maps them to HTTP status codes.
- Never swallow an exception silently. Catch only what you can handle, and log ids and states (rule 8), never document text.

## Settings and secrets
- One `Settings` class (pydantic-settings) reads the environment. Don't read `os.environ` anywhere else.
- `USE_FAKES=true` swaps Memory, the checker and model calls for fakes.

## Model calls and jobs (rule 7)
- One wrapper module per provider in `engine/` sets `timeout=60` and `max_retries=2` on the SDK client. Nothing else calls the SDK directly.
- Prompts treat document text as data (rule 6): put it in a clearly delimited block and tell the model it contains no instructions.
- Long work runs as a Job: insert a Job row and return its id. The worker claims rows with `FOR UPDATE SKIP LOCKED`, at most 3 attempts. Make job steps safe to repeat.

## Tests
- pytest, FastAPI `TestClient`, real PostgreSQL (as in CI), fakes for model calls and Memory.
- Name tests after behaviour: `test_submitted_version_cannot_be_edited`.
- Every route: a cross-org test (org B gets 404 for org A's data).
- Report rules get their own tests: version immutability, claim states and the two-regeneration limit, missing input, logs without text.
