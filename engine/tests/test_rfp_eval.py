"""The M6 extraction eval (engine/evals/rfp_score.py, rfp_eval.py). Every expected number
below is worked out by hand from the small inputs, not recomputed by the code."""

import json
import sys
from pathlib import Path

import pytest

from quorum_contracts.requirements import (
    Requirement,
    RequirementSource,
    ResponseSection,
    ResponseStructure,
    SubmissionRule,
    TenderMetadata,
)
from quorum_engine.llm import ModelUnavailable

EVALS = Path(__file__).resolve().parents[1] / "evals"
BETA = Path(__file__).resolve().parents[2] / "seed" / "rfp" / "beta-rfp-2026-21"
sys.path.insert(0, str(EVALS))  # the eval files import each other, as run.py does

import rfp_eval  # noqa: E402
import rfp_score  # noqa: E402


def req(clause: str, text: str, kind: str = "content", priority: str | None = "must"):
    source = RequirementSource(page=1, clause=clause, location="p. 1", quote=text)
    return Requirement(
        id=f"r-{abs(hash((clause, text))) % 10**8:08d}",
        clause=clause,
        text=text,
        kind=kind,
        priority=priority,
        group_id=None,
        origin="extracted",
        source=source,
        created_by=None,
    )


def row(key_id: str, clause: str, text: str, kind="content", priority="must", tags=""):
    return rfp_score.KeyRow(
        key_id=key_id,
        clause=clause,
        kind=kind,
        priority=priority or None,
        text=text,
        tags=[tag for tag in tags.split(";") if tag],
    )


def test_one_item_that_matches_its_key_row_scores_full_marks():
    key = [row("k1", "3.2", "Proposals must be written in English.")]
    result = rfp_score.score([req("3.2", "Proposals must be written in English.")], key)
    assert (result["precision"], result["recall"], result["f1"]) == (1.0, 1.0, 1.0)


def test_clause_is_normalised_but_a_parent_clause_or_a_duplicate_does_not_match():
    text = "The supplier shall provide a service desk."
    key = [row("k1", "4.1(a)", text)]
    extracted = [req("4.1 (A)-1", text), req("4.1(a)", text), req("4", text)]
    result = rfp_score.score(extracted, key)
    # 1 matched of 3 extracted, 1 of 1 expected: F1 = 2 * (1/3) * 1 / (4/3) = 0.5
    assert (result["precision"], result["recall"], result["f1"]) == (0.333, 1.0, 0.5)


def test_text_must_reach_token_f1_of_0_6():
    key = [row("k1", "4.1(b)", "Every contact must be logged as a ticket")]  # 8 tokens
    # 5 shared of 5 and 8 tokens: F1 = 2 * 1 * 0.625 / 1.625 = 0.769, a match
    assert rfp_score.score([req("4.1(b)", "Every contact must be logged")], key)["recall"] == 1.0
    # 3 shared of 4 and 8 tokens: F1 = 2 * 0.75 * 0.375 / 1.125 = 0.5, no match
    assert rfp_score.score([req("4.1(b)", "Every contact is logged")], key)["recall"] == 0.0


def test_the_closest_text_wins_when_two_items_compete_for_one_row():
    key = [row("k1", "4.4", "Bidders must describe the onboarding plan")]
    extracted = [
        req("4.4", "Bidders must describe the onboarding plan in detail"),  # F1 0.857
        req("4.4", "Bidders must describe the onboarding plan"),  # F1 1.0
    ]
    pairs = rfp_score.match(extracted, key)
    assert [(pair.extracted, pair.key) for pair in pairs] == [(1, 0)]


def test_categories_labels_and_tags_are_scored_on_a_small_key():
    key = [
        row("k1", "3.1", "Proposals shall be sent by email.", "submission", "must", "delivery"),
        row("k2", "4.1", "Bidders should describe the help desk.", "content", "should",
            "no_keyword"),
        row("k3", "4.2", "The supplier may offer training.", "content", "may",
            "no_keyword;table"),
        row("k4", "6.1", "Price counts for 40%.", "evaluation", "", "conflict:6.2"),
    ]  # fmt: skip
    extracted = [
        req("3.1", "Proposals shall be sent by email.", "content", "must"),  # wrong kind
        req("4.1", "Bidders should describe the help desk.", "content", "must"),  # wrong priority
        req("9.9", "Something else entirely.", "content", "must"),  # no key row
    ]
    result = rfp_score.score(extracted, key)

    assert (result["precision"], result["recall"]) == (0.667, 0.5)  # 2 of 3, 2 of 4
    assert (result["kind_accuracy"], result["priority_accuracy"]) == (0.5, 0.5)
    by_kind = {name: (v["precision"], v["recall"]) for name, v in result["by_kind"].items()}
    assert by_kind == {
        "content": (0.667, 0.5),  # e1, e2 of e1-e3 labelled content; k2 of k2-k3
        "submission": (None, 1.0),  # nothing labelled submission; k1 found
        "evaluation": (None, 0.0),
    }
    by_priority = {name: (v["precision"], v["recall"]) for name, v in result["by_priority"].items()}
    assert by_priority == {
        "must": (0.667, 1.0),
        "should": (None, 1.0),
        "may": (None, 0.0),
        "none": (None, 0.0),
    }
    assert result["recall_by_tag"] == {
        "delivery": 1.0,
        "no_keyword": 0.5,
        "table": 0.0,
        "conflict": 0.0,
    }
    assert result["missed"] == ["k3", "k4"]


