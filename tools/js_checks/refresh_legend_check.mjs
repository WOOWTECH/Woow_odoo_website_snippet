// Check the automatic updates and the legend of the widgets (no Odoo needed):
//   node tools/js_checks/refresh_legend_check.mjs woow_snippet_builder/static/src/snippets
// Exit 1 on any failure.
import fs from 'node:fs';
import path from 'node:path';

const dir = process.argv[2];
const read = (...file) => fs.readFileSync(path.join(dir, ...file), 'utf8')
  .replace(/^import .*$/mg, '').replace(/^export default .*$/mg, '').replace(/^export /mg, '');
let failures = 0;
const check = (ok, msg) => { console.log(`${ok ? 'OK  ' : 'FAIL'} ${msg}`); if (!ok) failures++; };

// ---------------------------------------------------------------- updates
const timers = new Map();
const page = { hidden: false, activeElement: null };
const clock = { time: 1e12, now: () => clock.time };
const names = ['setInterval', 'clearInterval', 'document', 'window', 'Date'];
const { startAutoRefresh } = new Function(...names, `${read('woow_snippet_content.js')}; return { startAutoRefresh };`)(
  (run, ms) => { timers.set(timers.size + 1, { run, ms }); return timers.size; },
  (id) => timers.delete(id), page, { innerHeight: 800 }, clock);

const make = (refreshInterval, values = {}) => {
  timers.clear();
  const state = { rect: { top: 10, bottom: 90 }, login: false, calls: 0 };
  const el = {
    dataset: { refreshInterval }, getBoundingClientRect: () => state.rect,
    listeners: new Set(),
    addEventListener: (type, run) => type === 'input' && el.listeners.add(run),
    removeEventListener: (type, run) => el.listeners.delete(run),
    contains: (other) => other === el, querySelector: () => (state.login ? {} : null),
  };
  state.el = el;
  state.stop = startAutoRefresh({ el, isDestroyed: () => false, ...values }, async () => {
    state.calls++;
    await state.pending;
  });
  state.tick = async () => { for (const timer of timers.values()) { await Promise.race([timer.run(), new Promise((r) => setTimeout(r, 5))]); } };
  return state;
};
const interval = (...args) => { make(...args); return [...timers.values()].map((timer) => timer.ms / 1000)[0]; };

check(interval('60') === 60, 'the chosen interval is used');
check(interval('5') === 30 && interval('10') === 30, 'blocks of older versions: at least 30 seconds');
check(interval('0') === undefined && interval('') === undefined && interval('x') === undefined, 'off');
check(interval('30', { editableMode: true }) === undefined, 'not in the website editor');
check(interval('30', { isDestroyed: () => true }) === undefined, 'not for a widget stopped while loading');

let block = make('30');
await block.tick();
check(block.calls === 1, 'the data is loaded again');
page.hidden = true; await block.tick();
check(block.calls === 1, 'paused in a hidden browser tab');
page.hidden = false; await block.tick();
check(block.calls === 2, 'continues when the tab is visible again');
for (const rect of [{ top: 900, bottom: 990 }, { top: -90, bottom: -10 }, { top: 0, bottom: 0 }]) {
  block.rect = rect; await block.tick();
}
check(block.calls === 2, 'paused while the block is out of view');
block.rect = { top: 10, bottom: 90 };
const type = () => block.el.listeners.forEach((run) => run());
page.activeElement = block.el; type(); await block.tick();
clock.time += 29000; await block.tick();
check(block.calls === 2, 'paused while somebody types in the block');
clock.time += 2000; await block.tick();
check(block.calls === 3, 'continues 30 seconds after the last input, also when the input keeps the focus');
page.activeElement = null; block.calls = 2;
block.login = true; await block.tick(); block.login = false;
check(block.calls === 2, 'paused once the visitor has to sign in');
let finish;
block.pending = new Promise((resolve) => { finish = resolve; });
await block.tick(); await block.tick();
check(block.calls === 3, 'one request at a time');
finish(); await new Promise((r) => setTimeout(r, 5)); await block.tick();
check(block.calls === 4, 'continues after a slow request');
block.stop();
check(timers.size === 0 && !block.el.listeners.size, 'the timer and the listener are removed');

for (const name of ['s_woow_stat', 's_woow_chart', 's_woow_data_table']) {
  let widget;
  let stopped = 0;
  const publicWidget = { registry: {}, Widget: { extend(o) { widget = o; return o; } } };
  new Function('publicWidget', 'startAutoRefresh', 'updateWidget', read(name, '000.js'))(
    publicWidget, (self, load) => { self.load = load; return () => { stopped++; }; }, () => {});
  let loads = 0;
  const self = Object.assign(Object.create(widget), { _super: () => {}, el: {}, _loadAndRender: async () => { loads++; } });
  await self.start();
  await self.load();
  self.destroy();
  check(loads === 2 && stopped === 1, `${name}: starts and stops the updates`);
}

// ----------------------------------------------------------------- legend
let chart;
const configs = [];
const canvas = { getContext: () => ({}) };
const registry = { registry: {}, Widget: { extend(o) { chart = o; return o; } } };
new Function('publicWidget', 'Chart', 'displayTitle', 'describeStale', read('s_woow_chart', '000.js'))(
  registry, class { constructor(ctx, config) { configs.push(config); } destroy() {} }, () => '', () => '');
const legend = (chartType, showLegend, series = 1) => {
  const container = { style: {}, querySelector: () => canvas };
  Object.assign(Object.create(chart), { el: { dataset: { showLegend }, querySelector: () => container } })._drawChart({
    chart_type: chartType, labels: ['a'], gauge_max: 100, datasets: Array(series).fill({ label: 'Count', data: [1] }),
  });
  return configs.at(-1).options.plugins.legend.display;
};
for (const type of ['bar', 'line', 'radar', 'bar_horizontal', 'bar_stacked', 'pie', 'doughnut', 'polarArea']) {
  check(legend(type, '1') === true && legend(type, '1', 2) === true, `${type}: legend shown, also for one series`);
  check(legend(type, '0') === false && legend(type, '0', 2) === false, `${type}: legend hidden`);
}
check(legend('bar', undefined) === false && legend('bar', undefined, 2) === true, 'without the setting: as before');
check(legend('gauge', '1') === false && legend('funnel', '1') === false, 'gauge and funnel have no legend');
process.exit(failures ? 1 : 0);
