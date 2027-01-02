from lxml import etree

from odoo.tests import new_test_user, tagged
from odoo.tools import file_open

from .common import WoowSnippetHttpCase


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestHaDashboard(WoowSnippetHttpCase):

    def test_every_shipped_widget_is_accepted(self):
        """The server accepts the configuration of every widget of
        /ha-dashboard: its fields exist and can be used the way the page uses
        them.  Whether there is data to show is not checked."""
        if 'ha.instance' not in self.env:
            self.skipTest('odoo_ha_addon is not installed')
        new_test_user(self.env, login='woowsec_ha',
                      groups='base.group_user,odoo_ha_addon.group_ha_manager')
        self.authenticate('woowsec_ha', 'woowsec_ha')
        with file_open('woow_snippet_builder/views/ha_dashboard.xml', 'rb') as xml_file:
            widgets = [dict(el.attrib) for el in
                       etree.parse(xml_file).iterfind('.//section[@data-model-name]')]
        self.assertGreater(len(widgets), 50)
        for widget in widgets:
            params = {'model_name': widget['data-model-name'], 'domain': widget['data-domain']}
            route = widget['data-snippet'].removeprefix('s_woow_')
            if route == 'stat':
                params.update(operation=widget['data-operation'],
                              field_name=widget['data-stat-field'],
                              group_by=widget['data-group-by'])
            elif route == 'chart':
                params.update(chart_type=widget['data-chart-type'],
                              label_field=widget['data-label-field'],
                              value_field=widget['data-value-field'],
                              series_field=widget['data-series-field'])
            else:
                params.update(field_names=widget['data-field-names'])
            with self.subTest(title=widget['data-title']):
                self.assertResult(self._rpc(f'/woow_snippet/{route}', **params))
