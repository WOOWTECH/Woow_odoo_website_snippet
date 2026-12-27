from odoo import models


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _get_translation_frontend_modules_name(cls):
        """Load this module's web translations on the website: without this
        the widgets show their English source texts in every language."""
        mods = super()._get_translation_frontend_modules_name()
        return mods + ['woow_snippet_builder']
