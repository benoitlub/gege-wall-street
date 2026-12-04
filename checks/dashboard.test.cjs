const assert = require('node:assert/strict');
const fs = require('node:fs');
const test = require('node:test');
const vm = require('node:vm');

const html = fs.readFileSync('docs/index.html', 'utf8');
const scripts = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)];
const styles = [...html.matchAll(/<style\b[^>]*>([\s\S]*?)<\/style>/g)];

test('dashboard scripts parse and styles are present', () => {
  assert.ok(styles.length && styles.every(([, css]) => css.trim()));
  assert.ok(scripts.length);
  for (const [, js] of scripts) new vm.Script(js);
});

test('collection labels distinguish attempt, previous success and stale data', () => {
  const script = scripts.map(([, js]) => js).join('\n');
  const start = script.indexOf('function stampLabel');
  const end = script.indexOf('async function evolutionView', start);
  const context = vm.createContext({});
  vm.runInContext(script.slice(start, end), context);
  const collection = {version: 1, attempted_at: 30000, last_success_at: 20000};
  for (const [status, label] of Object.entries({
    failed: 'échec', partial: 'partielle', ok: 'réussie', unchanged: 'aucune nouvelle donnée',
  })) {
    const message = context.collectionLabel({collection: {...collection, status}});
    assert.ok(message.includes(label));
    assert.ok(message.includes(context.stampLabel(30000)));
    assert.ok(message.includes(context.stampLabel(20000)));
  }
  assert.match(context.collectionLabel({observed_at: 30000}), /inconnu/);
  assert.match(context.assetLabel({data_at: 20000, status: 'error'}, 20001), /indisponible/);
  assert.match(context.assetLabel({data_at: 20000, status: 'ok'}, 31000), /hors fenêtre/);
  assert.match(context.assetLabel({data_at: 20000, status: 'ok'}, 19000), /hors fenêtre/);
});
