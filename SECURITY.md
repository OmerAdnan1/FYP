# Security

## Reporting
Found a leaked key, real data in the repo, or a way to read another organization's data? Tell the team in the team chat **the same day**. Write up what, where and when privately: use the repo's **Security** tab → **Report a vulnerability** (private vulnerability reporting), never a public Issue.

## What we do
- Leaked key: revoke and rotate it the same day, remove it from history if committed, note it in the access log.
- Cross-organization access bug: highest priority, blocks any release or demo until fixed and tested.
- GitHub secret scanning, push protection, Dependabot alerts and private vulnerability reporting must be on for this repo (Settings → Advanced Security; [setup checklist](docs/SETUP-CHECKLIST.md) item 8). Pre-commit and CI also run gitleaks.

## Scope
This is a student project with synthetic data only. It is not a production service.
