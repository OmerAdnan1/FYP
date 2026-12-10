# Third-party processors

Every outside service that receives Quorum data. Update this when a provider is added.

| Provider | Used for | Data sent | Training on our data | Retention setting | Account owner |
|---|---|---|---|---|---|
| LLM provider | drafting, claim checks | section text, evidence passages (synthetic) | off / not used for API | | team account |
| Puter (`api.puter.com`, OpenAI-compatible API) | M7 drafting model calls (default `LLM_BASE_URL`) | requirement text, evidence passages, prompts and drafted sections (synthetic) | to confirm in Puter's terms | to confirm | the Puter account whose token is in `LLM_API_KEY` (to confirm) |
| OpenAI, behind Puter | the GPT model Puter forwards M7 calls to | the same as Puter | to confirm (Puter's agreement with OpenAI) | to confirm | Puter |
| Embeddings provider | indexing | passage text (synthetic) | | | team account |
| Reranker provider (if used) | knowledge base reranking | query and passage text (synthetic) | | | team account |
| Fireflies.ai | meeting transcripts | test meeting audio and transcript | | | team account |
| Qdrant hosting (e.g. Qdrant Cloud, if not self-hosted) | vector store for staging/demo | passage text and embeddings (synthetic) | n/a | reset per release | team account |
| Hosting | staging/demo | all staging data (synthetic) | n/a | reset per release | team account |
