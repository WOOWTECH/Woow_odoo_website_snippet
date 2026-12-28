"""Second pass of post-migrate.py, now that all modules are loaded."""
import logging

from odoo import SUPERUSER_ID, api

from odoo.addons.woow_snippet_builder.tools.snippet_content import clean_stored_content

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    try:
        with cr.savepoint(flush=False):
            clean_stored_content(api.Environment(cr, SUPERUSER_ID, {}))
    except Exception as error:  # noqa: BLE001
        _logger.warning('Stored pages were not cleaned (%s)', type(error).__name__)
