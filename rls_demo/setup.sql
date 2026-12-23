-- Two customers share these tables. PostgreSQL, not the application, keeps them apart.
DROP SCHEMA IF EXISTS tenancy CASCADE;
CREATE SCHEMA tenancy;

CREATE TABLE tenancy.orders (
    tenant_id  uuid        NOT NULL,
    order_id   bigint      NOT NULL,
    status     text        NOT NULL,
    details    jsonb       NOT NULL DEFAULT '{}',
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id)
) PARTITION BY HASH (tenant_id);

CREATE TABLE tenancy.orders_p0 PARTITION OF tenancy.orders FOR VALUES WITH (MODULUS 4, REMAINDER 0);
CREATE TABLE tenancy.orders_p1 PARTITION OF tenancy.orders FOR VALUES WITH (MODULUS 4, REMAINDER 1);
CREATE TABLE tenancy.orders_p2 PARTITION OF tenancy.orders FOR VALUES WITH (MODULUS 4, REMAINDER 2);
CREATE TABLE tenancy.orders_p3 PARTITION OF tenancy.orders FOR VALUES WITH (MODULUS 4, REMAINDER 3);

CREATE INDEX ON tenancy.orders USING gin (details jsonb_path_ops);

ALTER TABLE tenancy.orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy.orders FORCE  ROW LEVEL SECURITY;  -- applies to the table owner too

-- With no tenant set, this compares to NULL and returns nothing: it fails closed.
CREATE POLICY tenant_isolation ON tenancy.orders
    USING      (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);

DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'ticks_demo_app') THEN
        CREATE ROLE ticks_demo_app NOLOGIN NOSUPERUSER NOBYPASSRLS;
    END IF;
END $$;

-- Grant on the parent only. Policies on a parent are NOT applied when a partition
-- is queried directly, so access to the partitions would bypass them.
GRANT USAGE ON SCHEMA tenancy TO ticks_demo_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON tenancy.orders TO ticks_demo_app;
