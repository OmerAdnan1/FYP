# Domain Docs

How the engineering skills (Matt Pocock's pack) should use this repo's domain documentation. This repo is **single-context**, but the files are not at the root:

## Before exploring, read these

- **`docs/context/glossary.md`**: the glossary (this repo's `GLOSSARY.md`). There is no root `GLOSSARY.md`; don't create one.
- **`docs/adr/`**: read ADRs that touch the area you're about to work in.
- **`docs/contract.md`**: the shared contract between modules.
- **`docs/context/codemap.md`** if you don't know where things are, and **`docs/context/lessons.md`** for known gotchas.
- The plan for your branch in **`docs/plans/`**.

If something you need isn't there, proceed; `/domain-modeling` (reached through `/grill-with-docs`) adds terms and ADRs when they are actually settled.

## Where `/domain-modeling` writes

- New or changed terms: `docs/context/glossary.md`, in its existing table format.
- New decisions: `docs/adr/NNNN-<slug>.md`, next free number, in the format of the existing ADRs (see `.agents/skills/adr/SKILL.md`). A new ADR starts as `Status: Proposed`; only a person accepts it.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in the glossary. Don't drift to synonyms the glossary avoids.

If the concept you need isn't in the glossary yet, either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag ADR and report conflicts

If your output contradicts an existing ADR, say so explicitly rather than overriding it silently:

> _Contradicts ADR-0007 (…), but worth reopening because…_

The FYP report is the spec. When code and the report disagree, ask before changing either (`AGENTS.md`).
