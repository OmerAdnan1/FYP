import pytest

from quorum_engine import format_check
from quorum_engine.format_check import PandocUnavailable, Section

try:
    PANDOC = format_check.find_pandoc()
except PandocUnavailable:
    PANDOC = None

needs_pandoc = pytest.mark.skipif(PANDOC is None, reason="Pandoc not installed (install Quarto)")

TIMELINE = """## Onboarding timeline {#sec-onboarding}

Alpha completes onboarding within six weeks of contract signature (@tbl-plan).

| Phase | Weeks | Owner |
|-------|------:|-------|
| Setup | 2 | Alpha |
| Training | 4 | Alpha + Beta |

: Onboarding plan {#tbl-plan}

![Delivery approach](assets/img-3b9e1c.png){#fig-approach width=80%}

Price per seat: {{< input price_per_seat >}}

{{< gap "ISO 27001 certificate not found in company memory" >}}

{{< pagebreak >}}

::: {.callout-note}
Prices exclude tax[^tax].
:::

[^tax]: Sales tax is added at invoice time.

$$ weeks = setup + training $$ {#eq-weeks}

See @eq-weeks, **bold**, *italic*, [our site](https://alpha.example) and
[mail](mailto:bids@alpha.example).

```python
shown_as_text = True
```
"""
ASSETS = {"img-3b9e1c.png"}


def run(*sources: str, assets: set[str] = ASSETS, only: set[str] | None = None):
    sections = [Section(f"s-0000000{n}", source) for n, source in enumerate(sources)]
    return format_check.check(sections, assets=assets, pandoc=PANDOC, only=only)


def messages(problems) -> str:
    return " | ".join(problem.message for problem in problems)


@needs_pandoc
def test_the_spec_example_passes():
    assert run(TIMELINE) == []


@needs_pandoc
def test_cross_reference_to_another_section_passes():
    assert run("## A {#sec-a}\n\nSee @sec-b.", "## B {#sec-b}\n\nBack to @sec-a.") == []


@needs_pandoc
@pytest.mark.parametrize(
    "source",
    [
        "```{python}\nimport os\n```",
        "~~~{r}\nsystem('ls')\n~~~",
        "``` {python}\nx\n```",
        "Inline `{python} 1 + 1` cell.",
    ],
)
def test_code_cells_are_rejected(source):
    assert "Code cells" in messages(run(source))


@needs_pandoc
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("```{=typst}\n#set page(fill: red)\n```", "Raw typst"),
        ("```{=latex}\n\\input{/etc/passwd}\n```", "Raw latex"),
        ("```{=openxml}\n<w:p/>\n```", "Raw openxml"),
        ("Text `<b>`{=html} here.", "HTML"),
        ("<script>alert(1)</script>", "HTML"),
        ("<div>block</div>", "HTML"),
        ("Some <span>html</span> here.", "HTML"),
    ],
)
def test_raw_blocks_and_html_are_rejected(source, expected):
    assert expected in messages(run(source))


@needs_pandoc
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("![x](https://evil.example/a.png)", "web pictures"),
        ("![x](//evil.example/a.png)", "web pictures"),
        ("![x](/etc/passwd)", "assets folder"),
        ("![x](assets/../_quarto.yml)", "assets folder"),
        ("![x](../assets/img-3b9e1c.png)", "assets folder"),
        ("![x](assets/img-missing.png)", "doesn't exist"),
    ],
)
def test_pictures_must_be_existing_assets(source, expected):
    assert expected in messages(run(source))


@needs_pandoc
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("{{< env DATABASE_URL >}}", "{{< env >}} isn't allowed"),
        ("{{< include ../_quarto.yml >}}", "{{< include >}} isn't allowed"),
        ("{{< meta title >}}", "{{< meta >}} isn't allowed"),
        ("{{% env HOME %}}", "{{< env >}} isn't allowed"),
        ("{{< gap missing quotes >}}", "Write the gap shortcode"),
        ("{{< input Bad-Key >}}", "Write the input shortcode"),
        ("{{< pagebreak now >}}", "Write the pagebreak shortcode"),
        ("```\n{{< env HOME >}}\n```", "{{< env >}} isn't allowed"),
    ],
)
def test_unknown_or_malformed_shortcodes_are_rejected(source, expected):
    assert expected in messages(run(source))


