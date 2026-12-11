"""Composite combobox fields.

Each combobox field is a FormField with its own inner form: a query
input, a search button, a suggestion listbox and a storage field. The
field's data is the stored value (single) or list (multi).
"""

from __future__ import annotations

import functools
import itertools
from collections.abc import Callable
from collections.abc import Iterable
from types import SimpleNamespace
from typing import Any

from markupsafe import escape
from markupsafe import Markup
from wtforms import ButtonField
from wtforms import FormField
from wtforms import HiddenField
from wtforms import Label
from wtforms import SelectChoice
from wtforms import SelectField
from wtforms import SelectMultipleField
from wtforms import StringField
from wtforms.utils import unset_value
from wtforms.validators import Disabled
from wtforms.validators import ReadOnly
from wtforms.validators import ValidationError
from wtforms.widgets import Button
from wtforms.widgets import html_params
from wtforms_htmx import HtmxForm
from wtforms_htmx import HtmxMeta
from wtforms_htmx.headers import _parse_request
from wtforms_htmx.mutations import value_add
from wtforms_htmx.mutations import value_remove
from wtforms_htmx.mutations import value_set
from wtforms_htmx.tree import _root_of

from .validators import MaxItems


class QueryInputWidget:
    """Render the search ``<input>`` with the ARIA combobox attributes.

    ``aria-expanded`` is true when the listbox has choices. After a
    click on a suggestion or on a chip's remove button, the input gets
    ``autofocus``, so a no-JS page reload puts the focus back on it.
    """

    def __call__(self, field: Any, **kwargs: Any) -> Markup:
        listbox = field._form.suggestions
        autofocus = (
            kwargs.pop("autofocus", False)
            or bool(listbox.raw_data)
            or bool(field._form.remove.raw_data)
        )
        attrs: dict[str, Any] = {
            "type": "text",
            "name": field.name,
            "id": field.id,
            "value": field._value(),
            "role": "combobox",
            "aria-autocomplete": "list",
            "aria-haspopup": "listbox",
            "aria-controls": listbox.id,
            "aria-expanded": "true" if listbox.choices else "false",
            "autocomplete": "off",
        }
        if autofocus:
            attrs["autofocus"] = True

        attrs.update(kwargs)
        return Markup(f"<input {html_params(**attrs)}>")


class ListboxWidget:
    """Render the suggestions as a ``<div role="listbox">``.

    Each suggestion is a submit button with ``role="option"``, rendered by
    the field's ``option_widget``. ``multi=True`` sets
    ``aria-multiselectable="true"``. Override :meth:`render_option` to
    change the label of a suggestion.
    """

    def __init__(self, *, multi: bool = False) -> None:
        self._multi = multi

    def __call__(self, field: Any, **kwargs: Any) -> Markup:
        attrs: dict[str, Any] = {"role": "listbox", "id": field.id}
        if self._multi:
            attrs["aria-multiselectable"] = "true"

        attrs.update(kwargs)
        items: list[str] = []
        for opt in field:
            button = functools.partial(
                opt,
                role="option",
                data_value=opt.choice.value,
                **opt._form.htmx_submit_attrs(opt),
            )
            items.append(self.render_option(opt, button))

        return Markup(f"<div {html_params(**attrs)}>{''.join(items)}</div>")

    def render_option(self, opt: Any, button: Callable[..., Markup]) -> str:
        """Render one suggestion.

        ``button`` renders the submit button that picks the suggestion,
        with ``role="option"``. It takes the button's ``label`` and extra
        HTML attributes.
        """
        return button(label=opt.choice.label)


def _locked(field: Any) -> bool:
    """Tell whether a storage field is read-only or disabled."""
    return bool(field.flags.readonly or field.flags.disabled)


