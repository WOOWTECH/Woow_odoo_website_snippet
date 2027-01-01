/** @odoo-module */

import { _t } from "@web/core/l10n/translation";

/** Pause in typing after which the block is drawn again, in milliseconds. */
const TYPING_PAUSE = 400;

/**
 * Editor options that the Stat Card, Chart and Data Table share.
 */
export const WoowBlockOptionMixin = {
    /**
     * Show the title in the block while it is typed.
     *
     * @param {boolean|string} previewMode truthy while the input is not left
     */
    async _refreshTitle(previewMode) {
        clearTimeout(this._titleTimeout);
        if (!previewMode) {
            await this._refreshPublicWidgets();
            return;
        }
        this._titleTimeout = setTimeout(() => {
            // The block may have been removed or the editor closed meanwhile.
            if (!this.isDestroyed() && this.$target[0].isConnected) {
                this._refreshPublicWidgets();
            }
        }, TYPING_PAUSE);
    },

    /**
     * Option method of the "Choose Filter" button: build the filter in the
     * dialog that Odoo uses elsewhere.  The server checks it like a typed one
     * and the block says what it does not accept.
     */
    async editFilter() {
        const target = this.$target[0];
        if (!target.dataset.modelName) {
            return;
        }
        // The options are also loaded in the edited page, which does not have
        // the dialog: an import would fail there.
        const { DomainSelectorDialog } = odoo.loader.modules.get(
            "@web/core/domain_selector_dialog/domain_selector_dialog");
        await new Promise((resolve) => {
            this.dialog.add(DomainSelectorDialog, {
                title: _t("Filter"),
                resModel: target.dataset.modelName,
                domain: target.dataset.domain || "[]",
                onConfirm: (domain) => {
                    target.dataset.domain = domain;
                },
            }, { onClose: resolve });
        });
        await this._refreshPublicWidgets();
    },

    /**
     * @param {string} widgetName
     * @returns {boolean} whether the widget needs a model that is not chosen
     */
    _isWaitingForModel(widgetName) {
        return ["filter_opt", "columns_opt"].includes(widgetName) && !this.$target[0].dataset.modelName;
    },
};
