"""Correct the widgets of edited copies of /ha-dashboard that never showed
anything (see ``tools/snippet_shipped.py``).  Idempotent, and never stops the
upgrade."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.woow_snippet_builder.tools.snippet_shipped import correct_stored_pages

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    try:
        with cr.savepoint(flush=False):
            correct_stored_pages(api.Environment(cr, SUPERUSER_ID, {}))
    except Exception as error:  # noqa: BLE001
        _logger.warning('Stored pages were not corrected (%s)', type(error).__name__)