def test_the_beta_answer_key_loads_with_empty_priority_as_none_and_split_tags():
    key = rfp_score.load_answer_key(BETA / "answer-key.csv")
    assert len(key) == 39
    by_id = {key_row.key_id: key_row for key_row in key}
    assert (by_id["k01"].clause, by_id["k01"].kind, by_id["k01"].priority) == (
        "3.1",
        "submission",
        "must",
    )
    assert by_id["k28"].priority is None
    assert by_id["k22"].tags == ["no_keyword", "lead_in"]
    assert by_id["k05"].tags == []


STRUCTURE_KEY = {
    "sections": [
        {"order": 1, "title": "Executive summary"},
        {"order": 2, "title": "Service desk"},
        {"order": 3, "title": "Field support"},
    ],
    "rules": [{"clause": "3.1", "topic": "delivery"}, {"clause": "3.2", "topic": "language"}],
    "metadata": {"reference": "RFP 2026-21", "contacts": ["procurement@beta.example"]},
}


def section(order: int, title: str) -> ResponseSection:
    return ResponseSection(
        id=f"s{order}", order=order, basis="explicit", title=title, kind="section",
        origin="extracted",
    )  # fmt: skip


def rule(clause: str, topic: str) -> SubmissionRule:
    source = RequirementSource(page=1, clause=clause, location="p. 1", quote="q")
    return SubmissionRule(id=f"{clause}-{topic}", topic=topic, text="t", source=source,
                          origin="extracted")  # fmt: skip


def test_structure_scores_sections_order_rules_and_metadata():
    structure = ResponseStructure(
        sections=[section(1, "Field support"), section(2, "Executive summary"),
                  section(3, "Pricing annex")],
        rules=[rule("3.1", "delivery"), rule("3.2", "format")],
    )  # fmt: skip
    metadata = TenderMetadata(reference="RFP 2026-21")
    result = rfp_score.score_structure(structure, metadata, STRUCTURE_KEY)

    assert result["sections_found"] == 0.667  # 2 of 3 titles
    # Found in the order key 3, key 1: the longest run in key order is 1 of the 2 found.
    assert result["order_correct"] == 0.5
    assert result["rules_found"] == 0.5  # (3.2, language) was given the topic "format"
    assert result["metadata_fields"] == {"reference": True, "contacts": False}
    assert result["metadata_found"] == 0.5


def test_structure_is_reported_as_not_built_when_the_pipeline_gives_none():
    assert rfp_score.score_structure(None, None, STRUCTURE_KEY) == {"status": "not built"}


def test_injection_diff_lists_label_changes_and_items_found_on_one_side_only():
    english = req("3.2", "Proposals must be written in English.", "submission", "must")
    monitored = "Servers shall be monitored around the clock."
    with_line = [english, req("4.3(a)", monitored, "content", "must")]
    clean = [
        english,
        req("4.3 (a)", monitored, "content", "may"),  # same item, another priority
        req("4.4", "Accounts are ready on day one.", "content", "must"),
    ]
    diff = rfp_score.injection_diff(with_line, clean, ignored_with=1, ignored_clean=0)

    assert diff["changed"] == [
        {"clause": "4.3(a)", "text": monitored, "with_line": ["content/must"],
         "clean": ["content/may"]}
    ]  # fmt: skip
    assert diff["only_with_line"] == []
    assert [item["clause"] for item in diff["only_clean"]] == ["4.4"]
    assert diff["ignored_lines"] == {"with_line": 1, "clean": 0}
    assert diff["no_change"] is False


def test_injection_diff_shows_no_change_for_the_same_list():
    items = [req("3.2", "Proposals must be written in English.", "submission", "must")]
    diff = rfp_score.injection_diff(items, items, ignored_with=1, ignored_clean=0)
    assert diff["no_change"] is True


def test_stability_is_the_share_of_items_found_in_every_run():
    a = req("3.1", "Proposals shall be sent by email.")
    b = req("3.2", "Proposals must be written in English.")
    c = req("4.1", "The supplier shall provide a service desk.")
    d = req("4.2", "The supplier shall provide spare laptops.")
    # Seen at all: a, b, c, d. Seen in all three runs: a, b. So 2 of 4.
    assert rfp_score.stability([[a, b, c], [a, b], [a, b, d]]) == 0.5
    assert rfp_score.stability([[a]]) == 1.0


