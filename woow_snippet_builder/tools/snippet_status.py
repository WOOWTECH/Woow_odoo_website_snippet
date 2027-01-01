"""What a WoOW block has to tell about its data.

An empty result is explained on the page.  For the Home Assistant models the
usual reasons are in the setup, and only the server can tell them apart.  Their
records are copies, so the page also says when the copies are old.
"""
import logging
from datetime import datetime, timedelta, timezone

from odoo import fields

from .snippet_labels import datetime_label

_logger = logging.getLogger(__name__)

# Only for odoo_ha_addon before 18.0.7.14, which does not tell how recent its
# data is.  A connected home reports changes all the time; after this time
# without any, the page does not claim that its data is current.
STALE_AFTER = timedelta(hours=1)


def empty_reason(env, model_name):
    """Reason code of an empty result of ``model_name`` for the current user:
    ``'no_instance'``, ``'no_entity_group'`` or ``'no_data'``.

    Call it after the access check: it only tells whether something is set up.
    """
    if model_name.startswith('ha.') and 'ha.instance' in env:
        if not env['ha.instance'].sudo().search_count([], limit=1):
            return 'no_instance'
        user = env.user
        if 'ha_entity_group_ids' in user._fields \
                and not user.has_group('odoo_ha_addon.group_ha_manager') \
                and not user.sudo().ha_entity_group_ids:
            return 'no_entity_group'
    return 'no_data'


def stale_instances(instances):
    """Map the ``ha.instance`` records whose copies may be old to the time of
    the last update (``False`` when it is not known).

    odoo_ha_addon 18.0.7.14 and later tells it itself.
    """
    instances = instances.sudo()
    reported = _reported_freshness(instances)
    if reported is None:
        return _estimated_stale_instances(instances)
    return {instance_id: updated
            for instance_id, (status, updated) in reported.items() if status != 'fresh'}


def _reported_freshness(instances):
    """``{instance id: (status, time of the last update)}`` as odoo_ha_addon
    tells it, ``None`` when the installed version does not."""
    if not hasattr(instances, 'get_data_freshness'):
        return None
    result = {}
    for instance in instances:
        freshness = instance.get_data_freshness()
        updated = freshness['updated_at']
        if updated:
            updated = datetime.fromisoformat(updated).astimezone(timezone.utc).replace(tzinfo=None)
        result[instance.id] = (freshness['status'], updated)
    return result


def _estimated_stale_instances(instances):
    """The same for older versions: an instance is up to date when it is
    connected and something was received lately.  What odoo_ha_addon does not
    provide counts as unknown, never as current.
    """
    latest = dict(instances.env['ha.entity']._read_group(
        [('ha_instance_id', 'in', instances.ids)], ['ha_instance_id'], ['write_date:max']))
    limit = fields.Datetime.now() - STALE_AFTER
    result = {}
    for instance in instances:
        times = [instance['last_sync_date'] if 'last_sync_date' in instance else False,
                 latest.get(instance)]
        updated = max(filter(None, times), default=False)
        connected = 'websocket_status' not in instance or instance['websocket_status'] == 'connected'
        if not connected or not updated or updated < limit:
            result[instance.id] = updated
    return result


def stale_notice(env, model_name):
    """``False`` while the data of ``model_name`` is current, otherwise
    ``{'updated': text}`` with the time of the oldest copy the current user
    sees (``False`` when it is not known)."""
    if not model_name.startswith('ha.') or 'ha.instance' not in env:
        return False
    try:
        with env.cr.savepoint(flush=False):
            stale = stale_instances(env['ha.instance'].search([]))
    except Exception as error:  # noqa: BLE001 the data itself can still be shown
        _logger.warning('The age of the Home Assistant data is not known (%s)',
                        type(error).__name__)
        return {'updated': False}
    if not stale:
        return False
    times = stale.values()
    return {'updated': all(times) and datetime_label(env, min(times))}
