from app.modules.capacity.packing.floor_2d import pack_floor_2d
from app.modules.capacity.packing.schemas import (
    ExistingFloorRect,
    PackageSpec,
    PackingOutcome,
    VehicleBoxSpec,
)


def make_eicher_14ft_box(allocated_weight_grams: int = 0) -> VehicleBoxSpec:
    return VehicleBoxSpec(
        usable_length_mm=4250,
        usable_width_mm=2000,
        usable_height_mm=2000,
        door_width_mm=1950,
        door_height_mm=1950,
        clearance_mm=30,
        usable_weight_grams=4_500_000,
        allocated_weight_grams=allocated_weight_grams,
    )


def test_non_stackable_prevents_dead_air_overbooking():
    box = make_eicher_14ft_box()
    # Non-stackable 1000x1000x800mm crates: with 30mm clearance, effective width is 1970mm
    # so 2x 1000mm crates side-by-side cannot fit; only 4 single-file fit in 4220mm!
    pkgs = [
        PackageSpec(
            sku_label="Crate",
            length_mm=1000,
            width_mm=1000,
            height_mm=800,
            weight_grams=50_000,
            quantity=5,
            is_stackable=False,
        )
    ]
    res: PackingOutcome = pack_floor_2d(box, [], pkgs)
    assert res.feasible is False  # Only 4 crates of 1000mm fit single-file in 4220x1970!

    # 4 crates fit single-file along length
    pkgs_four = [
        PackageSpec(
            sku_label="Crate",
            length_mm=1000,
            width_mm=1000,
            height_mm=800,
            weight_grams=50_000,
            quantity=4,
            is_stackable=False,
        )
    ]
    res_four = pack_floor_2d(box, [], pkgs_four)
    assert res_four.feasible is True
    assert len(res_four.new_rects) == 4


def test_stackable_reduces_columns_correctly():
    box = make_eicher_14ft_box()
    # 600x400x500mm stackable boxes inside 2000mm height -> 4 layers per column
    # 8 boxes = 2 floor columns!
    pkgs = [
        PackageSpec(
            sku_label="Carton",
            length_mm=600,
            width_mm=400,
            height_mm=500,
            weight_grams=15_000,
            quantity=8,
            is_stackable=True,
        )
    ]
    res = pack_floor_2d(box, [], pkgs)
    assert res.feasible is True
    assert len(res.new_rects) == 2
    assert all(r.used_height_mm == 2000 for r in res.new_rects)


def test_rotation_lock_enforced():
    box = make_eicher_14ft_box()  # effective 4220 x 1970 mm
    # Item is 1000 x 2100 mm with can_rotate=False -> 2100 > 1970 width -> cannot fit!
    locked_rot = PackageSpec(
        sku_label="LongMachine",
        length_mm=1000,
        width_mm=2100,
        height_mm=1000,
        weight_grams=300_000,
        quantity=1,
        is_stackable=False,
        can_rotate=False,
    )
    res_no = pack_floor_2d(box, [], [locked_rot])
    assert res_no.feasible is False

    # Same dims with can_rotate=True -> rotates 90 deg and min(1000, 2100) <= 1950 door!
    allow_rot = PackageSpec(
        sku_label="LongPallet",
        length_mm=1000,
        width_mm=2100,
        height_mm=1000,
        weight_grams=300_000,
        quantity=1,
        is_stackable=False,
        can_rotate=True,
    )
    res_yes = pack_floor_2d(box, [], [allow_rot])
    assert res_yes.feasible is True
    assert res_yes.new_rects[0].rotated is True
    assert res_yes.new_rects[0].length_mm == 2100
    assert res_yes.new_rects[0].width_mm == 1000


def test_locked_offline_zone_never_moves():
    box = make_eicher_14ft_box(allocated_weight_grams=1_000_000)
    locked_offline = ExistingFloorRect(
        id="off-1",
        allocation_id="alloc-1",
        allocation_type="OFFLINE_OCCUPANCY",
        label="Offline Cab",
        x_mm=0,
        y_mm=0,
        length_mm=2500,
        width_mm=1970,
        used_height_mm=2000,
        rotated=False,
        is_locked=True,
    )
    # Remaining length is 4220 - 2500 = 1720mm. A 1800mm long crate cannot fit.
    too_long = [
        PackageSpec(
            sku_label="LongCrate",
            length_mm=1800,
            width_mm=1800,
            height_mm=1000,
            weight_grams=100_000,
            quantity=1,
            is_stackable=False,
            can_rotate=False,
        )
    ]
    res_fail = pack_floor_2d(box, [locked_offline], too_long)
    assert res_fail.feasible is False

    # A 1500x1500 crate fits cleanly after x=2500
    fits_after = [
        PackageSpec(
            sku_label="FitCrate",
            length_mm=1500,
            width_mm=1500,
            height_mm=1000,
            weight_grams=100_000,
            quantity=1,
            is_stackable=False,
        )
    ]
    res_ok = pack_floor_2d(box, [locked_offline], fits_after)
    assert res_ok.feasible is True
    assert res_ok.new_rects[0].x_mm >= 2500


def test_repack_fallback_rearranges_unlocked_items():
    box = make_eicher_14ft_box()  # 4220 x 1970
    # Suppose an unlocked booking sits awkwardly in the middle (x=1500..2500, y=0..1000)
    unlocked_mid = ExistingFloorRect(
        id="u-1",
        allocation_id="alloc-u1",
        allocation_type="HOLD",
        label="Unlocked Hold",
        x_mm=1500,
        y_mm=0,
        length_mm=1000,
        width_mm=1000,
        used_height_mm=1000,
        rotated=False,
        is_locked=False,
    )
    # New cargo needs 2800x1500 (cannot fit in 0..1500 or 2500..4220 while u-1 sits at x=1500!)
    # But re-packing both (2800x1500 + 1000x1000) fits easily in 4220x1970!
    big_pkg = [
        PackageSpec(
            sku_label="Machinery",
            length_mm=2800,
            width_mm=1500,
            height_mm=1200,
            weight_grams=500_000,
            quantity=1,
            is_stackable=False,
            can_rotate=False,
        )
    ]
    res = pack_floor_2d(box, [unlocked_mid], big_pkg)
    assert res.feasible is True
    assert res.used_repack is True
    assert "u-1" in res.repacked_existing
