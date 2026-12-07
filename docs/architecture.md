# Architecture

Kept in step with the FYP report (Ch5). Update this file in the same PR as any change to components or data flow.

- Components: see report Fig 5.1. Owners per component go in the module plans (`docs/plans/modules/`, Components table).
- Module rule: Documentation and Meeting call the Memory API only; they never touch Qdrant, the parser or the knowledge base directly.
- Data: report Table 4.22. Every row has `org_id`.
- Jobs: PostgreSQL Job table, polled by workers; no message broker.
- Document rendering: Quarto (Pandoc for Word, Typst for PDF) renders a temporary copy of a document's files with a company template from `templates/<name>/v<N>/` (`app.export.quarto`, run as a background Job; ADR-0004). Code execution is off and the document cannot bring its own settings or extensions. Unapproved exports carry a DRAFT watermark on every page.
