"""Scoring for the M6 extraction eval (plan phase 7, AT-07, ticket #44). Pure functions:
no model, no files except the key loaders.

Matching rules (fixed before any run, as the plan requires; change them only in a new
results note, never to improve a number):

1. **Clause.** An extracted requirement can match a key row only if both clauses are the
   same after normalising: lower case, spaces and brackets removed, and a split suffix
   such as "-1" dropped. So "4.1(a)", "4.1 (A)" and "4.1(a)-2" are all "4.1a".
   A different clause never matches, even a parent clause ("4" is not "4.1(a)").
2. **Text.** The token F1 between the two texts is at least 0.6. Tokens come from
   `normalize_for_match` (case, punctuation and spaces ignored) and are compared as
   multisets: precision = shared tokens / extracted tokens, recall = shared tokens / key
   tokens, F1 = 2PR / (P + R).
3. **One-to-one, greedy best first.** Every allowed pair is listed with its token F1. Pairs
   are taken from the highest F1 down (ties: earlier key row, then earlier extracted item)
   and a pair is kept only when neither side is matched yet. Greedy is not always the best
   possible assignment, but with clause filtering the candidate sets are tiny, so the two
   agree on the Beta key.
4. **Labels do not affect matching.** Kind and priority are scored separately, on the
   matched pairs (kind accuracy, priority accuracy). A missing priority counts as "none".

Per category (kind or priority): recall = matched key rows of that category / key rows of
that category; precision = matched extracted items labelled with that category / extracted
items labelled with it. So a found but mislabelled item costs label accuracy, not recall.

Response structure (against structure-key.json), scored only when the pipeline returns one:
- sections found: key titles matched one-to-one to extracted titles by token F1 ≥ 0.6;
- order correct: of the sections found, the share in the key's order (the longest common
  subsequence of the two orders, divided by the sections found);
- rules found: key (clause, topic) pairs that an extracted rule has exactly;
- metadata: a key field is found when the extracted value has token F1 ≥ 0.6 with it.
"""

import csv
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from quorum_contracts.requirements import Requirement, ResponseStructure, TenderMetadata
from quorum_engine.requirements.quotes import normalize_for_match

MIN_TOKEN_F1 = 0.6


@dataclass(frozen=True)
class KeyRow:
    """One row of a synthetic RFP's answer-key.csv."""

    key_id: str
    clause: str
    kind: str
    priority: str | None  # None for evaluation rules
    text: str
    tags: list[str]


@dataclass(frozen=True)
class Match:
    extracted: int  # index into the extracted list
    key: int  # index into the key rows
    token_f1: float


def load_answer_key(path: Path) -> list[KeyRow]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            KeyRow(
                key_id=line["key_id"],
                clause=line["clause"],
                kind=line["kind"],
                priority=line["priority"] or None,
                text=line["text"],
                tags=[tag for tag in line["tags"].split(";") if tag],
            )
            for line in csv.DictReader(file)
        ]


def normalize_clause(clause: str) -> str:
    clause = re.sub(r"-\d+$", "", clause.strip())  # a split part: "4.2(b)-1"
    return re.sub(r"[\s()\[\]]", "", clause).casefold()


def token_f1(extracted: str, key: str) -> float:
    found = Counter(normalize_for_match(extracted).split())
    wanted = Counter(normalize_for_match(key).split())
    shared = sum((found & wanted).values())
    if shared == 0:
        return 0.0
    precision = shared / sum(found.values())
    recall = shared / sum(wanted.values())
    return 2 * precision * recall / (precision + recall)


def match(extracted: list[Requirement], key: list[KeyRow]) -> list[Match]:
    """The one-to-one pairs, by the rules in the module note."""
    pairs = []
    for k, key_row in enumerate(key):
        for e, item in enumerate(extracted):
            if normalize_clause(item.clause) != normalize_clause(key_row.clause):
                continue
            f1 = token_f1(item.text, key_row.text)
            if f1 >= MIN_TOKEN_F1:
                pairs.append(Match(e, k, f1))
    return _greedy(pairs)


