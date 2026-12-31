"""Phase 1 provider profiles, documents, verification history, and transport assets

Revision ID: 0002_phase1_providers_fleet
Revises: 0001_initial_users
Create Date: 2026-12-27
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_phase1_providers_fleet"
down_revision = "0001_initial_users"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "provider_profiles",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("business_name", sa.String(length=200), nullable=False),
        sa.Column("business_type", sa.String(length=32), nullable=False),
        sa.Column("pan_number", sa.String(length=16), nullable=False),
        sa.Column("gstin", sa.String(length=20), nullable=True),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False, server_default="DRAFT"),
        sa.Column("trust_tier", sa.String(length=16), nullable=False, server_default="NONE"),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_provider_profiles_user_id", "provider_profiles", ["user_id"], unique=True)
    op.create_index(
        "ix_provider_profiles_verification_status",
        "provider_profiles",
        ["verification_status"],
        unique=False,
    )

    op.create_table(
        "provider_documents",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("doc_type", sa.String(length=32), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="UPLOADED"),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_provider_documents_provider_id", "provider_documents", ["provider_id"], unique=False)
    op.create_index("ix_provider_documents_object_key", "provider_documents", ["object_key"], unique=True)

    op.create_table(
        "verification_history",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("previous_status", sa.String(length=24), nullable=False),
        sa.Column("new_status", sa.String(length=24), nullable=False),
        sa.Column("assigned_tier", sa.String(length=16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_verification_history_provider_id", "verification_history", ["provider_id"], unique=False)

    op.create_table(
        "transport_assets",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("registration_number", sa.String(length=24), nullable=False),
        sa.Column("vehicle_type", sa.String(length=32), nullable=False),
        sa.Column("internal_length_mm", sa.Integer(), nullable=False),
        sa.Column("internal_width_mm", sa.Integer(), nullable=False),
        sa.Column("internal_height_mm", sa.Integer(), nullable=False),
        sa.Column("door_width_mm", sa.Integer(), nullable=False),
        sa.Column("door_height_mm", sa.Integer(), nullable=False),
        sa.Column("clearance_mm", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("max_payload_grams", sa.BigInteger(), nullable=False),
        sa.Column("rc_expiry_date", sa.Date(), nullable=False),
        sa.Column("permit_type", sa.String(length=16), nullable=False),
        sa.Column("permit_expiry_date", sa.Date(), nullable=False),
        sa.Column("fitness_expiry_date", sa.Date(), nullable=False),
        sa.Column("insurance_expiry_date", sa.Date(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("internal_length_mm > 0", name="ck_asset_length_pos"),
        sa.CheckConstraint("internal_width_mm > 0", name="ck_asset_width_pos"),
        sa.CheckConstraint("internal_height_mm > 0", name="ck_asset_height_pos"),
        sa.CheckConstraint("door_width_mm > 0", name="ck_asset_door_w_pos"),
        sa.CheckConstraint("door_height_mm > 0", name="ck_asset_door_h_pos"),
        sa.CheckConstraint("clearance_mm >= 0", name="ck_asset_clearance_nonneg"),
        sa.CheckConstraint("max_payload_grams > 0", name="ck_asset_payload_pos"),
    )
    op.create_index("ix_transport_assets_provider_id", "transport_assets", ["provider_id"], unique=False)
    op.create_index("ix_transport_assets_registration_number", "transport_assets", ["registration_number"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_transport_assets_registration_number", table_name="transport_assets")
    op.drop_index("ix_transport_assets_provider_id", table_name="transport_assets")
    op.drop_table("transport_assets")
    op.drop_index("ix_verification_history_provider_id", table_name="verification_history")
    op.drop_table("verification_history")
    op.drop_index("ix_provider_documents_object_key", table_name="provider_documents")
    op.drop_index("ix_provider_documents_provider_id", table_name="provider_documents")
    op.drop_table("provider_documents")
    op.drop_index("ix_provider_profiles_verification_status", table_name="provider_profiles")
    op.drop_index("ix_provider_profiles_user_id", table_name="provider_profiles")
    op.drop_table("provider_profiles")