class _ComboboxLabel(Label):
    """Label of the query input, or of the chips of a locked multi combobox.

    A read-only or disabled multi combobox has no query input. Its label
    has an ``id`` and no ``for``: the chips container refers to it with
    ``aria-labelledby``. ``field_id`` is then ``None``.
    """

    def __init__(self, field: Any, text: str) -> None:
        self.text = text
        self.id = f"{field.id}-label"
        self._field = field

    @property
    def field_id(self) -> str | None:
        if self._labels_chips():
            return None

        return self._field.form.query.id

    def _labels_chips(self) -> bool:
        return self._field._values_first and _locked(self._field)

    def __call__(self, text: str | None = None, **kwargs: Any) -> Markup:
        if self._labels_chips():
            kwargs.setdefault("id", self.id)
            kwargs.setdefault("for_", False)
        return super().__call__(text, **kwargs)


def _render_chip(
    *,
    name: str,
    value: Any,
    label: Markup,
    remove_button: Markup | str,
    disabled: bool = False,
) -> str:
    """Render one chip: a label, a remove button and a hidden input."""
    hidden = html_params(type="hidden", name=name, value=value, disabled=disabled)
    return (
        f"<span {html_params(data_combobox_chip=True, data_value=value)}>"
        f"<span data-combobox-chip-label>{label}</span>"
        f"{remove_button}"
        f"<input {hidden}>"
        f"</span>"
    )


def _default_remove_label(label: Any) -> str:
    return f"Remove {label}"


class _RemoveLabel:
    _remove_label: Callable[[Any], str] | None = None

    def _resolve_remove_label(self, field: Any) -> Callable[[Any], str]:
        """Return the widget's remove_label, else the field's, else the default."""
        return (
            self._remove_label
            or getattr(field._form, "_remove_label", None)
            or _default_remove_label
        )


class ChipsWidget(_RemoveLabel):
    """Render the stored values of a multi combobox as chips.

    Each chip has a label, a ``×`` remove button and a hidden input
    that sends the value with the form. ``remove_label`` gives the
    accessible name of the remove button from the chip's label. With the
    ``readonly`` or ``disabled`` flag, the chips have no remove button,
    and a disabled field does not send its values. Override
    :meth:`render_chip_label` to change the label of a chip, or
    :meth:`render_chip` to change its whole markup.
    """

    def __init__(self, remove_label: Callable[[Any], str] | None = None) -> None:
        self._remove_label = remove_label

    def __call__(self, field: Any, **kwargs: Any) -> Markup:
        attrs: dict[str, Any] = {"id": field.id, "data-combobox-values": True}
        attrs.update(kwargs)
        remove = None if _locked(field) else field._form.remove
        chips = [
            self.render_chip(field, opt.data, opt.label.text, remove) for opt in field
        ]
        return Markup(f"<div {html_params(**attrs)}>{''.join(chips)}</div>")

    def render_chip_label(self, field: Any, value: Any, label: Any) -> Any:
        """Render the label of one chip.

        Return :class:`~markupsafe.Markup` to add HTML, such as an icon. A
        plain string is escaped.
        """
        return label

    def render_chip(self, field: Any, value: Any, label: Any, remove: Any) -> str:
        """Render one chip.

        ``remove`` is the button field that removes the value. Call it with
        ``value`` and the button's ``label`` and HTML attributes. It is
        ``None`` when the field is read-only or disabled.
        """
        button = (
            ""
            if remove is None
            else remove(
                value=value,
                label="×",
                id=False,
                aria_label=self._resolve_remove_label(field)(label),
            )
        )
        return _render_chip(
            name=field.name,
            value=value,
            label=escape(self.render_chip_label(field, value, label)),
            remove_button=button,
            disabled=bool(field.flags.disabled),
        )


