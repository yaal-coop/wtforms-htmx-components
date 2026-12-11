API
===

.. module:: wtforms_htmx_components

Composite fields
----------------

.. autoclass:: ComboboxSingleField

.. autoclass:: ComboboxMultiField

.. autoclass:: ComboboxField
    :members: label_for, pending_query

Sub-widgets
-----------

Subclass these widgets to change the rendering. Pass an instance to the
field constructor with the ``query_widget=`` / ``listbox_widget=`` /
``value_widget=`` / ``chips_widget=`` / ``widget=`` parameters.

.. autoclass:: QueryInputWidget

.. autoclass:: ListboxWidget
    :members: render_option

.. autoclass:: ChipsWidget
    :members: render_chip_label, render_chip

.. autoclass:: SingleChipWidget
    :members: render_chip_label, render_chip

.. autoclass:: ComboboxWidget

Validators
----------

.. autoclass:: MaxItems

.. autoclass:: NoPendingQuery
