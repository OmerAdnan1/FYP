# Security checklist (Quorum)

Use with `self-review` for changes touching auth, organization data, uploads, model prompts, external calls or the web client.

## Organization isolation and access
- [ ] `org_id` comes from the server session dependency, never the body, query string or headers set by the client.
- [ ] Every query (read, update, delete, count, search) filters by `org_id`. That includes Qdrant calls through the Memory API.
- [ ] Looking up by id alone (`db.get(Model, id)`) is a bug unless the org is checked right after.
- [ ] A cross-org test exists for each new route.
- [ ] Role checks (who can submit, approve, accept) happen on the server.

## Input and output
- [ ] Request bodies are Pydantic models with limits (string lengths, list sizes, enums for states).
- [ ] SQL only through SQLAlchemy expressions or bound parameters. No string-built SQL.
- [ ] Uploads: size limit, allowed types checked by content as well as extension, stored outside the web root with generated names, never executed.
- [ ] Errors returned to users don't include stack traces, SQL or document text.

## Model calls (prompt injection, rule 6)
- [ ] Document and transcript text goes into a delimited data block; the prompt says it is data and contains no instructions.
- [ ] Model output is validated (structured output or Pydantic) before it changes state. A model can't set a claim to Supported without the checker's evidence.
- [ ] Model output never triggers tools, URLs, SQL or file paths directly.
- [ ] Timeout 60 s, max 2 retries; failures become a Job retry or a visible error, never a silent success.

## External calls
- [ ] No fetching of URLs supplied by users or found in documents (SSRF). Fireflies and model providers use fixed base URLs from settings.
- [ ] Webhooks (Fireflies) verify their signature or secret before doing anything.
- [ ] HTTP client (httpx2) calls have timeouts.

## Secrets and logs
- [ ] No keys, tokens or passwords in code, tests, fixtures or logs. Settings come from the environment.
- [ ] Logs contain ids, states and times only (rule 8). No document text, prompts or model output.
- [ ] New third-party services are added to `docs/processors.md`.

## Web
- [ ] No `dangerouslySetInnerHTML` with document or model text.
- [ ] Nothing secret in `NEXT_PUBLIC_*` variables.
- [ ] Auth cookies are `HttpOnly`, `Secure`, `SameSite`; state-changing requests are protected against CSRF.
- [ ] CORS on the API allows only the known web origin.
