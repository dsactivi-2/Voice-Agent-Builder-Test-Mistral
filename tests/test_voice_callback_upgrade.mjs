import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { PGlite } from '@electric-sql/pglite';

const integrations = new URL('../integrations/', import.meta.url);
const read = (name) => readFileSync(new URL(name, integrations), 'utf8');
const install = read('n8n-rueckruf.sql');
const upgrade = read('n8n-rueckruf-upgrade.sql');
const queries = JSON.parse(read('n8n-rueckruf.json')).nodes
  .filter(node => node.type === 'n8n-nodes-base.postgres').map(node => node.parameters.query);
const v5 = '56a39869-e9e6-561a-a545-99817b3d4090'; // Worker-Kennung für praxis-a und call-bestand.
const legacy = "CHECK (regexp_like(request_id, '^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$'))";
const current = legacy.replace('-5[0-9a-f]', '-[45][0-9a-f]');
const standardName = 'requests_request_id_check';
const legacyName = 'Alte UUID-Regel';
const currentName = 'betreiber_uuid';
const plainName = 'requests_request_id_check_v5';
const arrayLikeName = '{Ruf,West}';
const renamedLegacy = `ADD CONSTRAINT "Alte UUID-Regel" ${legacy};
  COMMENT ON CONSTRAINT "Alte UUID-Regel" ON voice_callback.requests IS 'Betreiberkommentar'`;
const namedCurrent = `ADD CONSTRAINT betreiber_uuid ${current};
  COMMENT ON CONSTRAINT betreiber_uuid ON voice_callback.requests IS 'Betreiberkommentar'`;
const owner = 'RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION callback_owner';
const tenant = 'RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION "praxis-a"';

async function receipt(db, operation, call, key, expected) {
  const params = [operation, 'praxis-a', call, 'lead-17', key];
  await db.query(queries[0], params);
  assert.deepEqual((await db.query(queries[1], params)).rows, [{ status: expected, request_id: key }]);
}

async function catalog(db) {
  const rules = await db.query(`SELECT conname, oid, convalidated, pg_get_constraintdef(oid) AS definition,
      obj_description(oid, 'pg_constraint') AS annotation FROM pg_constraint
      WHERE conrelid = 'voice_callback.requests'::regclass ORDER BY conname`);
  const tables = await db.query(`SELECT relname, xmin::text, relrowsecurity, relforcerowsecurity FROM pg_class
      WHERE oid IN ('voice_callback.requests'::regclass, 'voice_callback.call_leads'::regclass) ORDER BY relname`);
  return { rules: rules.rows, tables: tables.rows };
}

async function repairInvalidHistory(db) {
  try {
    await assert.rejects(db.exec(upgrade), {
      code: '23514', message: /requests_request_id_check/, hint: /erneut/,
    });
  } finally {
    await db.exec('ROLLBACK');
  }
  const partial = await catalog(db);
  assert.ok(partial.tables.every(table => table.relforcerowsecurity));
  assert.equal(partial.rules.find(rule => rule.conname === standardName).convalidated, false);
  await db.exec(tenant);
  const oldRow = "SELECT request_id, requested_at FROM voice_callback.requests WHERE call_id = 'call-alt'";
  const { request_id, requested_at } = (await db.query(oldRow)).rows[0];
  assert.equal(request_id, 'alte-fehlkennung');
  await assert.rejects(db.exec(`INSERT INTO voice_callback.requests (tenant_id, call_id, lead_id, request_id)
    VALUES ('praxis-a', 'call-neu', 'lead-17', 'neue-fehlkennung')`), { code: '23514' });
  await db.exec('SET SESSION AUTHORIZATION postgres');
  const repaired = randomUUID();
  await db.query("UPDATE voice_callback.requests SET request_id=$1 WHERE call_id='call-alt'", [repaired]);
  assert.deepEqual((await db.query(oldRow)).rows, [{ request_id: repaired, requested_at }]);
  await db.exec(owner);
}

async function approve(db, names) {
  await db.query("SELECT set_config('voice_callback.legacy_uuid_constraints', ($1::text[])::text, false)", [names]);
}

async function rawApproval(db, value) {
  await db.query("SELECT set_config('voice_callback.legacy_uuid_constraints', $1, false)", [value]);
}

