import re

from lxml import html

from odoo.tests import tagged

from .common import WoowSnippetHttpCase

CHINESE = re.compile('[\u3400-\u9fff\uf900-\ufaff]')


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestPageLanguage(WoowSnippetHttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        en_US = cls.env['res.lang']._activate_lang('en_US')
        cls.env['res.lang']._activate_lang('zh_TW')
        zh_TW = cls.env.ref('base.lang_zh_TW')
        cls.env['ir.module.module']._load_module_terms(
            ['website', 'woow_snippet_builder'], ['zh_TW'])
        cls.website = cls.env['website'].get_current_website()
        cls.website.write({'language_ids': [(6, 0, [zh_TW.id, en_US.id])],
                           'default_lang_id': zh_TW.id})

    def _content(self, url, lang):
        # Without a language in the address the website goes by the cookie that
        # the last page left, and sends the visitor to /en/...
        self.authenticate(None, None)  # new cookies
        self.opener.cookies['frontend_lang'] = lang
        response = self.url_open(url)
        self.assertEqual(response.status_code, 200)
        page = html.fromstring(response.text)
        self.assertEqual(page.get('lang'), lang.replace('_', '-'))
        [wrap] = page.xpath('//div[@id="wrap"]')
        return wrap

    def test_dashboard_in_both_languages(self):
        """No text of one language on the page of the other."""
        wrap = self._content('/en/ha-dashboard', 'en_US')
        self.assertIn('Device Analytics', wrap.text_content())
        self.assertFalse(CHINESE.findall(html.tostring(wrap, encoding='unicode')))
        wrap = self._content('/ha-dashboard', 'zh_TW')
        for heading in wrap.xpath('.//h1 | .//h2'):
            with self.subTest(heading=heading.text_content()):
                self.assertTrue(CHINESE.search(heading.text_content()))
        self.assertNotIn('Device Analytics', wrap.text_content())

    def test_dashboard_is_found_once(self):
        """The search of the website finds the page once, also when it was
        edited: the website then has a copy of it."""
        def pages():
            return self.env['website.page'].search([
                ('url', '=', '/ha-dashboard'), ('website_id', 'in', (False, self.website.id))])

        # start from the shipped page, also in a database where it was edited
        pages().filtered('website_id').unlink()
        page = self.env.ref('woow_snippet_builder.ha_dashboard_page_view')

        def search(term):
            content = html.fromstring(self.url_open(f'/en/website/search?search={term}').text)
            return [link for link in content.xpath('//main//a/@href') if link.endswith('/ha-dashboard')]

        self.assertEqual(len(search('Complete overview')), 1)
        view = page.view_id.with_context(website_id=self.website.id, lang='en_US')
        view.arch = view.arch.replace('Complete overview', 'Woowsecoverview')
        self.assertEqual(len(pages()), 2)
        self.assertEqual(len(search('Woowsecoverview')), 1)
