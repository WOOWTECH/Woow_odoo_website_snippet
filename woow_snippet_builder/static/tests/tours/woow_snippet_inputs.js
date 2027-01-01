/** @odoo-module */

import { clickOnSave, registerWebsitePreviewTour } from "@website/js/tours/tour_utils";

const input = (name) => `.o_we_customize_panel we-input[data-attribute-name="${name}"] input`;

// Enter, not Tab: in a tour Tab only leaves an input that another one follows.
registerWebsitePreviewTour("woow_snippet_inputs", {
    url: "/woowsec-inputs",
    edition: true,
}, () => [
    {
        content: "Select the table",
        trigger: ":iframe .s_woow_data_table .woow_data_table_content th",
        run: "click",
    }, {
        content: "Type a title",
        trigger: input("title"),
        run: "edit Title from panel && press Enter",
    }, {
        content: "The table has the title",
        trigger: ':iframe .s_woow_data_table[data-title="Title from panel"] h5:contains(Title from panel)',
    }, {
        content: "Choose the columns",
        trigger: input("fieldNames"),
        run: "edit url,is_published && press Enter",
    }, {
        content: "The table has the columns",
        trigger: ':iframe .s_woow_data_table[data-field-names="url,is_published"] th:nth-child(2)',
    }, {
        content: "Enter a filter that finds nothing",
        trigger: input("domain"),
        run: "edit [('url','=','/woowsec-nothing')] && press Enter",
    }, {
        content: "The designer reads what the reason may be",
        trigger: ":iframe .s_woow_data_table td:contains(the filter of this block)",
    },
    ...clickOnSave(),
    {
        content: "Everything is kept after saving",
        trigger: ":iframe .s_woow_data_table:has(h5:contains(Title from panel)) " +
            "td:contains(There is no data to show yet.)",
    },
]);
