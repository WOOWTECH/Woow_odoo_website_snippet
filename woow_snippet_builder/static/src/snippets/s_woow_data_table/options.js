/** @odoo-module */
import options from "@web_editor/js/editor/snippets.options";
import { rpc } from "@web/core/network/rpc";
import { clearRenderedContent } from "@woow_snippet_builder/snippets/woow_snippet_content";

/**
 * Editor options for the WoOW Data Table snippet.
 *
 * Dynamically populates the Model select and provides a text input for
 * comma-separated field names.
 */
options.registry.woow_data_table = options.Class.extend({

    async willStart() {
        const _super = this._super.bind(this);
        this.availableModels = await rpc('/woow_snippet/available_models');
        return _super(...arguments);
    },

    _renderCustomXML(uiFragment) {
        const modelSelect = uiFragment.querySelector('[data-name="model_opt"]');
        if (modelSelect && this.availableModels) {
            for (const m of this.availableModels) {
                const btn = document.createElement('we-button');
                btn.dataset.selectDataAttribute = m.model;
                btn.textContent = m.name;
                modelSelect.appendChild(btn);
            }
        }
    },

    async selectDataAttribute(previewMode, widgetValue, params) {
        const previousModel = this.$target[0].dataset.modelName;
        await this._super(...arguments);
        if (params.attributeName === 'modelName' && !previewMode) {
            if (widgetValue !== previousModel) {
                // The fields and the filter belong to the previous model.
                for (const name of ['domain']) {
                    this.$target[0].dataset[name] = name === 'domain' ? '[]' : '';
                }
            }
            if (widgetValue !== previousModel) {
                const model = this.availableModels.find((m) => m.model === widgetValue);
                this.$target[0].dataset.fieldNames = model ? model.default_fields : '';
            }
            this.rerender = true;
            await this.updateUI();
            await this._refreshPublicWidgets();
        }
        if (['fieldNames', 'pageSize', 'searchable', 'sortable',
             'domain', 'title', 'refreshInterval'].includes(params.attributeName)) {
            await this._refreshPublicWidgets();
        }
    },

    async updateUI() {
        if (this.rerender) {
            this.rerender = false;
            await this._rerenderXML();
            return;
        }
        await this._super(...arguments);
    },

    /**
     * @override
     */
    cleanForSave() {
        clearRenderedContent(this.$target[0]);
    },
});

export default options.registry.woow_data_table;
