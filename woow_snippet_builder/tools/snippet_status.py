"""Why a WoOW block has nothing to show.

An empty result is explained on the page.  For the Home Assistant models the
usual reasons are in the setup, and only the server can tell them apart.
"""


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
