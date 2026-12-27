/** @odoo-module */
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import dynamicSnippetOptions from "@website/snippets/s_dynamic_snippet/options";
import { clearRenderedContent } from "@woow_snippet_builder/snippets/woow_snippet_content";

const TEMPLATE_PREFIX = "woow_snippet_builder.dynamic_filter_template_woow_";

// Names of the shipped templates: view names are not translated by Odoo.
const TEMPLATE_NAMES = {
    [`${TEMPLATE_PREFIX}card`]: _t("WoOW Card"),
    [`${TEMPLATE_PREFIX}list`]: _t("WoOW List"),
    [`${TEMPLATE_PREFIX}hero`]: _t("WoOW Hero Card"),
    [`${TEMPLATE_PREFIX}compact`]: _t("WoOW Compact"),
    [`${TEMPLATE_PREFIX}table`]: _t("WoOW Table"),
    [`${TEMPLATE_PREFIX}timeline`]: _t("WoOW Timeline"),
};

/**
 * Extends the native dynamic snippet options to allow all filters (not
 * restricted to a single model).  This gives the WoOW Dynamic Content
 * snippet access to any website.snippet.filter record, regardless of the
 * model it is configured for.
 */
const WoowDynamicContentOptions = dynamicSnippetOptions.extend({
    // Allow all models — don't restrict the filter list
    modelNameFilter: undefined,

    /**
     * The native method only finds the templates made for the model of the
     * filter, and fails when there is none.  The WoOW templates can show the
     * records of any model, so they are always offered, after the native ones.
     *
     * @override
     */
    async _fetchDynamicFilterTemplates() {
        this.dynamicFilterTemplates = {};
        this._defaultTemplateKey = undefined;
        const filter = this.dynamicFilters[this.$target[0].dataset.filterId]
            || this.dynamicFilters[this._defaultFilterId];
        if (!filter) {
            return;
        }
        const names = [(filter.model_name || "").replaceAll(".", "_"), "woow"].filter(Boolean);
        const templates = (await Promise.all(names.map((name) =>
            rpc("/website/snippet/filter_templates", { filter_name: name })
        ))).flat();
        for (const template of templates) {
            if (template.key.includes(".dynamic_filter_template_woow_")) {
                // They share one thumbnail: the list shows their names.
                delete template.thumb;
                template.name = String(TEMPLATE_NAMES[template.key] || template.name);
            }
            this.dynamicFilterTemplates[template.key] = template;
        }
        this._defaultTemplateKey = Object.keys(this.dynamicFilterTemplates)[0];
    },

    /**
     * @override
     */
    cleanForSave() {
        clearRenderedContent(this.$target[0]);
    },
});

import options from "@web_editor/js/editor/snippets.options";
options.registry.woow_dynamic_content = WoowDynamicContentOptions;

export default WoowDynamicContentOptions;