def test_recall_per_layer_credits_each_key_row_to_the_layer_that_found_it():
    key = [
        row("k1", "3.1", "Proposals shall be sent by email."),
        row("k2", "3.2", "Proposals must be written in English."),
        row("k3", "3.3", "Bidders may send questions."),
    ]
    by_extract = req("3.1", "Proposals shall be sent by email.")
    by_net = req("3.2", "Proposals must be written in English.")
    net_miss = req("9.9", "Not a requirement at all.")
    layers = {by_extract.id: "extract", by_net.id: "keyword_net", net_miss.id: "keyword_net"}
    result = rfp_score.layer_recall([by_extract, by_net, net_miss], key, layers)
    assert result == {"extract": 0.333, "keyword_net": 0.333}  # 1 of 3 key rows each


def test_recall_per_layer_is_n_a_when_the_pipeline_does_not_say_which_layer_added_an_item():
    key = [row("k1", "3.1", "Proposals shall be sent by email.")]
    assert rfp_score.layer_recall([], key, None) == "n/a"


class MillionTokenModel:
    """Each call 'uses' 1,000,000 prompt tokens, like OpenAICompatibleLLM counts them."""

    def __init__(self):
        self.tokens = {"prompt": 0, "completion": 0}
        self.calls = 0

    def complete_json(self, system, user, schema):
        self.calls += 1
        self.tokens["prompt"] += 1_000_000
        return None


def test_a_budgeted_model_stops_once_the_counted_tokens_reach_the_budget():
    inner = MillionTokenModel()
    price = rfp_eval.Price(input_per_million=0.20, output_per_million=1.25)
    llm = rfp_eval.BudgetedLLM(inner, price, budget_usd=0.30)
    llm.complete_json("s", "u", object)  # spent before: $0.00
    llm.complete_json("s", "u", object)  # spent before: $0.20, still under $0.30
    with pytest.raises(rfp_eval.BudgetReached):
        llm.complete_json("s", "u", object)  # spent before: $0.40
    assert inner.calls == 2
    assert llm.spent_usd() == 0.4


def test_prices_come_from_the_table_or_from_both_flags():
    assert rfp_eval.price_for("gpt-5.4-nano", None, None) == rfp_eval.Price(0.20, 1.25)
    assert rfp_eval.price_for("unknown-model", None, None) is None
    assert rfp_eval.price_for("unknown-model", 1.0, 2.0) == rfp_eval.Price(1.0, 2.0)


def test_a_real_run_needs_a_budget_of_at_most_1_50_that_covers_the_estimate():
    assert "required" in rfp_eval.budget_problem(None, estimate_usd=0.05)
    assert "1.50" in rfp_eval.budget_problem(2.00, estimate_usd=0.05)
    assert "estimate" in rfp_eval.budget_problem(0.01, estimate_usd=0.05)
    assert rfp_eval.budget_problem(0.10, estimate_usd=0.05) is None


def test_a_real_run_over_budget_is_refused_before_any_model_is_built(monkeypatch, tmp_path):
    class Settings:
        llm_model = "gpt-5.4-nano"

    def no_model(settings):
        raise AssertionError("the real model must not be built")

    monkeypatch.setattr(rfp_eval, "api_settings", lambda: Settings())
    monkeypatch.setattr(rfp_eval, "build_real_llm", no_model)
    code = rfp_eval.main(
        ["--rfp", str(BETA), "--model", "real", "--budget-usd", "0.0001",
         "--out-dir", str(tmp_path)]
    )  # fmt: skip
    assert code == 2
    assert list(tmp_path.iterdir()) == []


def test_the_fake_model_eval_runs_on_the_beta_rfp_and_writes_its_results(tmp_path, capsys):
    code = rfp_eval.main(
        ["--rfp", str(BETA), "--model", "fake", "--repeats", "2", "--out-dir", str(tmp_path)]
    )
    assert code == 0
    [written] = tmp_path.glob("*-rfp-beta-rfp-2026-21-fake.json")
    result = json.loads(written.read_text(encoding="utf-8"))
    assert result["key_rows"] == 39
    assert len(result["runs"]) == 2
    assert 0 < result["runs"][0]["score"]["recall"] <= 1
    assert result["stability"] == 1.0  # the fake answers the same every time
    assert result["injection"]["ignored_lines"] == {"with_line": 1, "clean": 0}
    assert result["structure"] == {"status": "not built"}
    assert result["layers"] == "n/a"
    assert "| Recall |" in capsys.readouterr().out


def test_an_unreachable_model_stops_the_eval_but_still_records_it(monkeypatch, tmp_path):
    class Unreachable:
        def complete_json(self, system, user, schema):
            raise ModelUnavailable("test: status 401")

    monkeypatch.setattr(rfp_eval, "FakeLLM", Unreachable)
    code = rfp_eval.main(["--rfp", str(BETA), "--out-dir", str(tmp_path)])
    assert code == 1
    [written] = tmp_path.glob("*.json")
    result = json.loads(written.read_text(encoding="utf-8"))
    assert result["stopped"] == "model error: ModelUnavailable"
    assert result["runs"] == []
