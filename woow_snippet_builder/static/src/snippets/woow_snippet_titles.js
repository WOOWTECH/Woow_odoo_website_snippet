/** @odoo-module */
import { _t } from "@web/core/l10n/translation";

/**
 * Titles of the widgets shipped with the /ha-dashboard page.  The page stores
 * them in ``data-title`` attributes, which Odoo does not translate, so they
 * are translated when the widget is displayed.
 */
const SHIPPED_TITLES = {
    "HA Instances": _t("HA Instances"),
    "Total Devices": _t("Total Devices"),
    "Total Entities": _t("Total Entities"),
    "Total Areas": _t("Total Areas"),
    "History Records": _t("History Records"),
    "Entity Groups": _t("Entity Groups"),
    "Labels": _t("Labels"),
    "Devices by Area": _t("Devices by Area"),
    "Devices by Manufacturer": _t("Devices by Manufacturer"),
    "Devices by Area (Bar)": _t("Devices by Area (Bar)"),
    "Devices by Manufacturer (Pie)": _t("Devices by Manufacturer (Pie)"),
    "Devices by Model (Doughnut)": _t("Devices by Model (Doughnut)"),
    "Devices by Manufacturer (H-Bar)": _t("Devices by Manufacturer (H-Bar)"),
    "Device List": _t("Device List"),
    "Entities by Domain": _t("Entities by Domain"),
    "Entities by Area": _t("Entities by Area"),
    "Entities per Device": _t("Entities per Device"),
    "Entities by Domain (Pie)": _t("Entities by Domain (Pie)"),
    "Entities by Area (Bar)": _t("Entities by Area (Bar)"),
    "Entity Domain Distribution (Doughnut)": _t("Entity Domain Distribution (Doughnut)"),
    "Entity Domain Radar": _t("Entity Domain Radar"),
    "Entity Domain (Polar Area)": _t("Entity Domain (Polar Area)"),
    "Entity List": _t("Entity List"),
    "Sensor Entities": _t("Sensor Entities"),
    "Total Entities across Areas": _t("Total Entities across Areas"),
    "Avg Entities per Area": _t("Avg Entities per Area"),
    "Entities per Area (Bar)": _t("Entities per Area (Bar)"),
    "Entities per Area (H-Bar)": _t("Entities per Area (H-Bar)"),
    "Area List": _t("Area List"),
    "Avg Numeric State": _t("Avg Numeric State"),
    "Max Numeric State": _t("Max Numeric State"),
    "Min Numeric State": _t("Min Numeric State"),
    "History by Domain": _t("History by Domain"),
    "History by State": _t("History by State"),
    "Avg State by Domain": _t("Avg State by Domain"),
    "History Count by Domain (Bar)": _t("History Count by Domain (Bar)"),
    "History by State (Pie)": _t("History by State (Pie)"),
    "History Domain Distribution (Doughnut)": _t("History Domain Distribution (Doughnut)"),
    "History Trend (Line)": _t("History Trend (Line)"),
    "History Domain x State (Stacked)": _t("History Domain x State (Stacked)"),
    "History Records (Full)": _t("History Records (Full)"),
    "Sensor History": _t("Sensor History"),
    "Switch History": _t("Switch History"),
    "Light History": _t("Light History"),
    "Total Grouped Entities": _t("Total Grouped Entities"),
    "Avg Entities per Group": _t("Avg Entities per Group"),
    "Entities per Group (Bar)": _t("Entities per Group (Bar)"),
    "Group Distribution (Pie)": _t("Group Distribution (Pie)"),
    "Entity Group List": _t("Entity Group List"),
    "Labeled Devices": _t("Labeled Devices"),
    "Labeled Entities": _t("Labeled Entities"),
    "Labeled Areas": _t("Labeled Areas"),
    "Devices per Label (Bar)": _t("Devices per Label (Bar)"),
    "Entities per Label (Pie)": _t("Entities per Label (Pie)"),
    "Label List": _t("Label List"),
    "Instance Area Count": _t("Instance Area Count"),
    "Instance Entity Count": _t("Instance Entity Count"),
    "HA Instance List": _t("HA Instance List"),
};

/**
 * Title of a widget in the visitor's language.  Only the untouched titles of
 * the shipped Home Assistant widgets are translated: a title typed in the
 * website editor is displayed as it was typed.
 *
 * @param {DOMStringMap} dataset of the snippet element
 * @returns {string}
 */
export function displayTitle(dataset) {
    const title = dataset.title || "";
    if ((dataset.modelName || "").startsWith("ha.") && Object.hasOwn(SHIPPED_TITLES, title)) {
        return String(SHIPPED_TITLES[title]);
    }
    return title;
}
