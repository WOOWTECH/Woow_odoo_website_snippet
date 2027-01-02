from lxml import etree

from odoo.tests import new_test_user, tagged
from odoo.tools import file_open

from odoo.addons.woow_snippet_builder.controllers.main import WoowSnippetController

from .common import WoowSnippetHttpCase


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestStatBreakdown(WoowSnippetHttpCase):

    def setUp(self):
        super().setUp()
        self.patch(WoowSnippetController, '_get_allowed_models',
                   lambda controller: {'res.partner.category'})
        new_test_user(self.env, login='woowsec_breakdown', groups='base.group_user')
        self.authenticate('woowsec_breakdown', 'woowsec_breakdown')
        Category = self.env['res.partner.category']
        self.parents = Category.create([{'name': 'WoowSec A'}, {'name': 'WoowSec B'}])
        self.children = Category.create([
            {'name': f'WoowSec {color}', 'parent_id': self.parents[parent].id, 'color': color}
            for parent, color in ((0, 2), (0, 6), (1, 5))])
        self.params = {
            'model_name': 'res.partner.category', 'group_by': 'parent_id',
            'domain': repr([('id', 'in', self.children.ids)])}

    def _breakdown(self, **params):
        stat = self.assertResult(self._rpc('/woow_snippet/stat', **{**self.params, **params}))
        return stat['value'], [line['value'] for line in stat['breakdown']]

    def test_lines_use_the_operation_of_the_card(self):
        for operation, expected in (
            ('count', (3, [2, 1])), ('sum', (13, [8, 5])), ('avg', (13 / 3, [4, 5])),
            ('min', (2, [2, 5])), ('max', (6, [6, 5])), ('count_distinct', (3, [2, 1])),
        ):
            with self.subTest(operation=operation):
                value, lines = self._breakdown(operation=operation, field_name='color')
                self.assertAlmostEqual(value, expected[0])
                self.assertEqual(lines, expected[1])
        # without a field every operation counts the records, like the card
        self.assertEqual(self._breakdown(operation='sum'), (3, [2, 1]))

    def test_lines_without_value(self):
        """A group without any value has no lowest value: not a zero."""
        self.env.cr.execute('UPDATE res_partner_category SET color = NULL WHERE id = %s',
                            [self.children[2].id])
        self.children.invalidate_recordset()
        self.assertEqual(self._breakdown(operation='min', field_name='color'), (2, [2, '—']))
        self.assertEqual(self._breakdown(), (3, [2, 1]))

    def test_record_count_of_a_chart(self):
        """Offered as "Count"; the names saved by older blocks still work."""
        params = {**self.params, 'label_field': 'parent_id'}
        params.pop('group_by')
        for name in ('id', '__count'):
            chart = self.assertResult(self._rpc('/woow_snippet/chart', value_field=name, **params))
            self.assertEqual(chart['datasets'][0]['data'], [2, 1])
        with file_open('woow_snippet_builder/views/snippets/s_woow_chart.xml', 'rb') as xml_file:
            [count] = etree.parse(xml_file).xpath(
                '//we-select[@data-name="value_field_opt"]/we-button[@data-select-data-attribute="id"]')
        self.assertEqual(count.text, 'Count')

    def test_offered_refresh_intervals(self):
        """Nothing below the shortest interval the widgets use."""
        for name in ('s_woow_stat', 's_woow_chart', 's_woow_data_table'):
            with file_open(f'woow_snippet_builder/views/snippets/{name}.xml', 'rb') as xml_file:
                buttons = etree.parse(xml_file).xpath(
                    '//we-select[@data-attribute-name="refreshInterval"]/we-button')
            self.assertEqual([b.get('data-select-data-attribute') for b in buttons], ['0', '30', '60'])
