# ADR-0002: Import online meetings from Fireflies.ai

- **Status:** Proposed
- **Date:** 2026-12-05
- **Deciders:** team
- **Report impact:** scope change: report assumption A11 and Sec 5.2.2 say no meeting-platform integration

## Context
The Meeting module needs transcripts. The report assumed manual transcript upload.

## Decision
Import finished meetings from Fireflies.ai (polling in development, webhooks once hosted). Transcript upload stays as the fallback.

## Consequences
Needs a team Fireflies account and, for webhooks, a public HTTPS backend. Must be stated as a scope change in the FYP-2 report and at the demo.
