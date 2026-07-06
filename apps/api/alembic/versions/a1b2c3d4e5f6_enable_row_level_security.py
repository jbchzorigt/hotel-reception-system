"""enable row-level security on tenant-scoped tables (M1, defense-in-depth)

Enables Postgres RLS with a `tenant_isolation` policy on every table that carries
a `tenant_id`. Each policy confines rows to the tenant named by the `app.tenant_id`
GUC, which the app sets per request from the authenticated user (see
`app.core.database.set_request_tenant`).

Notes:
- RLS is bypassed by superusers and table owners, so it only takes effect once the
  application connects as a NON-superuser, non-owner role. This migration is
  therefore safe to apply ahead of that role rollout.
- Postgres-only: on other backends (e.g. SQLite in tests) this is a no-op.
- `USING (current_setting(..., true))` uses missing_ok=true so a session that has
  not set the GUC simply matches no rows rather than erroring.

Revision ID: a1b2c3d4e5f6
Revises: 58d458a0ac38
Create Date: 2026-07-01 06:00:00.000000
"""
from alembic import op

revision = "a1b2c3d4e5f6"
down_revision = "58d458a0ac38"
branch_labels = None
depends_on = None

# Tables with a tenant_id column (kept in sync with the ORM models).
_TENANT_TABLES = [
    "audit_logs",
    "cleaning_tasks",
    "guest_registrations",
    "guest_stays",
    "guests",
    "hotels",
    "invoices",
    "minibar_check_logs",
    "minibar_consumptions",
    "minibar_items",
    "minibar_missing_reports",
    "minibar_stock",
    "payments",
    "police_match_events",
    "reception_shifts",
    "shift_transactions",
    "subscriptions",
]

_POLICY = "tenant_isolation"
_GUC = "app.tenant_id"


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table in _TENANT_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY {_POLICY} ON {table} "
            f"USING (tenant_id = current_setting('{_GUC}', true)::uuid)"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    for table in _TENANT_TABLES:
        op.execute(f"DROP POLICY IF EXISTS {_POLICY} ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
