"""Counterparts: the external organizations that meetings and documents concern (Table 4.23)."""

import uuid
from typing import Annotated

from pydantic import BaseModel, StringConstraints

CounterpartName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class Counterpart(BaseModel):
    id: uuid.UUID
    name: str


class CounterpartCreate(BaseModel):
    """What "Add counterpart" sends. The organization comes from the session, never from here."""

    name: CounterpartName
