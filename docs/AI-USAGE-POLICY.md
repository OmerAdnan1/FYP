# AI usage policy (Claude, Codex and other assistants)

We use AI to move faster, not to stop thinking. The person who opens a PR owns every line in it, however it was written.

## 1. Allowed uses
- Writing code, tests, migrations and docs **in the repo**, with the agent reading `AGENTS.md` (Claude Code reads it through `CLAUDE.md`).
- Explaining code, debugging, reviewing a diff, drafting Issues and ADRs.
- Planning and design discussion (keep the outcome in an Issue or ADR, not only in a chat).

## 2. Never give an AI tool
- API keys, passwords, `.env` contents, tokens (Claude Code is blocked from reading `.env` in `.claude/settings.json`).
- **Real client or company documents, real tenders, real meeting recordings or transcripts.** Use the synthetic Alpha/Beta data only (report A10).
- Other people's personal data (names, emails, phone numbers) beyond the team's own.
- University-restricted material, unless the instructor allows it.

## 3. How we work with AI coding agents
1. Start from an Issue. Give the agent the Issue number (it reads it with `gh`) and the relevant report refs.
2. **Plan first**: the agent writes the plan in `docs/plans/` (`make-plan` skill) and stops. You check it against the module plan and contracts and approve it; the agent never approves its own plan.
3. Let it work on **your feature branch only**. It does not push to `main` or `dev`, change CI secrets or merge.
4. **Read every diff** before committing. Run the tests yourself.
5. Shared files (`contracts/`, migrations, `AGENTS.md`, `CLAUDE.md`, `.agents/`, `.claude/`, CI) change only through a PR the whole team approves, even if an agent wrote the change.
6. If an agent gets the project wrong, it writes a line in `docs/context/lessons.md`; the second time, fix `AGENTS.md` in a PR, so every agent gets it right.
7. Switching tools (Claude Code ↔ Codex) is fine: run the `handoff` skill first, so the plan's Handoff section says where things stand.

## 4. Disclosure
- PR template has an "AI use" line: none / assisted / mostly generated, and what you checked.
- Commits and PRs carry no AI co-author or "generated with" lines (turned off in `.claude/settings.json`). AI use is disclosed in the PR's "AI use" line instead, which stays in the history because squash-merge commits use the PR description (repo setting, see `docs/SETUP-CHECKLIST.md`).
- The FYP-2 report states honestly where AI tools were used, as the course requires. Never claim AI output was measured or tested if it wasn't.

## 5. Privacy settings (each member, once)
- In your Claude account, open **Settings → Privacy** and turn off use of your chats for model training if you don't want them used.
- Same for any other AI tool: check whether prompts are used for training and turn it off.

## 6. Quorum's own AI features
The product itself sends document text to model providers. That is covered by the Data and Privacy Policy, not this file.
