"""per-room minibar contents

Revision ID: e5b6c7d8f9a0
Revises: d7a8b9c0e1f2
Create Date: 2026-07-02 15:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = "e5b6c7d8f9a0"
down_revision = "d7a8b9c0e1f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "room_minibar_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("hotel_id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"],
            name=op.f("fk_room_minibar_items_room_id_rooms"), ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["item_id"], ["minibar_items.id"],
            name=op.f("fk_room_minibar_items_item_id_minibar_items"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_room_minibar_items")),
        sa.UniqueConstraint("room_id", "item_id", name=op.f("uq_room_minibar_items_room_id")),
    )
    for col in ("tenant_id", "hotel_id", "room_id", "item_id"):
        op.create_index(op.f(f"ix_room_minibar_items_{col}"), "room_minibar_items", [col], unique=False)


def downgrade() -> None:
    for col in ("tenant_id", "hotel_id", "room_id", "item_id"):
        op.drop_index(op.f(f"ix_room_minibar_items_{col}"), table_name="room_minibar_items")
    op.drop_table("room_minibar_items")
