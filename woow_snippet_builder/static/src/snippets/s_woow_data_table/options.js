/** @odoo-module */
import options from "@web_editor/js/editor/snippets.options";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { clearRenderedContent } from "@woow_snippet_builder/snippets/woow_snippet_content";
import { WoowBlockOptionMixin } from "@woow_snippet_builder/snippets/woow_snippet_options";

/**
 * Editor options for the WoOW Data Table snippet.
 *
 * Dynamically populates the Model select and the list of columns, which can be
 * added, removed and dragged to another place.
 */
options.registry.woow_data_table = options.Class.extend(WoowBlockOptionMixin, {

    async willStart() {
        const _super = this._super.bind(this);
        this.availableModels = await rpc('/woow_snippet/available_models');
        await this._loadColumns();
        return _super(...arguments);
    },

    /**
     * Fetch what the chosen model can show as a column.
     */
    async _loadColumns() {
        const modelName = this.$target[0].dataset.modelName;
        this.modelColumns = this.availableModels.some((m) => m.model === modelName)
            ? await rpc('/woow_snippet/model_fields', { model_name: modelName, columns: true })
            : [];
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
        const columnList = uiFragment.querySelector('[data-name="columns_opt"]');
        if (columnList) {
            columnList.dataset.addItemTitle = _t("Add Column");
            columnList.dataset.availableRecords = JSON.stringify(
                this.modelColumns.map((column) => ({ id: column.name, display_name: column.string })));
        }
    },

    /**
     * Option method of the column list (add, remove, drag to another place).
     */
    async selectColumns(previewMode, widgetValue) {
        this.$target[0].dataset.fieldNames = JSON.parse(widgetValue || '[]')
            .map((column) => column.id).join(',');
        await this._refreshPublicWidgets();
    },

    /**
     * @override
     */
    _computeWidgetState(methodName) {
        if (methodName === 'selectColumns') {
            const names = (this.$target[0].dataset.fieldNames || '').split(',')
                .map((name) => name.trim()).filter(Boolean);
            return JSON.stringify([...new Set(names)].map((name) => ({
                id: name,
                display_name: this.modelColumns.find((column) => column.name === name)?.string || name,
            })));
        }
        return this._super(...arguments);
    },

    /**
     * @override
     */
    _computeWidgetVisibility(widgetName) {
        return this._isWaitingForModel(widgetName) ? false : this._super(...arguments);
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
                for (const name of ['domain']) {
                    this.$target[0].dataset[name] = name === 'domain' ? '[]' : '';
                }
            }
            if (widgetValue !== previousModel) {
                const model = this.availableModels.find((m) => m.model === widgetValue);
                this.$target[0].dataset.fieldNames = model ? model.default_fields : '';
            }
            await this._loadColumns();
            this.rerender = true;
            await this.updateUI();
            await this._refreshPublicWidgets();
        }
        if (['fieldNames', 'pageSize', 'searchable', 'sortable',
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
        // The list of columns is built anew.  A click on "Add Column" also
        // leaves the input used before, whose change ends up here: the menu
        // that was just opened stays open.
        const toggler = '[data-name="columns_opt"] .o_we_add_list_item we-toggler';
        const isOpen = this.$el[0].querySelector(toggler)?.classList.contains('active');
        await this._super(...arguments);
        if (isOpen) {
            this.$el[0].querySelector(toggler)?.classList.add('active');
        }
    },

    /**
     * @override
     */
    cleanForSave() {
        clearRenderedContent(this.$target[0]);
    },
});

export default options.registry.woow_data_table;
