"""police: watchlist entries + match alerts

Also drops the tenant_isolation RLS policy on police_match_events: the police
side consumes that queue across ALL tenants by design (national matching), so
tenant isolation must not apply to it. The new police tables get no RLS either —
they are protected by the police realm guard, not tenant scoping.

Revision ID: c9e1f2a3b4d5
Revises: a1b2c3d4e5f6
Create Date: 2026-07-02 10:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "c9e1f2a3b4d5"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "police_watchlist_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("registry_hash", sa.String(length=64), nullable=False),
        sa.Column("registry_masked", sa.String(length=64), nullable=False),
        sa.Column("registry_number_encrypted", sa.String(length=512), nullable=False),
        sa.Column("reason", sa.String(length=1000), nullable=False),
        sa.Column(
            "status",
            sa.Enum("active", "inactive", name="watchliststatus", native_enum=False,
                    create_constraint=True, length=16),
            server_default="active",
            nullable=False,
        ),
        sa.Column("created_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"], ["users.id"],
            name=op.f("fk_police_watchlist_entries_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_police_watchlist_entries")),
    )
    op.create_index(
        op.f("ix_police_watchlist_entries_registry_hash"),
        "police_watchlist_entries", ["registry_hash"], unique=False,
    )
    op.create_index(
        op.f("ix_police_watchlist_entries_status"),
        "police_watchlist_entries", ["status"], unique=False,
    )

    op.create_table(
        "police_alerts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("watchlist_entry_id", sa.Uuid(), nullable=False),
        sa.Column("match_event_id", sa.Uuid(), nullable=False),
        sa.Column("registry_hash", sa.String(length=64), nullable=False),
        sa.Column("guest_id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("hotel_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("open", "resolved", name="alertstatus", native_enum=False,
                    create_constraint=True, length=16),
            server_default="open",
            nullable=False,
        ),
        sa.Column("resolved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_note", sa.String(length=2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["watchlist_entry_id"], ["police_watchlist_entries.id"],
            name=op.f("fk_police_alerts_watchlist_entry_id_police_watchlist_entries"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["match_event_id"], ["police_match_events.id"],
            name=op.f("fk_police_alerts_match_event_id_police_match_events"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by_user_id"], ["users.id"],
            name=op.f("fk_police_alerts_resolved_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_police_alerts")),
    )
    for col in ("watchlist_entry_id", "match_event_id", "registry_hash", "hotel_id", "status"):
        op.create_index(op.f(f"ix_police_alerts_{col}"), "police_alerts", [col], unique=False)

    # Police consumes the outbox across tenants — tenant RLS must not apply.
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP POLICY IF EXISTS tenant_isolation ON police_match_events")
        op.execute("ALTER TABLE police_match_events DISABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("ALTER TABLE police_match_events ENABLE ROW LEVEL SECURITY")
        op.execute(
            "CREATE POLICY tenant_isolation ON police_match_events "
            "USING (tenant_id = current_setting('app.tenant_id', true)::uuid)"
        )
    for col in ("watchlist_entry_id", "match_event_id", "registry_hash", "hotel_id", "status"):
        op.drop_index(op.f(f"ix_police_alerts_{col}"), table_name="police_alerts")
    op.drop_table("police_alerts")
    op.drop_index(op.f("ix_police_watchlist_entries_status"), table_name="police_watchlist_entries")
    op.drop_index(op.f("ix_police_watchlist_entries_registry_hash"), table_name="police_watchlist_entries")
    op.drop_table("police_watchlist_entries")
