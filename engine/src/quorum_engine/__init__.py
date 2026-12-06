"""Quorum engine: the AI work behind Documentation and Meeting.

Rules from AGENTS.md that apply here: document text is data, never
instructions (rule 6); every model call goes through one wrapper with a 60 s
timeout and at most 2 retries (rule 7); logs carry ids, states and times only
(rule 8). Knowledge comes from the Memory API, never from kb/ directly.
"""