class SingleValueWidget(_RemoveLabel):
    """Render the value of a single combobox: a hidden input and a clear button.

    The query input shows the label of the value. The ``×`` button clears
    the value. It is left out without a value, or when the field is
    read-only or disabled. It is out of the tab order: emptying the query
    input clears the value too. ``remove_label`` gives its accessible name
    from the label of the value. ``data-combobox-label`` holds the label:
    ``combobox.js`` puts it back in the query input. Override
    :meth:`render_value` to add HTML next to the value, such as an icon.
    """

    def __init__(self, remove_label: Callable[[Any], str] | None = None) -> None:
        self._remove_label = remove_label

    def __call__(self, field: Any, **kwargs: Any) -> Markup:
        attrs: dict[str, Any] = {"id": field.id, "data-combobox-values": True}
        attrs.update(kwargs)
        value = field.data or ""
        label = field._form._label_for(value) if value else ""
        if value:
            attrs.setdefault("data-combobox-label", label)
        remove = None if _locked(field) else field._form.remove
        content = self.render_value(field, value, label, remove)
        return Markup(f"<div {html_params(**attrs)}>{content}</div>")

    def render_value(self, field: Any, value: Any, label: Any, remove: Any) -> Markup:
        """Render the hidden input and the ``×`` button.

        ``value`` and ``label`` are empty strings without a value. ``remove``
        is the button field that clears the value. It is ``None`` when the
        field is read-only or disabled. Return :class:`~markupsafe.Markup`.
        """
        disabled = bool(field.flags.disabled)
        hidden = html_params(
            type="hidden", name=field.name, value=value, disabled=disabled
        )
        if not value or remove is None:
            return Markup(f"<input {hidden}>")

        button = remove(
            value=value,
            label="×",
            id=False,
            tabindex="-1",
            aria_label=self._resolve_remove_label(field)(label),
        )
        return Markup(f"<input {hidden}>{button}")


_QUERY_ATTRS = frozenset({"aria-invalid", "aria-describedby", "aria-required"})


class ComboboxWidget:
    """Render the parts of a combobox in a ``<div data-combobox>``.

    A multi combobox renders its chips, the query input, the search button
    and the listbox. A single combobox renders the query input, the search
    button, its value and the listbox: without JavaScript, Enter in the
    query input clicks the first button of the form, which must not be the
    clear button. Without ``search_label``, the search button is left out.

    The ``<div>`` gets the field's ``id``, so htmx requests sent by the
    combobox name the field. ``aria-invalid``, ``aria-describedby`` and
    ``aria-required`` go to the query input, the element that has the
    focus.

    A read-only or disabled multi combobox renders its chips only, and the
    ``<div>`` keeps the error attributes. A read-only or disabled single
    combobox renders a read-only or disabled text input with the label of
    its value.
    """

    def __call__(self, field: Any, **kwargs: Any) -> Markup:
        attrs: dict[str, Any] = {"id": field.id, "data-combobox": True}
        query_attrs: dict[str, Any] = {}
        for key, value in kwargs.items():
            if key.replace("_", "-") in _QUERY_ATTRS:
                query_attrs[key] = value
            else:
                attrs[key] = value

        if field.flags.readonly or field.flags.disabled:
            return self._render_locked(field, attrs, query_attrs)

        search = field.search() if "search" in field.form else ""
        query = field.query(**query_attrs)
        if field._values_first:
            parts = [field.value(), query, search, field.suggestions()]
        else:
            parts = [query, search, field.value(), field.suggestions()]

        return Markup(f"<div {html_params(**attrs)}>{''.join(map(str, parts))}</div>")

    def _render_locked(
        self, field: Any, attrs: dict[str, Any], query_attrs: dict[str, Any]
    ) -> Markup:
        if field._values_first:
            attrs.update(query_attrs)
            attrs.setdefault("role", "group")
            label_id = getattr(field.label, "id", None)
            if label_id and not {"aria-labelledby", "aria_labelledby"} & attrs.keys():
                attrs["aria-labelledby"] = label_id
            return Markup(f"<div {html_params(**attrs)}>{field.value()}</div>")

        query = field.form.query
        value = field.form.value.data
        text = html_params(
            type="text",
            id=query.id,
            name=query.name,
            value=field.label_for(value) if value else "",
            readonly=bool(field.flags.readonly),
            disabled=bool(field.flags.disabled),
            **query_attrs,
        )
        return Markup(
            f"<div {html_params(**attrs)}><input {text}>{field.value()}</div>"
        )


def _pick_value(_form: Any, source: Any, target: Any) -> None:
    """Write the source button's submitted value into the target."""
    target.data = source.raw_data[0]


def _make_pick_label(label_for: Callable[[Any], str]) -> Callable[..., None]:
    """Build a callback that writes the label of the source's value into the target."""

    def _pick(_form: Any, source: Any, target: Any) -> None:
        target.data = label_for(source.raw_data[0])

    return _pick


