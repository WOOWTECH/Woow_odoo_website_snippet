from odoo import api, models

from ..tools.snippet_content import strip_rendered_content


class IrUiView(models.Model):
    _inherit = 'ir.ui.view'

    def _woow_without_rendered_content(self, vals):
        """The WoOW blocks of a view are stored without what the widgets have
        drawn in the browser of the person who saved it.  The views loaded from
        module files keep the preview shown in the list of blocks."""
        if 'install_filename' in self.env.context:
            return vals
        return {
            name: strip_rendered_content(value)
            if name in ('arch', 'arch_base', 'arch_db', 'arch_prev') else value
            for name, value in vals.items()
        }

    @api.model_create_multi
    def create(self, vals_list):
        return super().create(
            [self._woow_without_rendered_content(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._woow_without_rendered_content(vals))
