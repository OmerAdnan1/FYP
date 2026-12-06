# AI usage policy (Claude and other assistants)

We use AI to move faster, not to stop thinking. The person who opens a PR owns every line in it, however it was written.

## 1. Allowed uses
- Writing code, tests, migrations and docs **in the repo**, with Claude Code reading `CLAUDE.md`.
- Explaining code, debugging, reviewing a diff, drafting Issues and ADRs.
- Planning and design discussion (keep the outcome in an Issue or ADR, not only in a chat).

## 2. Never give an AI tool
- API keys, passwords, `.env` contents, tokens (Claude Code is blocked from reading `.env` in `.claude/settings.json`).
- **Real client or company documents, real tenders, real meeting recordings or transcripts.** Use the synthetic Alpha/Beta data only (report A10).
- Other people's personal data (names, emails, phone numbers) beyond the team's own.
- University-restricted material, unless the instructor allows it.

## 3. How we work with Claude Code
1. Start from an Issue. Give Claude the Issue text and the relevant report refs.
2. Ask for a **plan first** for anything over ~50 lines; check it against the module plan and contracts.
3. Let it work on **your feature branch only**. It does not push to `main`, change CI secrets or merge.
4. **Read every diff** before committing. Run the tests yourself.
5. Shared files (`contracts/`, migrations, `CLAUDE.md`, CI) change only through a PR both people approve, even if Claude wrote the change.
6. If Claude gets the project wrong more than once, fix `CLAUDE.md` in a PR, so the next session gets it right.

## 4. Disclosure
- PR template has an "AI use" line: none / assisted / mostly generated, and what you checked.
- Commits made with Claude Code keep its `Co-Authored-By` line.
- The FYP-2 report states honestly where AI tools were used, as the course requires. Never claim AI output was measured or tested if it wasn't.

## 5. Privacy settings (each member, once)
- In your Claude account, open **Settings → Privacy** and turn off use of your chats for model training if you don't want them used.
- Same for any other AI tool: check whether prompts are used for training and turn it off.

## 6. Quorum's own AI features
The product itself sends document text to model providers. That is covered by the Data and Privacy Policy, not this file.
