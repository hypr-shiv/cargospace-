import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ListingStatus(StrEnum):
    OPEN = "OPEN"
    FULL = "FULL"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class AllocationType(StrEnum):
    OFFLINE_OCCUPANCY = "OFFLINE_OCCUPANCY"
    HOLD = "HOLD"
    CONFIRMED = "CONFIRMED"


class AllocationStatus(StrEnum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"
    RELEASED = "RELEASED"


class CapacityListing(Base):
    __tablename__ = "capacity_listings"
    __table_args__ = (
        CheckConstraint(
            "allocated_weight_grams >= 0 AND allocated_weight_grams <= usable_weight_grams",
            name="ck_listing_weight_bounds",
        ),
        CheckConstraint(
            "allocated_floor_area_mm2 >= 0 AND allocated_floor_area_mm2 <= usable_floor_area_mm2",
            name="ck_listing_floor_bounds",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    journey_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("journeys.id", ondelete="CASCADE"), index=True
    )
    asset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("transport_assets.id", ondelete="CASCADE"), index=True
    )
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True
    )

    usable_length_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    usable_width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    usable_height_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    door_width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    door_height_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    clearance_mm: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    usable_weight_grams: Mapped[int] = mapped_column(BigInteger, nullable=False)
    allocated_weight_grams: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    usable_floor_area_mm2: Mapped[int] = mapped_column(BigInteger, nullable=False)
    allocated_floor_area_mm2: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)

    price_per_kg_paise: Mapped[int] = mapped_column(BigInteger, nullable=False)
    volumetric_divisor: Mapped[int] = mapped_column(Integer, default=5000, nullable=False)
    accepted_categories: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    excluded_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False)

    cut_off_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=ListingStatus.OPEN.value, index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    allocations: Mapped[list["CapacityAllocation"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )
    floor_rects: Mapped[list["CapacityFloorRect"]] = relationship(
        back_populates="listing", cascade="all, delete-orphan"
    )


class CapacityAllocation(Base):
    __tablename__ = "capacity_allocations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("capacity_listings.id", ondelete="CASCADE"), index=True
    )
    booking_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)

    allocation_type: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), default=AllocationStatus.ACTIVE.value, index=True, nullable=False
    )

    weight_grams: Mapped[int] = mapped_column(BigInteger, nullable=False)
    floor_area_mm2: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    listing: Mapped["CapacityListing"] = relationship(back_populates="allocations")
    floor_rects: Mapped[list["CapacityFloorRect"]] = relationship(
        back_populates="allocation", cascade="all, delete-orphan"
    )


class CapacityFloorRect(Base):
    __tablename__ = "capacity_floor_rects"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("capacity_listings.id", ondelete="CASCADE"), index=True
    )
    allocation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("capacity_allocations.id", ondelete="CASCADE"), index=True
    )

    label: Mapped[str] = mapped_column(String(120), nullable=False)
    x_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    y_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    length_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    used_height_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    rotated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    listing: Mapped["CapacityListing"] = relationship(back_populates="floor_rects")
    allocation: Mapped["CapacityAllocation"] = relationship(back_populates="floor_rects")