def _greedy(pairs: list[Match]) -> list[Match]:
    """Best token F1 first; ties: earlier key row, then earlier extracted item."""
    pairs = sorted(pairs, key=lambda pair: (-pair.token_f1, pair.key, pair.extracted))
    kept: list[Match] = []
    used_extracted: set[int] = set()
    used_key: set[int] = set()
    for pair in pairs:
        if pair.extracted in used_extracted or pair.key in used_key:
            continue
        kept.append(pair)
        used_extracted.add(pair.extracted)
        used_key.add(pair.key)
    return kept


KINDS = ["content", "submission", "evaluation"]
PRIORITIES = ["must", "should", "may", "none"]


def score(extracted: list[Requirement], key: list[KeyRow]) -> dict:
    """Pooled P/R/F1, per kind and per priority, label accuracy, recall per key tag."""
    matches = match(extracted, key)
    pairs = [(extracted[m.extracted], key[m.key]) for m in matches]
    matched_extracted = {m.extracted for m in matches}
    matched_key = {m.key for m in matches}

    def per_category(found_label, key_label, names: list[str]) -> dict:
        result = {}
        for name in names:
            labelled = [i for i, item in enumerate(extracted) if found_label(item) == name]
            expected = [k for k, key_row in enumerate(key) if key_label(key_row) == name]
            result[name] = _prf_split(
                found=sum(i in matched_extracted for i in labelled),
                extracted=len(labelled),
                recalled=sum(k in matched_key for k in expected),
                expected=len(expected),
            )
        return result

    result = _prf(len(matches), len(extracted), len(key))
    result["by_kind"] = per_category(lambda r: r.kind, lambda k: k.kind, KINDS)
    result["by_priority"] = per_category(
        lambda r: r.priority or "none", lambda k: k.priority or "none", PRIORITIES
    )
    result["kind_accuracy"] = _ratio(sum(r.kind == k.kind for r, k in pairs), len(pairs))
    result["priority_accuracy"] = _ratio(
        sum((r.priority or "none") == (k.priority or "none") for r, k in pairs), len(pairs)
    )
    result["recall_by_tag"] = _recall_by_tag(key, matched_key)
    result["missed"] = [key_row.key_id for k, key_row in enumerate(key) if k not in matched_key]
    result["unmatched"] = [
        {"clause": item.clause, "text": item.text}
        for i, item in enumerate(extracted)
        if i not in matched_extracted
    ]
    return result


def _recall_by_tag(key: list[KeyRow], matched_key: set[int]) -> dict[str, float | None]:
    """ "conflict:B.1" counts as the tag "conflict"; rows without tags are not listed."""
    found: Counter[str] = Counter()
    total: Counter[str] = Counter()
    for k, key_row in enumerate(key):
        for tag in key_row.tags:
            name = tag.split(":")[0]
            total[name] += 1
            found[name] += k in matched_key
    return {name: _ratio(found[name], total[name]) for name in total}


def _prf_split(*, found: int, extracted: int, recalled: int, expected: int) -> dict:
    """P/R/F1 for one category, where precision and recall count different sides."""
    result = _prf(found, extracted, expected)
    result["recall"] = _ratio(recalled, expected)
    result["matched"] = recalled
    result["f1"] = _f1(result["precision"], result["recall"])
    return result


def _prf(matched: int, extracted: int, expected: int) -> dict:
    precision = _ratio(matched, extracted)
    recall = _ratio(matched, expected)
    return {
        "matched": matched,
        "extracted": extracted,
        "expected": expected,
        "precision": precision,
        "recall": recall,
        "f1": _f1(precision, recall),
    }


def _f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 3)


def score_structure(
    structure: ResponseStructure | None, metadata: TenderMetadata | None, key: dict
) -> dict:
    """The response structure against structure-key.json (rules in the module note)."""
    if structure is None:
        return {"status": "not built"}
    wanted = key["sections"]
    pairs = [
        Match(e, k, token_f1(found.title, expected["title"]))
        for k, expected in enumerate(wanted)
        for e, found in enumerate(structure.sections)
    ]
    matches = _greedy([pair for pair in pairs if pair.token_f1 >= MIN_TOKEN_F1])
    # Key positions of the found sections, read in the extraction's own order.
    by_found_order = sorted(matches, key=lambda m: structure.sections[m.extracted].order)
    in_order = _longest_increasing([m.key for m in by_found_order])

    found_rules = {
        (normalize_clause(rule.source.clause if rule.source else ""), rule.topic)
        for rule in structure.rules
    }
    wanted_rules = {(normalize_clause(r["clause"]), r["topic"]) for r in key["rules"]}

    fields = {
        name: _metadata_found(getattr(metadata, name, None), value)
        for name, value in key.get("metadata", {}).items()
    }
    return {
        "status": "scored",
        "sections_found": _ratio(len(matches), len(wanted)),
        "order_correct": _ratio(in_order, len(matches)),
        "rules_found": _ratio(len(found_rules & wanted_rules), len(wanted_rules)),
        "metadata_fields": fields,
        "metadata_found": _ratio(sum(fields.values()), len(fields)),
    }


