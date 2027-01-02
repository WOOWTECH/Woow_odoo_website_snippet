/** @odoo-module */
import { session } from "@web/session";
import { _t } from "@web/core/l10n/translation";

/**
 * The Stat Card, Chart and Data Table data routes require a logged-in user
 * (auth='user').  Anonymous website visitors would only get a
 * "session expired" JSON error, so the widgets do not call the routes for
 * them and show a neutral sign-in notice instead of an error.
 */

const SESSION_EXPIRED = "odoo.http.SessionExpiredException";

/** True for the website's public (anonymous) user. */
export function isAnonymousVisitor() {
    return Boolean(session && session.is_website_user);
}

/** True when an RPC error means "you must be logged in". */
export function isLoginRequiredError(err) {
    if (!err) {
        return false;
    }
    const name = (err.data && err.data.name) || err.exceptionName;
    return name === SESSION_EXPIRED || err.code === 100;
}

/**
 * What to tell about a failed request.  ``text`` is for everybody and never
 * holds technical terms; ``detail`` helps the person who edits the page.
 *
 * @param {Error} err
 * @returns {{text: string, detail: string}}
 */
export function describeError(err) {
    const name = (err && err.data && err.data.name) || "";
    if (name === "odoo.exceptions.AccessError") {
        return {
            text: _t("You do not have access to this data."),
            detail: _t("An administrator can give you the access rights to the model of this block."),
        };
    }
    if (err && err.url && !err.data) {  // ConnectionLostError
        return {
            text: _t("The data could not be loaded. Check your connection and reload the page."),
            detail: "",
        };
    }
    const isExplained = ["odoo.exceptions.UserError", "odoo.exceptions.ValidationError"].includes(name);
    return {
        text: _t("This content cannot be shown right now."),
        detail: (isExplained && err.data.message)
            || _t("The server sent no usable answer. Check the settings of this block; the cause is in the server log."),
    };
}

/**
 * Why there is nothing to show (``empty`` of the data routes).
 *
 * @param {string} reason
 * @returns {{text: string, detail: string}}
 */
export function describeEmpty(reason) {
    switch (reason) {
        case "no_instance":
            return {
                text: _t("No Home Assistant is connected yet."),
                detail: _t("Add a Home Assistant instance in the Home Assistant app of Odoo."),
            };
        case "no_entity_group":
            return {
                text: _t("No Home Assistant devices are shared with you yet. Ask your administrator for access."),
                detail: _t("Add the user to an entity group in the Home Assistant app of Odoo."),
            };
        case "no_module":
            return {
                text: _t("The app that provides this data is not installed."),
                detail: _t("Install the app in Odoo (for Home Assistant: odoo_ha_addon), or choose another model."),
            };
        default:
            return {
                text: _t("There is no data to show yet."),
                detail: _t("No record matches the model and the filter of this block, or the field has no values."),
            };
    }
}

/**
 * Sentence for data that may be old (``stale`` of the data routes).
 *
 * @param {{updated: string|false}|false} [stale]
 * @returns {string} empty while the data is current
 */
export function describeStale(stale) {
    if (!stale) {
        return "";
    }
    return stale.updated
        ? _t("Data may be outdated, last updated %s", stale.updated)
        : _t("Data may be outdated, the time of the last update is not known");
}

/**
 * Replace the content of ``el`` with a message, below the title of the block.
 * Built with DOM APIs only (no HTML parsing of any value).
 *
 * @param {HTMLElement} el
 * @param {Object} notice
 * @param {string} [notice.icon] e.g. 'fa-bar-chart'
 * @param {string} [notice.title]
 * @param {string} notice.text
 * @param {string} [notice.detail] only given in the website editor
 * @param {boolean} [notice.isError]
 * @returns {HTMLElement|undefined} the element of the message
 */
export function renderNotice(el, { icon, title, text, detail, isError }) {
    if (!el) {
        return;
    }
    const parts = [];
    const add = (tag, className, content) => {
        const node = document.createElement(tag);
        node.className = className;
        node.textContent = content;
        parts.push(node);
    };
    if (title) {
        add("h5", "fw-bold mb-3", title);
    }
    add("i", isError
        ? "fa fa-exclamation-triangle fa-2x mb-2 d-block"
        : `fa ${icon || "fa-info-circle"} fa-2x mb-2 d-block opacity-50`, "");
    add("div", "woow_notice_text", text);
    if (detail) {
        add("small", "woow_notice_detail d-block mt-1", detail);
    }
    const wrapper = document.createElement("div");
    wrapper.className = `woow_notice text-center py-4 ${isError ? "text-danger" : "text-muted"}`;
    wrapper.append(...parts);
    el.replaceChildren(wrapper);
    return wrapper;
}

/**
 * Replace the content of ``el`` with a muted sign-in notice.
 *
 * @param {HTMLElement} el
 * @param {string} iconClass e.g. 'fa-bar-chart'
 * @param {string} [title] title of the block
 */
export function renderLoginRequired(el, iconClass, title) {
    const wrapper = renderNotice(el, {
        icon: iconClass || "fa-lock",
        title,
        text: _t("Sign in to view this content."),
    });
    if (!wrapper) {
        return;
    }
    wrapper.classList.add("woow_login_required");
    const link = document.createElement("a");
    link.className = "small";
    const redirect = window.location.pathname + window.location.search;
    link.href = `/web/login?redirect=${encodeURIComponent(redirect)}`;
    link.textContent = _t("Sign in");
    wrapper.append(link);
}
