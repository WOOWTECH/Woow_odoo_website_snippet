from types import SimpleNamespace
from unittest.mock import patch

from lxml import html

from odoo.tests import new_test_user, tagged

from odoo.addons.woow_snippet_builder.controllers import main
from odoo.addons.woow_snippet_builder.tools.snippet_columns import available_field, state_text

from .common import WoowSnippetHttpCase


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestColumnPicker(WoowSnippetHttpCase):

    def test_offered_columns(self):
        new_test_user(self.env, login='woowsec_columns', lang='en_US',
                      groups='base.group_user,website.group_website_designer')
        self.authenticate('woowsec_columns', 'woowsec_columns')
        plain = self.assertResult(self._rpc('/woow_snippet/model_fields', model_name='website.page'))
        offered = self.assertResult(self._rpc(
            '/woow_snippet/model_fields', model_name='website.page', columns=True))
        names = [column['name'] for column in offered]
        self.assertLessEqual({'url', 'name', 'is_published'}, set(names))
        # what the database cannot search is only offered as a column
        self.assertIn('display_name', names)
        self.assertNotIn('display_name', [field['name'] for field in plain])
        labels = [column['string'].lower() for column in offered]
        self.assertEqual(labels, sorted(labels))
        # everything that is offered can be shown
        for start in range(0, len(names), 30):
            table = self.assertResult(self._rpc(
                '/woow_snippet/data_table', model_name='website.page',
                field_names=','.join(names[start:start + 30]), limit=2))
            self.assertEqual(table['hidden_columns'], [])

    def test_technical_field_is_not_offered(self):
        new_test_user(self.env, login='woowsec_columns', groups='base.group_user,website.group_website_designer')
        self.authenticate('woowsec_columns', 'woowsec_columns')
        self.patch(self.env['website.page']._fields['url'], 'related', 'view_id.access_token')
        offered = self.assertResult(self._rpc(
            '/woow_snippet/model_fields', model_name='website.page', columns=True))
        self.assertNotIn('url', [column['name'] for column in offered])
        self.assertFalse([column for column in offered if 'password' in column['name']])

    def test_pickers_in_the_editor(self):
        """Title while typing, list of columns, filter editor."""
        self.env['res.lang']._activate_lang('en_US')
        website = self.env['website'].get_current_website()
        view = self.env['ir.ui.view'].create({
            'name': 'WoowSec pickers', 'type': 'qweb', 'key': 'website.woowsec_pickers',
            'arch': '''<t t-name="website.woowsec_pickers"><t t-call="website.layout">
                <div id="wrap" class="oe_structure oe_empty">
                <section class="s_woow_data_table" data-snippet="s_woow_data_table"
                         data-model-name="website.page" data-field-names="url,name"
                         data-domain="[('url','=','/woowsec-nothing')]">
                    <div class="container"><div class="woow_data_table_content"/></div></section>
                </div></t></t>'''})
        self.env['website.page'].create({
            'url': '/woowsec-pickers', 'view_id': view.id, 'website_id': website.id,
            'is_published': True})
        new_test_user(self.env, login='woowsec_pickers', lang='en_US',
                      groups='base.group_user,website.group_website_designer')
        self.start_tour(website.get_client_action_url('/woowsec-pickers', True),
                        'woow_snippet_pickers', login='woowsec_pickers', timeout=180)
        self.authenticate(None, None)
        [table] = html.fromstring(self.url_open('/woowsec-pickers').text).find_class('s_woow_data_table')
        self.assertEqual(table.get('data-title'), 'Typed title')
        self.assertEqual(table.get('data-field-names'), 'url,is_published')
        self.assertIn('/woowsec-pickers', table.get('data-domain'))


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestEntityColumns(WoowSnippetHttpCase):
    """The table of Home Assistant entities in words for a customer."""

    def setUp(self):
        super().setUp()
        if 'ha.entity' not in self.env:
            self.skipTest('odoo_ha_addon is not installed')
        new_test_user(self.env, login='woowsec_entity', lang='en_US',
                      groups='base.group_user,website.group_website_designer,odoo_ha_addon.group_ha_manager')
        self.instance = self.env['ha.instance'].create({
            'name': 'WoowSec HA', 'api_url': 'http://127.0.0.1:9', 'api_token': 'x'})
        Entity = self.env['ha.entity']
        self.area_field = 'display_area_id' if 'display_area_id' in Entity._fields else 'area_id'
        for name, state, attributes in (
            ('a power', '252.00000000000003', {
                'unit_of_measurement': 'W', 'entity_picture': '/api/image?token=woowsec-secret'}),
            ('b lamp', 'on', {}),
            ('c gone', 'unavailable', {'unit_of_measurement': ['W']}),
            ('d new', 'unknown', False),
        ):
            Entity.create({
                'name': name, 'entity_id': f'sensor.woowsec_{name[0]}', 'domain': 'sensor',
                'entity_state': state, 'attributes': attributes, 'ha_instance_id': self.instance.id})
        self.authenticate('woowsec_entity', 'woowsec_entity')

    def _table(self, is_stale=False, **params):
        model = next(model for model in self.assertResult(self._rpc('/woow_snippet/available_models'))
                     if model['model'] == 'ha.entity')
        stale = {self.instance.id: False} if is_stale else {}
        with patch('odoo.addons.woow_snippet_builder.controllers.main.stale_instances',
                   lambda instances: stale):
            return self.assertResult(self._rpc('/woow_snippet/data_table', **{
                'model_name': 'ha.entity', 'field_names': model['default_fields'],
                'domain': f"[('ha_instance_id', '=', {self.instance.id})]",
                'sort_field': 'name', **params}))

    def test_new_table(self):
        table = self._table()
        headers = {column['name']: column['string'] for column in table['columns']}
        self.assertEqual(list(headers), [
            'name', 'entity_state', 'woow_unit', 'woow_status', self.area_field, 'last_changed'])
        self.assertEqual(
            [headers[name] for name in ('entity_state', 'woow_unit', 'woow_status', self.area_field, 'last_changed')],
            ['Current value', 'Unit', 'Status', 'Area', 'Last change'])
        self.assertEqual(
            [(row['entity_state'], row['woow_unit'], row['woow_status']) for row in table['rows']],
            [('252.0', 'W', 'Online'), ('On', '', 'Online'),
             ('Offline', '', 'Offline'), ('No value yet', '', 'No value yet')])
        self.assertNotIn('woowsec-secret', str(table))

    def _area_answers(self):
        """The area of 'a power' in every kind of block."""
        domain = f"[('ha_instance_id', '=', {self.instance.id}), ('name', '=', 'a power')]"
        params = {'model_name': 'ha.entity', 'domain': domain}
        [line] = self.assertResult(self._rpc(
            '/woow_snippet/stat', group_by='display_area_id', **params))['breakdown']
        chart = self.assertResult(self._rpc(
            '/woow_snippet/chart', label_field='display_area_id', value_field='id', **params))
        series = self.assertResult(self._rpc(
            '/woow_snippet/chart', label_field='name', value_field='id', series_field='display_area_id', **params))
        table = self._table(domain=domain)
        [column] = [column for column in table['columns'] if column['string'] == 'Area']
        return [line['label'], *chart['labels'], series['datasets'][0]['label'], table['rows'][0][column['name']]]

    def test_area_of_the_device(self):
        """An entity without an area of its own is where its device is."""
        if self.area_field != 'display_area_id':
            self.skipTest('odoo_ha_addon only knows the area of the entity itself')
        area = self.env['ha.area'].with_context(from_ha_sync=True).create({
            'name': 'WoowSec lobby', 'area_id': 'woowsec_lobby', 'ha_instance_id': self.instance.id})
        device = self.env['ha.device'].with_context(from_ha_sync=True).create({
            'name': 'WoowSec meter', 'device_id': 'woowsec_meter', 'area_id': area.id,
            'ha_instance_id': self.instance.id})
        entity = self.env['ha.entity'].search([
            ('name', '=', 'a power'), ('ha_instance_id', '=', self.instance.id)])
        entity.with_context(from_ha_sync=True).write({'device_id': device.id, 'follows_device_area': True})
        self.env.flush_all()
        self.assertFalse(entity.area_id)
        self.assertEqual(self._area_answers(), [area.display_name] * 4)
        offered = {column['name']: column['string'] for column in self.assertResult(self._rpc(
            '/woow_snippet/model_fields', model_name='ha.entity'))}
        self.assertEqual(offered['display_area_id'], 'Area')
        self.assertNotEqual(offered['area_id'], 'Area')

    def test_module_without_the_area_of_the_device(self):
        """An older odoo_ha_addon: the area of the entity itself is shown."""
        area = self.env['ha.area'].with_context(from_ha_sync=True).create({
            'name': 'WoowSec hall', 'area_id': 'woowsec_hall', 'ha_instance_id': self.instance.id})
        entity = self.env['ha.entity'].search([
            ('name', '=', 'a power'), ('ha_instance_id', '=', self.instance.id)])
        entity.with_context(from_ha_sync=True).write({'area_id': area.id})
        self.env.flush_all()
        for model, name in (('ha.entity', 'area_id'), ('ha.device', 'display_area_id')):
            old_model = SimpleNamespace(_name=model, _fields={'name': None, 'area_id': None})
            self.assertEqual(available_field(old_model, 'display_area_id'), name)
        self.patch(main, 'available_field',
                   lambda model, name: 'area_id' if name == 'display_area_id' else name)
        self.assertEqual(self._area_answers(), [area.display_name] * 4)

    def test_old_data_is_not_online(self):
        self.assertEqual([row['woow_status'] for row in self._table(is_stale=True)['rows']],
                         ['May be outdated', 'May be outdated', 'Offline', 'May be outdated'])

    def test_computed_columns_are_only_shown(self):
        columns = {column['name']: column for column in self._table()['columns']}
        self.assertFalse(columns['woow_unit']['sortable'] or columns['woow_status']['sortable'])
        self._table(sort_field='woow_unit')
        self.assertEqual(self._table(search_term='a power')['total'], 1)
        for params in ({'domain': "[('woow_unit', '=', 'W')]"}, {'group_by': 'woow_status'}):
            self.assertRefused(self._rpc('/woow_snippet/stat', model_name='ha.entity', **params))
        self.assertRefused(self._rpc(
            '/woow_snippet/data_table', model_name='website.page', field_names='woow_unit'))

    def test_offered_in_the_picker(self):
        offered = {column['name']: column['string'] for column in self.assertResult(self._rpc(
            '/woow_snippet/model_fields', model_name='ha.entity', columns=True))}
        self.assertEqual((offered['woow_unit'], offered['entity_state']), ('Unit', 'Current value'))
        self.assertFalse({'access_token', 'attributes', 'attributes_str'} & set(offered))

    def test_state_in_a_chart(self):
        chart = self.assertResult(self._rpc(
            '/woow_snippet/chart', model_name='ha.entity', label_field='entity_state', value_field='id',
            domain=f"[('ha_instance_id', '=', {self.instance.id})]"))
        self.assertEqual(set(chart['labels']), {'252.0', 'On', 'Offline', 'No value yet'})

    def test_state_text(self):
        for state, text in (('35.5', '35.5'), ('0.1', '0.1'), ('open', 'open'), ('', ''), (False, False),
                            ('0.30000000000000004', '0.3'), ('nan', 'nan'), ('1e400', '1e400')):
            with self.subTest(state=state):
                self.assertEqual(state_text(self.env, state), text)
