from lxml import etree

from odoo.tests import new_test_user, tagged
from odoo.tools import file_open

from odoo.addons.woow_snippet_builder.controllers.main import WoowSnippetController

from .common import WoowSnippetHttpCase

NOTHING = "[('url', '=', '/woowsec-nothing')]"


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestEmptyResults(WoowSnippetHttpCase):
    """The widgets are told why there is nothing to show."""

    def _login(self, groups):
        login = f'woowsec_empty_{len(groups)}'
        user = new_test_user(self.env, login=login, groups=groups)
        self.authenticate(login, login)
        return user

    def _reasons(self, model, label='create_date', domain='[]', fields='display_name'):
        params = {'model_name': model, 'domain': domain}
        return [self.assertResult(self._rpc(f'/woow_snippet/{route}', **params, **extra))['empty']
                for route, extra in (
                    ('stat', {}),
                    ('chart', {'label_field': label, 'value_field': 'id'}),
                    ('chart', {'label_field': label, 'value_field': 'id', 'series_field': label}),
                    ('data_table', {'field_names': fields}))]

    def test_no_data(self):
        self._login('base.group_user,website.group_website_designer')
        self.assertEqual(self._reasons('website.page', domain=NOTHING), ['no_data'] * 4)
        self.assertEqual(self._reasons('website.page'), [False] * 4)
        # nothing found by the visitor is not a missing setup
        table = self.assertResult(self._rpc(
            '/woow_snippet/data_table', model_name='website.page', field_names='url',
            search_term='woowsec nothing'))
        self.assertEqual((table['total'], table['empty']), (0, False))

    def test_values_of_nothing(self):
        """The lowest of no values is not zero; a measured zero is a value."""
        self.patch(WoowSnippetController, '_get_allowed_models',
                   lambda controller: {'res.partner.category'})
        self.env['res.partner.category'].create({'name': 'WoowSec zero', 'color': 0})
        self._login('base.group_user')
        for operation in ('sum', 'avg', 'min', 'max'):
            for name, empty in (('WoowSec zero', False), ('WoowSec nothing', 'no_data')):
                with self.subTest(operation=operation, name=name):
                    stat = self.assertResult(self._rpc(
                        '/woow_snippet/stat', model_name='res.partner.category',
                        operation=operation, field_name='color',
                        domain=repr([('name', '=', name)])))
                    self.assertEqual((stat['value'], stat['empty']), (0, empty))

    def test_app_is_not_installed(self):
        """Not the same as a refused or a failed request."""
        self.patch(WoowSnippetController, '_get_allowed_models',
                   lambda controller: {'website.page', 'woowsec.model'})
        # only a designer can read website.page when no other app is installed
        self._login('base.group_user,website.group_website_designer')
        self.assertEqual(self._reasons('woowsec.model'), ['no_module'] * 4)
        self.assertEqual(self._reasons('website.page'), [False] * 4)
        for model in ('woowsec.other', 'res.users', False, ['website.page']):
            self.assertRefused(self._rpc('/woow_snippet/stat', model_name=model))

    def test_home_assistant_setup(self):
        if 'ha.instance' not in self.env:
            self.skipTest('odoo_ha_addon is not installed')
        self.env['ha.instance'].search([]).unlink()
        user = self._login('base.group_user,odoo_ha_addon.group_ha_user')
        self.assertEqual(self._reasons('ha.entity'), ['no_instance'] * 4)
        instance = self.env['ha.instance'].create({
            'name': 'WoowSec HA', 'api_url': 'http://127.0.0.1:9', 'api_token': 'x'})
        self.assertEqual(self._reasons('ha.entity'), ['no_entity_group'] * 4)
        group = self.env['ha.entity.group'].create({
            'name': 'WoowSec group', 'ha_instance_id': instance.id, 'user_ids': [(4, user.id)]})
        self.assertEqual(self._reasons('ha.entity'), ['no_data'] * 4)
        entity = self.env['ha.entity'].create({
            'name': 'WoowSec lamp', 'entity_id': 'light.woowsec', 'domain': 'light',
            'ha_instance_id': instance.id})
        self.assertEqual(self._reasons('ha.entity'), ['no_data'] * 4)
        group.entity_ids = [(4, entity.id)]
        self.assertEqual(self._reasons('ha.entity'), [False] * 4)


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestNoFictitiousValues(WoowSnippetHttpCase):

    def test_shipped_page_holds_no_values(self):
        with file_open('woow_snippet_builder/views/ha_dashboard.xml', 'rb') as xml_file:
            page = etree.parse(xml_file)
        contents = page.xpath(
            '//div[contains(@class, "woow_") and contains(@class, "_content")]')
        self.assertGreater(len(contents), 50)
        self.assertFalse([etree.tostring(el) for el in contents
                          if len(el) or (el.text or '').strip()])
        for section in page.iterfind('.//section[@data-model-name]'):
            for name in ('data-target-value', 'data-gauge-max'):
                self.assertFalse(section.get(name), section.get('data-title'))

    def test_new_blocks_start_without_numbers(self):
        """Targets are entered by the designer; the pictures in the list of
        blocks are examples and say so."""
        for name in ('s_woow_stat', 's_woow_chart', 's_woow_data_table'):
            with file_open(f'woow_snippet_builder/views/snippets/{name}.xml', 'rb') as xml_file:
                [section] = etree.parse(xml_file).xpath(f'//template[@id="{name}"]/section')
            with self.subTest(block=name):
                for attribute in ('data-target-value', 'data-previous-value', 'data-gauge-max'):
                    self.assertFalse(section.get(attribute))
                preview = ''.join(section.itertext())
                self.assertFalse([c for c in preview if c.isdigit()])
                self.assertFalse(section.xpath('.//div[contains(@class, "progress")]'))
                if name != 's_woow_stat':  # shows a dash, no value
                    self.assertIn('(example)', preview)

    def test_samples_of_dynamic_content_are_marked(self):
        """Shown in the website editor only, while no record is found."""
        ir_filter = self.env['ir.filters'].create({
            'name': 'WoowSec sample', 'model_id': 'res.partner.category', 'user_id': False,
            'domain': "[('name', '=', 'WoowSec nothing')]"})
        snippet = self.env['website.snippet.filter'].create({
            'name': 'WoowSec sample', 'filter_id': ir_filter.id, 'limit': 16, 'field_names': 'name'})
        params = {'filter_id': snippet.id, 'limit': 2}
        new_test_user(self.env, login='woowsec_sample',
                      groups='base.group_user,website.group_website_designer')
        templates = self.env['ir.ui.view'].search([('key', 'like', '.dynamic_filter_template_woow_')])
        self.assertEqual(len(templates), 6)
        for template in templates:
            with self.subTest(template=template.key):
                self.authenticate('woowsec_sample', 'woowsec_sample')
                html = self.assertResult(self._rpc(
                    '/website/snippet/filters', template_key=template.key, with_sample=True, **params))
                self.assertEqual(len(html), 2)
                for item in html:
                    self.assertIn('Sample', item)
                    self.assertIn('Example', item)
                self.assertFalse(self.assertResult(self._rpc(
                    '/website/snippet/filters', template_key=template.key, **params)))
                self.env['res.partner.category'].create({'name': 'WoowSec nothing'})
                html = ''.join(self.assertResult(self._rpc(
                    '/website/snippet/filters', template_key=template.key, with_sample=True, **params)))
                self.assertIn('WoowSec nothing', html)
                self.assertNotIn('Example', html)
                self.env['res.partner.category'].search([('name', '=', 'WoowSec nothing')]).unlink()
