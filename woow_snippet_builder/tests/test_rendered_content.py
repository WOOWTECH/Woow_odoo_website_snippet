import logging
from importlib.util import module_from_spec, spec_from_file_location
from unittest.mock import patch

from lxml import html
from markupsafe import Markup
from psycopg2.extras import Json

from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.misc import file_path

from odoo.addons.woow_snippet_builder.tools import snippet_content
from odoo.addons.woow_snippet_builder.tools.snippet_content import (
    clean_stored_content, strip_rendered_content,
)

from .common import WoowSnippetHttpCase

SAMPLE = 'WoowSec sample'
BLOCKS = {
    's_woow_stat': 'woow_stat_content text-center py-3',
    's_woow_chart': 'woow_chart_content',
    's_woow_data_table': 'woow_data_table_content',
    's_woow_dynamic_content': 'dynamic_snippet_template',
}


def block(name, content=''):
    """A configured block with texts of the designer around the widget."""
    return (
        f'<section class="{name} pt32 pb32" data-snippet="{name}" data-title="A &gt; B"'
        f''' data-domain="[('name', '!=', 'x')]"><div class="container"><h2>Heading</h2>'''
        f'<div class="{BLOCKS[name]}" style="height: 400px;">{content}</div>'
        '<p>Text <b>after</b></p></div></section>')


RENDERED = (f'<div class="py-3"><table><tr><td>{SAMPLE}<br/></td></tr></table></div>'
            f'<div>{SAMPLE}</div>')
