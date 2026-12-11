Changes
=======

Version 0.4.1
-------------

Released 2026-12-11

- ``combobox.js``: a click outside a single combobox, on the page
  background for example, puts the label of the value back in the
  input. Before, only a move to another field did.
- ``combobox.js``: :kbd:`Enter` in the query input submits the form when
  there is no option to pick, no text typed but not picked, and the
  first button of the form is not part of a combobox, such as a Save
  button placed first.
- A read-only or disabled multi combobox has an accessible name: its
  chips container refers to the label with ``aria-labelledby``. Before,
  the label pointed at a query input that was not rendered.
  ``field.label.id`` gives the id of the label, and
  ``field.label.field_id`` is ``None``.
- The search button has ``data-combobox-search``.

Version 0.4.0
-------------

Released 2026-12-11

- Breaking: a single combobox shows its value in the query input, not
  in a chip. Its value renders as a hidden input and a ``×`` button
  that clears it, after the search button. ``SingleValueWidget``
  replaces ``SingleChipWidget``. Emptying the query input clears the
  value: with htmx, the request sent while typing also swaps the value.
  With ``combobox.js``, moving the focus to another field puts the label
  of the value back in the input.
- A read-only or disabled single combobox renders a read-only or
  disabled text input with the label of its value.
- ``ChipsWidget.render_chip_label`` changes the label of a chip, for
  example to add an icon, without rewriting ``render_chip``.
  ``SingleValueWidget.render_value`` adds HTML to the value of a single
  combobox, such as an icon placed in the input with CSS.
- Chips have ``data-combobox-chip`` and their label
  ``data-combobox-chip-label``. The element that holds the values has
  ``data-combobox-values``. The documentation lists the attributes,
  roles and ids that stay stable, for CSS.
- ``combobox.js``: :kbd:`Backspace` in an empty query input only removes
  chips.
- A combobox can be the source of a wtforms-htmx trigger, with
  ``on="combobox:change"``. ``combobox.js`` dispatches this event on the
  ``<div data-combobox>`` when a value is added or removed. The
  ``<div>`` now has the ``id`` of the field.
- The ``NoPendingQuery`` validator rejects text typed in the query input
  but not picked. ``field.pending_query`` gives this text.
- ``custom_value_case_sensitive=True`` offers the create option for a
  query that matches a label in another case, for case-sensitive values
  such as OAuth scopes.
- ``field.label()`` points at the query input. Before, it pointed at
  nothing.
- ``aria-invalid``, ``aria-describedby`` and ``aria-required`` given to
  the field go to the query input instead of the ``<div>``.
- A form posted by another button, such as Save, renders the listbox
  closed. Before, a query left in the input opened it, and it could hide
  the error message.
- The ``remove_label`` of the field also applies to a custom chips widget
  without its own ``remove_label``.
- A ``Disabled`` combobox fails the validation on a forged suggestion or
  remove click. Before, the click changed the value.
- ``combobox.js``: :kbd:`Enter` no longer picks a suggestion after
  :kbd:`Esc` closed the listbox.
- A single combobox submitted with an empty query input clears its
  value. Before, the old value came back.
- ``ComboboxField.label_for`` gives the ``label_for`` callable of the
  field.

Version 0.3.0
-------------

Released 2026-10-28

- The listbox is a ``<div role="listbox">``, and each suggestion is the
  submit button itself, with ``role="option"`` and ``data-value``.
  Before, a ``<li role="option">`` held the button, and screen readers
  announced a button instead of an option. An override of
  ``ListboxWidget.render_option`` now returns ``button(label=...)``
  instead of a ``<li>``.
- ``combobox.js`` keeps the focus in the query input while an option is
  pressed, so a click on a suggestion works in Safari.
- ``combobox.js``: a click in an element with ``data-combobox-field``,
  such as a chip, focuses the query input and opens the listbox.

Version 0.2.0
-------------

Released 2026-10-27

- ``ComboboxWidget`` renders its ``<div>`` with ``data-combobox``, and
  each chip's ``×`` has ``data-combobox-remove``. The example script and
  CSS use these attributes instead of the CSS classes of the example
  app. A template that renders the parts one by one must put
  ``data-combobox`` on the element that holds them.
- The npm package ``wtforms-htmx-components`` ships the combobox script,
  as ``combobox.js``, and the CSS rules it needs, as ``combobox.css``.

Version 0.1.2
-------------

Released 2026-10-27

- After a click on a chip's ``×``, the focus goes back to the query
  input.
- In the example script, a closed listbox opens again on a click on the
  query input, or when the focus comes back to the combobox. Before, it
  stayed hidden until the user typed.

Version 0.1.1
-------------

Released 2026-10-25

- ``min_query_length`` sets the query length from which the listbox
  shows options. With ``0``, a short list shows all its options when
  the query input gets the focus.

Version 0.1.0
-------------

Released 2026-10-23

- Initial release.
