from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tools import file_open
from odoo.tools.translate import code_translations

from odoo.addons.woow_snippet_builder.tools.snippet_guard import parse_domain

from .common import WoowSnippetHttpCase

MODULE = 'woow_snippet_builder'


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestI18n(WoowSnippetHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('zh_TW')
        cls.env['ir.module.module']._load_module_terms(['website'], ['zh_TW'])

    def _web_terms(self):
        messages = code_translations.get_web_translations(MODULE, 'zh_TW')['messages']
        return {m['id']: m['string'] for m in messages}

    def test_website_loads_module_translations(self):
        website = self.url_open('/website/translations/i18n?lang=zh_TW').json()
        self.assertIn(MODULE, website['modules'])
        terms = self._web_terms()
        self.assertEqual(terms.get('Sign in to view this content.'), '請登入以檢視此內容。')
        self.assertEqual(terms.get('No records found'), '找不到記錄')

    def test_shipped_dashboard_titles_are_translated(self):
        """Every data-title of the shipped page is listed in
        woow_snippet_titles.js and has a Chinese text."""
        with file_open(f'{MODULE}/views/ha_dashboard.xml', 'rb') as xml_file:
            titles = {el.get('data-title') for el in
                      etree.parse(xml_file).iterfind('.//section[@data-title]')}
        self.assertGreater(len(titles), 50)
        with file_open(f'{MODULE}/static/src/snippets/woow_snippet_titles.js') as js_file:
            source = js_file.read()
        terms = self._web_terms()
        for title in titles:
            with self.subTest(title=title):
                self.assertIn(f'"{title}": _t("{title}")', source)
                self.assertTrue(terms.get(title))

    def test_validation_error_follows_language(self):
        for lang, text in (('en_US', 'Invalid domain leaf'), ('zh_TW', '篩選條件裡有無效的項目')):
            Model = self.env['res.country'].with_context(lang=lang)
            with self.subTest(lang=lang), self.assertRaises(UserError) as cm:
                parse_domain('[(1, 2)]', Model)
            self.assertEqual(cm.exception.args[0], text)

    def test_editor_labels_follow_language(self):
        """Model and field names offered in the editor panel are translated."""
        zh_TW = self.env.ref('base.lang_zh_TW')
        website = self.env['website'].get_current_website()
        website.write({'language_ids': [(4, zh_TW.id)], 'default_lang_id': zh_TW.id})
        new_test_user(self.env, login='woowsec_designer_zh', lang='zh_TW',
                      groups='base.group_user,website.group_website_designer')
        self.authenticate('woowsec_designer_zh', 'woowsec_designer_zh')
        IrModel = self.env['ir.model'].with_context(lang='zh_TW')
        models = self.assertResult(self._rpc('/woow_snippet/available_models'))
        names = {m['model']: m['name'] for m in models}
        self.assertEqual(names['website.page'], IrModel._get('website.page').name)
        self.assertNotEqual(names['website.page'], self.env['website.page']._description)
        fields = self.assertResult(self._rpc('/woow_snippet/model_fields',
                                             model_name='website.page'))
        labels = {f['name']: f['string'] for f in fields}
        zh_labels = self.env['website.page'].with_context(
            lang='zh_TW').fields_get(list(labels), ['string'])
        self.assertEqual(labels, {f: d['string'] for f, d in zh_labels.items()})
        self.assertNotEqual(
            labels['create_date'], self.env['website.page']._fields['create_date'].string)

    def test_editor_labels_follow_user_not_page_language(self):
        """The panel is in the designer's language while the edited page may
        be in another one; table headers are page content and follow the page."""
        # English is inactive on a site installed in Chinese only.
        en_US = self.env['res.lang']._activate_lang('en_US')
        zh_TW = self.env.ref('base.lang_zh_TW')
        website = self.env['website'].get_current_website()
        website.write({'language_ids': [(6, 0, [zh_TW.id, en_US.id])],
                       'default_lang_id': zh_TW.id})
        IrModel = self.env['ir.model']
        Page = self.env['website.page']
        for user_lang, page_lang in (('en_US', 'zh_TW'), ('zh_TW', 'en_US')):
            with self.subTest(user=user_lang, page=page_lang):
                login = f'woowsec_designer_{user_lang}'
                new_test_user(self.env, login=login, lang=user_lang,
                              groups='base.group_user,website.group_website_designer')
                self.authenticate(login, login)
                # set by the website when the page is opened in a language
                self.opener.cookies['frontend_lang'] = page_lang

                models = self.assertResult(self._rpc('/woow_snippet/available_models'))
                names = {m['model']: m['name'] for m in models}
                self.assertEqual(
                    names, {m: IrModel.with_context(lang=user_lang)._get(m).name
                            for m in names})
                fields = self.assertResult(self._rpc('/woow_snippet/model_fields',
                                                     model_name='website.page'))
                labels = {f['name']: f['string'] for f in fields}
                expected = Page.with_context(lang=user_lang).fields_get(
                    list(labels), ['string'])
                self.assertEqual(labels, {f: d['string'] for f, d in expected.items()})

                table = self.assertResult(self._rpc(
                    '/woow_snippet/data_table', model_name='website.page',
                    field_names='url,create_date'))
                page_labels = Page.with_context(lang=page_lang).fields_get(
                    ['url', 'create_date'], ['string'])
                self.assertEqual({c['name']: c['string'] for c in table['columns']},
                                 {f: d['string'] for f, d in page_labels.items()})
                self.assertNotEqual(labels['create_date'],
                                    page_labels['create_date']['string'])