async function expectRollback(db, expectedMessage, expectedFields = {}) {
  const before = await catalog(db);
  await assert.rejects(db.exec(upgrade), { message: expectedMessage, ...expectedFields });
  await db.exec('ROLLBACK');
  assert.deepEqual(await catalog(db), before);
}

async function checkSingleNameSettings(db) {
  for (const value of ['', ' \t ', '{}', ` ${plainName} `, `${plainName},andere_regel`]) {
    await rawApproval(db, value);
    await expectRollback(db, /benötigt eine Freigabe/);
  }
  for (const value of ['{unvollständig', '[1:x]={name}', `{{${plainName}}}`,
    `{NULL,${plainName}}`, `{"",${plainName}}`, `{"  ",${plainName}}`]) {
    await rawApproval(db, value);
    await expectRollback(db, /Ungültiges Format/, {
      code: '22023', detail: /eindimensionales Textarray/,
      hint: "SET voice_callback.legacy_uuid_constraints = '{requests_request_id_check_v5}'",
    });
  }
}

test('Rückrufschema in PostgreSQL installieren und aktualisieren', async (t) => {
  const db = await PGlite.create();
  t.after(() => db.close());
  await db.exec(`CREATE ROLE callback_owner LOGIN NOSUPERUSER NOBYPASSRLS;
    CREATE ROLE "praxis-a" LOGIN NOSUPERUSER NOBYPASSRLS;
    GRANT CREATE ON DATABASE postgres TO callback_owner;`);
  // DDL-Ende liegt nach dem Scan und vor der Freigabe seiner Transaktionssperren.
  await db.exec(`CREATE TABLE public.callback_ddl (validated boolean, modes text[]);
    GRANT SELECT, INSERT, DELETE ON public.callback_ddl TO callback_owner;
    CREATE FUNCTION public.callback_locks() RETURNS event_trigger LANGUAGE plpgsql AS $$
    BEGIN
      INSERT INTO public.callback_ddl
      SELECT c.convalidated, ARRAY(SELECT mode FROM pg_locks WHERE relation=c.conrelid AND pid=pg_backend_pid() AND granted)
      FROM pg_constraint c JOIN pg_event_trigger_ddl_commands() d ON d.objid=c.conrelid AND d.classid='pg_class'::regclass
      WHERE c.conrelid=to_regclass('voice_callback.requests') AND c.conname='requests_request_id_check';
    END $$;
    CREATE EVENT TRIGGER callback_locks ON ddl_command_end WHEN TAG IN ('ALTER TABLE')
      EXECUTE FUNCTION public.callback_locks();`);

  const cases = [
    { name: 'Neuinstallation' },
    { name: 'Ursprüngliche Regel', previous: 'ADD CONSTRAINT requests_request_id_check ' + legacy, checkLocks: true },
    { name: 'Fehlende Regel bei gleichnamigen temporären Tabellen', previous: '', shadowTables: true, checkLocks: true },
    { name: 'Ungültiger Bestandsauftrag und Wiederaufnahme nach Korrektur', previous: '', invalidHistory: true,
      pending: [standardName] },
    { name: 'Umbenannte v5-Regel mit namentlicher Freigabe', previous: renamedLegacy,
      approvals: [legacyName], expected: [legacyName] },
    { name: 'Zwei umbenannte v5-Regeln mit getrennten Freigaben',
      previous: `ADD CONSTRAINT zweite_v5 ${legacy}, ${renamedLegacy}`,
      approvals: [legacyName, 'zweite_v5'], expected: [legacyName, 'zweite_v5'] },
    { name: 'Einzelner Regelname über SET', previous: `ADD CONSTRAINT ${plainName} ${legacy}`,
      approvals: [plainName], expected: [plainName], approvalSql: "SET voice_callback.legacy_uuid_constraints = 'requests_request_id_check_v5'" },
    { name: 'Einzelname mit Komma und Anführungszeichen', previous: `ADD CONSTRAINT "Team ""Ruf"", West" ${legacy}`,
      approvals: ['Team "Ruf", West'], expected: ['Team "Ruf", West'],
      approvalSql: `SET voice_callback.legacy_uuid_constraints = 'Team "Ruf", West'` },
    { name: 'Listenähnlicher Name als einzelnes Arrayelement', previous: `ADD CONSTRAINT "{Ruf,West}" ${legacy}`,
      approvals: [arrayLikeName], expected: [arrayLikeName] },
    { name: 'Eigene gleichwertige UUID-Regel', previous: namedCurrent, expected: [currentName], preserve: [currentName] },
    { name: 'Vorhandene ungeprüfte v4/v5-Regel mit Kommentar', previous: namedCurrent.replace(';', ' NOT VALID;'),
      expected: [currentName], pending: [currentName] },
    { name: 'Freigegebene umbenannte v5-Regel mit ausstehender Bestandsprüfung',
      previous: renamedLegacy.replace(';', ' NOT VALID;'), approvals: [legacyName], expected: [legacyName] },
    { name: 'Doppelte gleichwertige UUID-Regel', previous: `ADD CONSTRAINT ${standardName} ${current}, ${namedCurrent}`,
      expected: [standardName, currentName], preserve: [standardName, currentName] },
    { name: 'Ursprüngliche v5-Regel neben gleichwertiger Betreiberregel',
      previous: `ADD CONSTRAINT ${standardName} ${legacy}, ${namedCurrent}`,
      expected: [standardName, currentName], preserve: [currentName] },
    { name: 'Eigene UUID-Regel', previous: 'ADD CONSTRAINT eigene_uuid CHECK (length(request_id) = 36)', unknown: 'eigene_uuid' },
    { name: 'Belegter Standardname', previous: "ADD CONSTRAINT requests_request_id_check CHECK (lead_id <> '')", unknown: 'requests_request_id_check' },
  ];
  for (const { name, previous, unknown, shadowTables, approvalSql, approvals = [], expected = [standardName],
    preserve = [], pending = [], invalidHistory, checkLocks } of cases) {
    await t.test(name, async (scenario) => {
      await db.exec(owner);
      await approve(db, []);
      await db.exec('DROP SCHEMA IF EXISTS voice_callback CASCADE');
      await db.exec(install);
      await db.exec(`CREATE POLICY test_assignments ON voice_callback.call_leads FOR INSERT TO callback_owner
          WITH CHECK (tenant_id = 'praxis-a');
        INSERT INTO voice_callback.call_leads VALUES ('praxis-a','call-bestand','lead-17'), ('praxis-a','call-neu','lead-17');
        GRANT USAGE ON SCHEMA voice_callback TO "praxis-a";
        GRANT SELECT ON ALL TABLES IN SCHEMA voice_callback TO "praxis-a";
        GRANT INSERT (tenant_id, call_id, lead_id, request_id) ON voice_callback.requests TO "praxis-a";
        ALTER TABLE voice_callback.requests ADD CONSTRAINT eigener_anruf CHECK (call_id <> '');`);
      if (previous !== undefined) {
        await db.exec(`ALTER TABLE voice_callback.call_leads NO FORCE ROW LEVEL SECURITY;
          ALTER TABLE voice_callback.requests NO FORCE ROW LEVEL SECURITY;
          ALTER TABLE voice_callback.requests DROP CONSTRAINT requests_request_id_check;`);
        if (previous) await db.exec('ALTER TABLE voice_callback.requests ' + previous);
      }
      if (invalidHistory) {
        await db.exec(`INSERT INTO voice_callback.call_leads VALUES ('praxis-a', 'call-alt', 'lead-17');
          INSERT INTO voice_callback.requests (tenant_id, call_id, lead_id, request_id)
            VALUES ('praxis-a', 'call-alt', 'lead-17', 'alte-fehlkennung');`);
      }
      await db.exec(tenant);
      await receipt(db, 'request', 'call-bestand', v5, 'recorded');
      const oldRow = "SELECT * FROM voice_callback.requests WHERE call_id = 'call-bestand'";
      const saved = (await db.query(oldRow)).rows;
      await db.exec(owner);
      if (shadowTables) {
        await db.exec('CREATE TEMP TABLE call_leads (note text); CREATE TEMP TABLE requests (note text)');
        scenario.after(async () => {
          await db.exec(owner);
          await db.exec('DROP TABLE pg_temp.call_leads, pg_temp.requests');
        });
      }
      if (unknown) {
        await approve(db, [unknown]);
        await expectRollback(db, new RegExp(unknown));
        assert.equal((await db.query("SELECT row_security_active('voice_callback.requests') AS active")).rows[0].active, false);
      } else {
        if (previous !== undefined) {
          if (approvals.length) {
            await expectRollback(db, /benötigt eine Freigabe/);
            await approve(db, ['anderer_name', ...approvals.slice(1)]);
            await expectRollback(db, /benötigt eine Freigabe/);
            if (approvals[0] === plainName) await checkSingleNameSettings(db);
            if (approvals[0] === arrayLikeName) {
              await rawApproval(db, arrayLikeName);
              await expectRollback(db, /benötigt eine Freigabe/);
            }
            if (approvalSql) await db.exec(approvalSql);
            else await approve(db, approvals);
          } else {
            await rawApproval(db, '{irrelevant');
          }
          if (invalidHistory) await repairInvalidHistory(db);
          if (checkLocks) {
            const old = await catalog(db);
            await db.exec('BEGIN');
            await assert.rejects(db.exec(upgrade), { code: '2D000' });
            await db.exec('ROLLBACK');
            assert.deepEqual(await catalog(db), old);
            await db.exec('DELETE FROM public.callback_ddl');
          }
          const before = await catalog(db);
          await db.exec(upgrade);
          const installed = await catalog(db);
          if (checkLocks) {
            const locks = (await db.query('SELECT validated, modes FROM public.callback_ddl')).rows;
            assert.ok(locks.some(row => !row.validated && row.modes.includes('AccessExclusiveLock')));
            assert.ok(locks.some(row => row.validated && row.modes.includes('ShareUpdateExclusiveLock') &&
              !row.modes.includes('AccessExclusiveLock')));
          }
          assert.ok(installed.tables.every(table => table.relrowsecurity && table.relforcerowsecurity));
          if (shadowTables) {
            const temp = await db.query(`SELECT relforcerowsecurity FROM pg_class
              WHERE oid IN ('pg_temp.call_leads'::regclass, 'pg_temp.requests'::regclass)`);
            assert.deepEqual(temp.rows.map(row => row.relforcerowsecurity), [false, false]);
          }
          assert.deepEqual(installed.rules.filter(rule => preserve.includes(rule.conname)),
            before.rules.filter(rule => preserve.includes(rule.conname)));
          for (const rule of before.rules.filter(rule => approvals.includes(rule.conname))) {
            assert.equal(installed.rules.find(updated => updated.conname === rule.conname).annotation, rule.annotation);
          }
          for (const name of pending) {
            const original = before.rules.find(rule => rule.conname === name);
            const checked = installed.rules.find(rule => rule.conname === name);
            assert.equal(original.convalidated, false);
            assert.equal(checked.oid, original.oid);
            assert.equal(checked.annotation, original.annotation);
          }
          await rawApproval(db, '{{unbenutzt');
          await db.exec(upgrade);
          assert.deepEqual(await catalog(db), installed);
        }
        assert.equal((await db.query("SELECT row_security_active('voice_callback.requests') AS active")).rows[0].active, true);
        const checks = await db.query("SELECT conname, convalidated FROM pg_constraint WHERE conrelid='voice_callback.requests'::regclass AND contype='c' ORDER BY conname");
        assert.deepEqual(checks.rows.map(row => row.conname).sort(), ['eigener_anruf', ...expected].sort());
        assert.ok(checks.rows.every(row => row.convalidated));
        await db.exec(tenant);
        const v4 = randomUUID();
        await receipt(db, 'status', 'call-neu', v4, 'absent');
        await receipt(db, 'request', 'call-neu', v4, 'recorded');
        await receipt(db, 'request', 'call-neu', v4, 'recorded');
        await receipt(db, 'status', 'call-neu', v4, 'recorded');
        assert.equal((await db.query('SELECT count(*)::int AS n FROM voice_callback.requests')).rows[0].n, invalidHistory ? 3 : 2);
      }
      await db.exec(tenant);
      await receipt(db, 'status', 'call-bestand', v5, 'recorded');
      assert.deepEqual((await db.query(oldRow)).rows, saved);
    });
  }
});