def _suggestions_asked(form: Any) -> bool:
    """Tell whether the user asked the combobox for its suggestions.

    Without JavaScript, the user clicked the search button or a suggestion.
    With htmx, the listbox sent the request, on focus or while typing.
    """
    submitter = form.submitter
    if submitter is not None and (
        submitter is form.suggestions or submitter is getattr(form, "search", None)
    ):
        return True

    headers = _root_of(form)._htmx_headers
    return _parse_request(headers).source_id == form.suggestions.id


def _wants_suggestions(form: Any, query: str) -> bool:
    """Tell whether the listbox shows suggestions.

    The user asked for them, or the query is not empty. A form submitted
    by a button that is not part of a combobox, such as Save, gets the
    listbox closed. Without JavaScript, Enter in a query input submits the
    form with its first button, often the search button of a combobox:
    every combobox with a query then shows its suggestions.
    """
    if _suggestions_asked(form):
        return True

    if not query:
        return False

    submitter = _root_of(form).submitter
    return submitter is None or isinstance(submitter._form, _ComboboxInnerForm)


def _query_event(min_query_length: int) -> str | None:
    """Return the event of the query declaration: also focus for an empty query."""
    if min_query_length:
        return None

    return f"{HtmxMeta.htmx_default_trigger}, focus"


def _make_single_choices(
    suggest: Callable[[str, Any], Iterable[SelectChoice]],
    label_for: Callable[[Any], str],
    max_n: int,
    min_length: int,
    close_on_match: bool,
    allow_custom_value: bool,
    custom_value_label: Callable[[str], str] | None,
    case_sensitive: bool,
) -> Callable[..., list[SelectChoice]]:
    """Build the choices callable of the single combobox suggestions.

    No suggestions for a query shorter than min_length, nor with
    close_on_match when the query is the label of the stored value. A
    posted form or an empty query only gets suggestions when the user
    asks for them. With allow_custom_value, a "create" choice for the raw
    query comes last.
    """

    def _choices(form: Any, _field: Any) -> list[SelectChoice]:
        query = (form.query.data or "").strip()
        if len(query) < min_length or not _wants_suggestions(form, query):
            return []

        if close_on_match and (value := form.value.data) and query == label_for(value):
            return []

        choices = list(itertools.islice(suggest(query, form._parent_form), max_n))
        if allow_custom_value:
            choices = _maybe_append_create(
                choices, query, custom_value_label, (), case_sensitive
            )

        return choices

    return _choices


def _make_multi_choices(
    suggest: Callable[[str, Any], Iterable[SelectChoice]],
    label_for: Callable[[Any], str],
    max_n: int,
    min_length: int,
    cap: int | None,
    allow_custom_value: bool,
    custom_value_label: Callable[[str], str] | None,
    case_sensitive: bool,
) -> Callable[..., list[SelectChoice]]:
    """Build the choices callable of the multi combobox suggestions.

    Picked values are left out. A query shorter than min_length or a
    reached MaxItems cap gives no suggestions. A posted form or an empty
    query only gets suggestions when the user asks for them. With
    allow_custom_value, a "create" choice for the raw query comes last
    unless the query is already picked.
    """

    def _choices(form: Any, _field: Any) -> list[SelectChoice]:
        query = (form.query.data or "").strip()
        if len(query) < min_length or not _wants_suggestions(form, query):
            return []

        picked = list(form.value.data or [])
        if cap is not None and len(picked) >= cap:
            return []

        gen = (c for c in suggest(query, form._parent_form) if c.value not in picked)
        choices = list(itertools.islice(gen, max_n))
        if allow_custom_value and query not in picked:
            picked_labels = tuple(str(label_for(v)) for v in picked)
            choices = _maybe_append_create(
                choices, query, custom_value_label, picked_labels, case_sensitive
            )

        return choices

    return _choices


