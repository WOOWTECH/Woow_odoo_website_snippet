/** @odoo-module */
import publicWidget from "@web/legacy/js/public/public_widget";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { describeEmpty, describeError, describeStale, isAnonymousVisitor, isLoginRequiredError, renderLoginRequired, renderNotice } from "@woow_snippet_builder/snippets/woow_snippet_access";
import { clearRenderedContent, startAutoRefresh, updateWidget } from "@woow_snippet_builder/snippets/woow_snippet_content";
import { displayTitle } from "@woow_snippet_builder/snippets/woow_snippet_titles";

/**
 * WoOW Stat Card — renders an aggregated KPI value with optional
 * progress bar, trend delta, or threshold indicator.  All configuration
 * is read from data-* attributes set by the CUSTOMIZE panel.
 */
publicWidget.registry.s_woow_stat = publicWidget.Widget.extend({
    selector: '.s_woow_stat',
    disabledInEditableMode: false,

    /**
     * @override
     */
    async start() {
        await this._super(...arguments);
        updateWidget(this, () => this._ensureStructure());
        await this._loadAndRender();
        this._stopRefresh = startAutoRefresh(this, () => this._loadAndRender());
    },

    /**
     * @override
     */
    destroy() {
        this._stopRefresh?.();
        updateWidget(this, () => clearRenderedContent(this.el));
        this._super(...arguments);
    },

    // ------------------------------------------------------------------
    // Private
    // ------------------------------------------------------------------

    _ensureStructure() {
        let content = this.el.querySelector('.woow_stat_content');
        if (!content) {
            // Rebuild expected DOM: .container > .woow_stat_content
            const container = document.createElement('div');
            container.className = 'container';
            content = document.createElement('div');
            content.className = 'woow_stat_content text-center py-3';
            container.appendChild(content);
            this.el.innerHTML = '';
            this.el.appendChild(container);
        } else if (!content.parentElement.classList.contains('container')) {
            // Content exists but not wrapped in .container
            const container = document.createElement('div');
            container.className = 'container';
            content.parentElement.insertBefore(container, content);
            container.appendChild(content);
        }
    },

    async _loadAndRender() {
        const ds = this.el.dataset;
        if (!ds.modelName) {
            updateWidget(this, () => this._renderPlaceholder());
            return;
        }
        if (isAnonymousVisitor()) {
            // The data route requires a logged-in user (auth='user').
            updateWidget(this, () => this._renderLoginRequired());
            return;
        }

        if ((ds.operation || 'count') !== 'count' && !ds.statField) {
            // The number of records is not the sum or average of anything.
            updateWidget(this, () => this._renderPlaceholder(
                _t("Choose the field to calculate with in the Customize panel →")));
            return;
        }

        // Without the number to compare with, there is no progress or trend.
        const style = ds.subType || 'default';
        this._missing = '';
        if (['progress', 'threshold'].includes(style) && !(parseFloat(ds.targetValue) > 0)) {
            this._missing = _t("Enter a target value to show the progress.");
        } else if (style === 'trend' && !parseFloat(ds.previousValue)) {
            this._missing = _t("Enter the previous value to show the trend.");
        }

        try {
            const result = await rpc('/woow_snippet/stat', {
                model_name: ds.modelName,
                operation: ds.operation || 'count',
                field_name: ds.statField || '',
                group_by: ds.groupBy || '',
                domain: ds.domain || '[]',
                sub_type: this._missing ? 'default' : style,
                target_value: parseFloat(ds.targetValue) || 100,
                threshold_warning: parseFloat(ds.thresholdWarning) || 50,
                threshold_danger: parseFloat(ds.thresholdDanger) || 25,
                previous_value: parseFloat(ds.previousValue) || 0,
            });
            if (result && result.empty === 'no_module') {
                updateWidget(this, () => this._renderNotice(describeEmpty(result.empty)));
                return;
            }
            if (!result || result.value === undefined) {
                throw new Error("Unexpected answer");
            }
            updateWidget(this, () => this._renderStat(result));
        } catch (err) {
            if (isLoginRequiredError(err)) {
                updateWidget(this, () => this._renderLoginRequired());
            } else {
                updateWidget(this, () => this._renderError(err));
            }
        }
    },

    _renderLoginRequired() {
        renderLoginRequired(
            this.el.querySelector('.woow_stat_content'), 'fa-bar-chart', displayTitle(this.el.dataset));
    },

    /**
     * Visitors read a plain sentence, the person who edits the page also what
     * can be done about it.
     */
    _renderNotice({ text, detail }, isError = false) {
        renderNotice(this.el.querySelector('.woow_stat_content'), {
            icon: 'fa-bar-chart',
            title: displayTitle(this.el.dataset),
            text,
            detail: this.editableMode ? detail : '',
            isError,
        });
    },

    _renderPlaceholder(hint) {
        this._renderNotice({
            text: this.editableMode
                ? hint || _t("Configure this stat card in the Customize panel →")
                : _t("This content has not been set up yet."),
        });
    },

    _renderError(err) {
        this._renderNotice(describeError(err), true);
    },

    _renderStat(result) {
        const el = this.el.querySelector('.woow_stat_content');
        if (!el) return;

        const ds = this.el.dataset;
        const operation = ds.operation || 'count';
        const isCount = ['count', 'count_distinct'].includes(operation);
        const empty = result.empty && describeEmpty(result.empty);
        if (empty && !isCount) {
            // The sum or average of nothing is not a number.
            this._renderNotice(empty);
            return;
        }

        // Every value interpolated into the HTML below is escaped: labels
        // come from database values (group-by labels) or data-* attributes.
        const value = this._escapeHtml(this._formatNumber(result.value));
        const customTitle = displayTitle(ds);
        const modelName = result.model_label || (ds.modelName || '').replace(/\./g, ' ');
        const label = this._escapeHtml(
            customTitle || this._defaultLabel(operation, modelName)
        );

        let html = '';
        switch (result.sub_type) {
            case 'progress':
                html = this._renderProgress(value, result, label);
                break;
            case 'trend':
                html = this._renderTrend(value, result, label);
                break;
            case 'threshold':
                html = this._renderThreshold(value, result, label);
                break;
            default:
                html = this._renderDefault(value, result, label);
        }

        // Append breakdown if present
        if (result.breakdown && result.breakdown.length) {
            html += this._renderBreakdown(result.breakdown);
        }

        // A zero that is due to the setup, and what is missing in the editor
        const hints = [];
        if (empty && result.empty !== 'no_data') {
            hints.push(empty.text);
        }
        if (this.editableMode) {
            hints.push(empty ? empty.detail : '', this._missing);
        }
        for (const hint of hints.filter(Boolean)) {
            html += `<div class="text-center text-muted small">${this._escapeHtml(hint)}</div>`;
        }

        const staleText = describeStale(result.stale);
        if (staleText) {
            html += `<div class="woow_stale text-center text-danger small">${this._escapeHtml(staleText)}</div>`;
        }

        el.innerHTML = html;
    },

    /**
     * Label of a card without a title, e.g. "Count of Page".
     */
    _defaultLabel(operation, modelName) {
        switch (operation) {
            case 'sum':
                return _t("Sum of %s", modelName);
            case 'avg':
                return _t("Avg of %s", modelName);
            case 'min':
                return _t("Min of %s", modelName);
            case 'max':
                return _t("Max of %s", modelName);
            case 'count_distinct':
                return _t("Distinct count of %s", modelName);
            default:
                return _t("Count of %s", modelName);
        }
    },

    _renderDefault(value, result, label) {
        return `
            <div class="text-center py-3">
                <div class="display-4 fw-bold text-primary">${value}</div>
                <div class="text-muted mt-1">${label}</div>
            </div>`;
    },

    _renderProgress(value, result, label) {
        const pct = this._toPercent(result.percent);
        const progressText = _t("%(percent)s of %(target)s", {
            percent: `${this._formatNumber(result.percent)}%`,
            target: this._formatNumber(result.target),
        });
        return `
            <div class="text-center py-3">
                <div class="display-4 fw-bold text-primary">${value}</div>
                <div class="text-muted mt-1">${label}</div>
                <div class="progress mt-3 mx-auto" style="max-width:300px; height:8px;">
                    <div class="progress-bar bg-primary" role="progressbar"
                         style="width:${pct}%"
                         aria-valuenow="${pct}" aria-valuemin="0"
                         aria-valuemax="100"></div>
                </div>
                <small class="text-muted">${this._escapeHtml(progressText)}</small>
            </div>`;
    },

    _renderTrend(value, result, label) {
        const delta = result.delta || 0;
        const deltaPct = this._escapeHtml(String(Number(result.delta_percent) || 0));
        const isPositive = delta >= 0;
        const icon = isPositive ? 'fa-arrow-up' : 'fa-arrow-down';
        const color = isPositive ? 'text-success' : 'text-danger';
        return `
            <div class="text-center py-3">
                <div class="display-4 fw-bold text-primary">${value}</div>
                <div class="text-muted mt-1">${label}</div>
                <div class="mt-2 ${color}">
                    <i class="fa ${icon} me-1"></i>
                    <span class="fw-bold">${isPositive ? '+' : ''}${this._escapeHtml(this._formatNumber(delta))}</span>
                    <span class="small">(${isPositive ? '+' : ''}${deltaPct}%)</span>
                </div>
            </div>`;
    },

    _renderThreshold(value, result, label) {
        const pct = this._toPercent(result.percent);
        const status = result.status || 'success';
        const colorMap = {success: 'bg-success', warning: 'bg-warning', danger: 'bg-danger'};
        const barClass = colorMap[status] || 'bg-primary';
        const progressText = _t("%(percent)s of target", { percent: `${this._formatNumber(result.percent)}%` });
        return `
            <div class="text-center py-3">
                <div class="display-4 fw-bold text-primary">${value}</div>
                <div class="text-muted mt-1">${label}</div>
                <div class="progress mt-3 mx-auto" style="max-width:300px; height:8px;">
                    <div class="progress-bar ${barClass}" role="progressbar"
                         style="width:${pct}%"
                         aria-valuenow="${pct}" aria-valuemin="0"
                         aria-valuemax="100"></div>
                </div>
                <small class="text-muted">${this._escapeHtml(progressText)}</small>
            </div>`;
    },

    _renderBreakdown(breakdown) {
        let rows = '';
        for (const item of breakdown) {
            rows += `
                <div class="d-flex justify-content-between py-1 border-bottom">
                    <span class="text-muted small">${this._escapeHtml(item.label)}</span>
                    <span class="fw-bold small">${this._escapeHtml(this._formatNumber(item.value))}</span>
                </div>`;
        }
        return `<div class="mt-3 mx-auto" style="max-width:300px;">${rows}</div>`;
    },

    _toPercent(percent) {
        const n = Number(percent);
        return Number.isFinite(n) ? Math.max(0, Math.min(n, 100)) : 0;
    },

    _escapeHtml(str) {
        if (str === undefined || str === null || str === false) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    },

    _formatNumber(num) {
        if (num === undefined || num === null) return '0';
        // Dates are sent as text and shown as they are.
        const n = typeof num === 'number' ? num : Number(num || NaN);
        if (isNaN(n)) return String(num);
        if (Number.isInteger(n)) return n.toLocaleString();
        return n.toLocaleString(undefined, {
            minimumFractionDigits: 0,
            maximumFractionDigits: 2,
        });
    },
});

export default publicWidget.registry.s_woow_stat;
