"""Values, pictures and gaps that changed inside a section."""

from app.compare.details import (
    PictureChange,
    ValueChange,
    gaps_changed,
    pictures_changed,
    values_changed,
)


def test_a_changed_duration_in_words_is_flagged():
    changes = values_changed("We deliver in six weeks.", "We deliver in eight weeks.")

    assert changes == [ValueChange("duration", "six weeks", "eight weeks")]


def test_amounts_percentages_dates_and_numbers():
    before = "Price 1,200 PKR, 10% off, start 1 Jan 2027, for 400 staff, fee $50."
    after = "Price 1,350 PKR, 12 % off, start 2027-02-01, for 400 staff, fee $50."

    changes = values_changed(before, after)

    assert changes == [
        ValueChange("amount", "1,200 PKR", "1,350 PKR"),
        ValueChange("percent", "10%", "12 %"),
        ValueChange("date", "1 Jan 2027", "2027-02-01"),
    ]


def test_an_added_value_has_no_before():
    assert values_changed("Two phases.", "Two phases, 3 people.") == [
        ValueChange("number", None, "3")
    ]


def test_ids_shortcodes_and_picture_names_are_not_values():
    before = "## Plan {#sec-3c4d5e6f}\n\n![x](assets/img-7014de51.png) {{< input price_2026 >}}"
    after = "## Plan {#sec-9d4d5e6f}\n\n![x](assets/img-1111de51.png) {{< input price_2027 >}}"

    assert values_changed(before, after) == []


def test_unchanged_values_in_a_new_order_are_not_flagged():
    assert values_changed("1 then 2.", "2 then 1.") == []


def test_a_replaced_picture():
    before = "![Plan](assets/img-aaaa.png){#fig-plan}"
    after = "![Plan](assets/img-bbbb.png){#fig-plan}"

    assert pictures_changed(before, after) == [PictureChange("img-aaaa.png", "img-bbbb.png")]


def test_added_and_removed_pictures():
    assert pictures_changed("", "![](assets/img-c.png)") == [PictureChange(None, "img-c.png")]
    assert pictures_changed("![](assets/img-c.png)", "") == [PictureChange("img-c.png", None)]
    assert pictures_changed("![](assets/img-c.png)", "![Same](assets/img-c.png)") == []


def test_gaps_closed_and_opened():
    before = '{{< gap "ISO certificate \\"2025\\" missing" >}} and {{< gap "Team CVs" >}}'
    after = 'Certified. {{< gap "Team CVs" >}} {{< gap "Insurance" >}}'

    closed, opened = gaps_changed(before, after)

    assert closed == ['ISO certificate "2025" missing']
    assert opened == ["Insurance"]
