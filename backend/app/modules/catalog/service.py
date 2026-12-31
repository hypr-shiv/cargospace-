from app.modules.catalog.data import CARGO_PRESETS, TRUCK_PRESETS
from app.modules.catalog.schemas import (
    CargoPresetRead,
    CatalogSearchResponse,
    PresetKind,
    TruckPresetRead,
)


def _score_item(query: str, model_name: str, aliases: list[str]) -> int:
    q = " ".join(query.strip().lower().split())
    if not q:
        return 1

    name_l = model_name.lower()
    aliases_l = [a.lower() for a in aliases]

    if name_l == q or q in aliases_l:
        return 100
    if name_l.startswith(q) or any(a.startswith(q) for a in aliases_l):
        return 80
    if q in name_l or any(q in a for a in aliases_l):
        return 60

    tokens = q.split()
    searchable = f"{name_l} {' '.join(aliases_l)}"
    if all(tok in searchable for tok in tokens):
        return 40
    if any(tok in searchable for tok in tokens):
        return 20
    return 0


def search_catalog(
    query: str = "",
    kind: PresetKind | None = None,
    limit: int = 10,
) -> CatalogSearchResponse:
    trucks: list[TruckPresetRead] = []
    cargo: list[CargoPresetRead] = []

    if kind in (None, PresetKind.TRUCK):
        scored_t = [
            (_score_item(query, item.model_name, item.aliases), item)
            for item in TRUCK_PRESETS
        ]
        trucks = [
            item
            for score, item in sorted(scored_t, key=lambda x: x[0], reverse=True)
            if score > 0
        ][:limit]

    if kind in (None, PresetKind.CARGO):
        scored_c = [
            (_score_item(query, item.model_name, item.aliases), item)
            for item in CARGO_PRESETS
        ]
        cargo = [
            item
            for score, item in sorted(scored_c, key=lambda x: x[0], reverse=True)
            if score > 0
        ][:limit]

    return CatalogSearchResponse(trucks=trucks, cargo=cargo)
