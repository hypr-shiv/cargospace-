"""Phase 3 cargo requirements and cargo packages

Revision ID: 0004_phase3_cargo_matching
Revises: 0003_phase2_journeys_capacity
Create Date: 2026-12-27
"""

import sqlalchemy as sa
from alembic import op

revision = "0004_phase3_cargo_matching"
down_revision = "0003_phase2_journeys_capacity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cargo_requirements",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "trader_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("handling_flags", sa.JSON(), nullable=False),
        sa.Column("pickup_name", sa.String(length=255), nullable=False),
        sa.Column("pickup_lat", sa.Float(), nullable=False),
        sa.Column("pickup_lng", sa.Float(), nullable=False),
        sa.Column("drop_name", sa.String(length=255), nullable=False),
        sa.Column("drop_lat", sa.Float(), nullable=False),
        sa.Column("drop_lng", sa.Float(), nullable=False),
        sa.Column("preferred_date_from", sa.Date(), nullable=True),
        sa.Column("preferred_date_to", sa.Date(), nullable=True),
        sa.Column("total_weight_grams", sa.BigInteger(), nullable=False),
        sa.Column("total_volume_cm3", sa.BigInteger(), nullable=False),
        sa.Column("min_footprint_mm2", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_cargo_requirements_trader_id", "cargo_requirements", ["trader_id"], unique=False)

    op.create_table(
        "cargo_packages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "cargo_requirement_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("cargo_requirements.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sku_label", sa.String(length=120), nullable=False),
        sa.Column("length_mm", sa.Integer(), nullable=False),
        sa.Column("width_mm", sa.Integer(), nullable=False),
        sa.Column("height_mm", sa.Integer(), nullable=False),
        sa.Column("weight_grams", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("is_stackable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("can_rotate", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("max_stack_layers", sa.Integer(), nullable=False, server_default="10"),
        sa.CheckConstraint("length_mm > 0 AND width_mm > 0 AND height_mm > 0", name="ck_pkg_dims_pos"),
        sa.CheckConstraint("weight_grams > 0 AND quantity > 0", name="ck_pkg_weight_qty_pos"),
    )
    op.create_index(
        "ix_cargo_packages_cargo_requirement_id",
        "cargo_packages",
        ["cargo_requirement_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("cargo_packages")
    op.drop_table("cargo_requirements")
