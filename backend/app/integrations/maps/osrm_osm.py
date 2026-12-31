import httpx

from app.core.exceptions import AppError
from app.integrations.base import GeocodeResult, RouteResult


class OsrmOsmMapsProvider:
    """Phase 1/2 free OpenStreetMap (Nominatim + OSRM) geocoding and routing adapter."""

    def __init__(
        self,
        osrm_base_url: str = "https://router.project-osrm.org",
        nominatim_base_url: str = "https://nominatim.openstreetmap.org",
        timeout_seconds: float = 5.0,
    ) -> None:
        self.osrm_base_url = osrm_base_url.rstrip("/")
        self.nominatim_base_url = nominatim_base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def geocode(self, query: str) -> GeocodeResult:
        headers = {"User-Agent": "CargoShare/0.1 (Pan-India Freight Marketplace)"}
        params = {
            "q": query,
            "format": "json",
            "countrycodes": "in",
            "limit": 1,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    f"{self.nominatim_base_url}/search",
                    params=params,
                    headers=headers,
                )
                resp.raise_for_status()
                items = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=502,
                code="maps_upstream_error",
                message="Geocoding service temporarily unavailable",
            ) from exc

        if not items:
            raise AppError(
                status_code=422,
                code="location_not_found",
                message=f"Could not find Indian location matching '{query}'",
            )

        top = items[0]
        return GeocodeResult(
            lat=float(top["lat"]),
            lng=float(top["lon"]),
            formatted_address=top.get("display_name", query),
        )

    async def get_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
    ) -> RouteResult:
        o_lat, o_lng = origin
        d_lat, d_lng = destination
        coord_path = f"{o_lng},{o_lat};{d_lng},{d_lat}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    f"{self.osrm_base_url}/route/v1/driving/{coord_path}",
                    params={"overview": "full", "geometries": "geojson"},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(
                status_code=502,
                code="routing_upstream_error",
                message="Routing service temporarily unavailable",
            ) from exc

        routes = data.get("routes") or []
        if not routes:
            raise AppError(
                status_code=422,
                code="route_not_found",
                message="No road route found between origin and destination",
            )

        route = routes[0]
        coords: list[list[float]] = route["geometry"]["coordinates"]
        if len(coords) < 2:
            coords = [[o_lng, o_lat], [d_lng, d_lat]]

        wkt_points = ", ".join(f"{lng} {lat}" for lng, lat in coords)
        return RouteResult(
            route_coords=coords,
            route_wkt=f"LINESTRING({wkt_points})",
            distance_meters=int(round(route["distance"])),
            duration_seconds=int(round(route["duration"])),
        )
