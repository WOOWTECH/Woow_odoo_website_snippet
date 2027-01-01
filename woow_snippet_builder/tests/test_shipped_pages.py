from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

from lxml import etree, html
from psycopg2.extras import Json

from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import file_open, file_path

from odoo.addons.woow_snippet_builder.tools import snippet_shipped
from odoo.addons.woow_snippet_builder.tools.snippet_shipped import (
    _CORRECTIONS, correct_shipped_widgets, correct_stored_pages,
)


def widget(attributes, extra='data-name="Block"'):
    attrs = ' '.join(f'{name}="{value}"' for name, value in attributes.items())
    return (f'<section class="{attributes["data-snippet"]} pt8" {extra} {attrs}>'
            '<div class="container"><div class="x"></div></div></section>')


OLD = [old for old, _new in _CORRECTIONS]
NEW = [{**old, **new} for old, new in _CORRECTIONS]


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

    def test_only_untouched_widgets_are_corrected(self):
        for old, new in zip(OLD, NEW):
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

    def _migrate(self, version):
        spec = spec_from_file_location('woow_post_migrate_18_0_2_0_5', file_path(
            'woow_snippet_builder/migrations/18.0.2.0.5/post-migrate.py'))
        script = module_from_spec(spec)
        spec.loader.exec_module(script)
        script.migrate(self.env.cr, version)

    def test_stored_pages(self):
        own = {**OLD[0], 'data-title': 'My own labels'}
        page = '<t t-name="x"><p>%s</p>' + widget(own) + '{}</t>'
        before = page.replace('{}', ''.join(map(widget, OLD)))
        after = page.replace('{}', ''.join(map(widget, NEW)))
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
