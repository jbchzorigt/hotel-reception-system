"""M1 — Postgres Row-Level Security actually confines rows to a tenant.

Skipped unless `RLS_TEST_DATABASE_URL` points at a Postgres database (RLS is a
Postgres feature; the default test DB is SQLite). The test builds a throwaway
table with the same `tenant_isolation` policy shape used by the migration and
FORCEs RLS so it applies even to the table owner, proving the policy mechanism
independent of role setup.
"""
from __future__ import annotations

import os
import uuid

import pytest
from sqlalchemy import create_engine, text

RLS_URL = os.getenv("RLS_TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not RLS_URL, reason="set RLS_TEST_DATABASE_URL to a Postgres DB to run RLS tests"
)


def test_tenant_guc_confines_raw_select():
    engine = create_engine(RLS_URL, future=True)
    tenant_a = uuid.uuid4()
    tenant_b = uuid.uuid4()
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE IF EXISTS rls_probe"))
        conn.execute(text(
            "CREATE TABLE rls_probe (id uuid PRIMARY KEY, tenant_id uuid NOT NULL)"
        ))
        conn.execute(text("ALTER TABLE rls_probe ENABLE ROW LEVEL SECURITY"))
        conn.execute(text("ALTER TABLE rls_probe FORCE ROW LEVEL SECURITY"))
        conn.execute(text(
            "CREATE POLICY tenant_isolation ON rls_probe "
            "USING (tenant_id = current_setting('app.tenant_id', true)::uuid)"
        ))

    try:
        # Seed two tenants' rows with the policy temporarily satisfied per insert.
        for tid in (tenant_a, tenant_b):
            with engine.begin() as conn:
                conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"),
                             {"t": str(tid)})
                conn.execute(text("INSERT INTO rls_probe VALUES (:i, :t)"),
                             {"i": str(uuid.uuid4()), "t": str(tid)})

        # With tenant A's GUC set, a raw SELECT (no app-level filter) sees only A.
        with engine.begin() as conn:
            conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"),
                         {"t": str(tenant_a)})
            rows = conn.execute(text("SELECT tenant_id FROM rls_probe")).scalars().all()
        assert rows == [tenant_a]

        # With no GUC set, the policy matches nothing (fails closed).
        with engine.begin() as conn:
            rows = conn.execute(text("SELECT tenant_id FROM rls_probe")).scalars().all()
        assert rows == []
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS rls_probe"))
        engine.dispose()
