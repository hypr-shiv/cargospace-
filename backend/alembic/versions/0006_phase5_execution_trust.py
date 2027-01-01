"""Phase 5 execution, LR/POD tracking, communications, reviews, disputes, and settlements

Revision ID: 0006_phase5_execution_trust
Revises: 0005_phase4_bookings_payments
Create Date: 2026-12-31
"""

import sqlalchemy as sa
from alembic import op

revision = "0006_phase5_execution_trust"
down_revision = "0005_phase4_bookings_payments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "journeys",
        sa.Column("driver_user_id", sa.Uuid(as_uuid=True), nullable=True),
    )
    op.create_index("ix_journeys_driver_user_id", "journeys", ["driver_user_id"], unique=False)

    op.create_table(
        "pickup_verifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("driver_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("qr_scanned_code", sa.String(length=128), nullable=False),
        sa.Column("booked_weight_grams", sa.BigInteger(), nullable=False),
        sa.Column("actual_weight_grams", sa.BigInteger(), nullable=False),
        sa.Column("weight_variance_pct", sa.Float(), nullable=False),
        sa.Column("tolerance_exceeded", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("photo_keys", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "verified_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_pickup_verifications_booking_id",
        "pickup_verifications",
        ["booking_id"],
        unique=True,
    )
    op.create_index(
        "ix_pickup_verifications_driver_user_id",
        "pickup_verifications",
        ["driver_user_id"],
        unique=False,
    )

    op.create_table(
        "shipment_milestones",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("milestone_type", sa.String(length=32), nullable=False),
        sa.Column("location_name", sa.String(length=255), nullable=False),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lng", sa.Float(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("actor_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_shipment_milestones_booking_id",
        "shipment_milestones",
        ["booking_id"],
        unique=False,
    )

    op.create_table(
        "delivery_proofs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("recipient_name", sa.String(length=160), nullable=False),
        sa.Column("recipient_phone", sa.String(length=32), nullable=True),
        sa.Column("otp_hash", sa.String(length=128), nullable=False),
        sa.Column("otp_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "otp_sent_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("otp_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("pod_photo_keys", sa.JSON(), nullable=False),
        sa.Column("driver_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_delivery_proofs_booking_id", "delivery_proofs", ["booking_id"], unique=True)

    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sender_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("sender_role", sa.String(length=24), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("attachment_key", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_messages_booking_id", "messages", ["booking_id"], unique=False)

    op.create_table(
        "reviews",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("trader_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id"),
            nullable=False,
        ),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_reviews_booking_id", "reviews", ["booking_id"], unique=True)
    op.create_index("ix_reviews_trader_id", "reviews", ["trader_id"], unique=False)
    op.create_index("ix_reviews_provider_id", "reviews", ["provider_id"], unique=False)

    op.create_table(
        "disputes",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "opened_by_user_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=False
        ),
        sa.Column("reason", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("evidence_keys", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("resolution_notes", sa.Text(), nullable=True),
        sa.Column("refund_amount_paise", sa.BigInteger(), nullable=True),
        sa.Column(
            "resolved_by_admin_id", sa.Uuid(as_uuid=True), sa.ForeignKey("users.id"), nullable=True
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_disputes_booking_id", "disputes", ["booking_id"], unique=False)
    op.create_index("ix_disputes_status", "disputes", ["status"], unique=False)

    op.create_table(
        "settlement_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "booking_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("bookings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id"),
            nullable=False,
        ),
        sa.Column("gross_amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("platform_fee_paise", sa.BigInteger(), nullable=False),
        sa.Column("net_payout_paise", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="SCHEDULED"),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("payout_reference", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_settlement_records_booking_id",
        "settlement_records",
        ["booking_id"],
        unique=True,
    )
    op.create_index(
        "ix_settlement_records_provider_id",
        "settlement_records",
        ["provider_id"],
        unique=False,
    )
    op.create_index(
        "ix_settlement_records_status",
        "settlement_records",
        ["status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_settlement_records_status", table_name="settlement_records")
    op.drop_index("ix_settlement_records_provider_id", table_name="settlement_records")
    op.drop_index("ix_settlement_records_booking_id", table_name="settlement_records")
    op.drop_table("settlement_records")
    op.drop_index("ix_disputes_status", table_name="disputes")
    op.drop_index("ix_disputes_booking_id", table_name="disputes")
    op.drop_table("disputes")
    op.drop_index("ix_reviews_provider_id", table_name="reviews")
    op.drop_index("ix_reviews_trader_id", table_name="reviews")
    op.drop_index("ix_reviews_booking_id", table_name="reviews")
    op.drop_table("reviews")
    op.drop_index("ix_messages_booking_id", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_delivery_proofs_booking_id", table_name="delivery_proofs")
    op.drop_table("delivery_proofs")
    op.drop_index("ix_shipment_milestones_booking_id", table_name="shipment_milestones")
    op.drop_table("shipment_milestones")
    op.drop_index("ix_pickup_verifications_driver_user_id", table_name="pickup_verifications")
    op.drop_index("ix_pickup_verifications_booking_id", table_name="pickup_verifications")
    op.drop_table("pickup_verifications")
    op.drop_index("ix_journeys_driver_user_id", table_name="journeys")
    op.drop_column("journeys", "driver_user_id")
