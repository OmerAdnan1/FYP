# kb

The existing Agentic-RAG knowledge base goes here. Bring it in with its own Issue and PR.

- Other modules never import from `kb/`. Documentation and Meeting reach it only through the Memory API.
- Qdrant has one collection per organization (ADR-0001), and every search filters by `org_id`.
- Indexed data and stores stay out of git (`kb/storage/` is ignored).
- ruff skips `kb/` until the imported code has been cleaned up (root `pyproject.toml`).
