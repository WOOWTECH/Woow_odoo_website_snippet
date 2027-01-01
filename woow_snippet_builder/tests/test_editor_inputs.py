from lxml import etree, html

from odoo.tests import new_test_user, tagged
from odoo.tools import file_open

from .common import WoowSnippetHttpCase


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestEditorInputs(WoowSnippetHttpCase):

    def test_every_input_is_bound_to_an_option_method(self):
        """The editor only calls an option method that is in the dataset of
        the input (web_editor ``loadMethodsData``)."""
        for name, number in (('s_woow_stat', 7), ('s_woow_chart', 3), ('s_woow_data_table', 3)):
            with file_open(f'woow_snippet_builder/views/snippets/{name}.xml', 'rb') as xml_file:
                inputs = etree.parse(xml_file).findall('.//we-input')
            self.assertEqual(len(inputs), number)
            for node in inputs:
                with self.subTest(block=name, option=node.get('string')):
                    self.assertIn('data-select-data-attribute', node.attrib)

    def test_filter_is_checked_for_designers(self):
        params = {'model_name': 'website.page', 'domain': "[('url', 'not ilike', 'x')]"}
        new_test_user(self.env, login='woowsec_filter', lang='en_US', groups='base.group_user')
        self.authenticate('woowsec_filter', 'woowsec_filter')
        self.assertRefused(self._rpc('/woow_snippet/check_filter', **params))
        new_test_user(self.env, login='woowsec_filter_ed', lang='en_US',
                      groups='base.group_user,website.group_website_designer')
        self.authenticate('woowsec_filter_ed', 'woowsec_filter_ed')
        self.assertIn('does not contain', self.assertResult(
            self._rpc('/woow_snippet/check_filter', **params))['problem'])
        params['domain'] = "[('url', 'ilike', 'x')]"
        self.assertIs(self.assertResult(self._rpc('/woow_snippet/check_filter', **params))['problem'], False)
        self.assertRefused(self._rpc('/woow_snippet/check_filter', model_name='res.users', domain='[]'))

    def test_typed_settings_are_saved(self):
        self.env['res.lang']._activate_lang('en_US')
        website = self.env['website'].get_current_website()
        view = self.env['ir.ui.view'].create({
            'name': 'WoowSec inputs', 'type': 'qweb', 'key': 'website.woowsec_inputs',
            'arch': '''<t t-name="website.woowsec_inputs"><t t-call="website.layout">
                <div id="wrap" class="oe_structure oe_empty">
                <section class="s_woow_data_table" data-snippet="s_woow_data_table"
                         data-model-name="website.page" data-field-names="url" data-domain="[]">
                    <div class="container"><div class="woow_data_table_content"/></div></section>
                </div></t></t>'''})
        self.env['website.page'].create({
            'url': '/woowsec-inputs', 'view_id': view.id, 'website_id': website.id,
            'is_published': True})
        new_test_user(self.env, login='woowsec_inputs', lang='en_US',
                      groups='base.group_user,website.group_website_designer')
        self.start_tour(website.get_client_action_url('/woowsec-inputs', True),
                        'woow_snippet_inputs', login='woowsec_inputs', timeout=180)
        # Saving makes a copy of the view for the website: read the page itself.
        self.authenticate(None, None)
        [table] = html.fromstring(self.url_open('/woowsec-inputs').text).find_class('s_woow_data_table')
        self.assertEqual(table.get('data-title'), 'Title from panel')
        self.assertEqual(table.get('data-field-names'), 'url,is_published')
        self.assertEqual(table.get('data-domain'), "[('url','=','/woowsec-nothing')]")
