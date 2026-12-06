# engine

The AI work behind Quorum: requirement extraction, the drafting workflow, the claim checker and suggestions. A plain Python library used by `api/` (and its background jobs).

- Plan each component in `docs/plans/` before building it, and measure it with the `engine-eval` skill.
- Knowledge comes from the Memory API, never from `kb/` directly.
- Model calls go through one wrapper per provider (60 s timeout, max 2 retries). With `USE_FAKES=true` they return fixed fake results.
- Conventions: [`docs/context/python.md`](../docs/context/python.md).