def _maybe_append_create(
    choices: list[SelectChoice],
    query: str,
    custom_value_label: Callable[[str], str] | None,
    extra_existing_labels: tuple[str, ...],
    case_sensitive: bool,
) -> list[SelectChoice]:
    """Append a "create" choice for the query.

    Skip it when the query is the value of a choice, or matches the label
    of a choice or one of extra_existing_labels. Labels match regardless
    of case unless case_sensitive.
    """
    if query in {c.value for c in choices}:
        return choices

    def fold(text: Any) -> str:
        return str(text) if case_sensitive else str(text).lower()

    labels = {fold(c.label) for c in choices} | {
        fold(text) for text in extra_existing_labels
    }
    if fold(query) in labels:
        return choices

    label = custom_value_label(query) if custom_value_label else query
    return [*choices, SelectChoice(query, label)]


def _make_value_choices(
    label_for: Callable[[Any], str],
) -> Callable[..., list[SelectChoice]]:
    """Build the choices callable of the chips: one choice per stored value."""

    def _choices(_form: Any, field: Any) -> list[SelectChoice]:
        return [SelectChoice(v, label_for(v)) for v in (field.data or [])]

    return _choices


class ComboboxField(FormField):
    """Base class of :class:`ComboboxSingleField` and :class:`ComboboxMultiField`.

    Use it to recognize a combobox, for example in a field wrapper:
    ``isinstance(field, ComboboxField)``.

    :class:`~wtforms.validators.ReadOnly` and
    :class:`~wtforms.validators.Disabled` work on the whole field: it
    renders its stored values only, and the validation checks the stored
    values, not the objects that ``coerce`` returns.
    """

    _storage_name: str = "value"
    _label_for: Callable[[Any], str]
    # Whether the stored values render before the query input.
    _values_first: bool = True

    @property
    def label_for(self) -> Callable[[Any], str]:
        """The ``label_for`` callable given to the constructor."""
        return self._label_for

    @property
    def pending_query(self) -> str:
        """The text typed in the query input but not picked, or ``""``."""
        return (self.form.query.data or "").strip()

    def _stored_values(self) -> list[str]:
        return _values_list(self.form.value.data)

    def _try_coerce(self, value: str) -> tuple[Any, bool]:
        try:
            return self._coerce(value), True
        except (ValueError, TypeError):
            return None, False

    def process(
        self,
        formdata: Any,
        data: Any = unset_value,
        extra_filters: Any = None,
    ) -> None:
        # Resolve the default here so a scalar default gets wrapped too.
        if data is unset_value:
            try:
                data = self.default()
            except TypeError:
                data = self.default

        if isinstance(data, dict):
            stored = data.get(self._storage_name)
        elif data is not None:
            stored = self._to_storage(data)
            data = SimpleNamespace(**{self._storage_name: stored})
        else:
            stored = None

        self._initial_values = _values_list(stored)
        super().process(formdata, data, extra_filters)
        # The storage widget reads the readonly and disabled flags, even when
        # they are set on this field after construction.
        getattr(self.form, self._storage_name).flags = self.flags
        self.label = _ComboboxLabel(self, self.label.text)

    def populate_obj(self, obj: Any, name: str) -> None:
        setattr(obj, name, self.data)

    @property
    def errors(self) -> list[str]:
        return self._combobox_errors

    def validate(self, form: Any, extra_validators: Iterable[Any] = ()) -> bool:
        """Validate the inner form, then run the validators with the outer form."""
        self._combobox_errors = []
        valid = self.form.validate()
        if not all(self._try_coerce(v)[1] for v in self._stored_values()):
            self._combobox_errors.append(self.gettext("Not a valid choice."))

        validators = itertools.chain(self.validators, extra_validators)
        self._run_validation_chain(form, map(_composite_validator, validators))
        return valid and not self._combobox_errors


def _values_list(stored: Any) -> list[str]:
    """Return stored data as a list of values: one value, a list, or none."""
    if not stored:
        return []

    if isinstance(stored, str):
        return [stored]

    return list(stored)


def _check_unchanged(_form: Any, field: ComboboxField) -> None:
    if field._stored_values() != field._initial_values:
        raise ValidationError(field.gettext("This field cannot be edited."))


