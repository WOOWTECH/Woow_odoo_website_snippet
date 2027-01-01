// Check that the Stat Card / Chart / Data Table widgets fail gracefully for
// anonymous visitors now that their data routes are auth='user' (no Odoo
// needed):
//   node tools/js_checks/login_required_check.mjs woow_snippet_builder/static/src/snippets
// For each widget: (1) an anonymous visitor (session.is_website_user) gets the
// sign-in notice and no RPC is sent; (2) a session-expired RPC error also
// renders the notice instead of the red error; (3) other errors render as an
// error: visitors read a plain sentence, the website editor also shows the
// explanation of the server; (4) an answer without data or in another format
// is explained; (5) the title of the block is always kept.  Exit 1 on any
// failure.
import fs from 'node:fs';
import path from 'node:path';

const dir = process.argv[2];
const strip = (src) => src
  .replace(/^import .*$/mg, '')
  .replace(/^export default .*$/mg, '')
  .replace(/^export /mg, '');

// Minimal DOM stub
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.className = ''; this.textContent = ''; this._html = ''; }
  get classList() { return { add: (c) => { this.className += ` ${c}`; } }; }
  append(...c) { this.children.push(...c); }
  querySelector() { return null; }
  replaceChildren(...c) { this.children = c; this._html = ''; }
  set innerHTML(v) { this._html = v; this.children = []; }
  get innerHTML() { return this._html; }
  get text() { return this.textContent + this.children.map((c) => c.text).join(' '); }
  get classes() { return [this.className, ...this.children.map((c) => c.classes)].join(' '); }
}
globalThis.document = { createElement: (t) => new El(t) };
globalThis.window = { location: { pathname: '/ha-dashboard', search: '?a=1' } };

const session = { is_website_user: true };
const accessSrc = strip(fs.readFileSync(path.join(dir, 'woow_snippet_access.js'), 'utf8'));
const _t = (s) => s;
const access = new Function('session', '_t',
  `${accessSrc}; return { describeEmpty, describeError, describeStale, isAnonymousVisitor, isLoginRequiredError, renderLoginRequired, renderNotice };`,
)(session, _t);

const rendering = new Function(`${strip(fs.readFileSync(path.join(dir, 'woow_snippet_content.js'), 'utf8'))}; return { clearRenderedContent, updateWidget };`)();

const widgets = {
  s_woow_stat: { content: '.woow_stat_content', ds: { title: 'My title', modelName: 'website.page' } },
  s_woow_chart: { content: '.woow_chart_content', ds: { title: 'My title', modelName: 'website.page', labelField: 'url', valueField: 'id' } },
  s_woow_data_table: { content: '.woow_data_table_content', ds: { title: 'My title', modelName: 'website.page', fieldNames: 'url' } },
};

let failures = 0;
const check = (ok, msg) => { console.log(`${ok ? 'OK  ' : 'FAIL'} ${msg}`); if (!ok) failures++; };

for (const [name, conf] of Object.entries(widgets)) {
  const src = strip(fs.readFileSync(path.join(dir, name, '000.js'), 'utf8'));
  let captured;
  const publicWidget = { registry: {}, Widget: { extend(o) { captured = o; return o; } } };
  let calls = 0;
  let rpcImpl = async () => { calls++; return {}; };
  const rpc = (...a) => rpcImpl(...a);
  new Function('publicWidget', 'rpc', 'loadJS', '_t', ...Object.keys(access), ...Object.keys(rendering), 'displayTitle', src)(
    publicWidget, rpc, async () => {}, _t, ...Object.values(access), ...Object.values(rendering), (ds) => ds.title || '');

  const make = (editableMode = false) => {
    const content = new El('div');
    const self = Object.assign(Object.create(captured), {
      el: { dataset: { ...conf.ds }, querySelector: (s) => (s === conf.content ? content : null) },
      isDestroyed: () => false, editableMode,
      _currentOffset: 0, _sortField: '', _sortOrder: 'asc', _searchTerm: '',
    });
    return { self, content };
  };

  // (1) anonymous visitor: notice, no RPC
  session.is_website_user = true;
  calls = 0;
  let { self, content } = make();
  await self._loadAndRender();
  check(calls === 0, `${name}: no RPC for anonymous visitor`);
  check(content.classes.includes('woow_login_required') && content.text.includes('Sign in'),
    `${name}: sign-in notice for anonymous visitor`);
  check(content.text.includes('My title'), `${name}: title kept in the sign-in notice`);

  // (2) logged in but the session expired meanwhile
  session.is_website_user = false;
  rpcImpl = async () => { calls++; const e = new Error('Odoo Session Expired'); e.code = 100; e.data = { name: 'odoo.http.SessionExpiredException' }; throw e; };
  ({ self, content } = make());
  await self._loadAndRender();
  check(content.classes.includes('woow_login_required') && !content.innerHTML.includes('text-danger'),
    `${name}: session-expired error renders the sign-in notice`);

  // (3) other errors keep the regular error rendering
  rpcImpl = async () => { const e = new Error('Model not allowed'); e.code = 200; e.data = { name: 'odoo.exceptions.UserError', message: e.message }; throw e; };
  ({ self, content } = make(true));
  await self._loadAndRender();
  check(!content.classes.includes('woow_login_required')
    && (content.innerHTML.includes('Model not allowed') || content.text.includes('Model not allowed')),
    `${name}: other errors still shown as errors`);
  ({ self, content } = make());
  await self._loadAndRender();
  check(content.classes.includes('text-danger') && content.text.includes('My title')
    && content.text.includes('cannot be shown right now') && !content.text.includes('Model not allowed'),
    `${name}: visitors read a plain sentence below the title`);

  // (4) answers the widget cannot draw
  for (const answer of [null, {}, { columns: null, labels: null }]) {
    rpcImpl = async () => answer;
    ({ self, content } = make());
    await self._loadAndRender();
    check(content.text.includes('cannot be shown right now'),
      `${name}: answer ${JSON.stringify(answer)} is an error, not an empty block`);
  }
  // no data (a stat card counts: it shows the zero, see below)
  rpcImpl = async () => ({ value: 0, labels: [], datasets: [], columns: [{ name: 'url', string: 'Url' }], rows: [], empty: 'no_entity_group' });
  ({ self, content } = make());
  await self._loadAndRender();
  check((content.text + content.innerHTML).includes('devices are shared with you')
    && !(content.text + content.innerHTML).includes('entity group'),
    `${name}: an empty result is explained`);
  ({ self, content } = make(true));
  await self._loadAndRender();
  check((content.text + content.innerHTML).includes('entity group'),
    `${name}: the website editor says what to do about it`);
}

