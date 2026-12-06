---
name: tdd
description: Test-driven development for this repo (pytest for api/engine, Vitest and Playwright for web). Use when adding a feature, fixing a bug or changing behaviour, and from implement-plan for each task.
---

# Test-driven development

## The loop, one behaviour at a time
1. **Red.** Write one test for the next behaviour. Run it and see it fail for the right reason.
2. **Green.** Write the smallest clear code that passes.
3. **Refactor.** Tidy names and duplication with the tests green.
4. Repeat. Work in thin vertical slices (route → service → database for one behaviour), not "all tests first, then all code".

For a bug: first write a test that reproduces it, then fix.

## What to test
- Behaviour through the public surface: an API endpoint via `TestClient`, a service function, a component as the user sees it. Not private helpers or internal calls.
- Every branch that matters: errors, empty input, permission denied.
- The report rules, as their own tests:
  - cross-org: org B can't read or change org A's data (every route);
  - a submitted version can't be edited; editing creates a Draft with `based_on`;
  - claim states are only the allowed ones; an unsupported claim becomes Gap after two regenerations;
  - prices, dates and quantities from documents are "missing input";
  - drafts are never returned as evidence;
  - logs contain no document text.
- No coverage percentage target. CI runs everything; a reviewer asks "what would break without this test?".

## Python (api/, engine/)
```python
def test_submitted_version_cannot_be_edited(client, alpha_org, submitted_version):
    response = client.patch(
        f"/versions/{submitted_version.id}",
        json={"body": "changed"},
        headers=alpha_org.auth_headers,
    )
    assert response.status_code == 409
```
- Fixtures for orgs (Alpha, Beta), sessions and sample data in `conftest.py`, built from synthetic seed data only.
- `USE_FAKES=true`: fake model and Memory responses are fixed and deterministic. No network in tests.
- Run from the repo root: `uv run pytest -q` (or one file while iterating: `uv run pytest api/tests/test_health.py`).

## Web (web/)
- Vitest and Testing Library for components and functions with logic. Query by role and label, like a user.
- Playwright for the demo flows (Memory, Documentation, Meeting) against seeded data. Use `getByRole` and `data-testid`. Keep traces on failure. A flaky test gets `test.fixme` and an Issue, never a silent retry loop.

## Rules
- Fix the code, not the test, unless the test is wrong. If it is, say why.
- Never delete or weaken a failing test to get green.
