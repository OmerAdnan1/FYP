# Accounts and access

Set these up in week 0 so nobody is blocked later. **Rule: every shared service is owned by a team account or by two people, never by one person alone.** Keys live in the password manager and in GitHub/hosting secrets, never in chat, code or documents.

| # | Service | Why | Owner / access | Plan and limit | Where the key lives |
|---|---|---|---|---|---|
| 1 | Shared team email (e.g. a Gmail for the FYP) | Owns all team accounts below, so access survives if someone leaves | Every member knows the password (in password manager), 2FA on | Free | Password manager |
| 2 | Password manager (Bitwarden free, shared collection) | One safe place for every password and API key | All members | Free | — |
| 3 | GitHub repo (`OmerAdnan1/FYP`, public) | Code, Issues, PRs, CODEOWNERS | OmerAdnan1 owner; the other members have Write access; supervisor read-only if wanted | Free (stays public so branch protection works on the free plan) | — |
| 4 | GitHub Student Developer Pack | Free GitHub Pro, Copilot, hosting credits | Each student applies | Free | — |
| 5 | LLM provider (Anthropic / OpenAI) | Drafting, claim checking, embeddings | Team account from #1; each dev gets their own key | **Monthly spend limit set** (e.g. USD 20) and email alert at 50% | Password manager → `.env` locally, GitHub secret for CI evals |
| 6 | Reranker provider (if used) | Knowledge base reranking | Team account | Free tier / limit | same |
| 7 | Fireflies.ai (Meeting module) | Meeting transcripts | Team account; the account owns all test meetings | Free (upload needs paid) | same |
| 8 | Hosting: web (e.g. Vercel) | Staging/demo web app | Team account, connected to the GitHub org | Free tier | Hosting env vars |
| 9 | Hosting: API + PostgreSQL + Qdrant (e.g. Render, Railway, Fly, or Qdrant Cloud free tier) | Staging/demo backend; Fireflies webhooks need public HTTPS | Team account | Free/student credits; **decide in an ADR** | Hosting env vars |
| 10 | Claude (claude.ai / Claude Code) | AI assistance under the AI usage policy | Each member's own account | Personal | — |
| 11 | Team chat (WhatsApp/Discord/Slack) | Daily stand-up, quick questions | All members | Free | — |

## Rules
- **2FA on every account.** Recovery codes in the password manager.
- **Least privilege:** CI gets only the keys it needs; production/demo keys differ from dev keys.
- **Rotate a key immediately** if it is ever pasted in chat, a commit, a screenshot or an AI prompt. GitHub secret scanning will warn you; treat that as an incident.
- **Offboarding:** if someone leaves, remove them from the org, rotate shared keys, change the shared email password.
- Keep a short **access log** in the password manager notes: who has what, since when.
