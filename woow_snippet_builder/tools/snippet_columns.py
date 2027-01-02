"""Columns of the Home Assistant entities in words for a website.

The state of an entity is one text for the value of a sensor, for on / off and
for "there is no connection".  Its unit is in the attributes, which also hold
technical data and are not shown.  The two computed columns below only take
from a record, read with the rights of the visitor, what a page needs.
"""
import math

_MAX_UNIT = 20


def state_text(env, state):
    """State of an entity as it is shown on a page."""
    _ = env._
    texts = {
        'on': _('On'),
        'off': _('Off'),
        'unavailable': _('Offline'),
        'unknown': _('No value yet'),
    }
    if state in texts:
        return texts[state]
    try:
        number = float(state)
    except (TypeError, ValueError):
        return state
    # 35.300000000000004 is the remainder of a computation, not a measure
    if math.isfinite(number) and len(str(state).partition('.')[2]) > 6:
        return str(round(number, 6))
    return state


def _unit(record, _is_stale):
    attributes = record.attributes if 'attributes' in record._fields else None
    unit = attributes.get('unit_of_measurement') if isinstance(attributes, dict) else None
    return unit[:_MAX_UNIT] if isinstance(unit, str) else ''


def _status(record, is_stale):
    _ = record.env._
    if record.entity_state == 'unavailable':
        return _('Offline')
    if is_stale:
        return _('May be outdated')
    if record.entity_state in (False, '', 'unknown'):
        return _('No value yet')
    return _('Online')


def available_field(model, name):
    """``name``, or the field that takes its place.

    An entity without an area of its own is in the area of its device;
    ``display_area_id`` holds the area it is really in.  odoo_ha_addon versions
    without that field only know the area of the entity itself.
    """
    if model._name == 'ha.entity' and name == 'display_area_id' and name not in model._fields:
        return 'area_id'
    return name


_COMPUTED = {'ha.entity': {'woow_unit': _unit, 'woow_status': _status}}


def computed_columns(model):
    """``{name: function(record, is_stale)}`` of the columns that ``model`` has
    in a Data Table besides its fields."""
    return _COMPUTED.get(model._name, {})


def column_label(model, name, env=None):
    """Header of a column in the language of ``env``."""
    env = env or model.env
    _ = env._
    if model._name == 'ha.entity':
        labels = {
            'entity_state': _('Current value'),
            'woow_unit': _('Unit'),
            'woow_status': _('Status'),
            'last_changed': _('Last change'),
            'area_id': _('Area'),
            'display_area_id': _('Area'),
        }
        if name in labels:
            return labels[name]
    return model._fields[name]._description_string(env) or name
