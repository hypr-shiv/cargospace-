from dataclasses import dataclass
from math import ceil

from rectpack import GuillotineBssfSas, newPacker

from app.modules.capacity.packing.schemas import (
    ExistingFloorRect,
    PackageSpec,
    PackingOutcome,
    PlacedFloorRect,
    VehicleBoxSpec,
)


@dataclass(frozen=True)
class _ColumnItem:
    item_id: str
    label: str
    length_mm: int
    width_mm: int
    used_height_mm: int
    weight_grams: int
    can_rotate: bool
    existing_id: str | None = None


@dataclass(frozen=True)
class _FreeRect:
    x: int
    y: int
    length: int
    width: int


def _fits_through_door_and_box(pkg: PackageSpec, box: VehicleBoxSpec) -> str | None:
    if pkg.height_mm > box.door_height_mm or pkg.height_mm > box.usable_height_mm:
        return f"{pkg.sku_label} exceeds vehicle door or internal height"

    eff_l = box.effective_length_mm
    eff_w = box.effective_width_mm
    if eff_l <= 0 or eff_w <= 0:
        return "Vehicle effective floor dimensions are non-positive"

    fits_straight = (
        pkg.width_mm <= box.door_width_mm
        and pkg.length_mm <= eff_l
        and pkg.width_mm <= eff_w
    )
    fits_rotated = (
        pkg.can_rotate
        and pkg.length_mm <= box.door_width_mm
        and pkg.width_mm <= eff_l
        and pkg.length_mm <= eff_w
    )
    if not (fits_straight or fits_rotated):
        return f"{pkg.sku_label} exceeds vehicle door width or internal floor bounds"
    return None


