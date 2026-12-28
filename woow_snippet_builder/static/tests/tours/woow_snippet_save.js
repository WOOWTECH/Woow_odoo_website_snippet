/** @odoo-module */

import {
    changeOption,
    clickOnSave,
    registerWebsitePreviewTour,
} from "@website/js/tours/tour_utils";

registerWebsitePreviewTour("woow_snippet_save", {
    url: "/woowsec-save",
    edition: true,
}, () => [
    {
        content: "The Stat Card shows its data to the designer",
        trigger: ":iframe .s_woow_stat .woow_stat_content:contains(/woowsec-sample)",
    }, {
        content: "The Chart is drawn",
        trigger: ":iframe .s_woow_chart .woow_chart_content canvas",
    }, {
        content: "The Data Table shows its data",
        trigger: ":iframe .s_woow_data_table td:contains(/woowsec-sample)",
    }, {
        content: "Select the Dynamic Content block: no template is made for its model",
        trigger: ":iframe .s_woow_dynamic_content .dynamic_snippet_template:contains(WoowSec sample tag)",
        run: "click",
    },
    changeOption("woow_dynamic_content", 'we-select[data-name="template_opt"] we-toggler'),
    {
        content: "The WoOW templates are offered by name",
        trigger: '.o_we_customize_panel we-select[data-name="template_opt"] we-button:contains(WoOW Timeline)',
        run: "click",
    }, {
        content: "The block uses the new template",
        trigger: ':iframe .s_woow_dynamic_content[data-template-key$="_woow_timeline"] ' +
            ".dynamic_snippet_template:contains(WoowSec sample tag)",
    }, {
        content: "Edit a text of the page",
        trigger: ":iframe #wrap .woowsec_text",
        run: "editor Edited by the tour",
    },
    ...clickOnSave(),
    {
        content: "The blocks show their data again after saving",
        trigger: ":iframe .s_woow_data_table td:contains(/woowsec-sample)",
    },
]);
