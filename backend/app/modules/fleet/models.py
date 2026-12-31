import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class VehicleType(StrEnum):
    TATA_ACE = "TATA_ACE"
    BOLERO_PICKUP = "BOLERO_PICKUP"
    EICHER_14FT = "EICHER_14FT"
    EICHER_17FT = "EICHER_17FT"
    TRUCK_20FT = "TRUCK_20FT"
    CONTAINER_32FT = "CONTAINER_32FT"
    OTHER = "OTHER"


class PermitType(StrEnum):
    NATIONAL = "NATIONAL"
    STATE = "STATE"


class TransportAsset(Base):
    __tablename__ = "transport_assets"
    __table_args__ = (
        CheckConstraint("internal_length_mm > 0", name="ck_asset_length_pos"),
        CheckConstraint("internal_width_mm > 0", name="ck_asset_width_pos"),
        CheckConstraint("internal_height_mm > 0", name="ck_asset_height_pos"),
        CheckConstraint("door_width_mm > 0", name="ck_asset_door_w_pos"),
        CheckConstraint("door_height_mm > 0", name="ck_asset_door_h_pos"),
        CheckConstraint("clearance_mm >= 0", name="ck_asset_clearance_nonneg"),
        CheckConstraint("max_payload_grams > 0", name="ck_asset_payload_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    provider_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("provider_profiles.id", ondelete="CASCADE"), index=True
    )
    registration_number: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(32), nullable=False)

    internal_length_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    internal_width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    internal_height_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    door_width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    door_height_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    clearance_mm: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    max_payload_grams: Mapped[int] = mapped_column(BigInteger, nullable=False)

    rc_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    permit_type: Mapped[str] = mapped_column(String(16), nullable=False)
    permit_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    fitness_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    insurance_expiry_date: Mapped[date] = mapped_column(Date, nullable=False)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
