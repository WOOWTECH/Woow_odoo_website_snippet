from odoo import api, models

from ..tools.snippet_content import strip_rendered_content


class IrQwebFieldHtml(models.AbstractModel):
    _inherit = 'ir.qweb.field.html'

    @api.model
    def from_html(self, model, field, element):
        """Same rule as for the views, for the html fields edited on the
        website (blog posts, events, products, mega menus, ...)."""
        return strip_rendered_content(super().from_html(model, field, element))