// the app of the model is not installed: said to everybody, in all blocks
for (const [name, conf] of Object.entries(widgets)) {
  let captured;
  const publicWidget = { registry: {}, Widget: { extend(o) { captured = o; return o; } } };
  let calls = 0;
  new Function('publicWidget', 'rpc', 'loadJS', '_t', ...Object.keys(access), ...Object.keys(rendering), 'displayTitle',
    strip(fs.readFileSync(path.join(dir, name, '000.js'), 'utf8')))(
    publicWidget, async () => { calls++; return { empty: 'no_module' }; }, async () => {}, _t,
    ...Object.values(access), ...Object.values(rendering), (ds) => ds.title || '');
  const draw = async (dataset, editableMode) => {
    const content = new El('div');
    await Object.assign(Object.create(captured), {
      el: { dataset: { ...conf.ds, ...dataset }, querySelector: (s) => (s === conf.content ? content : null) },
      isDestroyed: () => false, editableMode,
    })._loadAndRender();
    return content.text;
  };
  const text = await draw({}, false);
  check(text.includes('app that provides this data is not installed') && !text.includes('odoo_ha_addon')
    && !text.includes('cannot be shown right now'), `${name}: the app is not installed`);
  check((await draw({}, true)).includes('odoo_ha_addon'), `${name}: the website editor names the app`);
  if (name === 's_woow_stat') {
    calls = 0;
    for (const operation of ['sum', 'avg', 'min', 'max', 'count_distinct']) {
      check((await draw({ operation }, true)).includes('Choose the field')
        && (await draw({ operation }, false)).includes('not been set up yet'), `${name}: ${operation} without a field`);
    }
    check(calls === 0, `${name}: no number is asked for without a field`);
    await draw({ operation: 'sum', statField: 'x' }, false); await draw({ operation: 'count' }, false); await draw({}, false);
    check(calls === 3, `${name}: a field is not needed to count`);
  }
}

// data that may be old
check(access.describeStale(false) === '' && access.describeStale(undefined) === '',
  'describeStale: nothing while the data is current');
check(access.describeStale({ updated: '01/02/2027 04:30:00' }).startsWith('Data may be outdated, last updated')
  && access.describeStale({ updated: false }).includes('not known'), 'describeStale: may be outdated');

// (5) refused requests: the server's explanation is for the editor only, and
// core's generic text or the address of a route for nobody
const serverError = (name, message) => Object.assign(new Error('Odoo Server Error'), { data: { name, message } });
const describe = (err) => Object.values(access.describeError(err)).join(' ');
check(access.describeError(serverError('odoo.exceptions.UserError', 'Field is not stored')).detail === 'Field is not stored',
  'describeError: explanation of a refused configuration');
check(!access.describeError(serverError('odoo.exceptions.UserError', 'Field is not stored')).text.includes('Field'),
  'describeError: no explanation for visitors');
check(describe(serverError('odoo.exceptions.AccessError', 'internal details')).startsWith('You do not have access to this data.')
  && !describe(serverError('odoo.exceptions.AccessError', 'internal details')).includes('internal'),
  'describeError: no details for missing access rights');
check(!/internal|Odoo Server Error/.test(describe(serverError('builtins.ValueError', 'internal details'))),
  'describeError: no details for an unexpected failure');
const lost = Object.assign(new Error('Connection to "/woow_snippet/stat" could not be established'), { url: '/woow_snippet/stat' });
check(describe(lost).includes('Check your connection') && !describe(lost).includes('woow_snippet'),
  'describeError: a lost connection in plain words');
process.exit(failures ? 1 : 0);
