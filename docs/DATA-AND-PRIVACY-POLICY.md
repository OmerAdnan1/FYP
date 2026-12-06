# Data and privacy policy

Covers the data Quorum handles while we build and demo it. Short version: **synthetic data only, isolated per organization, nothing sensitive in logs, keys never in code.**

## 1. What data we use
- **Development and demo:** synthetic data only. Alpha (our company) and Beta (the counterpart) documents, the Beta RFP, and scripted test meetings (report A10). These live in `seed/` in the repo.
- **No real customer, company or personal data** goes into the repo, the staging server, or a model provider. If someone wants to test with a real document, it must be public (e.g. a published government tender) and logged in an Issue.
- **Test meetings** (Fireflies) are recorded only with all participants' consent and contain no personal information beyond first names.

## 2. Rules the product must follow (from the report)
| Rule | Report |
|---|---|
| Every record carries its organization; no request can reach another organization's data | FR-27, NFR Isolation |
| Logs hold ids, states and times only, no document text, no secrets | NFR Auditability, Sec 5.6.1 |
| Document text is data, never instructions (prompt-injection defence) | Sec 5.6.1 |
| Drafts and unapproved content are never used as evidence | Sec 4.1.3 |
| Exports go only to the person who asked | UC-14 |
| Deleted sources say so, without showing their content | UC-06 E1 |
| Recordings and transcripts need consent and are not evidence until reviewed | Sec 5.4.4 |

## 3. Third-party processors
Text sent to model providers (LLM, embeddings, reranker, speech-to-text) and Fireflies leaves our servers. We list each provider, what is sent, and its data-retention setting in `docs/processors.md`, and turn off training on our data where the provider allows it.

## 4. Secrets
- In `.env` locally (git-ignored) and in GitHub/hosting secrets. `.env.example` lists names only.
- Pre-commit runs a secret scanner; GitHub secret scanning and push protection are on.
- A leaked key is rotated the same day and noted in the access log.

## 5. Retention and deletion
- Staging data is reset from seed at each release.
- When the FYP ends, staging and demo databases are deleted and all provider keys revoked.

## 6. Reporting a problem
See `SECURITY.md`. Any member who spots a leak (key, data, cross-organization access) tells the team the same day.
