// Check that the editor does not store a filter that the data routes refuse (no
// Odoo needed):
//   node tools/js_checks/filter_check.mjs woow_snippet_builder/static/src/snippets
// Exit 1 on any failure.
import fs from 'node:fs';
import path from 'node:path';

const dir = process.argv[2];
const read = (...file) => fs.readFileSync(path.join(dir, ...file), 'utf8')
  .replace(/^import .*$/mg, '').replace(/^export default .*$/mg, '').replace(/^export /mg, '');
let failures = 0;
const check = (ok, msg) => { console.log(`${ok ? 'OK  ' : 'FAIL'} ${msg}`); if (!ok) failures++; };

const OLD = "[('name','=','x')]";
const REFUSED = "[('name', 'not ilike', 'x')]";
const ACCEPTED = "[('name', 'ilike', 'x')]";
const asked = [];
let isOffline = false;
const rpc = async (route, params) => {
  if (isOffline) { throw new Error('Connection lost'); }
  asked.push([route, params.model_name]);
  return { problem: params.domain === REFUSED && 'In plain words' };
};
// The dialog of Odoo 18, without its template
class DomainSelectorDialog {
  constructor(props) { this.props = props; this.state = { domain: props.domain }; this.confirmButtonRef = { el: { disabled: false } }; }
  async onConfirm() { this.props.onConfirm(this.state.domain); this.props.close(); }
}
const odoo = { loader: { modules: new Map([
  ['@web/core/domain_selector_dialog/domain_selector_dialog', { DomainSelectorDialog }]]) } };
const mixin = new Function('_t', 'rpc', 'odoo', `${read('woow_snippet_options.js')}; return WoowBlockOptionMixin;`)((s) => s, rpc, odoo);

const make = (option) => {
  const block = { stored: 0, drawn: 0, notices: [], open: new Set(), dialog: null };
  const dataset = { modelName: 'ha.entity', domain: OLD };
  const self = Object.assign(Object.create(option), {
    $target: [{ dataset }], availableModels: [],
    bindService: () => ({ add: (text) => {
      block.notices.push(text);
      block.open.add(text);
      return () => block.open.delete(text);
    } }),
    _refreshPublicWidgets: async () => { block.drawn++; },
    async _super(previewMode, value, params) { dataset[params.attributeName] = value; block.stored++; },
    dialog: { add: (Dialog, props, { onClose }) => {
      block.dialog = new Dialog({ ...props, close: () => { block.dialog = null; onClose(); } });
    } },
  });
  return Object.assign(block, { self, dataset });
};

// ------------------------------------------------- "Choose Filter..." button
const block = make(mixin);
const closed = block.self.editFilter();
await null;
block.dialog.state.domain = REFUSED;
await block.dialog.onConfirm();
check(block.dialog && block.dataset.domain === OLD && block.drawn === 0, 'a refused filter is not stored, the dialog stays open');
check(block.notices.join() === 'In plain words', 'the designer reads why');
check(block.dialog && !block.dialog.confirmButtonRef.el.disabled, 'the filter can be confirmed again');
isOffline = true;
block.dialog.state.domain = ACCEPTED;
await block.dialog.onConfirm().catch(() => {});
check(block.dialog && !block.dialog.confirmButtonRef.el.disabled && block.dataset.domain === OLD,
  'without an answer of the server: nothing is stored, the filter can be confirmed again');
check(block.notices.length === 2 && block.notices[1].includes('Check your connection'), 'the designer reads that the check failed');
isOffline = false;
if (block.dialog) {
  block.dialog.state.domain = ACCEPTED;
  await block.dialog.onConfirm();
  await closed;
}
check(!block.dialog && block.dataset.domain === ACCEPTED && block.drawn === 1, 'an accepted filter is stored');
check(block.open.size === 0, 'the reason is not shown any more');
const discarded = make(mixin);
const left = discarded.self.editFilter();
await null;
discarded.dialog.state.domain = REFUSED;
await discarded.dialog.onConfirm();
check(discarded.open.size === 1, 'the reason is shown as long as the dialog is open');
discarded.dialog.props.close();
await left;
check(discarded.open.size === 0 && discarded.dataset.domain === OLD, 'the reason goes away with the dialog');
check(asked.length === 3 && asked.every(([route, model]) => route === '/woow_snippet/check_filter' && model === 'ha.entity'),
  'the server is asked for the model of the block');

// --------------------------------------------------------------- typed filter
for (const name of ['s_woow_stat', 's_woow_chart', 's_woow_data_table']) {
  let option;
  const options = { registry: {}, Class: { extend: (...parts) => { option = Object.assign({}, ...parts); return option; } } };
  new Function('options', 'rpc', '_t', 'clearRenderedContent', 'WoowBlockOptionMixin', read(name, 'options.js'))(
    options, rpc, (s) => s, () => {}, mixin);
  const typed = make(option);
  const type = (value, preview = false) => typed.self.selectDataAttribute(preview, value, { attributeName: 'domain' });
  await type(REFUSED);
  check(typed.dataset.domain === OLD && typed.notices.length === 1, `${name}: a refused typed filter is not stored`);
  await type(ACCEPTED);
  check(typed.dataset.domain === ACCEPTED && typed.drawn === 1 && !typed.open.size, `${name}: an accepted typed filter is stored`);
  await type('');
  check(typed.dataset.domain === '' && typed.notices.length === 1, `${name}: the filter can be removed`);
}
process.exit(failures ? 1 : 0);
