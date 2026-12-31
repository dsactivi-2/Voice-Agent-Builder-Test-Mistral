BEGIN;

CREATE SCHEMA voice_callback;
REVOKE ALL ON SCHEMA voice_callback FROM PUBLIC;
SET LOCAL search_path = voice_callback, pg_catalog;

CREATE TABLE call_leads (
    tenant_id text NOT NULL CHECK (regexp_like(tenant_id, '^[a-z0-9][a-z0-9-]{0,62}$')),
    call_id text NOT NULL CHECK (regexp_like(call_id, '^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$')),
    lead_id text NOT NULL CHECK (regexp_like(lead_id, '^[A-Za-z0-9][A-Za-z0-9_-]{0,127}$')),
    PRIMARY KEY (tenant_id, call_id),
    UNIQUE (tenant_id, call_id, lead_id)
);

CREATE TABLE requests (
    tenant_id text NOT NULL,
    call_id text NOT NULL,
    lead_id text NOT NULL,
    request_id text NOT NULL UNIQUE CHECK (regexp_like(request_id, '^[0-9a-f]{8}-[0-9a-f]{4}-[45][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')),
    requested_at timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, call_id),
    FOREIGN KEY (tenant_id, call_id, lead_id) REFERENCES call_leads (tenant_id, call_id, lead_id)
);

ALTER TABLE call_leads ENABLE ROW LEVEL SECURITY;
ALTER TABLE call_leads FORCE ROW LEVEL SECURITY;
ALTER TABLE requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE requests FORCE ROW LEVEL SECURITY;

CREATE POLICY assigned_leads ON call_leads FOR SELECT USING (tenant_id = session_user::text);
CREATE POLICY assigned_requests ON requests FOR SELECT USING (tenant_id = session_user::text);
CREATE POLICY new_requests ON requests FOR INSERT WITH CHECK (tenant_id = session_user::text);

COMMIT;
