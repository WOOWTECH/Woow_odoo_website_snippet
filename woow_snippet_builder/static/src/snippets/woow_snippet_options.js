/** @odoo-module */

import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";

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
     * Ask the server whether the block can use a filter.  The dialog offers
     * more conditions than a website page accepts: say so before it is stored,
     * visitors would only see that the block does not work.
     *
     * @param {string} domain
     * @returns {boolean} false when the filter must not be stored
     */
    async _acceptsFilter(domain) {
        this._closeFilterProblem?.();
        const modelName = this.$target[0].dataset.modelName;
        if (!modelName || !domain) {
            return true;
        }
        let problem;
        try {
            ({ problem } = await rpc("/woow_snippet/check_filter", { model_name: modelName, domain }));
        } catch {
            problem = _t("The filter could not be checked. Check your connection and try again.");
        }
        if (problem) {
            // Shown until the next check, or until the dialog is closed.
            this._closeFilterProblem = this.bindService("notification").add(problem, {
                title: _t("This filter was not applied"),
                type: "danger",
                sticky: true,
            });
        }
        return !problem;
    },

    /**
     * Option method of the "Choose Filter" button: build the filter in the
     * dialog that Odoo uses elsewhere.  It stays open while the block cannot
     * use the filter.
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
        const acceptsFilter = this._acceptsFilter.bind(this);
        class FilterDialog extends DomainSelectorDialog {
            async onConfirm() {
                this.confirmButtonRef.el.disabled = true;
                try {
                    if (await acceptsFilter(this.state.domain)) {
                        await super.onConfirm();
                    }
                } finally {
                    if (this.confirmButtonRef.el) {
                        this.confirmButtonRef.el.disabled = false;
                    }
                }
            }
        }
        await new Promise((resolve) => {
            this.dialog.add(FilterDialog, {
                title: _t("Filter"),
                resModel: target.dataset.modelName,
                domain: target.dataset.domain || "[]",
                onConfirm: (domain) => {
                    target.dataset.domain = domain;
                },
            }, { onClose: resolve });
        });
        this._closeFilterProblem?.();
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
