from app.memory_adapter.schemas import EvidenceQuery


def test_long_query_preserves_first_500_characters() -> None:
    text = "alpha " * 100
    assert EvidenceQuery(text=text).text == text[:500]
