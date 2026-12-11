"""End-to-end tests of the combobox example.

The page has five comboboxes: ``country`` (single, strict),
``country_free`` (single, free), ``countries`` (multi, strict),
``countries_free`` (multi, free) and ``continents`` (multi, suggested
on focus).
"""

import re

import pytest
from playwright.sync_api import expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError


def _goto(page, nav):
    with page.expect_navigation():
        nav.get_by_role("link", name="Combobox").click()


def _wait_for_settle(page):
    """Wait until htmx 2 has processed the swapped elements."""
    page.wait_for_function("!document.querySelector('.htmx-settling')")


def _single_value(page, name):
    return page.locator(f'#{name}-value input[type="hidden"]')


def _clear_country(page):
    """Clear the initial FR value with the × button."""
    page.locator("#country-value [data-combobox-remove]").click()
    expect(_single_value(page, "country")).to_have_value("")
    _wait_for_settle(page)


def test_combobox_single_keystroke_swaps_only_listbox(page, nav):
    """Typing in the search input swaps just the listbox, not the input."""
    _goto(page, nav)
    _clear_country(page)
    search = page.locator("input#country-query")
    search.fill("ger")
    listbox = page.locator("#country-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()
    expect(listbox.locator("[role='option']", has_text="Germany")).not_to_have_count(0)


def test_combobox_single_click_stores_the_value(page, nav):
    """Clicking a suggestion stores its value and shows its label in the input."""
    _goto(page, nav)
    _clear_country(page)
    page.locator("input#country-query").fill("ger")
    expect(page.locator("#country-suggestions [role='option']").first).to_be_visible()
    page.locator("#country-suggestions button", has_text="Germany").click()
    expect(_single_value(page, "country")).to_have_value("DE")
    expect(page.locator("input#country-query")).to_have_value("Germany")
    expect(page.locator("#country-value [data-combobox-remove]")).to_have_count(1)


def test_combobox_single_flag_follows_the_value(page, nav):
    """The example shows the flag of the value, and drops it with the value."""
    _goto(page, nav)
    flag = page.locator("#country-value img.flag")
    expect(flag).to_have_attribute("src", re.compile(r"/FR\.svg$"))
    page.locator("input#country-query").fill("ger")
    page.locator("#country-suggestions button", has_text="Germany").click()
    expect(flag).to_have_attribute("src", re.compile(r"/DE\.svg$"))
    page.locator("#country-value [data-combobox-remove]").click()
    expect(flag).to_have_count(0)


def test_combobox_single_pick_puts_the_caret_at_the_end(page, nav):
    """After a pick, the caret is at the end of the label, not at the start."""
    _goto(page, nav)
    page.locator("input#country_free-query").fill("ger")
    page.locator("#country_free-suggestions button", has_text="Germany").click()
    page.wait_for_function(
        "document.activeElement.id === 'country_free-query'"
        " && document.activeElement.value === 'Germany'"
        " && document.activeElement.selectionStart === 7"
    )


def test_combobox_single_clear_button_clears_value(page, nav):
    """Clicking × clears the value and the input, and focuses the input."""
    _goto(page, nav)
    query = page.locator("input#country-query")
    expect(query).to_have_value("France")
    page.locator("#country-value [data-combobox-remove]").click()
    expect(_single_value(page, "country")).to_have_value("")
    expect(query).to_have_value("")
    expect(query).to_be_focused()
    expect(page.locator("#country-value [data-combobox-remove]")).to_have_count(0)


def test_combobox_single_emptying_the_input_clears_value(page, nav):
    """Deleting the text clears the value without a click on ×."""
    _goto(page, nav)
    page.locator("input#country-query").fill("")
    expect(_single_value(page, "country")).to_have_value("")
    expect(page.locator("#country-value [data-combobox-remove]")).to_have_count(0)


def test_combobox_single_leaving_restores_the_label(page, nav):
    """Text typed but not picked goes back to the label of the value on blur."""
    _goto(page, nav)
    query = page.locator("input#country-query")
    query.fill("Fran")
    expect(page.locator("#country-suggestions [role='option']").first).to_be_visible()
    page.locator("input#countries-query").focus()
    expect(query).to_have_value("France")
    expect(_single_value(page, "country")).to_have_value("FR")


def test_combobox_single_submit_button_keeps_the_typed_text(page, nav):
    """Moving the focus to a submit button keeps the text, for the server to check."""
    _goto(page, nav)
    query = page.locator("input#country-query")
    query.fill("Fran")
    expect(page.locator("#country-suggestions [role='option']").first).to_be_visible()
    page.get_by_role("button", name="Save").focus()
    expect(query).to_have_value("Fran")


def test_combobox_multi_add_chip(page, nav):
    """Clicking a multi-suggestion adds a chip for that country."""
    _goto(page, nav)
    page.locator("input#countries-query").fill("ger")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    page.locator("#countries-suggestions button", has_text="Germany").click()
    chip = page.locator("#countries-value [data-combobox-chip]", has_text="Germany")
    expect(chip).to_have_count(1)


def test_combobox_multi_listbox_reopens_after_pick(page, nav):
    """Typing again after a pick must re-populate the listbox."""
    _goto(page, nav)
    page.locator("input#countries-query").fill("ger")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    page.locator("#countries-suggestions button", has_text="Germany").click()
    expect(
        page.locator("#countries-value [data-combobox-chip]", has_text="Germany")
    ).to_be_visible()
    expect(page.locator("input#countries-query")).to_have_value("")
    _wait_for_settle(page)

    # Refill with a query whose match isn't already picked.
    page.locator("input#countries-query").fill("spa")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    expect(
        page.locator("#countries-suggestions [role='option']", has_text="Spain")
    ).not_to_have_count(0)


def test_combobox_multi_remove_chip(page, nav):
    """Clicking the chip's ``×`` removes it from the list."""
    _goto(page, nav)
    page.locator("input#countries-query").fill("ger")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    page.locator("#countries-suggestions button", has_text="Germany").click()
    chip = page.locator("#countries-value [data-combobox-chip]", has_text="Germany")
    expect(chip).to_be_visible()

    chip.locator("[data-combobox-remove]").click()
    expect(
        page.locator('#countries-value [data-combobox-chip][data-value="DE"]')
    ).to_have_count(0)
    expect(page.locator("input#countries-query")).to_be_focused()


def test_combobox_multi_focus_returns_to_query_after_pick(page, nav):
    """Picking a multi suggestion returns focus to the query input."""
    _goto(page, nav)
    page.locator("input#countries-query").fill("ger")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    page.locator("#countries-suggestions button", has_text="Germany").click()
    expect(page.locator("input#countries-query")).to_be_focused()


def test_combobox_pressing_an_option_keeps_the_focus_in_the_query(page, nav):
    """The query keeps the focus while an option is pressed, so the click lands."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("ger")
    option = page.locator("#countries-suggestions [role='option']", has_text="Germany")
    expect(option).to_be_visible()

    option.hover()
    page.mouse.down()
    expect(query).to_be_focused()
    page.mouse.up()
    expect(
        page.locator('#countries-value [data-combobox-chip][data-value="DE"]')
    ).to_have_count(1)


def test_combobox_click_on_a_chip_focuses_the_query(page, nav):
    """A click on a chip's label, in data-combobox-field, focuses the query."""
    _goto(page, nav)
    page.locator(
        '#countries-value [data-combobox-chip][data-value="FR"] [data-combobox-chip-label]'
    ).click()
    expect(page.locator("input#countries-query")).to_be_focused()


def test_combobox_click_on_a_chip_reopens_after_escape(page, nav):
    """After Esc, a click on a chip's label opens the listbox again."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()
    query.press("Escape")
    expect(listbox).not_to_be_visible()

    page.locator(
        '#countries-value [data-combobox-chip][data-value="FR"] [data-combobox-chip-label]'
    ).click()
    expect(query).to_be_focused()
    expect(listbox).to_be_visible()


def test_combobox_backspace_removes_last_chip(page, nav):
    """Backspace in an empty query removes the last chip."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("ger")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    page.locator("#countries-suggestions button", has_text="Germany").click()
    expect(
        page.locator("#countries-value [data-combobox-chip]", has_text="Germany")
    ).to_be_visible()
    query.press("Backspace")
    expect(
        page.locator('#countries-value [data-combobox-chip][data-value="DE"]')
    ).to_have_count(0)
    expect(query).to_be_focused()


def test_combobox_single_free_synthetic_option_appears(page, nav):
    """Typing an off-catalog query surfaces an "Add" option in the listbox."""
    _goto(page, nav)
    page.locator("input#country_free-query").fill("Atlantis")
    listbox = page.locator("#country_free-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()
    expect(listbox.locator("button", has_text='Add "Atlantis"')).to_have_count(1)


def test_combobox_single_free_pick_synthetic_stores_the_query(page, nav):
    """Clicking the synthetic option stores the raw query."""
    _goto(page, nav)
    page.locator("input#country_free-query").fill("Atlantis")
    expect(
        page.locator("#country_free-suggestions [role='option']").first
    ).to_be_visible()
    page.locator("#country_free-suggestions button", has_text="Atlantis").click()
    expect(_single_value(page, "country_free")).to_have_value("Atlantis")


def test_combobox_single_free_synthetic_suppressed_when_catalog_match(page, nav):
    """An exact catalog label doesn't double up with a synthetic option."""
    _goto(page, nav)
    page.locator("input#country_free-query").fill("France")
    listbox = page.locator("#country_free-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()
    expect(listbox.locator("button", has_text='Add "France"')).to_have_count(0)


def test_combobox_multi_free_synthetic_pick_adds_chip(page, nav):
    """Picking the synthetic option appends a chip with the raw query."""
    _goto(page, nav)
    page.locator("input#countries_free-query").fill("Atlantis")
    expect(
        page.locator("#countries_free-suggestions [role='option']").first
    ).to_be_visible()
    page.locator("#countries_free-suggestions button", has_text="Atlantis").click()
    chip = page.locator(
        '#countries_free-value [data-combobox-chip][data-value="Atlantis"]'
    )
    expect(chip).to_have_count(1)


def test_combobox_arrow_down_from_input_focuses_first_option(page, nav):
    """↓ from the input moves focus to the first suggestion button."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    first_option = page.locator("#countries-suggestions [role='option']").first
    expect(first_option).to_be_visible()
    query.press("ArrowDown")
    expect(first_option).to_be_focused()


def test_combobox_arrow_navigation_between_options(page, nav):
    """↓/↑ cycle through options; ↑ from the first returns focus to the input."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("a")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    query.press("ArrowDown")
    expect(options.nth(0)).to_be_focused()

    options.nth(0).press("ArrowDown")
    expect(options.nth(1)).to_be_focused()

    options.nth(1).press("ArrowUp")
    expect(options.nth(0)).to_be_focused()

    options.nth(0).press("ArrowUp")
    expect(query).to_be_focused()


def test_combobox_home_end_jump_to_extremes(page, nav):
    """Home/End jumps focus to the first/last option."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("a")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    query.press("ArrowDown")
    options.nth(0).press("End")
    expect(options.last).to_be_focused()

    options.last.press("Home")
    expect(options.nth(0)).to_be_focused()


def test_combobox_escape_closes_listbox(page, nav):
    """Esc hides the listbox and keeps focus on the input."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("Escape")
    expect(query).to_be_focused()
    expect(listbox).not_to_be_visible()


def test_combobox_enter_after_escape_picks_nothing(page, nav):
    """Enter does not pick a suggestion of a closed listbox."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("Escape")
    with (
        pytest.raises(PlaywrightTimeoutError),
        page.expect_request(
            lambda r: r.resource_type in ("xhr", "fetch"), timeout=1_000
        ),
    ):
        query.press("Enter")

    expect(query).to_have_value("fr")


def test_combobox_escape_from_option_closes_listbox(page, nav):
    """Esc still closes the listbox when focus is on a suggestion button."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("ArrowDown")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_focused()

    options.first.press("Escape")
    expect(query).to_be_focused()
    expect(listbox).not_to_be_visible()


def test_combobox_arrow_up_from_input_focuses_last_option(page, nav):
    """↑ from the input opens the listbox at the last option (APG)."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    query.press("ArrowUp")
    expect(options.last).to_be_focused()


def test_combobox_arrow_down_after_hover_advances_from_hovered(page, nav):
    """↓ from input with a hovered option moves focus past it, not to option 0."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    options.nth(3).hover()
    query.press("ArrowDown")
    expect(options.nth(4)).to_be_focused()


def test_combobox_arrow_up_after_hover_steps_back_from_hovered(page, nav):
    """↑ from input with a hovered option moves focus to the previous one."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    options.nth(3).hover()
    query.press("ArrowUp")
    expect(options.nth(2)).to_be_focused()


def test_combobox_mouseover_follows_keyboard_focus(page, nav):
    """When focus is on an option, hovering another moves focus to it."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    query.press("ArrowDown")
    expect(options.nth(0)).to_be_focused()

    options.nth(4).hover()
    expect(options.nth(4)).to_be_focused()


def test_combobox_mouseover_does_not_steal_focus_from_input(page, nav):
    """Hovering an option while typing in the input must not move focus."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    options = page.locator("#countries-suggestions [role='option']")
    expect(options.first).to_be_visible()

    options.nth(2).hover()
    expect(query).to_be_focused()


def test_combobox_click_back_into_input_after_escape_reopens_listbox(page, nav):
    """Clicking back into the input after Esc and a click outside reopens the listbox."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("Escape")
    expect(listbox).not_to_be_visible()

    page.locator("h1").click()
    query.click()
    expect(query).to_be_focused()
    expect(listbox).to_be_visible()


def test_combobox_click_on_focused_input_after_escape_reopens_listbox(page, nav):
    """Clicking the input that kept the focus after Esc reopens the listbox."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("Escape")
    expect(listbox).not_to_be_visible()

    query.click()
    expect(listbox).to_be_visible()


def test_combobox_suggest_on_focus_reopens_on_click_after_focusout(page, nav):
    """With suggestions on focus, clicking back into the input shows them again."""
    _goto(page, nav)
    query = page.locator("input#continents-query")
    listbox = page.locator("#continents-suggestions")
    query.click()
    expect(listbox.locator("[role='option']").first).to_be_visible()

    page.locator("h1").click()
    expect(listbox).not_to_be_visible()

    query.click()
    expect(listbox.locator("[role='option']").first).to_be_visible()


def test_combobox_suggest_on_focus_reopens_on_keyboard_focus(page, nav):
    """With suggestions on focus, focus coming back without a click shows them again."""
    _goto(page, nav)
    query = page.locator("input#continents-query")
    listbox = page.locator("#continents-suggestions")
    query.click()
    expect(listbox.locator("[role='option']").first).to_be_visible()

    page.locator("h1").click()
    expect(listbox).not_to_be_visible()

    query.focus()
    expect(listbox.locator("[role='option']").first).to_be_visible()


def test_combobox_click_outside_closes_listbox(page, nav):
    """Clicking outside the wrap closes the listbox."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    page.locator("h1").click()
    expect(listbox).not_to_be_visible()


def test_combobox_arrow_down_reopens_after_escape(page, nav):
    """↓ from the input after Esc reopens the listbox and focuses the first option."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("Escape")
    expect(listbox).not_to_be_visible()

    query.press("ArrowDown")
    expect(listbox).to_be_visible()
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_focused()


def test_combobox_resume_typing_reopens_after_escape(page, nav):
    """Resuming typing after Esc clears the closed flag and re-shows the listbox."""
    _goto(page, nav)
    query = page.locator("input#countries-query")
    query.fill("fr")
    listbox = page.locator("#countries-suggestions")
    expect(listbox.locator("[role='option']").first).to_be_visible()

    query.press("Escape")
    expect(listbox).not_to_be_visible()

    query.press("a")
    expect(listbox.locator("[role='option']").first).to_be_visible()
    expect(listbox).to_be_visible()


def test_combobox_min_query_length_zero_suggests_on_focus(page, nav):
    """The continents listbox is empty on load and lists every continent on focus."""
    _goto(page, nav)
    options = page.locator("#continents-suggestions [role='option']")
    expect(options).to_have_count(0)

    page.locator("input#continents-query").focus()
    expect(options).to_have_count(7)
    _wait_for_settle(page)

    page.locator("input#continents-query").fill("am")
    expect(options).to_have_count(2)


def test_combobox_min_query_length_zero_suggests_the_rest_after_a_pick(page, nav):
    """After a pick, the listbox lists the continents not picked yet."""
    _goto(page, nav)
    page.locator("input#continents-query").focus()
    page.locator('#continents-suggestions button[value="Asia"]').click()

    expect(
        page.locator('#continents-value [data-combobox-chip][data-value="Asia"]')
    ).to_have_count(1)
    expect(page.locator("#continents-suggestions [role='option']")).to_have_count(6)


_RECORD_CHANGES = """() => {
  window.comboboxChanges = [];
  document.addEventListener("combobox:change", (e) => {
    // The example renders the parts one by one, in a root without id.
    const name = e.target.querySelector('[role="combobox"]').name.replace(/-query$/, "");
    const data = new FormData(e.target.closest("form"));
    window.comboboxChanges.push([name, data.getAll(name + "-value")]);
  });
}"""


def _changes(page, count):
    page.wait_for_function(f"window.comboboxChanges.length >= {count}")
    return page.evaluate("window.comboboxChanges")


def test_combobox_change_event_on_pick_remove_and_backspace(page, nav):
    """Each added or removed value dispatches one combobox:change on the root.

    The form already holds the new values when the event fires. Typing
    dispatches nothing.
    """
    _goto(page, nav)
    page.evaluate(_RECORD_CHANGES)
    query = page.locator("input#countries-query")
    query.fill("ger")
    expect(page.locator("#countries-suggestions [role='option']").first).to_be_visible()
    page.locator("#countries-suggestions button", has_text="Germany").click()
    assert _changes(page, 1) == [["countries", ["FR", "JP", "DE"]]]

    _wait_for_settle(page)
    page.locator(
        '#countries-value [data-combobox-chip][data-value="FR"] [data-combobox-remove]'
    ).click()
    assert _changes(page, 2)[1] == ["countries", ["JP", "DE"]]

    _wait_for_settle(page)
    query.press("Backspace")
    assert _changes(page, 3)[2] == ["countries", ["JP"]]

    _wait_for_settle(page)
    assert len(page.evaluate("window.comboboxChanges")) == 3


def test_combobox_change_event_on_single_pick(page, nav):
    """Picking a value in a single combobox dispatches combobox:change."""
    _goto(page, nav)
    _clear_country(page)
    page.evaluate(_RECORD_CHANGES)
    page.locator("input#country-query").fill("ger")
    expect(page.locator("#country-suggestions [role='option']").first).to_be_visible()
    page.locator("#country-suggestions button", has_text="Germany").click()
    assert _changes(page, 1) == [["country", ["DE"]]]


def test_combobox_single_click_on_the_background_restores_the_label(page, nav):
    """A click on a part of the page that takes no focus restores the label."""
    _goto(page, nav)
    query = page.locator("input#country-query")
    query.fill("Fran")
    expect(page.locator("#country-suggestions [role='option']").first).to_be_visible()
    page.get_by_role("heading", name="Combobox", exact=True).click()
    expect(query).to_have_value("France")


def test_combobox_single_pointer_on_a_submit_button_keeps_the_typed_text(page, nav):
    """Pressing a submit button keeps the text, even where it takes no focus."""
    _goto(page, nav)
    query = page.locator("input#country-query")
    query.fill("Fran")
    page.get_by_role("button", name="Save").dispatch_event("pointerdown")
    expect(query).to_have_value("Fran")


def _saves(request):
    return request.method == "POST" and "first-save" in (request.post_data or "")


_PREPEND_SAVE = """() => {
  const save = document.createElement("button");
  save.type = "submit";
  save.name = "first-save";
  save.textContent = "First save";
  document.querySelector("#countries-query").form.prepend(save);
}"""


def test_enter_submits_when_the_default_button_is_outside_the_comboboxes(page, nav):
    """Enter without an option to pick clicks a default button placed first."""
    _goto(page, nav)
    page.evaluate(_PREPEND_SAVE)
    with page.expect_request(_saves):
        page.locator("input#countries-query").press("Enter")


def test_enter_does_not_submit_text_typed_but_not_picked(page, nav):
    """Enter keeps a typed query on the page, even before its options arrive."""
    _goto(page, nav)
    page.evaluate(_PREPEND_SAVE)
    query = page.locator("input#countries-query")
    query.fill("zzz")
    expect(page.locator("#countries-suggestions [role='option']")).to_have_count(0)
    with (
        pytest.raises(PlaywrightTimeoutError),
        page.expect_request(_saves, timeout=1_000),
    ):
        query.press("Enter")
    expect(query).to_have_value("zzz")


def test_combobox_single_pointer_that_keeps_the_focus_restores_nothing(page, nav):
    """A pointer outside the combobox that does not move the focus keeps the text."""
    _goto(page, nav)
    query = page.locator("input#country-query")
    query.fill("Fran")
    page.locator("body").dispatch_event("pointerdown")
    expect(query).to_be_focused()
    expect(query).to_have_value("Fran")
