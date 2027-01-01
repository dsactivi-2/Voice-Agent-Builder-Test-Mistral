import assert from 'node:assert/strict';
import test from 'node:test';
import { createReportReader } from '../oberflaeche/report-reader.mjs';

function file(name, text) {
  return { name, size: Buffer.byteLength(text), text: async () => text };
}

function delayed(name) {
  let resolve;
  let reject;
  const pending = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { file: { name, size: 64, text: () => pending }, resolve, reject };
}

function slot() {
  const read = createReportReader();
  const state = { report: null, error: '' };
  return {
    state,
    select: file => read(file, (report, error) => Object.assign(state, { report, error })),
  };
}

test('liest 12.000 Ebenen und bewahrt benachbarte Berichtsfelder in Quellreihenfolge', async () => {
  const depth = 12000;
  const report = '{"anfang":1,"tief":' + '['.repeat(depth) + 'false' + ']'.repeat(depth) + ',"ende":[]}';
  const input = slot();
  await input.select(file('tief.json', report));
  assert.equal(input.state.error, '');
  assert.deepEqual(Object.entries(input.state.report.data), [
    ['$.anfang', '1'], ['$.tief' + '[0]'.repeat(depth), 'false'], ['$.ende', '[]'],
  ]);
});

test('neuere Auswahl bleibt bei verspätetem Erfolg und Lesefehler erhalten', async () => {
  const input = slot();
  const old = delayed('alt.json');
  const bad = delayed('fehler.json');
  const first = input.select(old.file);
  const second = input.select(bad.file);
  await input.select(file('neu.json', '{"wert":"neu"}'));
  old.resolve('{"wert":"alt"}');
  bad.reject(new Error('Lesefehler'));
  await Promise.all([first, second]);
  assert.deepEqual(input.state, { report: { name: 'neu.json', data: { '$.wert': '"neu"' } }, error: '' });
});

test('Fehler, gleichzeitig geladene Dateien und geleerte Auswahl betreffen jeweils nur ihr Feld', async () => {
  const left = slot();
  const right = slot();
  const old = delayed('alt.json');
  const other = delayed('rechts.json');
  const first = left.select(old.file);
  const second = right.select(other.file);
  await left.select(file('defekt.json', '{'));
  other.resolve('[2]');
  old.resolve('[1]');
  await Promise.all([first, second]);
  assert.deepEqual(left.state, { report: null, error: 'Die Datei enthält ungültiges JSON.' });
  assert.deepEqual(right.state.report, { name: 'rechts.json', data: { '$[0]': '2' } });
  const cleared = delayed('abgebrochen.json');
  const third = left.select(cleared.file);
  await left.select(undefined);
  cleared.resolve('[3]');
  await third;
  assert.deepEqual(left.state, { report: null, error: '' });
});

test('bestätigt Eingabegrenzen vor dem Vergleich', async () => {
  const input = slot();
  await input.select({ name: 'gross.json', size: 1024 * 1024 + 1 });
  assert.deepEqual(input.state, { report: null, error: 'Die Datei darf höchstens 1 MiB groß sein.' });
  await input.select(file('einzelwert.json', 'null'));
  assert.deepEqual(input.state, { report: null, error: 'Ein Bericht muss ein JSON-Objekt oder eine Liste sein.' });
});
