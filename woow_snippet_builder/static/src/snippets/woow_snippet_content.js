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

/** Shortest interval between two automatic updates of a block, in seconds. */
const MIN_REFRESH_SECONDS = 30;
/** No automatic update this long after the last typing, in milliseconds. */
const TYPING_TIME = 30 * 1000;

/**
 * Load the data of a block again at the interval chosen in its options.
 * A turn is skipped while nobody can see the block (other browser tab, block
 * scrolled out of view), while somebody types in it, while the previous
 * turn is not finished, and once the visitor has to sign in.
 *
 * @param {Object} widget public widget
 * @param {Function} load async
 * @returns {Function} stops the updates
 */
export function startAutoRefresh(widget, load) {
    const el = widget.el;
    const seconds = parseInt(el.dataset.refreshInterval, 10) || 0;
    if (seconds <= 0 || widget.editableMode || widget.isDestroyed()) {
        return () => {};
    }
    let isLoading = false;
    let lastTyped = -Infinity;
    const onInput = () => {
        lastTyped = Date.now();
    };
    el.addEventListener("input", onInput);
    const timer = setInterval(async () => {
        const { top, bottom } = el.getBoundingClientRect();
        if (isLoading || document.hidden || bottom <= 0 || top >= window.innerHeight
                || Date.now() - lastTyped < TYPING_TIME || el.querySelector(".woow_login_required")) {
            return;
        }
        isLoading = true;
        try {
            await load();
        } finally {
            isLoading = false;
        }
    }, Math.max(MIN_REFRESH_SECONDS, seconds) * 1000);
    return () => {
        clearInterval(timer);
        el.removeEventListener("input", onInput);
    };
}