def _check_not_posted(_form: Any, field: ComboboxField) -> None:
    # A forged suggestion or remove click changes the value without posting it.
    inner = field.form
    controls = (getattr(inner, field._storage_name), inner.suggestions, inner.remove)
    if any(control.raw_data for control in controls):
        raise ValidationError(
            field.gettext("This field is disabled and cannot have a value.")
        )


def _composite_validator(validator: Any) -> Any:
    """Replace ReadOnly and Disabled with checks on the stored values.

    The originals compare ``data`` and ``object_data``, which a composite
    field does not keep comparable.
    """
    if isinstance(validator, ReadOnly):
        return _check_unchanged

    if isinstance(validator, Disabled):
        return _check_not_posted

    return validator


class _ComboboxInnerForm(HtmxForm):
    """Base class of the inner forms."""


class _InnerMeta:
    """Meta of the inner forms: their fields have no validators to show inline.

    The other htmx settings come from the form that holds the combobox.
    """

    htmx_inline_validation = False


def _query_render_kw(
    placeholder: str | None, render_kw: dict[str, Any] | None
) -> dict[str, Any] | None:
    """Merge the placeholder into the query input's render_kw."""
    if placeholder:
        return {**(render_kw or {}), "placeholder": placeholder}

    return render_kw


def _static_or_none(func: Callable[..., Any] | None) -> Any:
    """Wrap a callable so a class attribute does not bind it as a method."""
    return None if func is None else staticmethod(func)


def _sync_single_query(form: Any, label_for: Callable[[Any], str]) -> None:
    """Clear the value of an emptied query, or fill an empty query with the label.

    The user empties the query to clear the value. A read-only field
    posts the label as query, and a disabled one posts nothing: both keep
    their value. A value with an empty label renders an empty query, which
    does not clear it.
    """
    value = form.value.data
    if not value or (form.query.data or "").strip():
        return

    label = label_for(value)
    if form.query.raw_data and form.value.raw_data and str(label).strip():
        form.value.data = ""
        return

    form.query.data = label


def _refresh_cleared_value(_form: Any, _source: Any, target: Any) -> Any:
    """Re-render the value of a single combobox that typing has just cleared.

    The request sent while the user types posts the query. An empty query
    clears the value, and the response also swaps the value, out of band.
    """
    value = target._form.value
    if value.raw_data and value.raw_data[0] and not value.data:
        return [None, value]

    return None


def _build_single_inner_form(
    *,
    choices_cb: Callable[..., list[SelectChoice]],
    pick_label: Callable[..., None],
    label_for: Callable[[Any], str],
    query_event: str | None,
    placeholder: str | None,
    search_label: str | None,
    query_widget: Any,
    listbox_widget: Any,
    value_widget: Any,
    query_render_kw: dict[str, Any] | None,
    listbox_render_kw: dict[str, Any] | None,
    value_render_kw: dict[str, Any] | None,
    remove_label: Callable[[Any], str] | None,
) -> type[HtmxForm]:
    """Construct the inner form class for a single combobox."""
    query_render_kw = _query_render_kw(placeholder, query_render_kw)

    attrs: dict[str, Any] = {
        "query": StringField(render_kw=query_render_kw, widget=query_widget).triggers(
            "suggestions", _refresh_cleared_value, on=query_event
        ),
        "suggestions": (
            SelectField(
                choices=choices_cb,
                option_widget=Button(),
                widget=listbox_widget,
                validate_choice=False,
                render_kw=listbox_render_kw,
            )
            .triggers("value", _pick_value)
            .triggers("query", pick_label)
            .triggers("suggestions")
        ),
        "value": HiddenField(widget=value_widget, render_kw=value_render_kw),
        "remove": (
            ButtonField("×", render_kw={"data-combobox-remove": True})
            .triggers("value", value_set(""))
            .triggers("query", value_set(""))
            .triggers("suggestions")
        ),
    }
    if search_label is not None:
        attrs["search"] = ButtonField(
            search_label, render_kw={"data-combobox-search": True}
        ).triggers("suggestions")

    def post_process(self: Any, formdata: Any = None) -> None:
        # Before the choices callables run again.
        _sync_single_query(self, label_for)
        HtmxForm.post_process(self, formdata)

    attrs["post_process"] = post_process
    attrs["_remove_label"] = _static_or_none(remove_label)
    attrs["_label_for"] = staticmethod(label_for)
    attrs["Meta"] = _InnerMeta
    return type("_ComboboxSingleInnerForm", (_ComboboxInnerForm,), attrs)


