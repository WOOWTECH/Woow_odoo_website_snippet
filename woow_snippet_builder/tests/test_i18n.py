from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import new_test_user, tagged
from odoo.tools import file_open
from odoo.tools.translate import code_translations

from odoo.addons.woow_snippet_builder.controllers.main import WoowSnippetController
from odoo.addons.woow_snippet_builder.tools.snippet_guard import parse_domain
from odoo.addons.woow_snippet_builder.tools.snippet_labels import group_key, group_label

from .common import WoowSnippetHttpCase

MODULE = 'woow_snippet_builder'

# {language: {source text: translation}} of the few words used by the widgets
WORDS = {
    'en_US': {'Yes': 'Yes', 'No': 'No', 'None': 'None', 'Count': 'Count'},
    'zh_TW': {'Yes': '是', 'No': '否', 'None': '無', 'Count': '計數'},
}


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


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestI18nValues(WoowSnippetHttpCase):
    """Names and values shown by the widgets follow the page language, for a
    user whose own language is the other one."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('zh_TW')
        en_US = cls.env['res.lang']._activate_lang('en_US')
        zh_TW = cls.env.ref('base.lang_zh_TW')
        cls.env['ir.module.module']._load_module_terms(['base', 'website'], ['zh_TW'])
        cls.website = cls.env['website'].get_current_website()
        cls.website.write({'language_ids': [(6, 0, [zh_TW.id, en_US.id])],
                           'default_lang_id': zh_TW.id})
        for lang in WORDS:
            new_test_user(cls.env, login=f'woowsec_values_{lang}', lang=lang,
                          groups='base.group_user,website.group_website_designer')
        View = cls.env['ir.ui.view']
        cls.pages = cls.env['website.page'].create([{
            'url': f'/woowsec-i18n-{i}', 'is_published': True,
            'website_indexed': bool(i), 'website_id': cls.website.id,
            'view_id': View.create({
                'name': f'WoowSec i18n {i}', 'type': 'qweb',
                'key': f'website.woowsec_i18n_{i}',
                'arch': '<t t-name="website.woowsec_i18n"><div/></t>',
            }).id,
        } for i in range(2)])
        cls.params = {'model_name': 'website.page',
                      'domain': repr([('id', 'in', cls.pages.ids)])}

    def setUp(self):
        super().setUp()
        # website.page has no stored selection field and the other shipped
        # models are in modules this one does not depend on.
        self.patch(WoowSnippetController, '_get_allowed_models',
                   lambda controller: {'website.page', 'ir.ui.view'})
        self.pages[0].view_id.visibility = 'connected'
        self.view_params = {'model_name': 'ir.ui.view',
                            'domain': repr([('id', 'in', self.pages.view_id.ids)])}

    def _open_page(self, lang):
        """Page in ``lang``, seen by a user whose own language is the other."""
        login = 'woowsec_values_%s' % ('zh_TW' if lang == 'en_US' else 'en_US')
        self.authenticate(login, login)
        self.opener.cookies['frontend_lang'] = lang

    def _field(self, lang, model, fname):
        return self.env[model].with_context(lang=lang).fields_get([fname])[fname]

    def _connected(self, lang):
        return dict(self._field(lang, 'ir.ui.view', 'visibility')['selection'])['connected']

    def test_words_of_the_widgets(self):
        for lang, words in WORDS.items():
            View = self.env['ir.ui.view'].with_context(lang=lang)
            with self.subTest(lang=lang):
                self.assertEqual([group_label(View, 'active', v) for v in (True, False)],
                                 [words['Yes'], words['No']])
                self.assertEqual(group_label(View, 'visibility', False), words['None'])
                self.assertEqual(group_label(View, 'priority', 0), '0')
                # a key that is no longer in the selection
                self.assertEqual(group_label(View, 'visibility', 'gone'), 'gone')
        self.assertNotEqual(self._connected('zh_TW'), self._connected('en_US'))

    def test_stat_names(self):
        for lang, words in WORDS.items():
            self._open_page(lang)
            with self.subTest(page=lang):
                stat = self.assertResult(self._rpc(
                    '/woow_snippet/stat', group_by='website_indexed', **self.params))
                self.assertEqual(
                    stat['model_label'],
                    self.env['ir.model'].with_context(lang=lang)._get('website.page').name)
                self.assertEqual({b['label']: b['value'] for b in stat['breakdown']},
                                 {words['Yes']: 1, words['No']: 1})
                stat = self.assertResult(self._rpc(
                    '/woow_snippet/stat', group_by='visibility', **self.view_params))
                self.assertEqual({b['label'] for b in stat['breakdown']},
                                 {self._connected(lang), words['None']})

    def test_chart_names(self):
        for lang, words in WORDS.items():
            self._open_page(lang)
            with self.subTest(page=lang):
                chart = self.assertResult(self._rpc(
                    '/woow_snippet/chart', label_field='visibility', value_field='id',
                    **self.view_params))
                self.assertEqual(set(chart['labels']), {self._connected(lang), words['None']})
                self.assertEqual(chart['datasets'][0]['label'], words['Count'])
                chart = self.assertResult(self._rpc(
                    '/woow_snippet/chart', label_field='visibility', value_field='priority',
                    **self.view_params))
                self.assertEqual(chart['datasets'][0]['label'],
                                 self._field(lang, 'ir.ui.view', 'priority')['string'])
                chart = self.assertResult(self._rpc(
                    '/woow_snippet/chart', label_field='visibility', value_field='id',
                    series_field='active', **self.view_params))
                self.assertEqual(set(chart['labels']), {self._connected(lang), words['None']})
                self.assertEqual([d['label'] for d in chart['datasets']], [words['Yes']])

    def test_group_keys(self):
        """Zero and "no value" are different groups."""
        values = [0, False, True, 1, '', 'x', (0, 'Zero'), (3, 'Same'), (4, 'Same')]
        self.assertEqual(len({group_key(value) for value in values}), len(values) - 1)
        self.assertNotEqual(group_key(0), group_key(False))
        self.assertEqual(group_key((3, 'One')), group_key((3, 'Two')))

    def test_date_times(self):
        """Date-times are shown in the time zone and the format of the
        visitor by every widget; dates have no time zone."""
        self.env['res.users'].search([('login', 'like', 'woowsec_values_')]).tz = 'Asia/Taipei'
        self.pages.flush_recordset()
        self.env.cr.execute("UPDATE website_page SET create_date = '2026-01-31 20:30:00' "
                            "WHERE id IN %s", [tuple(self.pages.ids)])
        self.pages.invalidate_recordset()
        ir_filter = self.env['ir.filters'].create({
            'name': 'WoowSec dates', 'model_id': 'website.page', 'user_id': False,
            'domain': repr([('id', 'in', self.pages.ids)])})
        snippet = self.env['website.snippet.filter'].create({
            'name': 'WoowSec dates', 'filter_id': ir_filter.id, 'limit': 16,
            'field_names': 'create_date'})
        for lang, text in (('en_US', '02/01/2026 04:30:00'), ('zh_TW', None)):
            self._open_page(lang)
            text = text or self.env['ir.qweb.field.datetime'].with_context(
                lang=lang, tz='Asia/Taipei').value_to_html('2026-01-31 20:30:00', {})
            with self.subTest(page=lang):
                table = self.assertResult(self._rpc(
                    '/woow_snippet/data_table', field_names='create_date', **self.params))
                self.assertEqual({r['create_date'] for r in table['rows']}, {text})
                stat = self.assertResult(self._rpc(
                    '/woow_snippet/stat', operation='min', field_name='create_date',
                    group_by='create_date', **self.params))
                self.assertEqual(stat['value'], text)
                self.assertEqual(len(stat['breakdown']), 1)
                chart = self.assertResult(self._rpc(
                    '/woow_snippet/chart', label_field='create_date', value_field='id',
                    **self.params))
                self.assertEqual(chart['labels'], [stat['breakdown'][0]['label']])
                self.assertIn({'en_US': 'February', 'zh_TW': '2'}[lang], chart['labels'][0])
                html = ''.join(self.assertResult(self._rpc(
                    '/website/snippet/filters', filter_id=snippet.id, limit=16,
                    template_key='woow_snippet_builder.dynamic_filter_template_woow_card')))
                self.assertIn(text, html)
                self.assertNotIn('2026-01-31', html)
        rate = self.env['res.currency.rate'].new({'name': '2026-01-31'})
        self.assertEqual(str(WoowSnippetController()._display_value(rate, 'name')), '2026-01-31')

    def test_chart_series_with_equal_names(self):
        """Groups are told apart by their value, not by their text."""
        first, second = (new_test_user(
            self.env, login=f'woowsec_same_{i}', name='WoowSec Same Name',
            groups='base.group_user') for i in range(2))
        self.pages[0].with_user(first).sudo().copy({'url': '/woowsec-i18n-a'})
        self.pages[0].with_user(second).sudo().copy({'url': '/woowsec-i18n-b'})
        self.authenticate('woowsec_values_en_US', 'woowsec_values_en_US')
        chart = self.assertResult(self._rpc(
            '/woow_snippet/chart', model_name='website.page', label_field='create_uid',
            value_field='id', series_field='is_published',
            domain=repr([('create_uid', 'in', [first.id, second.id])])))
        self.assertEqual(len(chart['labels']), 2)
        self.assertEqual(sum(sum(d['data']) for d in chart['datasets']), 2)

    def test_table_values(self):
        for lang, words in WORDS.items():
            self._open_page(lang)
            with self.subTest(page=lang):
                table = self.assertResult(self._rpc(
                    '/woow_snippet/data_table', field_names='url,visibility,website_indexed',
                    **self.params))
                rows = {r['url']: (r['visibility'], r['website_indexed']) for r in table['rows']}
                self.assertEqual(rows, {
                    '/woowsec-i18n-0': (self._connected(lang), words['No']),
                    '/woowsec-i18n-1': (False, words['Yes']),
                })

    def test_dynamic_content_values(self):
        """Dynamic Content also follows the page language: it used to load the
        records in the default language of the website."""
        ir_filter = self.env['ir.filters'].create({
            'name': 'WoowSec i18n', 'model_id': 'website.page', 'user_id': False,
            'domain': repr([('id', 'in', self.pages.ids)]), 'sort': '["url"]'})
        snippet = self.env['website.snippet.filter'].create({
            'name': 'WoowSec i18n', 'filter_id': ir_filter.id, 'limit': 16,
            'field_names': 'url,visibility,website_indexed'})
        for lang, words in WORDS.items():
            self._open_page(lang)
            with self.subTest(page=lang):
                html = ''.join(self.assertResult(self._rpc(
                    '/website/snippet/filters', filter_id=snippet.id, limit=16,
                    template_key='woow_snippet_builder.dynamic_filter_template_woow_table')))
                texts = [t.strip() for t in etree.HTML(html).itertext() if t.strip()]
                self.assertEqual(texts, ['/woowsec-i18n-0', self._connected(lang),
                                         '/woowsec-i18n-1', words['Yes']])
