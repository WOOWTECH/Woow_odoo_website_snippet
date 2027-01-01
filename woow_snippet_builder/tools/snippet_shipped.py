"""Bring copies of the /ha-dashboard page up to date with the shipped one.

Editing the page in the website editor makes a copy that module updates do not
reach.  Seven of its widgets used to add up fields that only exist while a
record is displayed, which the database cannot do, and never showed anything.
They are corrected in the copies when their whole configuration is still the
one that was shipped; a widget with any change of its own is left alone.
"""
import logging

from psycopg2.extras import Json

from odoo.tools import SQL

from .snippet_content import _ATTRIBUTE, _TOKEN

_logger = logging.getLogger(__name__)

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


def correct_shipped_widgets(markup):
    """Return ``markup`` with the widgets described above corrected.  Only the
    values of the attributes concerned are replaced; can be run again."""
    def correct(tag):
        if not tag['tag'] or tag['close']:
            return tag[0]
        attributes = {match[1]: (match[2] or '')[1:-1]
                      for match in _ATTRIBUTE.finditer(tag['attrs'])}
        for old, new in _CORRECTIONS:
            if all(attributes.get(name) == value for name, value in old.items()):
                return _ATTRIBUTE.sub(
                    lambda match: f'{match[1]}="{new[match[1]]}"' if match[1] in new else match[0],
                    tag[0])
        return tag[0]

    return _TOKEN.sub(correct, markup)


def correct_stored_pages(env):
    """Correct the widgets in every view and language.

    :return: number of changed views
    """
    env.flush_all()
    cr = env.cr
    cr.execute(SQL("SELECT id FROM ir_ui_view WHERE arch_db::text LIKE ANY(%s) ORDER BY id",
                   ['%ha.label%', '%ha.instance%']))
    changed = 0
    for [view_id] in cr.fetchall():
        cr.execute(SQL("SELECT arch_db FROM ir_ui_view WHERE id = %s", view_id))
        [arch] = cr.fetchone()
        corrected = {lang: correct_shipped_widgets(text) if isinstance(text, str) else text
                     for lang, text in arch.items()}
        if corrected != arch:
            cr.execute(SQL("UPDATE ir_ui_view SET arch_db = %s WHERE id = %s",
                           Json(corrected), view_id))
            changed += 1
    env.invalidate_all(flush=False)
    env.registry.clear_cache('templates')
    _logger.info('Shipped Home Assistant widgets corrected in %d page(s)', changed)
    return changed
