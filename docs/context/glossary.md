# Glossary

Domain terms, as the report and the code use them. Add a term when an Issue, the report or a review uses a word that could be misread. Use these exact words in code, UI and tests.

| Term | Meaning |
|---|---|
| Organization (`org_id`) | The customer company that owns data. Every row and every query carries `org_id`, taken from the server session. |
| Memory | The module that stores and retrieves organization knowledge. Other modules reach it only through the Memory API. |
| Documentation | The main demo module: drafting documents section by section with evidence. |
| Meeting | The module that turns meeting transcripts into knowledge (Fireflies import, upload as fallback; ADR-0002). |
| Draft | An editable document version. Never used as evidence. |
| Submitted version | A version sent for review. It never changes; edits create a new Draft with `based_on` pointing to it. |
| Approval | A person's sign-off on one exact version. |
| Evidence | Approved content a claim can be checked against. Drafts and unapproved content are never evidence. |
| Claim | A statement in a draft that the claim checker tests against evidence. |
| Supported / Partial / Conflict / Gap | The only claim states. Gap = not supported after at most two regenerations. |
| Uncertain | The extra claim state used by the Meeting module. |
| Missing input | A price, date or quantity found only in documents. It stays missing until a person supplies a current value. |
| Input placeholder | `{{< input key >}}` in a section. Prints the value a person supplied in `data/inputs.json`, or a highlighted "INPUT NEEDED". This is how a missing input appears in a document. |
| Gap placeholder | `{{< gap "what is missing" >}}` in a section. Prints a highlighted "MISSING: …" box. A claim in state Gap becomes one; a version with any gap can't be approved. |
| Template ref | `<name>@v<N>`, for example `alpha-tender@v1`: one exact version of a company template in `templates/<name>/v<N>/`. A document records it so it always renders the same way. |
| Reference doc | The Word file (`reference.docx`) whose styles, header and footer Pandoc copies into every Word export. Built from `template.json` by `app.export.template_build`; for an unapproved export the renderer adds the watermark to a copy's header. |
| Suggestion | A proposed change the system offers. Only a person accepts it. |
| Project | What the guided flow calls one document from brief to export. Today a project is a document; projects have no table of their own yet (#42). |
| Stage | One of the eight guided-flow steps, in order: Brief, Template, Requirements, Evidence, Checklist, Draft, Review, Export. A returned version is back at Draft. |
| Brief | The first step: the RFP file (if any), what the author needs, the counterpart, the deadline and the project name. Guides tone; adds no facts. |
| Checklist | The step before drafting: a person confirms what the response must contain, picks between conflicting values, and gives missing inputs with a source note. |
| Open item | Something the draft still shows as unresolved: an unsupplied input, a Conflict or a Gap. |
| Demo data | Synthetic fixtures (`web/lib/projects/demo-data.ts`) for guided-flow screens with no backend yet. Shown only with `NEXT_PUBLIC_DEMO_DATA=true`, always labelled "Demo data". |
| Job | A row in the PostgreSQL Job table for long work, polled by a worker. Max 3 attempts. |
| Alpha / Beta | The synthetic demo organizations in `seed/`. The only data allowed. |
| Counterpart | The other company a meeting is with (e.g. Alpha's counterpart "Beta Manufacturing"). Every meeting has one (FR-11); the user picks it on Import or Upload. Shared table `counterparts`, unique name per organization. |
| Common transcript | `CommonTranscript` in `contracts`: title, date, participants and segments. Fireflies and uploads are both converted into it, and only it is saved. |
| Segment | One speaker turn of a transcript: speaker label, start and end in milliseconds, text. |
| Transcript version | One saved version of a meeting's transcript. Never changed: a correction (Phase 2) adds a new version. Imports create version 1. |
| Reference notes | Fireflies' own overview and action items. Shown as "Fireflies notes (reference only)"; never outcomes or evidence. |
| Sync now | Lists the recent Fireflies meetings (up to 50) the organization hasn't imported yet. Saves nothing; each meeting is then imported with "Import". |
| Same-call detection | A meeting's `content_hash` is a SHA-256 of its spoken words only. A new meeting with the same words as one the organization already has is "already in Quorum", whichever source it came from. |
| `USE_FAKES` | Setting that replaces Memory and the checker with stubs, so no paid model calls are made. |
