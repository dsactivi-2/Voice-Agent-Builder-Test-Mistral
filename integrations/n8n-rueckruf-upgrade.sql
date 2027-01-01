-- Aktualisiert das Rückrufschema aus Builder 1.2.0 und 1.3.0.
-- Als eigenen SQL-Aufruf ausführen. Der COMMIT vor dem Bestandsscan gibt die DDL-Sperren frei.
DO $upgrade$
DECLARE
    uuid_pattern CONSTANT text := '^[0-9a-f]{8}-[0-9a-f]{4}-[45][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$';
    uuid_check CONSTANT text := pg_catalog.format('CHECK (regexp_like(request_id, %L::text))', uuid_pattern);
    legacy_check CONSTANT text := pg_catalog.replace(uuid_check, '[45]', '5');
    approval_setting text;
    approved_legacy_names text[];
    current_check_installed boolean := false;
    pending_checks oid[];
    pending_oid oid;
    candidate record;
BEGIN
    SET LOCAL search_path = pg_catalog, pg_temp;
    LOCK TABLE voice_callback.call_leads, voice_callback.requests IN SHARE UPDATE EXCLUSIVE MODE;
    IF NOT (SELECT relforcerowsecurity FROM pg_class WHERE oid = 'voice_callback.call_leads'::regclass) THEN
        ALTER TABLE voice_callback.call_leads FORCE ROW LEVEL SECURITY;
    END IF;
    IF NOT (SELECT relforcerowsecurity FROM pg_class WHERE oid = 'voice_callback.requests'::regclass) THEN
        ALTER TABLE voice_callback.requests FORCE ROW LEVEL SECURITY;
    END IF;

    FOR candidate IN
        SELECT c.conname, pg_get_constraintdef(c.oid) AS definition,
               obj_description(c.oid, 'pg_constraint') AS annotation
        FROM pg_constraint AS c
        JOIN pg_attribute AS a ON a.attrelid = c.conrelid AND a.attname = 'request_id'
        WHERE c.conrelid = 'voice_callback.requests'::regclass
          AND (c.conname = 'requests_request_id_check' OR (c.contype = 'c' AND a.attnum = ANY(c.conkey)))
    LOOP
        IF candidate.definition IN (uuid_check, uuid_check || ' NOT VALID') THEN
            current_check_installed := true;
        ELSIF candidate.definition IN (legacy_check, legacy_check || ' NOT VALID') THEN
            IF candidate.conname <> 'requests_request_id_check' THEN
                IF approved_legacy_names IS NULL THEN
                    approval_setting := current_setting('voice_callback.legacy_uuid_constraints', true);
                    BEGIN
                        approved_legacy_names := CASE
                            WHEN left(regexp_replace(approval_setting, '^[[:space:]]+', ''), 1) IN ('{', '[')
                                THEN approval_setting::text[]
                            WHEN approval_setting ~ '[^[:space:]]' THEN ARRAY[approval_setting]
                            ELSE ARRAY[]::text[]
                        END;
                        IF array_ndims(approved_legacy_names) > 1 OR EXISTS (
                            SELECT FROM unnest(approved_legacy_names) AS item(name)
                            WHERE name IS NULL OR name !~ '[^[:space:]]'
                        ) THEN
                            RAISE invalid_parameter_value;
                        END IF;
                    EXCEPTION WHEN data_exception THEN
                        RAISE EXCEPTION 'Ungültiges Format für voice_callback.legacy_uuid_constraints'
                            USING ERRCODE = '22023',
                                  DETAIL = 'Erwartet wird ein exakter Regelname oder ein eindimensionales Textarray ohne NULL oder leere Namen.',
                                  HINT = format('SET voice_callback.legacy_uuid_constraints = %L', ARRAY[candidate.conname::text]);
                    END;
                END IF;
                IF array_position(approved_legacy_names, candidate.conname::text) IS NULL THEN
                    RAISE EXCEPTION 'UUIDv5-Regel % auf voice_callback.requests benötigt eine Freigabe', candidate.conname
                        USING DETAIL = candidate.definition,
                              HINT = format('SET voice_callback.legacy_uuid_constraints = %L', ARRAY[candidate.conname::text]);
                END IF;
            END IF;
            EXECUTE format('ALTER TABLE voice_callback.requests DROP CONSTRAINT IF EXISTS %1$I, ADD CONSTRAINT %1$I %2$s NOT VALID',
                           candidate.conname, uuid_check);
            IF candidate.annotation IS NOT NULL THEN
                EXECUTE format('COMMENT ON CONSTRAINT %I ON voice_callback.requests IS %L', candidate.conname, candidate.annotation);
            END IF;
            current_check_installed := true;
        ELSE
            RAISE EXCEPTION 'Unbekannte Tabellenregel % auf voice_callback.requests', candidate.conname
                USING DETAIL = candidate.definition,
                      HINT = 'Gleiche die Betreiberregel vor dem Upgrade mit der UUIDv4/v5-Prüfung ab.';
        END IF;
    END LOOP;
    IF NOT current_check_installed THEN
        EXECUTE format('ALTER TABLE voice_callback.requests ADD CONSTRAINT requests_request_id_check %s NOT VALID', uuid_check);
    END IF;

    SELECT array_agg(c.oid) INTO pending_checks FROM pg_constraint AS c
    WHERE c.conrelid = 'voice_callback.requests'::regclass AND NOT c.convalidated
      AND pg_get_constraintdef(c.oid) = uuid_check || ' NOT VALID';
    COMMIT;
    IF pending_checks IS NULL THEN RETURN; END IF;

    SET LOCAL search_path = pg_catalog, pg_temp;
    LOCK TABLE voice_callback.requests IN SHARE UPDATE EXCLUSIVE MODE;
    FOREACH pending_oid IN ARRAY pending_checks LOOP
        SELECT c.conname, c.convalidated INTO candidate FROM pg_constraint AS c
        WHERE c.oid = pending_oid AND c.conrelid = 'voice_callback.requests'::regclass
          AND pg_get_constraintdef(c.oid) IN (uuid_check, uuid_check || ' NOT VALID');
        IF NOT FOUND THEN
            RAISE EXCEPTION 'UUID-Regel auf voice_callback.requests zwischen den Upgrade-Schritten geändert'
                USING HINT = 'Prüfe die Tabellenregeln und führe das Upgrade erneut aus.';
        END IF;
        IF NOT candidate.convalidated THEN
            BEGIN
                EXECUTE format('ALTER TABLE voice_callback.requests VALIDATE CONSTRAINT %I', candidate.conname);
            EXCEPTION WHEN check_violation THEN
                RAISE EXCEPTION 'Bestandskennung verletzt die UUID-Regel % auf voice_callback.requests', candidate.conname
                    USING ERRCODE = '23514', DETAIL = SQLERRM,
                          HINT = 'Prüfe und korrigiere die betroffenen Bestandskennungen. Führe das Upgrade anschließend erneut aus.';
            END;
        END IF;
    END LOOP;
END
$upgrade$;
