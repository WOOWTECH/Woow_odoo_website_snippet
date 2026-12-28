"""Empty the content elements of the WoOW blocks in the stored pages.

The blocks are saved with their configuration only.  Older versions also
stored what the widget had drawn, so the stored pages are brought to the same
state.  Idempotent, and never stops the upgrade.

``post``: saved together with the new version number of the module, so an
upgrade that is interrupted later has done it.  ``end-migrate.py`` does it once
more when all modules are loaded, for models with a table name of their own.
"""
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
