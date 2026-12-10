# Web conventions (`web/`)

Defaults; follow what the folder already does if it differs, and raise it in the plan. Libraries: [ADR-0003](../adr/0003-library-defaults.md).

How screens look (tokens, components, patterns): [`styling.md`](styling.md).

## Structure
- Next.js App Router. **Server components by default**; add `"use client"` only to components that need state, effects or browser events.
- Organize by feature: `app/documents/[id]/page.tsx`, with the feature's components next to it. Shared UI in `components/ui` (shadcn/ui, copied in) and `components/`.
- Components under ~200 lines. Split by responsibility, not by size alone.

## Talking to the API
- One small client in `lib/api.ts`. Types come from FastAPI's OpenAPI schema via openapi-typescript into `lib/api-types.ts` (generated: never edit by hand, regenerate after API changes).
- Fetch in server components where possible. For job progress, poll the Job endpoint with a small hook; stop polling when the job finishes.
- Show loading, empty and error states for every fetch. Never show a raw error object to the user.
- The browser never sends `org_id`; the API takes it from the session (rule 1).

## State and forms
- React state and URL search params. No global store.
- Update state immutably (`setItems(items => [...items, item])`), never mutate arrays or objects in place.
- Native `<form>` with server actions or a simple submit handler. Add zod and react-hook-form only when a plan needs complex validation.

## UI rules from the report
- Claim states always show their exact name (Supported, Partial, Conflict, Gap, Uncertain), with text, not colour alone.
- Suggestions and conflict resolution always need a user action (rule 9). No auto-accept.
- A submitted version is read-only in the UI; editing starts a new Draft (rule 2).

## Quality
- TypeScript strict. No `any`, no `@ts-ignore` without a comment saying why.
- No `console.log` left in committed code.
- Accessible by default: labels on inputs, buttons are `<button>`, keyboard works, focus is visible.

## Tests
- Vitest and Testing Library for components and functions with logic.
- Playwright for the demo flows (Memory, Documentation, Meeting) against seeded Alpha/Beta data. Use roles and `data-testid`, not CSS selectors. Keep traces on failure.
