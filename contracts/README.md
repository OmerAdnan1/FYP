# contracts

Shared Pydantic types used by `api/`, `engine/` and (through the API's OpenAPI schema) `web/`.

**Don't change without being asked.** Every module depends on these types, so the whole team approves changes (CODEOWNERS). A breaking change uses a `feat!:` commit and says so in the PR.
