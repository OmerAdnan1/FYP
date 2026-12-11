from quorum_contracts.requirements import Requirement, ResponseStructure
from quorum_engine.requirements.grouping import GroupAnswer, assign


def test_an_ambiguous_assignment_goes_to_other():
    items = [
        Requirement(
            id=k,
            text=k,
            clause="",
            origin="added",
            kind="content",
            group_id=None,
            source=None,
            created_by=None,
            priority="must",
        )
        for k in ["a", "b"]
    ]

    class Model:
        def complete_json(self, system, user, schema):
            return GroupAnswer(
                groups=[
                    {"name": name, "ids": ids}
                    for name, ids in [
                        ("Desk", ["a", "b"]),
                        ("Support", ["b"]),
                        ("Staff", []),
                        ("Terms", []),
                        ("Quality", []),
                    ]
                ]
            )

    groups = assign(items, ResponseStructure(), Model())
    names = {g.id: g.name for g in groups}
    assert [names[r.group_id] for r in items] == ["Desk", "Other"]
