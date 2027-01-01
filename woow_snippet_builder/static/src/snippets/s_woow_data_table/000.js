/** @odoo-module */
import publicWidget from "@web/legacy/js/public/public_widget";
import { _t } from "@web/core/l10n/translation";
import { rpc } from "@web/core/network/rpc";
import { describeEmpty, describeError, describeStale, isAnonymousVisitor, isLoginRequiredError, renderLoginRequired, renderNotice } from "@woow_snippet_builder/snippets/woow_snippet_access";
import { clearRenderedContent, startAutoRefresh, updateWidget } from "@woow_snippet_builder/snippets/woow_snippet_content";
import { displayTitle } from "@woow_snippet_builder/snippets/woow_snippet_titles";

/**
 * WoOW Data Table — renders a paginated, searchable, sortable data table.
 * All configuration is read from data-* attributes.
 */
publicWidget.registry.s_woow_data_table = publicWidget.Widget.extend({
    selector: '.s_woow_data_table',
    disabledInEditableMode: false,
    events: {
        'click .woow_dt_page': '_onPageClick',
        'click .woow_dt_sort': '_onSortClick',
        'input .woow_dt_search': '_onSearchInput',
    },

    async start() {
        await this._super(...arguments);
        updateWidget(this, () => this._ensureStructure());
        this._currentOffset = 0;
        this._sortField = '';
        this._sortOrder = 'asc';
        this._searchTerm = '';
        this._searchTimeout = null;
        await this._loadAndRender();
        this._stopRefresh = startAutoRefresh(this, () => this._loadAndRender());
    },

    /**
     * @override
     */
    destroy() {
        this._stopRefresh?.();
        clearTimeout(this._searchTimeout);
        updateWidget(this, () => clearRenderedContent(this.el));
        this._super(...arguments);
    },

    // ------------------------------------------------------------------
    // Event handlers
    // ------------------------------------------------------------------

    _onPageClick(ev) {
        ev.preventDefault();
        const offset = parseInt(ev.currentTarget.dataset.offset, 10);
        if (!isNaN(offset)) {
            this._currentOffset = offset;
            this._loadAndRender();
        }
    },

    _onSortClick(ev) {
        ev.preventDefault();
        const field = ev.currentTarget.dataset.field;
        if (this._sortField === field) {
            this._sortOrder = this._sortOrder === 'asc' ? 'desc' : 'asc';
        } else {
            this._sortField = field;
            this._sortOrder = 'asc';
        }
        this._currentOffset = 0;
        this._loadAndRender();
    },

    _onSearchInput(ev) {
        clearTimeout(this._searchTimeout);
        this._searchTimeout = setTimeout(() => {
            this._searchTerm = ev.target.value;
            this._currentOffset = 0;
            this._loadAndRender();
        }, 300);
    },

    // ------------------------------------------------------------------
    // Private
    // ------------------------------------------------------------------

    _ensureStructure() {
        let content = this.el.querySelector('.woow_data_table_content');
        if (!content) {
            const container = document.createElement('div');
            container.className = 'container';
            content = document.createElement('div');
            content.className = 'woow_data_table_content';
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
        if (!ds.modelName || !ds.fieldNames) {
            updateWidget(this, () => this._renderPlaceholder());
            return;
        }
        if (isAnonymousVisitor()) {
            // The data route requires a logged-in user (auth='user').
            updateWidget(this, () => this._renderLoginRequired());
            return;
        }

        // An answer that arrives after a newer request is out of date.
        const request = this._request = {};
        try {
            const result = await rpc('/woow_snippet/data_table', {
                model_name: ds.modelName,
                field_names: ds.fieldNames,
                domain: ds.domain || '[]',
                offset: this._currentOffset,
                limit: parseInt(ds.pageSize, 10) || 25,
                sort_field: this._sortField,
                sort_order: this._sortOrder,
                search_term: this._searchTerm,
            });
            if (this._request !== request) {
                return;
            }
            if (result && result.empty === 'no_module') {
                updateWidget(this, () => this._renderNotice(describeEmpty(result.empty)));
                return;
            }
            if (!result || !Array.isArray(result.columns) || !Array.isArray(result.rows)) {
                throw new Error("Unexpected answer");
            }
            updateWidget(this, () => this._renderTable(result, ds));
        } catch (err) {
            if (this._request !== request) {
                return;
            }
            if (isLoginRequiredError(err)) {
                updateWidget(this, () => this._renderLoginRequired());
            } else {
                updateWidget(this, () => this._renderError(err));
            }
        }
    },

    _renderLoginRequired() {
        renderLoginRequired(
            this.el.querySelector('.woow_data_table_content'), 'fa-table', displayTitle(this.el.dataset));
    },

    /**
     * Visitors read a plain sentence, the person who edits the page also what
     * can be done about it.
     */
    _renderNotice({ text, detail }, isError = false) {
        renderNotice(this.el.querySelector('.woow_data_table_content'), {
            icon: 'fa-table',
            title: displayTitle(this.el.dataset),
            text,
            detail: this.editableMode ? detail : '',
            isError,
        });
    },

    _renderPlaceholder(hint) {
        this._renderNotice({
            text: this.editableMode
                ? hint || _t("Configure this data table in the Customize panel →")
                : _t("This content has not been set up yet."),
        });
    },

    _renderError(err) {
        this._renderNotice(describeError(err), true);
    },

    _renderTable(result, ds) {
        const el = this.el.querySelector('.woow_data_table_content');
        if (!el) return;

        const hidden = result.hidden_columns || [];
        if (!(result.columns || []).length) {
            this._renderPlaceholder(hidden.length
                ? _t("These columns cannot be shown on a website: %s", hidden.join(', ')) : '');
            return;
        }

        const searchable = ds.searchable !== '0';
        const sortable = ds.sortable !== '0';
        const columns = result.columns || [];
        const rows = result.rows || [];
        const total = result.total || 0;
        const offset = result.offset || 0;
        const limit = result.limit || 25;

        let html = '';

        // Title
        const title = displayTitle(ds);
        if (title) {
            html += `<h5 class="fw-bold mb-3">${this._escapeHtml(title)}</h5>`;
        }

        // Search bar
        if (searchable) {
            const searchText = _t("Search...");
            html += `
                <div class="woow_dt_search_box mb-3">
                    <input type="text" class="form-control woow_dt_search"
                           placeholder="${this._escapeHtml(searchText)}" value="${this._escapeHtml(this._searchTerm)}"/>
                </div>`;
        }

        // Table
        html += '<div class="table-responsive"><table class="table table-sm table-hover">';

        // Header
        html += '<thead class="table-light"><tr>';
        for (const col of columns) {
            if (sortable && col.sortable !== false) {
                let icon = 'fa-sort';
                if (this._sortField === col.name) {
                    icon = this._sortOrder === 'asc' ? 'fa-sort-asc' : 'fa-sort-desc';
                }
                html += `<th class="woow_dt_sort" data-field="${this._escapeHtml(col.name)}"
                             role="button" style="cursor:pointer;">
                    ${this._escapeHtml(col.string)}
                    <i class="fa ${icon} ms-1 small opacity-50"></i>
                </th>`;
            } else {
                html += `<th>${this._escapeHtml(col.string)}</th>`;
            }
        }
        html += '</tr></thead>';

        // Body
        html += '<tbody>';
        if (rows.length === 0) {
            const empty = result.empty && describeEmpty(result.empty);
            const emptyText = !empty ? _t("No records found")
                : [empty.text, this.editableMode ? empty.detail : ''].join(' ').trim();
            html += `<tr><td colspan="${columns.length}" class="text-center text-muted py-3">
                ${this._escapeHtml(emptyText)}</td></tr>`;
        }
        for (const row of rows) {
            html += '<tr>';
            for (const col of columns) {
                const val = row[col.name];
                const display = val === null || val === undefined || val === false
                    ? ''
                    : String(val);
                html += `<td>${this._escapeHtml(display)}</td>`;
            }
            html += '</tr>';
        }
        html += '</tbody></table></div>';

        // Pagination
        if (total > limit) {
            const totalPages = Math.ceil(total / limit);
            const currentPage = Math.floor(offset / limit);
            html += '<nav><ul class="pagination pagination-sm justify-content-center">';
            for (let i = 0; i < totalPages && i < 10; i++) {
                const pgOffset = i * limit;
                const active = i === currentPage ? 'active' : '';
                html += `<li class="page-item ${active}">
                    <a href="#" class="page-link woow_dt_page"
                       data-offset="${pgOffset}">${i + 1}</a>
                </li>`;
            }
            if (totalPages > 10) {
                const pagesText = _t("... (%s pages)", totalPages);
                html += `<li class="page-item disabled">
                    <span class="page-link">${this._escapeHtml(pagesText)}</span>
                </li>`;
            }
            html += '</ul></nav>';
        }

        if (this.editableMode && hidden.length) {
            const hiddenText = _t("These columns cannot be shown on a website: %s", hidden.join(', '));
            html += `<div class="text-muted small">${this._escapeHtml(hiddenText)}</div>`;
        }

        // Record count
        const countText = _t("%(start)s–%(end)s of %(total)s", {
            start: Math.min(offset + 1, total),
            end: Math.min(offset + limit, total),
            total,
        });
        html += `<div class="text-muted small text-center">
            ${this._escapeHtml(countText)}
        </div>`;

        const staleText = describeStale(result.stale);
        if (staleText) {
            html += `<div class="woow_stale text-center text-danger small">${this._escapeHtml(staleText)}</div>`;
        }

        this._replaceTable(el, html);
    },

    /**
     * Draw the block around the search input, which stays where it is:
     * somebody may be typing in it (a new or moved input would lose the text
     * that was not searched yet, the focus and an unfinished composition).
     */
    _replaceTable(el, html) {
        const oldBox = el.querySelector('.woow_dt_search_box');
        const fresh = document.createElement('div');
        fresh.innerHTML = html;
        const newBox = oldBox && fresh.querySelector('.woow_dt_search_box');
        if (!newBox) {
            el.innerHTML = html;
            return;
        }
        const nodes = [...fresh.childNodes];
        const position = nodes.indexOf(newBox);
        for (const node of [...el.childNodes]) {
            if (node !== oldBox) {
                node.remove();
            }
        }
        oldBox.before(...nodes.slice(0, position));
        oldBox.after(...nodes.slice(position + 1));
    },

    _escapeHtml(str) {
        if (!str) return '';
        return String(str)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    },
});

export default publicWidget.registry.s_woow_data_table;
