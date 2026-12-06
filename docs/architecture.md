# Architecture

Kept in step with the FYP report (Ch5). Update this file in the same PR as any change to components or data flow.

- Components and their owners: see report Fig 5.1 and `dev-plan/documentation-two-person-split.md` (P1-P8).
- Module rule: Documentation and Meeting call the Memory API only; they never touch Qdrant, the parser or the knowledge base directly.
- Data: report Table 4.22. Every row has `org_id`.
- Jobs: PostgreSQL Job table, polled by workers; no message broker.
