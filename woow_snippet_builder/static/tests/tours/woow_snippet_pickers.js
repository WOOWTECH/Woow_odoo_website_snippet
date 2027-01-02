/** @odoo-module */

import { clickOnSave, registerWebsitePreviewTour } from "@website/js/tours/tour_utils";

const panel = ".o_we_customize_panel";
const columns = `${panel} we-list[data-name="columns_opt"]`;
const table = ":iframe .s_woow_data_table";

registerWebsitePreviewTour("woow_snippet_pickers", {
    url: "/woowsec-pickers",
    edition: true,
}, () => [
    {
        content: "Select the table",
        trigger: `${table} .woow_data_table_content th`,
        run: "click",
    }, {
        content: "Type a title and stay in the input",
        trigger: `${panel} we-input[data-attribute-name="title"] input`,
        run: "edit Typed title",
    }, {
        content: "The table already has the title",
        trigger: `${table} h5:contains(Typed title)`,
    }, {
        content: "The input was not left",
        trigger: `${panel} we-input[data-attribute-name="title"] input:focus`,
    }, {
        content: "Open the list of columns",
        trigger: `${columns} we-select.o_we_add_list_item we-toggler`,
        run: "click",
    }, {
        // Leaving the input stored the title, after which the panel is updated
        // and the list built anew: nothing on the page tells when it is done.
        content: "The list stays open when the panel is updated",
        trigger: `${table}[data-title="Typed title"]`,
        run: () => new Promise((resolve) => setTimeout(resolve, 1000)),
    }, {
        content: "Add a column",
        trigger: `${columns} we-button[data-add-option="is_published"]`,
        run: "click",
    }, {
        content: "The table has the column",
        trigger: `${table}[data-field-names="url,name,is_published"] th:nth-child(3)`,
    }, {
        content: "Remove a column",
        trigger: `${columns} we-button[data-remove-option="name"]`,
        run: "click",
    }, {
        content: "The table does not have it any more",
        trigger: `${table}[data-field-names="url,is_published"]:not(:has(th:nth-child(3)))`,
    }, {
        content: "Open the filter editor",
        trigger: `${panel} we-button[data-edit-filter]`,
        run: "click",
    }, {
        content: "Choose a condition that a website page cannot use",
        trigger: ".modal .o_tree_editor_condition select:has(option[value*='not ilike'])",
        run: `select "not ilike"`,
    }, {
        content: "Confirm it",
        trigger: ".modal footer .btn-primary",
        run: "click",
    }, {
        content: "The designer reads why, and the block keeps its filter",
        trigger: ".o_notification:contains(does not contain)",
    }, {
        content: "The dialog is still open",
        trigger: ".modal .o_tree_editor_condition select:has(option[value*='not ilike'])",
        run: `select "="`,
    }, {
        content: "The block still has the old filter",
        trigger: `${table}[data-domain="[('url','=','/woowsec-nothing')]"]`,
    }, {
        content: "Change the value of the rule",
        trigger: ".modal .o_tree_editor_condition input.o_input",
        run: "edit /woowsec-pickers && press Tab",
    }, {
        content: "Confirm",
        trigger: ".modal footer .btn-primary",
        run: "click",
    }, {
        content: "The reason is not shown any more",
        trigger: "body:not(:has(.o_notification_bar))",
    }, {
        content: "The table shows the page that the filter finds",
        trigger: `${table}[data-domain*="/woowsec-pickers"] td:contains(/woowsec-pickers)`,
    },
    ...clickOnSave(),
    {
        content: "Everything is kept after saving",
        trigger: `${table}:has(h5:contains(Typed title)) td:contains(/woowsec-pickers)`,
    },
]);
