"""Display text of the values shown by the WoOW snippets.

``read_group`` and record values hold technical values for selection fields
(the key) and booleans (``True`` / ``False``).  The helpers below turn them into
the text the user sees elsewhere in Odoo, in the language of the environment.
They only format values the caller has already been allowed to read.
"""
from .snippet_columns import state_text


def selection_label(env, field, value):
    """Label of a selection key; an unknown key is returned unchanged."""
    return dict(field._description_selection(env)).get(value, value)


def group_label(model, fname, value):
    """Text of one ``read_group`` group of ``model`` by ``fname``."""
    _ = model.env._
    field = model._fields[fname]
    if field.type == 'boolean':
        return _('Yes') if value else _('No')
    if isinstance(value, (list, tuple)):  # relational: (id, display name)
        value = value[1] if len(value) > 1 else value[0]
    if field.type == 'selection':
        value = selection_label(model.env, field, value)
    if value is None or value is False or value == '':
        return _('None')
    if fname == 'entity_state' and model._name.startswith('ha.'):
        value = state_text(model.env, value)
    return str(value)


def group_key(value):
    """Identity of a ``read_group`` value.  Different groups may have the same
    label (two records with one name), so labels cannot identify them.  The
    type is part of the key: ``0`` and ``False`` (no value) are equal."""
    if isinstance(value, (list, tuple)):  # relational: (id, display name)
        value = value[0]
    return type(value), value


def datetime_label(env, value):
    """A date and time as Odoo shows it on the website: in the time zone and
    the format of the visitor (values are stored in UTC)."""
    return str(env['ir.qweb.field.datetime'].value_to_html(value, {}))