@needs_pandoc
@pytest.mark.parametrize("ref", ["@sec-nowhere", "[@fig-nowhere]", "@tbl-nowhere", "@eq-nowhere"])
def test_bad_cross_references_are_rejected(ref):
    assert f"{ref.strip('[]')} points to nothing" in messages(run(f"See {ref}."))


@needs_pandoc
def test_an_id_used_twice_is_rejected():
    problems = run("## A {#sec-a}", "## Again {#sec-a}")
    assert "#sec-a is used more than once" in messages(problems)


@needs_pandoc
def test_a_settings_block_in_a_section_is_rejected():
    source = "---\ntitle: Evil\nexecute:\n  enabled: true\n---\n\nText."
    assert "settings block" in messages(run(source))


@needs_pandoc
@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("# Top level", "heading levels"),
        ("##### Too deep", "heading levels"),
        ("## Title {#intro}", "Heading ids start with sec-"),
        ("::: {.columns}\nx\n:::", "Only callout boxes"),
        ("::: {#box}\nx\n:::", "Only callout boxes"),
        ("[click](javascript:alert(1))", "Links must be web"),
        ("[file](../_quarto.yml)", "Links must be web"),
        ("Some [styled]{.mark} text.", "Styled text"),
    ],
)
def test_other_constructs_outside_the_profile_are_rejected(source, expected):
    assert expected in messages(run(source))


@needs_pandoc
def test_a_section_that_swallows_the_next_one_is_rejected():
    problems = run("## A\n\n::: {.callout-note}\nNever closed", "## B\n\nMore text.")
    assert any("left open" in p.message and p.section == "s-00000000" for p in problems)


@needs_pandoc
def test_only_reports_the_sections_asked_for():
    broken = "{{< env HOME >}} and @sec-nowhere"
    assert run("## Fine", broken, only={"s-00000000"}) == []
    assert {p.section for p in run("## Fine", broken)} == {"s-00000001"}


@needs_pandoc
def test_a_save_may_break_references_elsewhere_until_submit():
    # Renaming a heading id is two saves; the first must not be blocked by the other section.
    renamed = "## A {#sec-renamed}"
    referrer = "See @sec-a."
    assert run(renamed, referrer, only={"s-00000000"}) == []
    assert "@sec-a points to nothing" in messages(run(renamed, referrer))


def test_a_missing_pandoc_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(format_check.shutil, "which", lambda name: None)
    monkeypatch.setattr(format_check, "_WINDOWS_QUARTO_PANDOC", tmp_path / "none.exe")
    with pytest.raises(PandocUnavailable):
        format_check.find_pandoc(tmp_path / "also-none")


def test_a_pandoc_that_fails_to_run_is_reported(tmp_path):
    with pytest.raises(PandocUnavailable):
        format_check.check(
            [Section("s-00000000", "Text")], assets=set(), pandoc=tmp_path / "not-a-program"
        )


def test_the_configured_pandoc_wins(tmp_path):
    configured = tmp_path / "pandoc"
    configured.write_text("")
    assert format_check.find_pandoc(configured) == configured


def fake_tools(tmp_path, monkeypatch, *, quarto: bool, system: bool):
    """A fake Quarto install with its bundled Pandoc, and a separate system Pandoc."""
    bundled = tmp_path / "quarto" / "bin" / "tools" / "pandoc.exe"
    bundled.parent.mkdir(parents=True)
    bundled.write_text("")
    (tmp_path / "quarto" / "bin" / "quarto.exe").write_text("")
    other = tmp_path / "usr" / "bin" / "pandoc"
    other.parent.mkdir(parents=True)
    other.write_text("")
    found = {
        "quarto": str(tmp_path / "quarto" / "bin" / "quarto.exe") if quarto else None,
        "pandoc": str(other) if system else None,
    }
    monkeypatch.setattr(format_check.shutil, "which", lambda name: found[name])
    monkeypatch.setattr(format_check, "_WINDOWS_QUARTO_PANDOC", tmp_path / "none.exe")
    return bundled, other


def test_quartos_bundled_pandoc_wins_over_one_on_path(tmp_path, monkeypatch):
    # ADR-0006: the format check must parse with the same Pandoc the renderer uses.
    bundled, _ = fake_tools(tmp_path, monkeypatch, quarto=True, system=True)
    assert format_check.find_pandoc() == bundled


def test_the_pandoc_on_path_is_used_only_without_quarto(tmp_path, monkeypatch):
    _, system = fake_tools(tmp_path, monkeypatch, quarto=False, system=True)
    assert format_check.find_pandoc() == system
