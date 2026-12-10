# pstack model configuration

This project's sheet. In this repository it replaces the user's pstack-models.md; ignore that sheet's lines.

Per-role model overrides for pstack skills. Each pstack SKILL.md names its defaults in a Models section; the values here override those defaults. Delete a line to fall back to the skill default. A value of `inherit-parent` or `auto` runs that role on the parent session's model. A model may carry a reasoning effort, as in `opus @xhigh`. `session hook: off` stops pstack's startup hook from injecting the poteto-mode mandate.

Panels are cut from four models to two to save tokens, and the startup hook is off: it routed every multi-file task into poteto-mode, a second workflow next to docs/context/skill-workflow.md (team decision, 2026-12-10). pstack skills still work when called.

feature, refactoring: sonnet
bug-fix: opus
perf-issue: opus
hillclimb: opus
judgment and prose: opus
strongest judgment: opus
arena runners: opus, sonnet
arena cross-judge pool: opus, sonnet
swarm workers: sonnet
interrogate reviewers: opus, sonnet
thermos reviewers: opus
no-comments reviewer: sonnet

default effort: session
session hook: off
