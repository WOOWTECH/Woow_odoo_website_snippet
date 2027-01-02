/** @odoo-module */
import options from "@web_editor/js/editor/snippets.options";
import { rpc } from "@web/core/network/rpc";
import { clearRenderedContent } from "@woow_snippet_builder/snippets/woow_snippet_content";
import { WoowBlockOptionMixin } from "@woow_snippet_builder/snippets/woow_snippet_options";

/**
 * Editor options for the WoOW Stat Card snippet.
 *
 * Dynamically populates Model / Field / Group By selects from the
 * /woow_snippet/available_models and /woow_snippet/model_fields endpoints.
 * Implements conditional visibility for style-dependent fields.
 */
options.registry.woow_stat = options.Class.extend(WoowBlockOptionMixin, {

    /**
     * Fetch available models before the option panel renders.
     */
    async willStart() {
        const _super = this._super.bind(this);
        this.availableModels = await rpc('/woow_snippet/available_models');
        this.modelFields = [];
        // A block that is already configured shows the names of its fields.
        const modelName = this.$target[0].dataset.modelName;
        if (this.availableModels.some((m) => m.model === modelName)) {
            this.modelFields = await rpc('/woow_snippet/model_fields', {
                model_name: modelName,
            });
        }
        return _super(...arguments);
    },

    /**
     * When the Model select changes, fetch the fields and refresh the
     * Field / Group By dropdowns.
     */
    async selectDataAttribute(previewMode, widgetValue, params) {
        const _super = this._super.bind(this);
        const previousModel = this.$target[0].dataset.modelName;
        if (params.attributeName === 'domain' && !previewMode && !await this._acceptsFilter(widgetValue)) {
            return;
        }
        await _super(...arguments);
        if (params.attributeName === 'title') {
            await this._refreshTitle(previewMode);
            return;
        }
        if (params.attributeName === 'modelName' && !previewMode) {
            if (widgetValue !== previousModel) {
                // The fields and the filter belong to the previous model.
                for (const name of ['statField', 'groupBy', 'domain']) {
                    this.$target[0].dataset[name] = name === 'domain' ? '[]' : '';
                }
            }
            if (widgetValue) {
                this.modelFields = await rpc('/woow_snippet/model_fields', {
                    model_name: widgetValue,
                });
            } else {
                this.modelFields = [];
            }
            this.rerender = true;
            await this.updateUI();
            await this._refreshPublicWidgets();
        }
        if (['operation', 'statField', 'groupBy', 'subType', 'targetValue',
             'previousValue', 'thresholdWarning', 'thresholdDanger',
             'domain', 'refreshInterval'].includes(params.attributeName)) {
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
     * Hide the "Field" select when operation is "count" (no field needed).
     */
    _computeWidgetVisibility(widgetName) {
        if (this._isWaitingForModel(widgetName)) {
            return false;
        }
        if (widgetName === 'field_opt') {
            const operation = this.$target[0].dataset.operation || 'count';
            return operation !== 'count';
        }
        return this._super(...arguments);
    },

    /**
     * Populate the Model, Field, and Group By selects with dynamic entries.
     */
    _renderCustomXML(uiFragment) {
        // Populate model_opt
        const modelSelect = uiFragment.querySelector('[data-name="model_opt"]');
        if (modelSelect && this.availableModels) {
            for (const m of this.availableModels) {
                const btn = document.createElement('we-button');
                btn.dataset.selectDataAttribute = m.model;
                btn.textContent = m.name;
                modelSelect.appendChild(btn);
            }
        }

        // Populate field_opt and group_by_opt
        const fieldSelect = uiFragment.querySelector('[data-name="field_opt"]');
        const groupBySelect = uiFragment.querySelector('[data-name="group_by_opt"]');

        if (this.modelFields && this.modelFields.length) {
            for (const f of this.modelFields) {
                // Field select — only numeric fields for aggregation; the id
                // is no quantity (an older block may still hold it)
                if (fieldSelect &&
                    (f.name !== 'id' || this.$target[0].dataset.statField === 'id') &&
                    ['integer', 'float', 'monetary'].includes(f.type)) {
                    const btn = document.createElement('we-button');
                    btn.dataset.selectDataAttribute = f.name;
                    btn.textContent = f.string;
                    fieldSelect.appendChild(btn);
                }

                // Group by — allow selection/many2one/char/date fields
                if (groupBySelect &&
                    ['selection', 'many2one', 'char', 'date', 'datetime',
                     'boolean'].includes(f.type)) {
                    const btn = document.createElement('we-button');
                    btn.dataset.selectDataAttribute = f.name;
                    btn.textContent = f.string;
                    groupBySelect.appendChild(btn);
                }
            }
        }
    },

    /**
     * @override
     */
    cleanForSave() {
        clearRenderedContent(this.$target[0]);
    },
});

export default options.registry.woow_stat;
