"""Comboboxes in one form: single and multi, strict and free.

======  =====================================================  ===========================
.       strict (catalog only)                                  ``allow_custom_value=True``
======  =====================================================  ===========================
single  :class:`~wtforms_htmx_components.ComboboxSingleField`  same + "create" option
multi   :class:`~wtforms_htmx_components.ComboboxMultiField`   same + "create" option
======  =====================================================  ===========================

The strict comboboxes accept only catalog values. The free ones add an
"Add ..." option when the query is not in the catalog. Picking it stores
the typed text. The last combobox has a short list of continents. With
``min_query_length=0``, it shows them all when its input gets the focus.

The example subclasses the widgets:

- ``FlaggedListboxWidget`` shows a country flag before each catalog
  option.
- ``FlaggedChipsWidget`` shows a flag in the chips of catalog values.
- ``FlaggedValueWidget`` shows the flag of a catalog value in the query
  input of a single combobox.

The example CSS styles the combobox with its ``data-combobox-*``
attributes and ARIA roles.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from dataclasses import field as dc_field

from flask import flash
from flask import redirect
from flask import render_template
from flask import request
from flask import Response
from flask import url_for
from markupsafe import Markup
from wtforms import SelectChoice
from wtforms import SubmitField

from wtforms_htmx_components import ChipsWidget
from wtforms_htmx_components import ComboboxMultiField
from wtforms_htmx_components import ComboboxSingleField
from wtforms_htmx_components import ListboxWidget
from wtforms_htmx_components import SingleValueWidget

from .. import bp
from .._shared import _INITIAL_STATE
from .._shared import _STATE
from .._shared import COUNTRY_BY_CODE
from .._shared import ExampleForm
from .._shared import NAME_BY_CODE
from .._shared import valid_country_code


@dataclass
class ComboboxData:
    country: str = "FR"
    country_free: str = ""
    countries: list[str] = dc_field(default_factory=lambda: ["FR", "JP"])
    countries_free: list[str] = dc_field(default_factory=list)
    continents: list[str] = dc_field(default_factory=list)


_STATE["combobox"] = ComboboxData()
_INITIAL_STATE["combobox"] = deepcopy(_STATE["combobox"])


def _flag_img(code: str) -> Markup:
    return Markup(
        '<img class="flag"'
        f' src="https://cdn.jsdelivr.net/npm/country-flag-icons/3x2/{code}.svg"'
        ' alt="" width="24" height="16">'
    )


def _label_for_country(code: str) -> str:
    """Return the country name of a code, or the code itself for free values."""
    return NAME_BY_CODE.get(code, code)


class FlaggedListboxWidget(ListboxWidget):
    """Listbox with a country flag before each catalog option."""

    def render_option(self, opt, button):
        label = opt.choice.label
        if opt.choice.value in NAME_BY_CODE:
            label = _flag_img(opt.choice.value) + label

        return button(label=label)


class FlaggedChipsWidget(ChipsWidget):
    """Chips with a flag before the label of catalog values."""

    def render_chip_label(self, field, value, label):
        if value not in NAME_BY_CODE:
            return label

        return _flag_img(value) + label


class FlaggedValueWidget(SingleValueWidget):
    """Single value with the flag of catalog values, shown in the input by CSS."""

    def render_value(self, field, value, label, remove):
        html = super().render_value(field, value, label, remove)
        if value not in NAME_BY_CODE:
            return html

        return _flag_img(value) + html


def suggest_countries(query, _form):
    """Match ISO countries by name substring or alpha-2 code."""
    q = query.lower()
    return (
        SelectChoice(c, n)
        for c, n in COUNTRY_BY_CODE
        if q in n.lower() or q == c.lower()
    )


CONTINENTS = [
    "Africa",
    "Antarctica",
    "Asia",
    "Europe",
    "North America",
    "Oceania",
    "South America",
]


def suggest_continents(query, _form):
    """Match continents by name substring."""
    q = query.lower()
    return (SelectChoice(name, name) for name in CONTINENTS if q in name.lower())


def _add_label(query: str) -> str:
    return f'Add "{query}"'


class ComboboxForm(ExampleForm):
    """Combobox declarations in one form: single/multi × strict/free."""

    country = ComboboxSingleField(
        "Country (strict)",
        suggest=suggest_countries,
        label_for=_label_for_country,
        validators=[valid_country_code],
        placeholder="Type a country…",
        listbox_widget=FlaggedListboxWidget(),
        value_widget=FlaggedValueWidget(),
    )
    country_free = ComboboxSingleField(
        "Country (allow custom)",
        suggest=suggest_countries,
        label_for=_label_for_country,
        placeholder="Type any value…",
        allow_custom_value=True,
        custom_value_label=_add_label,
        listbox_widget=FlaggedListboxWidget(),
        value_widget=FlaggedValueWidget(),
    )
    countries = ComboboxMultiField(
        "Countries (strict)",
        suggest=suggest_countries,
        label_for=_label_for_country,
        placeholder="Type a country…",
        listbox_widget=FlaggedListboxWidget(multi=True),
        chips_widget=FlaggedChipsWidget(),
    )
    countries_free = ComboboxMultiField(
        "Countries (allow custom)",
        suggest=suggest_countries,
        label_for=_label_for_country,
        placeholder="Type any value…",
        allow_custom_value=True,
        custom_value_label=_add_label,
        listbox_widget=FlaggedListboxWidget(multi=True),
        chips_widget=FlaggedChipsWidget(),
    )
    continents = ComboboxMultiField(
        "Continents",
        suggest=suggest_continents,
        placeholder="Pick continents…",
        min_query_length=0,
        chips_widget=FlaggedChipsWidget(),
    )
    save = SubmitField("Save")


@bp.route("/patterns/combobox", methods=["GET", "POST"])
def combobox():
    state = _STATE["combobox"]
    form = ComboboxForm(request.form or None, obj=state, headers=request.headers)
    if result := form.partial():
        return Response(result.body, headers=result.headers)

    if form.submitter is not form.save:
        return render_template("patterns/combobox.html", form=form)

    if not form.validate():
        flash("Please fix the errors below.", "error")
        return render_template("patterns/combobox.html", form=form)

    form.populate_obj(state)
    flash(
        f"Saved: country={state.country!r}, country_free={state.country_free!r}, "
        f"countries={state.countries!r}, countries_free={state.countries_free!r}, "
        f"continents={state.continents!r}.",
        "success",
    )
    return redirect(url_for("main.combobox"))
