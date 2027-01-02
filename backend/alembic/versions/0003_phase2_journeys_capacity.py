"""Phase 2 geocode cache, journeys with PostGIS LineString, and capacity listings

Revision ID: 0003_phase2_journeys_capacity
Revises: 0002_phase1_providers_fleet
Create Date: 2026-12-27
"""

import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geography

revision = "0003_phase2_journeys_capacity"
down_revision = "0002_phase1_providers_fleet"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "geocode_cache",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("query_hash", sa.String(length=64), nullable=False),
        sa.Column("query_text", sa.String(length=255), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("formatted_address", sa.String(length=512), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_geocode_cache_query_hash", "geocode_cache", ["query_hash"], unique=True)

    route_geom_type = Geography("LINESTRING", srid=4326) if is_pg else sa.Text()
    op.create_table(
        "journeys",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "asset_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transport_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("origin_name", sa.String(length=255), nullable=False),
        sa.Column("origin_lat", sa.Float(), nullable=False),
        sa.Column("origin_lng", sa.Float(), nullable=False),
        sa.Column("destination_name", sa.String(length=255), nullable=False),
        sa.Column("destination_lat", sa.Float(), nullable=False),
        sa.Column("destination_lng", sa.Float(), nullable=False),
        sa.Column("route_geom", route_geom_type, nullable=False),
        sa.Column("route_coords", sa.JSON(), nullable=False),
        sa.Column("distance_meters", sa.Integer(), nullable=False),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("departure_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("estimated_arrival_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="SCHEDULED"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_journeys_provider_id", "journeys", ["provider_id"], unique=False)
    op.create_index("ix_journeys_asset_id", "journeys", ["asset_id"], unique=False)
    op.create_index("ix_journeys_status", "journeys", ["status"], unique=False)
    if is_pg:
        op.execute("CREATE INDEX ix_journeys_route_geom ON journeys USING GIST (route_geom)")

    op.create_table(
        "capacity_listings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "journey_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("journeys.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "asset_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("transport_assets.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "provider_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("provider_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("usable_length_mm", sa.Integer(), nullable=False),
        sa.Column("usable_width_mm", sa.Integer(), nullable=False),
        sa.Column("usable_height_mm", sa.Integer(), nullable=False),
        sa.Column("door_width_mm", sa.Integer(), nullable=False),
        sa.Column("door_height_mm", sa.Integer(), nullable=False),
        sa.Column("clearance_mm", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("usable_weight_grams", sa.BigInteger(), nullable=False),
        sa.Column("allocated_weight_grams", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("usable_floor_area_mm2", sa.BigInteger(), nullable=False),
        sa.Column("allocated_floor_area_mm2", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("price_per_kg_paise", sa.BigInteger(), nullable=False),
        sa.Column("volumetric_divisor", sa.Integer(), nullable=False, server_default="5000"),
        sa.Column("accepted_categories", sa.JSON(), nullable=False),
        sa.Column("excluded_flags", sa.JSON(), nullable=False),
        sa.Column("cut_off_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="OPEN"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "allocated_weight_grams >= 0 AND allocated_weight_grams <= usable_weight_grams",
            name="ck_listing_weight_bounds",
        ),
        sa.CheckConstraint(
            "allocated_floor_area_mm2 >= 0 AND allocated_floor_area_mm2 <= usable_floor_area_mm2",
            name="ck_listing_floor_bounds",
        ),
    )
    op.create_index("ix_capacity_listings_journey_id", "capacity_listings", ["journey_id"], unique=False)
    op.create_index("ix_capacity_listings_asset_id", "capacity_listings", ["asset_id"], unique=False)
    op.create_index("ix_capacity_listings_provider_id", "capacity_listings", ["provider_id"], unique=False)
    op.create_index("ix_capacity_listings_status", "capacity_listings", ["status"], unique=False)

    op.create_table(
        "capacity_allocations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "listing_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("capacity_listings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("booking_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("allocation_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="ACTIVE"),
        sa.Column("weight_grams", sa.BigInteger(), nullable=False),
        sa.Column("floor_area_mm2", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_capacity_allocations_listing_id", "capacity_allocations", ["listing_id"], unique=False)
    op.create_index(
        "ix_capacity_allocations_allocation_type",
        "capacity_allocations",
        ["allocation_type"],
        unique=False,
    )
    op.create_index("ix_capacity_allocations_status", "capacity_allocations", ["status"], unique=False)

    op.create_table(
        "capacity_floor_rects",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "listing_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("capacity_listings.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "allocation_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("capacity_allocations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("x_mm", sa.Integer(), nullable=False),
        sa.Column("y_mm", sa.Integer(), nullable=False),
        sa.Column("length_mm", sa.Integer(), nullable=False),
        sa.Column("width_mm", sa.Integer(), nullable=False),
        sa.Column("used_height_mm", sa.Integer(), nullable=False),
        sa.Column("rotated", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_capacity_floor_rects_listing_id", "capacity_floor_rects", ["listing_id"], unique=False)
    op.create_index(
        "ix_capacity_floor_rects_allocation_id",
        "capacity_floor_rects",
        ["allocation_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("capacity_floor_rects")
    op.drop_table("capacity_allocations")
    op.drop_table("capacity_listings")
    op.drop_table("journeys")
    op.drop_table("geocode_cache")
