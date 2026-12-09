"""What the web app sees of a Job while it polls."""

import uuid

from pydantic import BaseModel


class JobOut(BaseModel):
    id: uuid.UUID
    kind: str
    state: str  # queued, running, succeeded, failed
    attempts: int
    error_code: str | None
    result: dict | None  # ids only, e.g. {"render_output_id": "…"}