class ComboboxSingleField(ComboboxField):
    """Single-value combobox.

    Typing in the query input refreshes the suggestions. Clicking a
    suggestion stores its value and shows its label. Submitting an empty
    query input clears the value. ``.data`` is the
    stored value, for example ``"FR"``, or what ``coerce`` makes of it.
    The validators get the form that holds the field, and their errors
    show on the field.

    See :doc:`/how-to/combobox` for the constructor parameters.
    """

    _storage_name = "value"
    _values_first = False

    def _to_storage(self, data: Any) -> Any:
        return self._value_for(data)

    @property
    def pending_query(self) -> str:
        """The query text, unless it is the label of the stored value."""
        query = super().pending_query
        value = self.form.value.data
        if value and query == str(self._label_for(value)).strip():
            return ""

        return query

    @property
    def data(self) -> Any:
        raw = self.form.value.data
        if not raw:
            return raw

        return self._try_coerce(raw)[0]

    def __init__(
        self,
        label: str | None = None,
        *,
        suggest: Callable[[str, Any], Iterable[SelectChoice]],
        label_for: Callable[[Any], str] = str,
        coerce: Callable[[str], Any] = str,
        value_for: Callable[[Any], str] = str,
        validators: list | None = None,
        placeholder: str | None = None,
        search_label: str | None = "Search",
        max_suggestions: int = 10,
        min_query_length: int = 1,
        close_listbox_on_match: bool = True,
        allow_custom_value: bool = False,
        custom_value_label: Callable[[str], str] | None = None,
        custom_value_case_sensitive: bool = False,
        remove_label: Callable[[Any], str] | None = None,
        query_widget: Any = None,
        listbox_widget: Any = None,
        value_widget: Any = None,
        widget: Any = None,
        query_render_kw: dict[str, Any] | None = None,
        listbox_render_kw: dict[str, Any] | None = None,
        value_render_kw: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        inner_form_class = _build_single_inner_form(
            choices_cb=_make_single_choices(
                suggest,
                label_for,
                max_suggestions,
                min_query_length,
                close_listbox_on_match,
                allow_custom_value,
                custom_value_label,
                custom_value_case_sensitive,
            ),
            pick_label=_make_pick_label(label_for),
            label_for=label_for,
            query_event=_query_event(min_query_length),
            placeholder=placeholder,
            search_label=search_label,
            query_widget=query_widget or QueryInputWidget(),
            listbox_widget=listbox_widget or ListboxWidget(),
            value_widget=value_widget or SingleValueWidget(),
            query_render_kw=query_render_kw,
            listbox_render_kw=listbox_render_kw,
            value_render_kw=value_render_kw,
            remove_label=remove_label,
        )
        super().__init__(inner_form_class, label=label, **kwargs)
        self.validators = list(validators or [])
        for validator in self.validators:
            for flag, value in getattr(validator, "field_flags", {}).items():
                setattr(self.flags, flag, value)

        self._combobox_errors: list[str] = []
        self._coerce = coerce
        self._value_for = value_for
        self._label_for = label_for
        self.widget = widget or ComboboxWidget()


def _build_multi_inner_form(
    *,
    choices_cb: Callable[..., list[SelectChoice]],
    value_choices_cb: Callable[..., list[SelectChoice]],
    query_event: str | None,
    placeholder: str | None,
    search_label: str | None,
    query_widget: Any,
    listbox_widget: Any,
    chips_widget: Any,
    query_render_kw: dict[str, Any] | None,
    listbox_render_kw: dict[str, Any] | None,
    chips_render_kw: dict[str, Any] | None,
    remove_label: Callable[[Any], str] | None,
) -> type[HtmxForm]:
    """Construct the inner form class for a multi combobox."""
    query_render_kw = _query_render_kw(placeholder, query_render_kw)

    attrs: dict[str, Any] = {
        "query": StringField(render_kw=query_render_kw, widget=query_widget).triggers(
            "suggestions", on=query_event
        ),
        "value": SelectMultipleField(
            choices=value_choices_cb,
            widget=chips_widget,
            validate_choice=False,
            render_kw=chips_render_kw,
        ),
        "suggestions": (
            SelectField(
                choices=choices_cb,
                option_widget=Button(),
                widget=listbox_widget,
                validate_choice=False,
                render_kw=listbox_render_kw,
            )
            .triggers("value", value_add)
            .triggers("query", value_set(""))
            .triggers("suggestions")
        ),
        "remove": (
            ButtonField("×", render_kw={"data-combobox-remove": True})
            .triggers("value", value_remove)
            .triggers("query")
        ),
    }
    if search_label is not None:
        attrs["search"] = ButtonField(
            search_label, render_kw={"data-combobox-search": True}
        ).triggers("suggestions")

    attrs["_remove_label"] = _static_or_none(remove_label)
    attrs["Meta"] = _InnerMeta
    return type("_ComboboxMultiInnerForm", (_ComboboxInnerForm,), attrs)


class ComboboxMultiField(ComboboxField):
    """Multi-value combobox.

    Clicking a suggestion adds a chip, and a chip's ``×`` removes it.
    Picked values are left out of the suggestions. ``.data`` is a list,
    for example ``["FR", "JP"]``, or what ``coerce`` makes of each value.
    The validators get the form that holds the field, and their errors
    show on the field.

    See :doc:`/how-to/combobox` for the constructor parameters.
    """

    _storage_name = "value"

    def _to_storage(self, data: Any) -> Any:
        if isinstance(data, str):
            data = [data]

        return [self._value_for(item) for item in data]

    @property
    def data(self) -> Any:
        raw = self.form.value.data
        if not raw:
            return raw

        coerced = (self._try_coerce(value) for value in raw)
        return [item for item, ok in coerced if ok]

    def __init__(
        self,
        label: str | None = None,
        *,
        suggest: Callable[[str, Any], Iterable[SelectChoice]],
        label_for: Callable[[Any], str] = str,
        coerce: Callable[[str], Any] = str,
        value_for: Callable[[Any], str] = str,
        validators: list | None = None,
        placeholder: str | None = None,
        search_label: str | None = "Search",
        max_suggestions: int = 10,
        min_query_length: int = 1,
        allow_custom_value: bool = False,
        custom_value_label: Callable[[str], str] | None = None,
        custom_value_case_sensitive: bool = False,
        remove_label: Callable[[Any], str] | None = None,
        query_widget: Any = None,
        listbox_widget: Any = None,
        chips_widget: Any = None,
        widget: Any = None,
        query_render_kw: dict[str, Any] | None = None,
        listbox_render_kw: dict[str, Any] | None = None,
        chips_render_kw: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        inner_form_class = _build_multi_inner_form(
            choices_cb=_make_multi_choices(
                suggest,
                label_for,
                max_suggestions,
                min_query_length,
                MaxItems.tightest_cap(validators),
                allow_custom_value,
                custom_value_label,
                custom_value_case_sensitive,
            ),
            value_choices_cb=_make_value_choices(label_for),
            query_event=_query_event(min_query_length),
            placeholder=placeholder,
            search_label=search_label,
            query_widget=query_widget or QueryInputWidget(),
            listbox_widget=listbox_widget or ListboxWidget(multi=True),
            chips_widget=chips_widget or ChipsWidget(),
            query_render_kw=query_render_kw,
            listbox_render_kw=listbox_render_kw,
            chips_render_kw=chips_render_kw,
            remove_label=remove_label,
        )
        super().__init__(inner_form_class, label=label, **kwargs)
        self.validators = list(validators or [])
        for validator in self.validators:
            for flag, value in getattr(validator, "field_flags", {}).items():
                setattr(self.flags, flag, value)

        self._combobox_errors: list[str] = []
        self._coerce = coerce
        self._value_for = value_for
        self._label_for = label_for
        self.widget = widget or ComboboxWidget()
