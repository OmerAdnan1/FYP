# Project context

Everything an AI agent (or a new person) needs that isn't obvious from the code. Any agent can read it, so you can switch between Claude Code, Codex or another tool and carry on. Keep each file short and true; delete lines that stop being true.

| File | What it holds | Read it when |
|---|---|---|
| [`../../AGENTS.md`](../../AGENTS.md) | Rules, workflow, commands | Always (agents load it automatically) |
| [`lessons.md`](lessons.md) | Corrections and gotchas learned while working | Before starting a task |
| [`codemap.md`](codemap.md) | Where things live, entry points | You don't know where something is |
| [`glossary.md`](glossary.md) | Domain terms (claim states, versions, Gap…) | A term in an Issue or the report is unclear |
| [`python.md`](python.md) | Conventions for `api/`, `engine/`, `contracts/` | Before editing Python |
| [`web.md`](web.md) | Conventions for `web/` | Before editing the frontend |
| [`styling.md`](styling.md) | Colours, type, layout, UI components and patterns for `web/` | Before building or restyling a screen |
| [`agent-setup.md`](agent-setup.md) | How the agent tooling is set up, Codex notes, recommended add-ons | Setting up a machine or changing the tooling |
| [`skill-workflow.md`](skill-workflow.md) | Which skill (pack or ours) runs at each step, and the team rules on top | Starting any task in Claude Code |
| [`../plans/`](../plans/) | One plan per module and per Issue, with Handoff notes | Starting or continuing work |
| [`../adr/`](../adr/) | Decisions and why | Before changing a decision |
| [`../architecture.md`](../architecture.md) | Components and data flow | Changing components or data flow |

## Where session memory lives
There is no hidden memory. State that must survive a session goes in the repo:
- Work in progress → the **Handoff** section of the branch's plan.
- Something learned → `lessons.md`, `glossary.md` or `codemap.md`.
- A decision → an ADR.
