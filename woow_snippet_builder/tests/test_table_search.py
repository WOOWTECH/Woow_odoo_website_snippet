from odoo.tests import new_test_user, tagged

from .common import WoowSnippetHttpCase

# Sorting loads the table while the typed text is not searched yet, like an
# automatic update does.
TYPE_WHILE_LOADING = """
    const until = async (test, what) => {
        for (let i = 0; i < 100; i++) {
            if (test()) { return; }
            await new Promise((resolve) => setTimeout(resolve, 100));
        }
        throw new Error(`Timeout: ${what}`);
    };
    const check = (ok, what) => { if (!ok) { throw new Error(what); } };
    (async () => {
        const table = document.querySelector(".s_woow_data_table");
        const input = () => table.querySelector(".woow_dt_search");
        await until(() => table.querySelectorAll("tbody tr").length > 1, "first load");
        const typing = input();
        typing.focus();
        typing.value = "/woowsec-search";
        typing.dispatchEvent(new Event("input", { bubbles: true }));
        table.querySelector(".woow_dt_sort").click();
        await until(() => table.querySelector(".fa-sort-asc"), "sorted");
        check(input().value === "/woowsec-search", "The typed text is lost");
        check(document.activeElement === input(), "The focus is lost");
        check(input() === typing, "The input was replaced");
        await until(() => table.querySelectorAll("tbody tr").length === 1, "search");
        check(table.querySelector("td").textContent === "/woowsec-search", "Wrong row");
        check(table.querySelectorAll(".woow_dt_search, table").length === 2, "Drawn twice");
        check(document.activeElement === typing, "The focus is lost after the search");
        console.log("test successful");
    })().catch((error) => console.error(error.message));
"""


@tagged('post_install', '-at_install', 'woow_snippet_builder')
class TestTableSearch(WoowSnippetHttpCase):

    def test_typing_while_the_table_is_loaded(self):
        website = self.env['website'].get_current_website()
        view = self.env['ir.ui.view'].create({
            'name': 'WoowSec search', 'type': 'qweb', 'key': 'website.woowsec_search',
            'arch': '''<t t-name="website.woowsec_search"><t t-call="website.layout">
                <div id="wrap"><section class="s_woow_data_table" data-snippet="s_woow_data_table"
                     data-model-name="website.page" data-field-names="url" data-domain="[]">
                    <div class="container"><div class="woow_data_table_content"/></div></section>
                </div></t></t>'''})
        self.env['website.page'].create({
            'url': '/woowsec-search', 'view_id': view.id, 'website_id': website.id, 'is_published': True})
        # only a designer can read website.page when no other app is installed
        new_test_user(self.env, login='woowsec_search', lang='en_US',
                      groups='base.group_user,website.group_website_designer')
        self.browser_js('/woowsec-search', TYPE_WHILE_LOADING, login='woowsec_search')
