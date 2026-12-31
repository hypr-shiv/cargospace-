from typing import Annotated

from fastapi import APIRouter, Query

from app.modules.catalog.schemas import CatalogSearchResponse, PresetKind
from app.modules.catalog.service import search_catalog

router = APIRouter(prefix="/catalog", tags=["Dimension Catalog"])


@router.get("/presets", response_model=CatalogSearchResponse)
async def lookup_model_dimensions(
    q: Annotated[str, Query(max_length=100, description="Truck or cargo model name")] = "",
    kind: Annotated[PresetKind | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=25)] = 10,
) -> CatalogSearchResponse:
    return search_catalog(query=q, kind=kind, limit=limit)
