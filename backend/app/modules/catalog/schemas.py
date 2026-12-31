from enum import StrEnum

from pydantic import BaseModel

from app.modules.fleet.models import VehicleType


class PresetKind(StrEnum):
    TRUCK = "TRUCK"
    CARGO = "CARGO"


class TruckPresetRead(BaseModel):
    id: str
    kind: PresetKind = PresetKind.TRUCK
    model_name: str
    aliases: list[str]
    vehicle_type: VehicleType
    internal_length_mm: int
    internal_width_mm: int
    internal_height_mm: int
    door_width_mm: int
    door_height_mm: int
    clearance_mm: int
    max_payload_grams: int


class CargoPresetRead(BaseModel):
    id: str
    kind: PresetKind = PresetKind.CARGO
    model_name: str
    aliases: list[str]
    category: str
    length_mm: int
    width_mm: int
    height_mm: int
    weight_grams: int
    is_stackable: bool
    can_rotate: bool


class CatalogSearchResponse(BaseModel):
    trucks: list[TruckPresetRead]
    cargo: list[CargoPresetRead]
