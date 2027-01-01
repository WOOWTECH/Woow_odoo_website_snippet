from odoo.tests import new_test_user, tagged

from odoo.addons.woow_snippet_builder.controllers.main import (
    _DEFAULT_TABLE_FIELDS, WoowSnippetController,
)
from odoo.addons.woow_snippet_builder.tools.snippet_guard import is_sensitive

from .common import WoowSnippetHttpCase

# Fields that are no content of a website, checked when their module is installed.
TECHNICAL = {
    'ha.instance': ('api_url', 'last_api_url', 'ws_url', 'ha_instance_uuid'),
    'ha.entity': ('access_token', 'attributes_str'),
    'ha.entity.group': ('access_token',),
    'ha.device': ('access_token', 'configuration_url', 'serial_number'),
    'slide.channel': ('access_token',),
}


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestTechnicalFields(WoowSnippetHttpCase):

    def setUp(self):
        super().setUp()
        groups = 'base.group_user,website.group_website_designer'
        if 'ha.entity' in self.env:
            groups += ',odoo_ha_addon.group_ha_manager'
        new_test_user(self.env, login='woowsec_technical', groups=groups)
        self.authenticate('woowsec_technical', 'woowsec_technical')

    def _cases(self):
        # A field of ``website`` is declared to be the copy of a technical one,
        # so that the rules are checked without any other module.
        self.patch(self.env['website.page']._fields['url'], 'related', 'view_id.access_token')
        return [('website.page', 'url')] + [
            (model, name) for model, names in TECHNICAL.items() if model in self.env
            for name in names if name in self.env[model]._fields]

    def test_recognised(self):
        fields = self.env['website.page']._fields
        self.assertFalse([name for name, field in fields.items() if is_sensitive(field)
                          and name not in ('visibility_password', 'visibility_password_display')])
        for model, name in self._cases():
            with self.subTest(model=model, field=name):
                self.assertTrue(is_sensitive(self.env[model]._fields[name]))

    def test_not_offered(self):
        for model, name in self._cases():
            with self.subTest(model=model, field=name):
                fields = self.assertResult(self._rpc('/woow_snippet/model_fields', model_name=model))
                self.assertTrue(fields)
                self.assertNotIn(name, {f['name'] for f in fields})

    def test_old_table_keeps_its_other_columns(self):
        """A block saved by an older version still names the field."""
        for model, name in self._cases():
            with self.subTest(model=model, field=name):
                table = self.assertResult(self._rpc(
                    '/woow_snippet/data_table', model_name=model,
                    field_names=f'display_name,{name}', sort_field=name, search_term=''))
                self.assertEqual([c['name'] for c in table['columns']], ['display_name'])
                self.assertEqual(table['hidden_columns'], [name])
                self.assertFalse([row for row in table['rows'] if name in row])
                table = self.assertResult(self._rpc(
                    '/woow_snippet/data_table', model_name=model, field_names=name))
                self.assertEqual((table['columns'], table['rows']), ([], []))

    def test_tables_of_older_versions(self):
        """Also for a reader who may not see the field in the backend."""
        if 'ha.instance' not in self.env:
            self.skipTest('odoo_ha_addon is not installed')
        new_test_user(self.env, login='woowsec_reader', groups='base.group_user,odoo_ha_addon.group_ha_user')
        for login in ('woowsec_technical', 'woowsec_reader'):
            self.authenticate(login, login)
            for model, names, hidden in (
                ('ha.instance', 'name,api_url,area_count,entity_count,last_sync_date,websocket_status', ['api_url']),
                ('ha.entity', 'access_token,name,attributes_str', ['access_token', 'attributes_str']),
            ):
                with self.subTest(login=login, model=model):
                    table = self.assertResult(self._rpc(
                        '/woow_snippet/data_table', model_name=model, field_names=names))
                    self.assertEqual([column['name'] for column in table['columns']],
                                     [name for name in names.split(',') if name not in hidden])
                    self.assertEqual(table['hidden_columns'], hidden)

    def test_not_usable_otherwise(self):
        for model, name in self._cases():
            if not self.env[model]._fields[name].store:
                continue
            for route, params in (
                ('stat', {'domain': f"[('{name}', 'like', 'a')]"}),
                ('stat', {'group_by': name}),
                ('stat', {'operation': 'count_distinct', 'field_name': name}),
                ('stat', {'operation': 'max', 'field_name': name}),
                ('chart', {'label_field': name, 'value_field': 'id'}),
                ('chart', {'label_field': 'create_date', 'value_field': name}),
                ('chart', {'label_field': 'create_date', 'value_field': 'id', 'series_field': name}),
                ('data_table', {'field_names': 'display_name', 'domain': f"[('{name}', '!=', False)]"}),
            ):
                with self.subTest(model=model, field=name, params=params):
                    self.assertRefused(self._rpc(
                        f'/woow_snippet/{route}', model_name=model, **params))

    def test_not_in_dynamic_content(self):
        ir_filter = self.env['ir.filters'].create({
            'name': 'WoowSec technical', 'model_id': 'website.menu', 'user_id': False,
            'domain': "[('url', '!=', False)]"})
        menu = self.env['website.menu'].create({'name': 'WoowSec menu', 'url': '/woowsec-technical'})
        ir_filter.domain = repr([('id', '=', menu.id)])
        snippet = self.env['website.snippet.filter'].create({
            'name': 'WoowSec technical', 'filter_id': ir_filter.id, 'limit': 16,
            'field_names': 'name,url'})
        params = {'filter_id': snippet.id, 'limit': 16,
                  'template_key': 'woow_snippet_builder.dynamic_filter_template_woow_card'}
        html = ''.join(self.assertResult(self._rpc('/website/snippet/filters', **params)))
        self.assertIn('/woowsec-technical', html)
        self.patch(menu._fields['url'], 'related', 'page_id.access_token')
        html = ''.join(self.assertResult(self._rpc('/website/snippet/filters', **params)))
        self.assertIn('WoowSec menu', html)
        self.assertNotIn('/woowsec-technical', html)

    def test_default_columns(self):
        """A new table starts with columns chosen for its model."""
        controller = WoowSnippetController()
        models = self.assertResult(self._rpc('/woow_snippet/available_models'))
        self.assertTrue(models)
        for model in models:
            with self.subTest(model=model['model']):
                names = model['default_fields'].split(',')
                self.assertTrue(all(names))
                table = self._rpc('/woow_snippet/data_table', model_name=model['model'],
                                  field_names=model['default_fields'])
                if 'result' in table:  # else no access to the model
                    self.assertEqual([c['name'] for c in table['result']['columns']], names)
                    self.assertEqual(table['result']['hidden_columns'], [])
                # a name of the list that does not exist would go unnoticed
                self.assertEqual(model['default_fields'], _DEFAULT_TABLE_FIELDS[model['model']])
        self.assertEqual(controller._get_default_table_fields(self.env['res.country']), 'display_name')

    def test_sort_on_x2many_column(self):
        """Such a column has no ORDER BY; asking for it is no server error."""
        self.patch(WoowSnippetController, '_get_allowed_models', lambda controller: {'ir.ui.view'})
        table = self.assertResult(self._rpc(
            '/woow_snippet/data_table', model_name='ir.ui.view',
            field_names='name,groups_id,xml_id', sort_field='groups_id', limit=2))
        self.assertEqual([c['sortable'] for c in table['columns']], [True, False, False])

    def test_out_of_range_values_are_explained(self):
        """Refused with a user error instead of an error of the database."""
        for domain in (f"[('id', '>', {10 ** 40})]", f"[('id', 'in', [{2 ** 31}])]",
                       f"[('website_id', '=', {2 ** 31})]", "[('create_date', '=', 0)]",
                       "[('create_date', 'in', [0])]", r"[('url', '=', 'a\x00b')]",
                       r"[('url', '=', '\ud800')]"):
            with self.subTest(domain=domain):
                response = self._rpc('/woow_snippet/stat', model_name='website.page', domain=domain)
                self.assertRefused(response)
                self.assertEqual(response['error']['data']['name'], 'odoo.exceptions.UserError')
        response = self._rpc('/woow_snippet/data_table', model_name='website.page',
                             field_names='url', search_term='a\0b')
        self.assertEqual(response['error']['data']['name'], 'odoo.exceptions.UserError')
        for domain in ("[('create_date', '!=', False)]", f"[('id', '<', {2 ** 31 - 1})]"):
            self.assertResult(self._rpc(
                '/woow_snippet/stat', model_name='website.page', domain=domain))
