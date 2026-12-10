"""A counterpart needs a real name."""

import pytest
from pydantic import ValidationError

from quorum_contracts.counterparts import CounterpartCreate


def test_counterpart_name_is_trimmed() -> None:
    assert CounterpartCreate(name="  Beta Manufacturing  ").name == "Beta Manufacturing"


@pytest.mark.parametrize("name", ["", "   ", "x" * 201])
def test_counterpart_name_cannot_be_blank_or_too_long(name: str) -> None:
    with pytest.raises(ValidationError):
        CounterpartCreate(name=name)
