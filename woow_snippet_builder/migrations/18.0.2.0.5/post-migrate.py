"""Empty the content elements of the WoOW blocks once more: the upgrade to
18.0.2.0.4 left out copies of the views of this module that were not marked as
edited.  Then correct the widgets of edited copies of /ha-dashboard, and remove
target values that nobody entered from the cards of older versions (see
``tools/snippet_shipped.py``).  Idempotent; each step is tried on its own and
never stops the upgrade."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.woow_snippet_builder.tools.snippet_content import clean_stored_content
from odoo.addons.woow_snippet_builder.tools.snippet_shipped import correct_stored_pages

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    for step, result in ((clean_stored_content, 'cleaned'), (correct_stored_pages, 'corrected')):
        try:
            with cr.savepoint(flush=False):
                step(env)
        except Exception as error:  # noqa: BLE001
            _logger.warning('Stored pages were not %s (%s)', result, type(error).__name__)