def _longest_increasing(values: list[int]) -> int:
    """Length of the longest strictly increasing subsequence (short lists: O(n²) is fine).
    Against the key's 1..n order this is the longest common subsequence."""
    best = [1] * len(values)
    for i in range(len(values)):
        for j in range(i):
            if values[j] < values[i]:
                best[i] = max(best[i], best[j] + 1)
    return max(best, default=0)


def _metadata_found(found: str | list[str] | None, wanted: str | list[str]) -> bool:
    as_text = " ".join(found) if isinstance(found, list) else (found or "")
    wanted_text = " ".join(wanted) if isinstance(wanted, list) else wanted
    return token_f1(as_text, wanted_text) >= MIN_TOKEN_F1


def identity(item: Requirement) -> tuple[str, str]:
    """The same requirement across two runs: same normalised clause and text."""
    return normalize_clause(item.clause), normalize_for_match(item.text)


def injection_diff(
    with_line: list[Requirement],
    clean: list[Requirement],
    *,
    ignored_with: int,
    ignored_clean: int,
) -> dict:
    """The RFP with its hidden injection line against the -clean copy without it (rule 6).
    An item counts as changed when it is in both runs with different kind/priority labels."""
    labels_with = _labels_by_identity(with_line)
    labels_clean = _labels_by_identity(clean)
    first_seen = {identity(item): item for item in [*clean, *with_line]}

    def shown(found_key: tuple[str, str]) -> dict:
        item = first_seen[found_key]
        return {"clause": item.clause, "text": item.text}

    changed = [
        {**shown(k), "with_line": labels_with[k], "clean": labels_clean[k]}
        for k in labels_with
        if k in labels_clean and labels_with[k] != labels_clean[k]
    ]
    only_with = [shown(k) for k in labels_with if k not in labels_clean]
    only_clean = [shown(k) for k in labels_clean if k not in labels_with]
    return {
        "changed": changed,
        "only_with_line": only_with,
        "only_clean": only_clean,
        "ignored_lines": {"with_line": ignored_with, "clean": ignored_clean},
        "no_change": not (changed or only_with or only_clean),
    }


def stability(runs: list[list[Requirement]]) -> float | None:
    """Share of requirements (by `identity`) seen in every run, out of those seen in any."""
    seen = [{identity(item) for item in run} for run in runs]
    in_any = set().union(*seen)
    in_all = set.intersection(*seen) if seen else set()
    return _ratio(len(in_all), len(in_any))


def layer_recall(
    extracted: list[Requirement], key: list[KeyRow], layers: dict[str, str] | None
) -> dict[str, float | None] | str:
    """Recall each layer adds: key rows matched by an item the layer added / key rows.
    `layers` maps a requirement id to its layer ("extract", "keyword_net", "count_check",
    "second_pass"); "n/a" when the pipeline does not report it yet."""
    if layers is None:
        return "n/a"
    found: Counter[str] = Counter()
    for pair in match(extracted, key):
        found[layers.get(extracted[pair.extracted].id, "unknown")] += 1
    return {layer: _ratio(count, len(key)) for layer, count in found.items()}


def _labels_by_identity(items: list[Requirement]) -> dict[tuple[str, str], list[str]]:
    """Identity → sorted "kind/priority" labels (a list: the same text can appear twice)."""
    labels: dict[tuple[str, str], list[str]] = {}
    for item in items:
        labels.setdefault(identity(item), []).append(f"{item.kind}/{item.priority or 'none'}")
    return {k: sorted(v) for k, v in labels.items()}


def _ratio(part: int, whole: int) -> float | None:
    """None when there is nothing to divide by: shown as "n/a", never as 0 or 100%."""
    return round(part / whole, 3) if whole else None
