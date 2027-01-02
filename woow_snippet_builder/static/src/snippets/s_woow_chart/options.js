/** @odoo-module */
import options from "@web_editor/js/editor/snippets.options";
import { rpc } from "@web/core/network/rpc";
import { clearRenderedContent } from "@woow_snippet_builder/snippets/woow_snippet_content";
import { WoowBlockOptionMixin } from "@woow_snippet_builder/snippets/woow_snippet_options";

/**
 * Editor options for the WoOW Chart snippet.
 *
 * Dynamically populates Model / Label Field / Value Field / Series Field
 * selects from backend RPC endpoints.
 * Implements conditional visibility for chart-type-dependent fields.
 */
options.registry.woow_chart = options.Class.extend(WoowBlockOptionMixin, {

    // Chart types that don't support multi-series
    _singleSeriesTypes: new Set(['pie', 'doughnut', 'gauge', 'funnel', 'polarArea']),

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

        // Populate label / value / series field selects
        const labelSelect = uiFragment.querySelector('[data-name="label_field_opt"]');
        const valueSelect = uiFragment.querySelector('[data-name="value_field_opt"]');
        const seriesSelect = uiFragment.querySelector('[data-name="series_field_opt"]');

        // Older blocks may hold the other name of the record count
        if (valueSelect && this.$target[0].dataset.valueField === '__count') {
            valueSelect.querySelector('[data-select-data-attribute="id"]')
                .dataset.selectDataAttribute = '__count';
        }

        if (this.modelFields && this.modelFields.length) {
            for (const f of this.modelFields) {
                // Label field — categorical types
                if (labelSelect &&
                    ['char', 'selection', 'many2one', 'date', 'datetime',
                     'boolean'].includes(f.type)) {
                    const btn = document.createElement('we-button');
                    btn.dataset.selectDataAttribute = f.name;
                    btn.textContent = f.string;
                    labelSelect.appendChild(btn);
                }

                // Value field — numeric types (the id only counts records:
                // it is the "Count" of the template)
                if (valueSelect && f.name !== 'id' &&
                    ['integer', 'float', 'monetary'].includes(f.type)) {
                    const btn = document.createElement('we-button');
                    btn.dataset.selectDataAttribute = f.name;
                    btn.textContent = f.string;
                    valueSelect.appendChild(btn);
                }

                // Series field — categorical types
                if (seriesSelect &&
                    ['char', 'selection', 'many2one', 'boolean'].includes(f.type)) {
                    const btn = document.createElement('we-button');
                    btn.dataset.selectDataAttribute = f.name;
                    btn.textContent = f.string;
                    seriesSelect.appendChild(btn);
                }
            }
        }
    },

    /**
     * Hide Series Field for chart types that don't support multi-series.
     */
    _computeWidgetVisibility(widgetName) {
        if (this._isWaitingForModel(widgetName)) {
            return false;
        }
        if (widgetName === 'series_field_opt') {
            const chartType = this.$target[0].dataset.chartType || 'bar';
            return !this._singleSeriesTypes.has(chartType);
        }
        return this._super(...arguments);
    },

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
                for (const name of ['labelField', 'valueField', 'seriesField', 'domain']) {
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
        if (params.attributeName === 'chartType' && !previewMode) {
            // Re-render to update visibility of series_field_opt
            this.rerender = true;
            await this.updateUI();
            await this._refreshPublicWidgets();
        }
        if (['labelField', 'valueField', 'seriesField',
             'gaugeMax', 'domain', 'chartHeight',
             'showLegend', 'refreshInterval'].includes(params.attributeName)) {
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

export default options.registry.woow_chart;
