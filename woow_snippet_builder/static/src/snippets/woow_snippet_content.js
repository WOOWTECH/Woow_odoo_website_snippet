/** @odoo-module */

/**
 * What a widget draws belongs to the person who is looking at the page and is
 * never part of the page: the block is stored with its configuration and an
 * empty content element.  Used by the widgets (website page) and by their
 * options (website editor), so it may not import anything of either side.
 */

const CONTENT_SELECTOR = [
    ".woow_stat_content",
    ".woow_chart_content",
    ".woow_data_table_content",
    ".s_woow_dynamic_content .dynamic_snippet_template",
].join(", ");

/**
 * Bring a block back to its stored state.
 *
 * @param {HTMLElement} blockEl
 */
export function clearRenderedContent(blockEl) {
    for (const el of blockEl.querySelectorAll(CONTENT_SELECTOR)) {
        el.replaceChildren();
    }
}

/**
 * Change the DOM of a widget without recording it as an edition of the page.
 * Does nothing for a widget that was stopped in the meantime, e.g. when the
 * data arrives while the page is being saved.
 *
 * @param {Object} widget public widget
 * @param {Function} update synchronous
 */
export function updateWidget(widget, update) {
    if (widget.isDestroyed()) {
        return;
    }
    const editor = widget.options?.wysiwyg?.odooEditor;
    editor?.observerUnactive("woow_snippet");
    try {
        update();
    } finally {
        editor?.observerActive("woow_snippet");
    }
}
