// Regression check for the Stat Card XSS fix (no Odoo needed):
//   node tools/js_checks/stat_escape_check.mjs woow_snippet_builder/static/src/snippets/s_woow_stat/000.js
// Renders a stat card whose title, group-by label and time of the last update
// are an HTML payload, with stubbed Odoo imports and fails (exit 1) when the payload reaches innerHTML
// unescaped.
import fs from 'node:fs';
import path from 'node:path';
const src = fs.readFileSync(process.argv[2], 'utf8')
  .replace(/^import .*$/mg, '')
  .replace('export default publicWidget.registry.s_woow_stat;', '');
let captured;
const publicWidget = { registry: {}, Widget: { extend(o) { captured = o; return o; } } };
const rpc = async () => {};
let notice;
new Function('publicWidget', 'rpc', '_t', 'displayTitle', 'describeError', 'describeStale', 'renderNotice', src)(
  publicWidget, rpc, (s) => s, (ds) => ds.title, (err) => ({ text: err.message, detail: err.message }),
  (stale) => stale && stale.updated,
  (target, values) => { notice = values; });
const payload = '<img src=x onerror=alert(1)>';
const el = { innerHTML: '' };
const self = Object.assign(Object.create(captured), {
  el: { dataset: { title: payload, operation: 'count', modelName: 'x' },
        querySelector: () => el },
});
self._renderStat({ value: 3, sub_type: 'default', breakdown: [{ label: payload, value: 1 }], stale: { updated: payload } });
const escaped = payload.replace(/</g, '&lt;').replace(/>/g, '&gt;');
// title, group and the time of data that may be outdated
const bad = el.innerHTML.includes('<img') || el.innerHTML.split(escaped).length !== 4;
console.log(bad ? 'VULNERABLE: raw <img> in innerHTML' : 'SAFE: payload escaped');
self._renderError({ message: payload });
// Messages are drawn by renderNotice, with DOM APIs only
const access = fs.readFileSync(new URL('../woow_snippet_access.js', `file://${path.resolve(process.argv[2])}`), 'utf8');
const badError = el.innerHTML.includes('<img') || notice.text !== payload || /innerHTML|insertAdjacentHTML/.test(access);
console.log(badError ? 'VULNERABLE: error message not escaped' : 'SAFE: error escaped');
process.exit(bad || badError ? 1 : 0);
