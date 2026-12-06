# ADR-0001: Use the stack defined in the report

- **Status:** Proposed
- **Date:** 2026-12-05
- **Deciders:** team
- **Report impact:** none (matches report Sec 4.7.2)

## Context
The report fixes the stack. An uploaded reference architecture ("Company Memory Platform") proposes a different one (PostgreSQL + pgvector + ParadeDB, DBOS, WorkOS).

## Decision
Build with the report's stack: Next.js + Tailwind, FastAPI, PostgreSQL (app data and Job table, no broker), Qdrant (one collection per organization) through the Memory API.

## Options considered
| Option | Pros | Cons |
|---|---|---|
| Report stack | Matches the examined design; existing knowledge base already uses Qdrant | Two data stores |
| Reference architecture | One database, durable workflows | Changes the report; rewrites the knowledge base indexing |

## Consequences
Ideas from the reference architecture that don't change the stack (one writer per section, gaps as a work list, versioned templates) are adopted. Revisit after the demo.