def expand_packages_to_columns(
    packages: list[PackageSpec],
    box: VehicleBoxSpec,
) -> tuple[list[_ColumnItem], str | None]:
    columns: list[_ColumnItem] = []
    for pkg_idx, pkg in enumerate(packages):
        err = _fits_through_door_and_box(pkg, box)
        if err is not None:
            return [], err

        if pkg.is_stackable:
            layers = max(1, min(box.usable_height_mm // pkg.height_mm, pkg.max_stack_layers))
        else:
            layers = 1

        num_cols = ceil(pkg.quantity / layers)
        remaining_qty = pkg.quantity
        for col_idx in range(num_cols):
            stack_count = min(layers, remaining_qty)
            remaining_qty -= stack_count
            label = f"{pkg.sku_label} ×{stack_count}" if stack_count > 1 else pkg.sku_label
            columns.append(
                _ColumnItem(
                    item_id=f"new:{pkg_idx}:{col_idx}",
                    label=label,
                    length_mm=pkg.length_mm,
                    width_mm=pkg.width_mm,
                    used_height_mm=pkg.height_mm * stack_count,
                    weight_grams=pkg.weight_grams * stack_count,
                    can_rotate=pkg.can_rotate,
                )
            )

    # Sort heavy & large columns first so they anchor near cab (x = 0)
    columns.sort(
        key=lambda c: (c.weight_grams, c.length_mm * c.width_mm),
        reverse=True,
    )
    return columns, None


def _subtract_obstacle(free_rects: list[_FreeRect], obs: _FreeRect) -> list[_FreeRect]:
    """Guillotine split subtracting obstacle from free rectangles."""
    next_rects: list[_FreeRect] = []
    ox1, oy1 = obs.x, obs.y
    ox2, oy2 = obs.x + obs.length, obs.y + obs.width

    for fr in free_rects:
        fx1, fy1 = fr.x, fr.y
        fx2, fy2 = fr.x + fr.length, fr.y + fr.width

        # No overlap
        if ox2 <= fx1 or ox1 >= fx2 or oy2 <= fy1 or oy1 >= fy2:
            next_rects.append(fr)
            continue

        # Left slice (closer to cab)
        if ox1 > fx1:
            next_rects.append(_FreeRect(fx1, fy1, ox1 - fx1, fr.width))
        # Right slice (toward tailgate)
        if ox2 < fx2:
            next_rects.append(_FreeRect(ox2, fy1, fx2 - ox2, fr.width))
        # Bottom/Top slices
        if oy1 > fy1:
            next_rects.append(_FreeRect(fx1, fy1, fr.length, oy1 - fy1))
        if oy2 < fy2:
            next_rects.append(_FreeRect(fx1, oy2, fr.length, fy2 - oy2))

    # Prune rectangles completely contained inside another free rectangle
    pruned: list[_FreeRect] = []
    for i, a in enumerate(next_rects):
        if a.length <= 0 or a.width <= 0:
            continue
        contained = False
        for j, b in enumerate(next_rects):
            if i == j:
                continue
            if (
                b.x <= a.x
                and b.y <= a.y
                and b.x + b.length >= a.x + a.length
                and b.y + b.width >= a.y + a.width
            ):
                contained = True
                break
        if not contained:
            pruned.append(a)

    pruned.sort(key=lambda r: (r.x, r.y, -(r.length * r.width)))
    return pruned


def _pack_group_with_rectpack(
    free_rects: list[_FreeRect],
    items: list[_ColumnItem],
    allow_rotation: bool,
) -> tuple[dict[str, PlacedFloorRect], list[_FreeRect]] | None:
    if not items:
        return {}, free_rects

    remaining_free = list(free_rects)
    placed_map: dict[str, PlacedFloorRect] = {}
    unpacked = list(items)

    # Greedily pack into earliest free rectangles (front-to-back) using rectpack Guillotine
    while unpacked:
        if not remaining_free:
            return None

        best_bin: _FreeRect | None = None
        best_packed: list[tuple[int, int, int, int, int, str]] = []

        # Try packing remaining items into each available free rectangle; pick best fit
        for candidate_bin in remaining_free:
            packer = newPacker(pack_algo=GuillotineBssfSas, rotation=allow_rotation)
            packer.add_bin(candidate_bin.length, candidate_bin.width)
            for col in unpacked:
                packer.add_rect(col.length_mm, col.width_mm, rid=col.item_id)
            packer.pack()
            packed = packer.rect_list()
            if len(packed) > len(best_packed):
                best_packed = packed
                best_bin = candidate_bin
            if len(packed) == len(unpacked):
                break

        if best_bin is None or not best_packed:
            return None

        col_by_id = {c.item_id: c for c in unpacked}
        placed_ids = set()
        for _, rx, ry, rl, rw, rid in best_packed:
            col = col_by_id[rid]
            abs_x = best_bin.x + rx
            abs_y = best_bin.y + ry
            placed_map[rid] = PlacedFloorRect(
                label=col.label,
                x_mm=abs_x,
                y_mm=abs_y,
                length_mm=rl,
                width_mm=rw,
                used_height_mm=col.used_height_mm,
                rotated=(rl != col.length_mm),
            )
            placed_ids.add(rid)
            remaining_free = _subtract_obstacle(
                remaining_free, _FreeRect(abs_x, abs_y, rl, rw)
            )

        unpacked = [c for c in unpacked if c.item_id not in placed_ids]

    return placed_map, remaining_free


def _run_pack_attempt(
    box: VehicleBoxSpec,
    fixed_obstacles: list[ExistingFloorRect],
    items_to_pack: list[_ColumnItem],
) -> dict[str, PlacedFloorRect] | None:
    free_rects = [_FreeRect(0, 0, box.effective_length_mm, box.effective_width_mm)]
    for obs in fixed_obstacles:
        free_rects = _subtract_obstacle(
            free_rects, _FreeRect(obs.x_mm, obs.y_mm, obs.length_mm, obs.width_mm)
        )

    non_rotatable = [c for c in items_to_pack if not c.can_rotate]
    rotatable = [c for c in items_to_pack if c.can_rotate]

    non_rot_res = _pack_group_with_rectpack(
        free_rects, non_rotatable, allow_rotation=False
    )
    if non_rot_res is None:
        return None

    placed_non_rot, free_after_non_rot = non_rot_res
    rot_res = _pack_group_with_rectpack(
        free_after_non_rot, rotatable, allow_rotation=True
    )
    if rot_res is None:
        return None

    placed_rot, _ = rot_res
    return {**placed_non_rot, **placed_rot}


def pack_floor_2d(
    box: VehicleBoxSpec,
    existing_rects: list[ExistingFloorRect],
    packages: list[PackageSpec],
) -> PackingOutcome:
    """
    Deterministic 2D floor bin-packing:
    1. Validate weight + door/height limits.
    2. Convert stackable/non-stackable packages to 2D floor columns.
    3. Try incremental fit with all existing rects fixed.
    4. If incremental fails and unlocked existing rects exist, retry pre-dispatch re-pack.
    """
    incoming_weight = sum(p.weight_grams * p.quantity for p in packages)
    if box.usable_weight_grams > 0 and (
        box.allocated_weight_grams + incoming_weight > box.usable_weight_grams
    ):
        return PackingOutcome(
            feasible=False,
            used_repack=False,
            new_rects=[],
            repacked_existing={},
            reason="Exceeds remaining vehicle payload capacity",
        )

    new_columns, err = expand_packages_to_columns(packages, box)
    if err is not None:
        return PackingOutcome(
            feasible=False,
            used_repack=False,
            new_rects=[],
            repacked_existing={},
            reason=err,
        )

    # Pass 1: Incremental fit (existing rects stay at their exact x, y)
    inc_placed = _run_pack_attempt(box, existing_rects, new_columns)
    if inc_placed is not None:
        new_rects = [inc_placed[c.item_id] for c in new_columns]
        return PackingOutcome(
            feasible=True,
            used_repack=False,
            new_rects=new_rects,
            repacked_existing={},
        )

    # Pass 2: Pre-dispatch re-pack around locked rects (if any unlocked rects exist)
    unlocked = [r for r in existing_rects if not r.is_locked]
    if unlocked:
        locked = [r for r in existing_rects if r.is_locked]
        unlocked_cols = [
            _ColumnItem(
                item_id=f"existing:{r.id}",
                label=r.label,
                length_mm=r.length_mm,
                width_mm=r.width_mm,
                used_height_mm=r.used_height_mm,
                weight_grams=r.length_mm * r.width_mm,
                can_rotate=True,
                existing_id=r.id,
            )
            for r in unlocked
        ]
        combined = sorted(
            unlocked_cols + new_columns,
            key=lambda c: (c.weight_grams, c.length_mm * c.width_mm),
            reverse=True,
        )
        repack_placed = _run_pack_attempt(box, locked, combined)
        if repack_placed is not None:
            new_rects = [repack_placed[c.item_id] for c in new_columns]
            repacked_existing = {
                c.existing_id: repack_placed[c.item_id]
                for c in unlocked_cols
                if c.existing_id is not None
            }
            return PackingOutcome(
                feasible=True,
                used_repack=True,
                new_rects=new_rects,
                repacked_existing=repacked_existing,
            )

    return PackingOutcome(
        feasible=False,
        used_repack=False,
        new_rects=[],
        repacked_existing={},
        reason="Cargo dimensions do not fit remaining 2D truck floor space",
    )
