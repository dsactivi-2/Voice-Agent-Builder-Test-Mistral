import { reportRows } from './report-rows.mjs';

export function createReportReader() {
  let selection = 0;
  return async function read(file, publish) {
    const request = ++selection;
    publish(null, '');
    if (!file) return;
    try {
      if (file.size > 1024 * 1024) throw new Error('Die Datei darf höchstens 1 MiB groß sein.');
      const text = await file.text();
      if (request !== selection) return;
      const value = JSON.parse(text);
      if (value === null || typeof value !== 'object') {
        throw new Error('Ein Bericht muss ein JSON-Objekt oder eine Liste sein.');
      }
      publish({ name: file.name, data: Object.fromEntries(reportRows(value)) }, '');
    } catch (error) {
      if (request === selection) {
        publish(null, error instanceof SyntaxError ? 'Die Datei enthält ungültiges JSON.' : error.message);
      }
    }
  };
}