EMPTY_PAGE = '<p>First</p>' + ''.join(block(name) for name in BLOCKS) + '<p>Last</p>'
RENDERED_PAGE = '<p>First</p>' + ''.join(block(name, RENDERED) for name in BLOCKS) + '<p>Last</p>'


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestStripRenderedContent(TransactionCase):

    def test_only_the_content_is_removed(self):
        self.assertEqual(strip_rendered_content(RENDERED_PAGE), EMPTY_PAGE)
        for name in BLOCKS:
            with self.subTest(block=name):
                self.assertEqual(strip_rendered_content(block(name, RENDERED)), block(name))

    def test_nothing_to_remove(self):
        native = (f'<section class="s_dynamic_snippet"><div class="dynamic_snippet_template">'
                  f'{SAMPLE}</div></section>')
        for markup in (EMPTY_PAGE, native, block('s_woow_stat', '\n  '), '<p>Text</p>',
                       '<div class="woow_stat_content"/><p>Text</p>', '', None, False):
            self.assertIs(strip_rendered_content(markup), markup)

    def test_types_are_kept(self):
        self.assertEqual(strip_rendered_content(RENDERED_PAGE.encode()), EMPTY_PAGE.encode())
        self.assertIsInstance(strip_rendered_content(Markup(RENDERED_PAGE)), Markup)

    def test_unusual_markup(self):
        for markup, expected in (
            # single quotes, ">" in an attribute, upper case
            ("<DIV title='a > b' CLASS='x woow_stat_content' data-y='>'>S</DIV>T",
             "<DIV title='a > b' CLASS='x woow_stat_content' data-y='>'></DIV>T"),
            # not closed: ends with the block
            ('<section><div class="woow_stat_content"><div>S<br></section><p>T',
             '<section><div class="woow_stat_content"></section><p>T'),
            ('<div class="woow_stat_content"><p>S', '<div class="woow_stat_content">'),
            # closed too often
            ('</div></p><div class="woow_stat_content">S</p></div></div>T',
             '</div></p><div class="woow_stat_content"></div></div>T'),
            # a missing quote before the block
            ('<p title="a>T</p><div class="woow_stat_content">S</div>T"',
             '<p title="a>T</p><div class="woow_stat_content"></div>T"'),
            # tags that are only text
            ('<script>"<div class=woow_stat_content>"</script><!-- </div> --><p>T</p>',
             '<script>"<div class=woow_stat_content>"</script><!-- </div> --><p>T</p>'),
            ('<div class="woow_stat_content"><!-- </div> --><script>"</div>"</script>S</div>T',
             '<div class="woow_stat_content"></div>T'),
        ):
            with self.subTest(markup=markup):
                self.assertEqual(strip_rendered_content(markup), expected)
                self.assertEqual(strip_rendered_content(expected), expected)


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestStoredContent(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('en_US')
        cls.env['res.lang']._activate_lang('zh_TW')

    def _create_view(self, content, **values):
        return self.env['ir.ui.view'].create({
            'name': 'WoowSec stored', 'type': 'qweb', 'key': 'website.woowsec_stored',
            'arch': '<t t-name="website.woowsec_stored"><div id="wrap" class="oe_structure">'
                    f'{content}</div></t>', **values})

    def _read(self, record, column):
        record.flush_recordset()
        self.env.cr.execute(f'SELECT {column} FROM {record._table} WHERE id = %s', [record.id])
        return self.env.cr.fetchone()[0]

    def _write(self, record, column, value):
        record.flush_recordset()
        self.env.cr.execute(f'UPDATE {record._table} SET {column} = %s WHERE id = %s',
                            [Json(value) if isinstance(value, dict) else value, record.id])
        record.invalidate_recordset()

    def assertCleaned(self, markup):
        self.assertNotIn(SAMPLE, markup)
        self.assertEqual(markup.count('Heading'), len(BLOCKS))
        self.assertEqual(markup.count('<b>after</b>'), len(BLOCKS))
        self.assertEqual(markup.count('data-title="A &gt; B"'), len(BLOCKS))

    def test_page_is_stored_without_rendered_content(self):
        """Whatever the browser sends, a view keeps the configuration only."""
        view = self._create_view(RENDERED_PAGE)
        self.assertCleaned(view.arch_db)
        self.assertCleaned(view.arch_prev)
        view.save(f'<div id="wrap" class="oe_structure">{RENDERED_PAGE}<p>New</p></div>',
                  xpath='/t[1]/div[1]')
        self.assertIn('<p>New</p>', view.arch_db)
        self.assertCleaned(view.arch_db)
        for field in ('arch', 'arch_base', 'arch_db'):
            with self.subTest(field=field):
                view.write({field: f'<t t-name="x"><p>{field}</p>{RENDERED_PAGE}</t>'})
                self.assertIn(f'<p>{field}</p>', view.arch_db)
                self.assertCleaned(view.arch_db)

    def test_saved_block_is_stored_without_rendered_content(self):
        self.env['ir.ui.view'].save_snippet(
            name='WoowSec saved', arch=block('s_woow_data_table', RENDERED),
            template_key='website.snippets', snippet_key='s_woow_data_table', thumbnail_url='/x')
        view = self.env['ir.ui.view'].search([('name', '=', 'WoowSec saved')])
        self.assertIn('Heading', view.arch_db)
        self.assertNotIn(SAMPLE, view.arch_db)

    def test_html_field_is_stored_without_rendered_content(self):
        menu = self.env['website.menu'].create({'name': 'WoowSec', 'is_mega_menu': True})
        self.env['ir.ui.view'].browse(self._create_view('').id).save(
            f'<div data-oe-model="website.menu" data-oe-id="{menu.id}" data-oe-type="html" '
            f'data-oe-field="mega_menu_content">{RENDERED_PAGE}</div>')
        self.assertCleaned(html.tostring(
            html.fromstring(menu.mega_menu_content), encoding='unicode'))

    def test_shipped_previews_are_kept(self):
        for name in ('s_woow_stat', 's_woow_chart', 's_woow_data_table'):
            view = self.env.ref(f'woow_snippet_builder.{name}')
            [content] = html.fromstring(view.arch_db).find_class(BLOCKS[name].split()[0])
            self.assertTrue(len(content), name)

    def test_clean_stored_content(self):
        view = self._create_view(EMPTY_PAGE)
        copy = view.copy({'website_id': self.env['website'].create({'name': 'WoowSec'}).id})
        partner = self.env['res.partner'].create({'name': 'WoowSec'})
        arch = '<t t-name="x">%s</t>'
        zh_page = RENDERED_PAGE.replace('First', '第一')
        for record in (view, copy):
            self._write(record, 'arch_db', {
                'en_US': arch % RENDERED_PAGE, 'zh_TW': arch % zh_page,
                '_en_US': arch % RENDERED_PAGE})  # translation still to be confirmed
            self._write(record, 'arch_prev', arch % RENDERED_PAGE)
        self._write(partner, 'comment', RENDERED_PAGE + '<p>not closed')

        with self.assertLogs(snippet_content.__name__, logging.INFO) as logs:
            result = clean_stored_content(self.env)
        self.assertGreaterEqual(result['ir_ui_view.arch_db'], 2)
        self.assertGreaterEqual(result['ir_ui_view.arch_prev'], 2)
        self.assertEqual(result['res_partner.comment'], 1)
        self.assertNotIn(SAMPLE, ''.join(logs.output))
        for record in (view, copy):
            self.assertEqual(self._read(record, 'arch_db'), {
                'en_US': arch % EMPTY_PAGE, '_en_US': arch % EMPTY_PAGE,
                'zh_TW': arch % EMPTY_PAGE.replace('First', '第一')})
            self.assertEqual(self._read(record, 'arch_prev'), arch % EMPTY_PAGE)
            self.assertIn('第一', record.with_context(lang='zh_TW').arch)
        self.assertEqual(self._read(partner, 'comment'), EMPTY_PAGE + '<p>not closed')
        self.assertEqual(clean_stored_content(self.env), {})

    def test_copy_of_a_shipped_view_is_cleaned(self):
        """A copy keeps the file name of the shipped view, which is left alone."""
        shipped = self.env.ref('woow_snippet_builder.ha_dashboard_page')
        copy = shipped.copy({'website_id': self.env['website'].create({'name': 'WoowSec'}).id})
        self.assertTrue(copy.arch_fs.startswith('woow_snippet_builder/'))
        self.assertFalse(copy.arch_updated)
        for view in (shipped, copy):
            self._write(view, 'arch_db', {'en_US': RENDERED_PAGE})
        clean_stored_content(self.env)
        self.assertEqual(self._read(copy, 'arch_db'), {'en_US': EMPTY_PAGE})
        self.assertEqual(self._read(shipped, 'arch_db'), {'en_US': RENDERED_PAGE})

    def test_upgrade_cleans_copies_that_were_left_out(self):
        """The upgrade to 18.0.2.0.4 left out copies that are not marked as
        edited, so the next one cleans the stored pages again."""
        shipped = self.env.ref('woow_snippet_builder.ha_dashboard_page')
        copy = shipped.copy({'website_id': self.env['website'].create({'name': 'WoowSec'}).id})
        self.assertFalse(copy.arch_updated)
        arch = '<t t-name="x">%s</t>'
        rendered = {'en_US': arch % RENDERED_PAGE,
                    'zh_TW': arch % RENDERED_PAGE.replace('First', '第一')}
        for view in (shipped, copy):
            self._write(view, 'arch_db', rendered)
        spec = spec_from_file_location('woow_post_migrate_18_0_2_0_5', file_path(
            'woow_snippet_builder/migrations/18.0.2.0.5/post-migrate.py'))
        script = module_from_spec(spec)
        spec.loader.exec_module(script)

        script.migrate(self.env.cr, None)  # new installation
        self.assertEqual(self._read(copy, 'arch_db'), rendered)
        with patch.object(script, 'clean_stored_content', side_effect=ValueError(SAMPLE)), \
                patch.object(script, 'correct_stored_pages') as correct, \
                self.assertLogs(script.__name__, 'WARNING') as logs:
            script.migrate(self.env.cr, '18.0.2.0.4')
        correct.assert_called_once()  # one step does not stop the other
        self.assertNotIn(SAMPLE, ''.join(logs.output))
        for _run in range(2):
            script.migrate(self.env.cr, '18.0.2.0.4')
            self.assertEqual(self._read(copy, 'arch_db'), {
                'en_US': arch % EMPTY_PAGE,
                'zh_TW': arch % EMPTY_PAGE.replace('First', '第一')})
            self.assertEqual(self._read(shipped, 'arch_db'), rendered)

    def test_failure_does_not_stop_the_upgrade(self):
        view = self._create_view(EMPTY_PAGE)
        self._write(view, 'arch_prev', RENDERED_PAGE)
        scripts = []
        for stage in ('post', 'end'):
            spec = spec_from_file_location(f'woow_{stage}_migrate_18_0_2_0_4', file_path(
                f'woow_snippet_builder/migrations/18.0.2.0.4/{stage}-migrate.py'))
            scripts.append(module_from_spec(spec))
            spec.loader.exec_module(scripts[-1])
        for script in scripts:
            with patch.object(snippet_content, 'strip_rendered_content',
                              side_effect=ValueError(SAMPLE)), \
                    self.assertLogs(snippet_content.__name__, 'WARNING') as logs:
                script.migrate(self.env.cr, '18.0.2.0.3')
            self.assertNotIn(SAMPLE, ''.join(logs.output))
            script.migrate(self.env.cr, None)  # new installation
            self.assertIn(SAMPLE, self._read(view, 'arch_prev'))
            script.migrate(self.env.cr, '18.0.2.0.3')
            self.assertEqual(self._read(view, 'arch_prev'), EMPTY_PAGE)
            self._write(view, 'arch_prev', RENDERED_PAGE)


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestSaveInEditor(WoowSnippetHttpCase):

    def test_saved_page_has_no_rendered_content(self):
        """Edit and save a page in the website editor, then open it without
        being signed in.  The rule of the server is switched off: the editor
        alone must already send the blocks without their content."""
        self.env['res.lang']._activate_lang('en_US')
        website = self.env['website'].get_current_website()
        View = self.env['ir.ui.view']
        view = View.create({'name': 'WoowSec hidden', 'type': 'qweb',
                            'key': 'website.woowsec_sample', 'arch': '<div/>'})
        self.env['website.page'].create({
            'url': '/woowsec-sample', 'view_id': view.id, 'website_id': website.id,
            'is_published': False})
        self.env['res.partner.category'].create({'name': 'WoowSec sample tag'})
        snippet_filter = self.env['website.snippet.filter'].create({
            'name': 'WoowSec tags', 'field_names': 'name,create_date', 'limit': 16,
            'filter_id': self.env['ir.filters'].create({
                'name': 'WoowSec tags', 'model_id': 'res.partner.category', 'user_id': False,
                'domain': "[('name', '=', 'WoowSec sample tag')]"}).id})
        config = ('data-model-name="website.page" '
                  '''data-domain="[('url', 'like', '/woowsec-sample')]"''')
        page_view = View.create({
            'name': 'WoowSec save', 'type': 'qweb', 'key': 'website.woowsec_save',
            'arch': f'''<t t-name="website.woowsec_save"><t t-call="website.layout">
                <div id="wrap" class="oe_structure oe_empty">
                <section class="s_text_block"><div class="container">
                    <p class="woowsec_text">Text of the page</p></div></section>
                <section class="s_woow_stat" data-snippet="s_woow_stat" {config}
                         data-group-by="url" data-title="Title of the card">
                    <div class="container"><div class="woow_stat_content"/></div></section>
                <section class="s_woow_chart" data-snippet="s_woow_chart" {config}
                         data-label-field="url" data-value-field="id">
                    <div class="container"><div class="woow_chart_content"/></div></section>
                <section class="s_woow_data_table" data-snippet="s_woow_data_table" {config}
                         data-field-names="url">
                    <div class="container"><div class="woow_data_table_content"/></div></section>
                <section class="s_woow_dynamic_content s_dynamic" data-custom-template-data="{{}}"
                         data-snippet="s_woow_dynamic_content" data-filter-id="{snippet_filter.id}"
                         data-template-key="woow_snippet_builder.dynamic_filter_template_woow_card"
                         data-number-of-records="4" data-number-of-elements="1">
                    <div class="container"><section class="s_dynamic_snippet_content o_not_editable">
                        <div class="dynamic_snippet_template"/></section></div></section>
                </div></t></t>'''})
        self.env['website.page'].create({
            'url': '/woowsec-save', 'view_id': page_view.id, 'website_id': website.id,
            'is_published': True})
        new_test_user(self.env, login='woowsec_save', lang='en_US',
                      groups='base.group_user,website.group_website_designer')

        guard = 'odoo.addons.woow_snippet_builder.models.ir_ui_view.strip_rendered_content'
        with patch(guard, lambda markup: markup):
            self.start_tour(website.get_client_action_url('/woowsec-save', True),
                            'woow_snippet_save', login='woowsec_save', timeout=180)

        self.authenticate(None, None)
        page = html.fromstring(self.url_open('/woowsec-save').text)
        [wrap] = page.xpath('//div[@id="wrap"]')
        self.assertEqual(wrap.find_class('woowsec_text')[0].text_content().strip(),
                         'Edited by the tour')
        self.assertNotIn('woowsec-sample</', html.tostring(wrap, encoding='unicode'))
        self.assertNotIn('WoowSec sample tag', html.tostring(wrap, encoding='unicode'))
        for name, css_class in BLOCKS.items():
            with self.subTest(block=name):
                [saved] = wrap.find_class(name)
                [content] = saved.find_class(css_class.split()[0])
                self.assertFalse(len(content) or (content.text or '').strip())
        self.assertEqual(wrap.find_class('s_woow_stat')[0].get('data-title'), 'Title of the card')
        self.assertTrue(wrap.find_class('s_woow_dynamic_content')[0].get(
            'data-template-key').endswith('_woow_timeline'))
