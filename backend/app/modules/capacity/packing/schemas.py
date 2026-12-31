from dataclasses import dataclass


@dataclass(frozen=True)
class VehicleBoxSpec:
    usable_length_mm: int
    usable_width_mm: int
    usable_height_mm: int
    door_width_mm: int
    door_height_mm: int
    clearance_mm: int = 30
    usable_weight_grams: int = 0
    allocated_weight_grams: int = 0

    @property
    def effective_length_mm(self) -> int:
        return self.usable_length_mm - self.clearance_mm

    @property
    def effective_width_mm(self) -> int:
        return self.usable_width_mm - self.clearance_mm


@dataclass(frozen=True)
class PackageSpec:
    sku_label: str
    length_mm: int
    width_mm: int
    height_mm: int
    weight_grams: int
    quantity: int
    is_stackable: bool
    can_rotate: bool = True
    max_stack_layers: int = 10


@dataclass(frozen=True)
class ExistingFloorRect:
    id: str
    allocation_id: str
    allocation_type: str
    label: str
    x_mm: int
    y_mm: int
    length_mm: int
    width_mm: int
    used_height_mm: int
    rotated: bool
    is_locked: bool


@dataclass(frozen=True)
class PlacedFloorRect:
    label: str
    x_mm: int
    y_mm: int
    length_mm: int
    width_mm: int
    used_height_mm: int
    rotated: bool


@dataclass(frozen=True)
class PackingOutcome:
    feasible: bool
    used_repack: bool
    new_rects: list[PlacedFloorRect]
    repacked_existing: dict[str, PlacedFloorRect]
    reason: str | None = None
