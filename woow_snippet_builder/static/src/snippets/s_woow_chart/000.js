/** @odoo-module */
import publicWidget from "@web/legacy/js/public/public_widget";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { describeEmpty, describeError, describeStale, isAnonymousVisitor, isLoginRequiredError, renderLoginRequired, renderNotice } from "@woow_snippet_builder/snippets/woow_snippet_access";
import { clearRenderedContent, startAutoRefresh, updateWidget } from "@woow_snippet_builder/snippets/woow_snippet_content";
import { displayTitle } from "@woow_snippet_builder/snippets/woow_snippet_titles";
import { loadJS } from "@web/core/assets";

// Palette used for chart datasets
const COLORS = [
    '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6',
    '#EC4899', '#06B6D4', '#84CC16', '#F97316', '#6366F1',
    '#14B8A6', '#E11D48', '#0EA5E9', '#A855F7', '#22C55E',
];

/**
 * WoOW Chart — renders a Chart.js visualisation from aggregated data.
 * All configuration is read from data-* attributes.
 */
publicWidget.registry.s_woow_chart = publicWidget.Widget.extend({
    selector: '.s_woow_chart',
    disabledInEditableMode: false,

    async start() {
        await this._super(...arguments);
        updateWidget(this, () => this._ensureStructure());
        await this._loadAndRender();
        this._stopRefresh = startAutoRefresh(this, () => this._loadAndRender());
    },

    destroy() {
        this._stopRefresh?.();
        updateWidget(this, () => {
            this._destroyChart();
            clearRenderedContent(this.el);
        });
        this._super(...arguments);
    },

    // ------------------------------------------------------------------
    // Private
    // ------------------------------------------------------------------

    _ensureStructure() {
        let content = this.el.querySelector('.woow_chart_content');
        if (!content) {
            const container = document.createElement('div');
            container.className = 'container';
            content = document.createElement('div');
            content.className = 'woow_chart_content';
            content.style.cssText = 'position:relative; height:400px;';
            container.appendChild(content);
            this.el.innerHTML = '';
            this.el.appendChild(container);
        } else if (!content.parentElement.classList.contains('container')) {
            const container = document.createElement('div');
            container.className = 'container';
            content.parentElement.insertBefore(container, content);
            container.appendChild(content);
        }
    },

    async _loadAndRender() {
        const ds = this.el.dataset;
        if (!ds.modelName || !ds.labelField || !ds.valueField) {
            updateWidget(this, () => this._renderPlaceholder());
            return;
        }
        if (isAnonymousVisitor()) {
            // The data route requires a logged-in user (auth='user').
            updateWidget(this, () => this._renderLoginRequired());
            return;
        }

        if (ds.chartType === 'gauge' && !(parseFloat(ds.gaugeMax) > 0)) {
            updateWidget(this, () => this._renderPlaceholder(
                _t("Enter the maximum of the gauge in the Customize panel →")));
            return;
        }

        try {
            const result = await rpc('/woow_snippet/chart', {
                model_name: ds.modelName,
                chart_type: ds.chartType || 'bar',
                label_field: ds.labelField,
                value_field: ds.valueField,
                domain: ds.domain || '[]',
                gauge_max: parseFloat(ds.gaugeMax) || 100,
                series_field: ds.seriesField || '',
            });
            if (result && result.empty === 'no_module') {
                updateWidget(this, () => this._renderNotice(describeEmpty(result.empty)));
                return;
            }
            if (!result || !Array.isArray(result.labels) || !Array.isArray(result.datasets)) {
                throw new Error("Unexpected answer");
            }
            const values = result.datasets.flatMap((dataset) => dataset.data);
            if (!result.labels.length || !values.length) {
                updateWidget(this, () => this._renderNotice(describeEmpty(result.empty)));
            } else if (['pie', 'doughnut', 'polarArea'].includes(result.chart_type)
                    && !values.some(Boolean)) {
                // These charts have no axis: nothing at all would be drawn.
                updateWidget(this, () => this._renderNotice({ text: _t("All values are zero.") }));
            } else {
                await this._renderChart(result);
            }
        } catch (err) {
            if (isLoginRequiredError(err)) {
                updateWidget(this, () => this._renderLoginRequired());
            } else {
                updateWidget(this, () => this._renderError(err));
            }
        }
    },

    _renderLoginRequired() {
        this._destroyChart();
        renderLoginRequired(
            this.el.querySelector('.woow_chart_content'), 'fa-pie-chart', displayTitle(this.el.dataset));
    },

    /**
     * Visitors read a plain sentence, the person who edits the page also what
     * can be done about it.
     */
    _renderNotice({ text, detail }, isError = false) {
        this._destroyChart();
        renderNotice(this.el.querySelector('.woow_chart_content'), {
            icon: 'fa-pie-chart',
            title: displayTitle(this.el.dataset),
            text,
            detail: this.editableMode ? detail : '',
            isError,
        });
    },

    _renderPlaceholder(hint) {
        this._renderNotice({
            text: this.editableMode
                ? hint || _t("Configure this chart in the Customize panel →")
                : _t("This content has not been set up yet."),
        });
    },

    _renderError(err) {
        this._renderNotice(describeError(err), true);
    },

    _destroyChart() {
        if (this._chartInstance) {
            this._chartInstance.destroy();
            this._chartInstance = null;
        }
    },

    async _renderChart(result) {
        // Ensure Chart.js is loaded
        if (typeof Chart === 'undefined') {
            await loadJS('/web/static/lib/Chart/Chart.js');
        }
        updateWidget(this, () => {
            if (typeof Chart === 'undefined') {
                this._renderError(new Error("Chart.js is not available"));
            } else {
                this._drawChart(result);
            }
        });
    },

    _drawChart(result) {
        const container = this.el.querySelector('.woow_chart_content');
        if (!container) return;

        const ds = this.el.dataset;

        // Apply chart height from data attribute
        const height = parseInt(ds.chartHeight, 10) || 400;
        container.style.height = height + 'px';

        this._destroyChart();
        container.innerHTML = `
            <div class="d-flex flex-column h-100">
                <div class="position-relative flex-grow-1" style="min-height:0;"><canvas></canvas></div>
                <div class="woow_stale text-center text-danger small"></div>
            </div>`;
        container.querySelector('.woow_stale').textContent = describeStale(result.stale);
        const canvas = container.querySelector('canvas');
        const ctx = canvas.getContext('2d');
        const chartType = result.chart_type || 'bar';

        let config;
        if (chartType === 'gauge') {
            config = this._buildGaugeConfig(result);
        } else if (chartType === 'funnel') {
            config = this._buildFunnelConfig(result);
        } else {
            config = this._buildStandardConfig(result, chartType);
        }

        // Apply title from data attribute
        const title = displayTitle(ds);
        if (title) {
            config.options = config.options || {};
            config.options.plugins = config.options.plugins || {};
            config.options.plugins.title = {
                display: true,
                text: title,
                font: { size: 16, weight: 'bold' },
                padding: { bottom: 12 },
            };
        }

        // Apply legend visibility from data attribute
        const showLegend = ds.showLegend;
        if (showLegend === '0') {
            config.options = config.options || {};
            config.options.plugins = config.options.plugins || {};
            config.options.plugins.legend = { display: false };
        } else if (showLegend === '1' && !['gauge', 'funnel'].includes(chartType)) {
            config.options.plugins.legend = { display: true };
        }

        this._chartInstance = new Chart(ctx, config);
    },

    _buildStandardConfig(result, chartType) {
        const isPie = ['pie', 'doughnut', 'polarArea'].includes(chartType);
        const isHorizontal = chartType === 'bar_horizontal';
        const isStacked = chartType === 'bar_stacked';

        // Map internal type names to Chart.js types
        let type = chartType;
        if (isHorizontal || isStacked) type = 'bar';

        const datasets = result.datasets.map((ds, idx) => {
            const color = COLORS[idx % COLORS.length];
            const entry = {
                label: ds.label,
                data: ds.data,
            };
            if (isPie) {
                entry.backgroundColor = ds.data.map((_, i) => COLORS[i % COLORS.length]);
            } else {
                entry.backgroundColor = color + '99';
                entry.borderColor = color;
                entry.borderWidth = 2;
            }
            if (type === 'line') {
                entry.fill = false;
                entry.tension = 0.3;
            }
            return entry;
        });

        const config = {
            type,
            data: {
                labels: result.labels,
                datasets,
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: datasets.length > 1 || isPie,
                    },
                },
            },
        };

        if (isHorizontal) {
            config.options.indexAxis = 'y';
        }
        if (isStacked) {
            config.options.scales = {
                x: {stacked: true},
                y: {stacked: true},
            };
        }

        return config;
    },

    _buildGaugeConfig(result) {
        const value = result.datasets[0]?.data[0] || 0;
        const max = result.gauge_max || 100;
        const pct = Math.min(value / max * 100, 100);
        return {
            type: 'doughnut',
            data: {
                datasets: [{
                    data: [pct, 100 - pct],
                    backgroundColor: [COLORS[0], '#e5e7eb'],
                    borderWidth: 0,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                circumference: 180,
                rotation: -90,
                cutout: '75%',
                plugins: {
                    legend: {display: false},
                    tooltip: {enabled: false},
                },
            },
            plugins: [{
                id: 'gaugeLabel',
                afterDraw(chart) {
                    const {ctx: c, chartArea: {left, right, top, bottom}} = chart;
                    const cx = (left + right) / 2;
                    const cy = bottom - 10;
                    c.save();
                    c.textAlign = 'center';
                    c.font = 'bold 28px sans-serif';
                    c.fillStyle = COLORS[0];
                    c.fillText(value.toLocaleString(), cx, cy);
                    c.font = '14px sans-serif';
                    c.fillStyle = '#6b7280';
                    c.fillText(`/ ${max.toLocaleString()}`, cx, cy + 20);
                    c.restore();
                },
            }],
        };
    },

    _buildFunnelConfig(result) {
        // Funnel rendered as horizontal bar chart sorted descending
        const data = result.datasets[0]?.data || [];
        const labels = result.labels || [];

        // Sort descending by value
        const pairs = labels.map((l, i) => ({label: l, value: data[i] || 0}));
        pairs.sort((a, b) => b.value - a.value);

        return {
            type: 'bar',
            data: {
                labels: pairs.map(p => p.label),
                datasets: [{
                    data: pairs.map(p => p.value),
                    backgroundColor: pairs.map((_, i) => COLORS[i % COLORS.length] + '99'),
                    borderColor: pairs.map((_, i) => COLORS[i % COLORS.length]),
                    borderWidth: 1,
                }],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                plugins: {legend: {display: false}},
                scales: {
                    x: {beginAtZero: true},
                },
            },
        };
    },
});

export default publicWidget.registry.s_woow_chart;
