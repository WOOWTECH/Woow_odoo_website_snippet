"""Bring copies of the /ha-dashboard page up to date with the shipped one.

Editing the page in the website editor makes a copy that module updates do not
reach.  Seven of its widgets used to add up fields that only exist while a
record is displayed, which the database cannot do, and never showed anything.
They are corrected in the copies when their whole configuration is still the
one that was shipped; a widget with any change of its own is left alone.
So are four widgets that showed the area set on an entity, which most entities
take from their device, and the table of the instances, which listed a column
that is not shown any more.
"""
import logging

from .snippet_content import (
    _ATTRIBUTE, _TOKEN, _classes, _clean_column, _existing_columns, _html_columns,
)

_logger = logging.getLogger(__name__)

_BLOCKS = ('s_woow_stat', 's_woow_chart', 's_woow_data_table')
_LABELED = "[('label_ids','!=',False)]"


def _stat(title, model, field, target, **new):
    old = {
        'data-snippet': 's_woow_stat', 'data-model-name': model,
        'data-operation': 'sum', 'data-stat-field': field, 'data-group-by': '',
        'data-domain': '[]', 'data-sub-type': 'default', 'data-target-value': target,
        'data-threshold-warning': '50', 'data-threshold-danger': '25',
        'data-previous-value': '0', 'data-title': title, 'data-refresh-interval': '30',
    }
    return old, {'data-operation': 'count', 'data-stat-field': '',
                 **{f'data-{key.replace("_", "-")}': value for key, value in new.items()}}


def _label_chart(title, chart_type, field, legend, model):
    old = {
        'data-snippet': 's_woow_chart', 'data-model-name': 'ha.label',
        'data-chart-type': chart_type, 'data-label-field': 'name', 'data-value-field': field,
        'data-domain': '[]', 'data-gauge-max': '100', 'data-series-field': '',
        'data-title': title, 'data-chart-height': '400', 'data-show-legend': legend,
        'data-refresh-interval': '60',
    }
    return old, {'data-model-name': model, 'data-label-field': 'label_ids',
                 'data-value-field': 'id', 'data-domain': _LABELED}


# (shipped configuration up to 18.0.2.0.3, attributes to replace)
_CORRECTIONS = (
    _stat('Labeled Devices', 'ha.label', 'device_count', '200',
          model_name='ha.device', domain=_LABELED),
    _stat('Labeled Entities', 'ha.label', 'entity_count', '500',
          model_name='ha.entity', domain=_LABELED),
    _stat('Labeled Areas', 'ha.label', 'area_count', '20',
          model_name='ha.area', domain=_LABELED),
    _label_chart('Devices per Label (Bar)', 'bar', 'device_count', '0', 'ha.device'),
    _label_chart('Entities per Label (Pie)', 'pie', 'entity_count', '1', 'ha.entity'),
    _stat('Instance Area Count', 'ha.instance', 'area_count', '20',
          model_name='ha.area', group_by='ha_instance_id'),
    _stat('Instance Entity Count', 'ha.instance', 'entity_count', '1000',
          model_name='ha.entity', group_by='ha_instance_id'),
)


def _entity_table(title, domain, names):
    return {
        'data-snippet': 's_woow_data_table', 'data-model-name': 'ha.entity',
        'data-field-names': names, 'data-domain': domain, 'data-page-size': '10',
        'data-searchable': '1', 'data-sortable': '1', 'data-title': title,
        'data-refresh-interval': '60',
    }, {'data-field-names': names.replace('area_id', 'display_area_id')}


# The same for the area of an entity, shipped up to 18.0.2.0.4.  A version of
# odoo_ha_addon without the new field shows the old one (``available_field``).
_AREA_CORRECTIONS = (
    ({**_stat('Entities by Area', 'ha.entity', '', '100')[0],
      'data-operation': 'count', 'data-group-by': 'area_id'},
     {'data-group-by': 'display_area_id'}),
    ({**_label_chart('Entities by Area (Bar)', 'bar', 'id', '1', 'ha.entity')[0],
      'data-model-name': 'ha.entity', 'data-label-field': 'area_id'},
     {'data-label-field': 'display_area_id'}),
    _entity_table('Entity List', '[]',
                  'entity_id,name,domain,entity_state,area_id,device_id,last_changed'),
    _entity_table('Sensor Entities', "[('domain','=','sensor')]",
                  'entity_id,name,entity_state,area_id,last_changed'),
)

# The table of the instances, shipped up to 18.0.2.0.4.
_TABLE_CORRECTIONS = (
    ({'data-snippet': 's_woow_data_table', 'data-model-name': 'ha.instance',
      'data-field-names': 'name,api_url,area_count,entity_count,last_sync_date,websocket_status',
      'data-domain': '[]', 'data-page-size': '10', 'data-searchable': '1', 'data-sortable': '1',
      'data-title': 'HA Instance List', 'data-refresh-interval': '60'},
     {'data-field-names': 'name,area_count,entity_count,last_sync_date,websocket_status'}),
)


def correct_shipped_widgets(markup):
    """Return ``markup`` with the widgets described above corrected.  Only the
    values of the attributes concerned are replaced; can be run again."""
    def correct(tag):
        if not tag['tag'] or tag['close']:
            return tag[0]
        attributes = {match[1]: (match[2] or '')[1:-1]
                      for match in _ATTRIBUTE.finditer(tag['attrs'])}
        for old, new in _CORRECTIONS + _AREA_CORRECTIONS + _TABLE_CORRECTIONS:
            if all(attributes.get(name) == value for name, value in old.items()):
                return _ATTRIBUTE.sub(
                    lambda match: f'{match[1]}="{new[match[1]]}"' if match[1] in new else match[0],
                    tag[0])
        return tag[0]

    return _TOKEN.sub(correct, markup)


def clear_default_targets(markup):
    """Remove the target value of 100 that the Stat Cards of older versions hold.

    It was the start value of every new card.  The input in the editor did not
    store what was entered, so it is no target that somebody chose.  The editor
    asks for the number now.  The maximum of 100 of a gauge is kept: it is the
    scale, no data, and right for percentages.
    """
    def clear(tag):
        if not tag['tag'] or tag['close'] or 's_woow_stat' not in _classes(tag['attrs']):
            return tag[0]
        return _ATTRIBUTE.sub(
            lambda match: f'{match[1]}=""' if match[1] == 'data-target-value'
                          and (match[2] or '').strip('"\'') == '100' else match[0],
            tag[0])

    return _TOKEN.sub(clear, markup)


def correct_stored_pages(env):
    """Correct the widgets in everything the database holds: views in every
    language and html fields of any model.

    :return: number of changed records
    """
    def correct(markup):
        return clear_default_targets(correct_shipped_widgets(markup))

    env.flush_all()
    total = 0
    columns = _html_columns(env) | {('ir_ui_view', 'arch_db')}
    for (table, column), kind in _existing_columns(env.cr, columns).items():
        try:
            with env.cr.savepoint(flush=False):
                changed, failed = _clean_column(
                    env.cr, table, column, kind == 'jsonb', correct, _BLOCKS)
        except Exception as error:  # noqa: BLE001 never stop an upgrade
            _logger.warning('%s.%s was not corrected (%s)', table, column, type(error).__name__)
            continue
        total += changed
        if failed:
            _logger.warning('%s.%s: %d record(s) were not corrected', table, column, failed)
    env.invalidate_all(flush=False)
    env.registry.clear_cache('templates')
    _logger.info('Widgets of older versions corrected in %d record(s)', total)
    return total
