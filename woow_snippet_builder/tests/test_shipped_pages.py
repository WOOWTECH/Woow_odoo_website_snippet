from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

from lxml import etree, html
from psycopg2.extras import Json

from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_open, file_path

from odoo.addons.woow_snippet_builder.tools import snippet_shipped
from odoo.addons.woow_snippet_builder.tools.snippet_shipped import (
    _AREA_CORRECTIONS, _CORRECTIONS, _TABLE_CORRECTIONS, clear_default_targets, correct_shipped_widgets,
    correct_stored_pages,
)


def widget(attributes, extra='data-name="Block"'):
    attrs = ' '.join(f'{name}="{value}"' for name, value in attributes.items())
    return (f'<section class="{attributes["data-snippet"]} pt8" {extra} {attrs}>'
            '<div class="container"><div class="x"></div></div></section>')


OLD = [old for old, _new in _CORRECTIONS]
NEW = [{**old, **new} for old, new in _CORRECTIONS]
OLD_AREA = [old for old, _new in _AREA_CORRECTIONS]
NEW_AREA = [{**old, **new} for old, new in _AREA_CORRECTIONS]
OLD_TABLE = [old for old, _new in _TABLE_CORRECTIONS]
NEW_TABLE = [{**old, **new} for old, new in _TABLE_CORRECTIONS]


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestShippedPages(TransactionCase):

    def test_result_is_the_shipped_configuration(self):
        """A corrected widget asks the same question as the shipped page."""
        with file_open('woow_snippet_builder/views/ha_dashboard.xml', 'rb') as xml_file:
            shipped = {el.get('data-title'): dict(el.attrib) for el in
                       etree.parse(xml_file).iterfind('.//section[@data-model-name]')}
        self.assertEqual(len(NEW), 7)
        for old, new in zip(OLD, NEW):
            with self.subTest(title=new['data-title']):
                current = shipped[new['data-title']]
                for name in set(new) - {'data-target-value', 'data-gauge-max'}:
                    self.assertEqual(new[name], current[name], name)
                self.assertNotEqual(old['data-model-name'], current['data-model-name'])

    def test_area_of_an_entity(self):
        """The copies show the same area as the shipped page."""
        with file_open('woow_snippet_builder/views/ha_dashboard.xml', 'rb') as xml_file:
            shipped = {el.get('data-title'): dict(el.attrib) for el in
                       etree.parse(xml_file).iterfind('.//section[@data-model-name]')}
        self.assertEqual(len(NEW_AREA), 4)
        for new in NEW_AREA:
            with self.subTest(title=new['data-title']):
                current = shipped[new['data-title']]
                if 'data-field-names' not in new:
                    for name in set(new) - {'data-target-value', 'data-gauge-max'}:
                        self.assertEqual(new[name], current[name], name)
                for widget_values in (new, current):
                    names = ','.join(widget_values.get(name, '') for name in (
                        'data-group-by', 'data-label-field', 'data-field-names')).split(',')
                    self.assertIn('display_area_id', names)
                    self.assertNotIn('area_id', names)

    def test_table_of_the_instances(self):
        with file_open('woow_snippet_builder/views/ha_dashboard.xml', 'rb') as xml_file:
            shipped = {el.get('data-title'): dict(el.attrib) for el in
                       etree.parse(xml_file).iterfind('.//section[@data-model-name]')}
        [new] = NEW_TABLE
        self.assertEqual(new, {name: shipped[new['data-title']][name] for name in new})

    def test_only_untouched_widgets_are_corrected(self):
        for old, new in zip(OLD + OLD_AREA + OLD_TABLE, NEW + NEW_AREA + NEW_TABLE):
            with self.subTest(title=old['data-title']):
                self.assertEqual(correct_shipped_widgets(widget(old)), widget(new))
                self.assertEqual(correct_shipped_widgets(widget(new)), widget(new))
                # attribute order, and classes of the designer, do not matter
                flipped = dict(reversed(old.items()))
                fixed = html.fromstring(correct_shipped_widgets(widget(flipped, 'data-x="1"')))
                self.assertEqual({k: v for k, v in fixed.attrib.items() if k in new}, new)
                # any change of the customer
                for name in old:
                    changed = widget({**old, name: 'changed'})
                    self.assertEqual(correct_shipped_widgets(changed), changed)
                    missing = widget({**{'data-snippet': ''}, **{k: v for k, v in old.items() if k != name}})
                    self.assertEqual(correct_shipped_widgets(missing), missing)

    def test_default_target(self):
        name = 'data-target-value="100"'
        old = widget({'data-snippet': 's_woow_stat', 'data-target-value': '100', 'data-title': '100'})
        self.assertEqual(clear_default_targets(old), old.replace(name, 'data-target-value=""'))
        for kept in (widget({'data-snippet': 's_woow_stat', 'data-target-value': '1000'}),
                     # the scale of a gauge is no data: the gauge keeps working
                     widget({'data-snippet': 's_woow_chart', 'data-chart-type': 'gauge', 'data-gauge-max': '100'}),
                     f'<div {name}></div>', f'<p>{name}</p>', f'<!-- {old} -->'):
            self.assertEqual(clear_default_targets(kept), kept)

    def _migrate(self, version):
        spec = spec_from_file_location('woow_post_migrate_18_0_2_0_5', file_path(
            'woow_snippet_builder/migrations/18.0.2.0.5/post-migrate.py'))
        script = module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, version)

    def test_stored_pages(self):
        old, new = OLD + OLD_AREA + OLD_TABLE, NEW + NEW_AREA + NEW_TABLE
        own = {**OLD[0], 'data-title': 'My own labels'}
        page = '<t t-name="x"><p>%s</p>' + widget(own) + '{}</t>'
        before = page.replace('{}', ''.join(map(widget, old)))
        after = clear_default_targets(page.replace('{}', ''.join(map(widget, new))))
        self.assertNotIn('data-target-value="100"', after)
        self.assertIn('data-gauge-max="100"', after)
        view = self.env['ir.ui.view'].create({
            'name': 'WoowSec copy', 'type': 'qweb', 'key': 'website.woowsec_copy', 'arch': '<div/>'})
        view.flush_recordset()

        def write():
            self.env.cr.execute('UPDATE ir_ui_view SET arch_db = %s WHERE id = %s', [
                Json({'en_US': before % 'Mine', 'zh_TW': before % '我的'}), view.id])

        def read():
            self.env.cr.execute('SELECT arch_db FROM ir_ui_view WHERE id = %s', [view.id])
            return self.env.cr.fetchone()[0]

        write()
        stored = read()
        self._migrate(None)  # new installation
        self.assertEqual(read(), stored)
        with patch.object(snippet_shipped, 'correct_shipped_widgets', side_effect=ValueError):
            self._migrate('18.0.2.0.4')  # never stops the upgrade
        self.assertEqual(read(), stored)
        self._migrate('18.0.2.0.4')
        self.assertEqual(read(), {'en_US': after % 'Mine', 'zh_TW': after % '我的'})
        self.assertEqual(correct_stored_pages(self.env), 0)

    def test_pages_of_two_websites(self):
        """Each website has a copy of its own; only what was not changed there
        is corrected."""
        View = self.env['ir.ui.view']
        websites = self.env['website'].create([{'name': 'WoowSec 1'}, {'name': 'WoowSec 2'}])
        changed = [{**old, 'data-title': f"Mine {old['data-title']}", 'data-target-value': '250'}
                   for old in OLD + OLD_AREA]
        content = {websites[0]: (OLD + OLD_AREA, NEW + NEW_AREA), websites[1]: (changed, changed)}
        views = {}
        for website, (old, _new) in content.items():
            views[website] = View.create({
                'name': 'WoowSec copy', 'type': 'qweb', 'key': 'woow_snippet_builder.woowsec_copy',
                'website_id': website.id, 'arch': f"<div>{''.join(map(widget, old))}</div>"})
        self.env.flush_all()
        self._migrate('18.0.2.0.4')
        for website, (_old, new) in content.items():
            with self.subTest(website=website.name):
                expected = html.fromstring(clear_default_targets(f"<div>{''.join(map(widget, new))}</div>"))
                stored = html.fromstring(views[website].arch)
                self.assertEqual([dict(el.attrib) for el in stored.iter('section')],
                                 [dict(el.attrib) for el in expected.iter('section')])

    def test_blocks_in_other_contents(self):
        """A block in an html field, here of a contact."""
        if 'website_description' not in self.env['res.partner']._fields:
            self.skipTest('no html field for website content')
        partner = self.env['res.partner'].create({'name': 'WoowSec'})
        self.env.flush_all()
        self.env.cr.execute('SELECT data_type FROM information_schema.columns '
                            "WHERE table_name = 'res_partner' AND column_name = 'website_description'")
        markup = widget({'data-snippet': 's_woow_stat', 'data-target-value': '100'})
        value = Json({'en_US': markup}) if self.env.cr.fetchone()[0] == 'jsonb' else markup
        self.env.cr.execute('UPDATE res_partner SET website_description = %s WHERE id = %s', [value, partner.id])
        self._migrate('18.0.2.0.4')
        self.env.cr.execute('SELECT website_description::text FROM res_partner WHERE id = %s', [partner.id])
        self.assertNotIn('100', self.env.cr.fetchone()[0])

    def test_copies_of_the_website(self):
        """A website gets its own copy of the page when it is changed there: by
        its settings (the copy still counts as not modified) or in the editor
        (attributes in another order, and more of them)."""
        shipped = self.env.ref('woow_snippet_builder.ha_dashboard_page')
        old, new = OLD + OLD_AREA + OLD_TABLE, NEW + NEW_AREA + NEW_TABLE
        before = ''.join(widget(dict(reversed(values.items())), 'data-name="Block" data-anchor="true"')
                         for values in old)
        copies = []
        for in_editor in (False, True):
            website = self.env['website'].create({'name': 'WoowSec copy'})
            view = shipped.with_context(website_id=website.id)
            if in_editor:
                view.save(f'<div id="wrap" class="oe_structure oe_empty">{before}</div>',
                          xpath='/t[1]/t[1]/div[1]')
            else:
                view.write({'name': 'WoowSec settings'})
            copy = self.env['ir.ui.view'].search([
                ('key', '=', shipped.key), ('website_id', '=', website.id)])
            self.assertTrue(copy.arch_fs.startswith('woow_snippet_builder/'))
            self.assertEqual(copy.arch_updated, in_editor)
            if not in_editor:
                copy.flush_recordset()
                self.env.cr.execute('UPDATE ir_ui_view SET arch_db = %s WHERE id = %s', [
                    Json({'en_US': f'<t t-name="x"><div>{before}</div></t>'}), copy.id])
                copy.invalidate_recordset()
            copies.append(copy)
        shipped_arch = shipped.arch_db
        self._migrate('18.0.2.0.2')
        for copy in copies:
            with self.subTest(arch_updated=copy.arch_updated):
                widgets = {el.get('data-title'): el.attrib for el in
                           etree.fromstring(copy.arch_db).iterfind('.//section[@data-model-name]')}
                self.assertEqual(len(widgets), len(new))
                for values in new:
                    stored = widgets[values['data-title']]
                    expected = {**values, **({'data-target-value': ''}
                                             if values.get('data-target-value') == '100' else {})}
                    self.assertEqual({name: stored[name] for name in expected}, expected)
                    self.assertEqual(stored['data-anchor'], 'true')
        self.assertEqual(shipped.arch_db, shipped_arch)
        self.assertEqual(correct_stored_pages(self.env), 0)
