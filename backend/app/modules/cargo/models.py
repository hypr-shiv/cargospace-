import uuid
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class CargoCategory(StrEnum):
    GENERAL = "GENERAL"
    AGRI = "AGRI"
    FMCG = "FMCG"
    TEXTILES = "TEXTILES"
    INDUSTRIAL = "INDUSTRIAL"
    ELECTRONICS = "ELECTRONICS"
    AUTOMOTIVE = "AUTOMOTIVE"


class CargoRequirement(Base):
    __tablename__ = "cargo_requirements"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    trader_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )

    category: Mapped[str] = mapped_column(String(32), nullable=False)
    handling_flags: Mapped[list[str]] = mapped_column(JSON, nullable=False)

    pickup_name: Mapped[str] = mapped_column(String(255), nullable=False)
    pickup_lat: Mapped[float] = mapped_column(Float, nullable=False)
    pickup_lng: Mapped[float] = mapped_column(Float, nullable=False)

    drop_name: Mapped[str] = mapped_column(String(255), nullable=False)
    drop_lat: Mapped[float] = mapped_column(Float, nullable=False)
    drop_lng: Mapped[float] = mapped_column(Float, nullable=False)

    preferred_date_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    preferred_date_to: Mapped[date | None] = mapped_column(Date, nullable=True)

    total_weight_grams: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total_volume_cm3: Mapped[int] = mapped_column(BigInteger, nullable=False)
    min_footprint_mm2: Mapped[int] = mapped_column(BigInteger, nullable=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    packages: Mapped[list["CargoPackage"]] = relationship(
        back_populates="cargo_requirement", cascade="all, delete-orphan"
    )


class CargoPackage(Base):
    __tablename__ = "cargo_packages"
    __table_args__ = (
        CheckConstraint("length_mm > 0 AND width_mm > 0 AND height_mm > 0", name="ck_pkg_dims_pos"),
        CheckConstraint("weight_grams > 0 AND quantity > 0", name="ck_pkg_weight_qty_pos"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    cargo_requirement_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("cargo_requirements.id", ondelete="CASCADE"),
        index=True,
    )

    sku_label: Mapped[str] = mapped_column(String(120), nullable=False)
    length_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    width_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    height_mm: Mapped[int] = mapped_column(Integer, nullable=False)
    weight_grams: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    is_stackable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_rotate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    max_stack_layers: Mapped[int] = mapped_column(Integer, default=10, nullable=False)

    cargo_requirement: Mapped["CargoRequirement"] = relationship(back_populates="packages")
