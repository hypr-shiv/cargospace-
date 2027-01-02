import httpx

from app.core.exceptions import AppError
from app.integrations.base import GeocodeResult, RouteResult


def _decode_polyline(encoded: str) -> list[list[float]]:
    """Decodes an encoded polyline string into [[lng, lat], ...] coordinates."""
    coords: list[list[float]] = []
    index = 0
    lat = 0
    lng = 0
    length = len(encoded)
    while index < length:
        for is_lng in (False, True):
            shift = 0
            result = 0
            while index < length:
                b = ord(encoded[index]) - 63
                index += 1
                result |= (b & 0x1F) << shift
                shift += 5
                if b < 0x20:
                    break
            delta = ~(result >> 1) if (result & 1) else (result >> 1)
            if is_lng:
                lng += delta
            else:
                lat += delta
        coords.append([round(lng / 1e5, 6), round(lat / 1e5, 6)])
    return coords


class GoogleMapsProvider:
    """Phase 2 Google Maps Platform Geocoding + Directions adapter (5s timeout)."""

    def __init__(self, api_key: str, timeout_seconds: float = 5.0) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    async def geocode(self, query: str) -> GeocodeResult:
        if not self.api_key:
            raise AppError(503, "maps_not_configured", "GOOGLE_MAPS_API_KEY is not configured")
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    "https://maps.googleapis.com/maps/api/geocode/json",
                    params={"address": query, "region": "in", "key": self.api_key},
                )
                resp.raise_for_status()
                payload = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(502, "google_maps_error", "Google Geocoding failed") from exc

        results = payload.get("results") or []
        if not results:
            raise AppError(422, "location_not_found", f"Could not geocode '{query}'")
        top = results[0]
        loc = top["geometry"]["location"]
        return GeocodeResult(
            lat=float(loc["lat"]),
            lng=float(loc["lng"]),
            formatted_address=top.get("formatted_address", query),
        )

    async def get_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
    ) -> RouteResult:
        if not self.api_key:
            raise AppError(503, "maps_not_configured", "GOOGLE_MAPS_API_KEY is not configured")
        o_lat, o_lng = origin
        d_lat, d_lng = destination
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    "https://maps.googleapis.com/maps/api/directions/json",
                    params={
                        "origin": f"{o_lat},{o_lng}",
                        "destination": f"{d_lat},{d_lng}",
                        "departure_time": "now",
                        "key": self.api_key,
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(502, "google_routing_error", "Google Directions failed") from exc

        routes = payload.get("routes") or []
        if not routes:
            raise AppError(422, "route_not_found", "No road route found via Google Maps")
        route = routes[0]
        leg = route["legs"][0]
        poly = route.get("overview_polyline", {}).get("points", "")
        coords = _decode_polyline(poly) if poly else [[o_lng, o_lat], [d_lng, d_lat]]
        if len(coords) < 2:
            coords = [[o_lng, o_lat], [d_lng, d_lat]]
        wkt = ", ".join(f"{lng} {lat}" for lng, lat in coords)
        duration = leg.get("duration_in_traffic", leg["duration"])["value"]
        return RouteResult(
            route_coords=coords,
            route_wkt=f"LINESTRING({wkt})",
            distance_meters=int(leg["distance"]["value"]),
            duration_seconds=int(duration),
        )


class MapplsProvider:
    """Phase 2 Mappls (MapmyIndia) transport-nagar geocoding & highway routing adapter."""

    def __init__(self, rest_key: str, timeout_seconds: float = 5.0) -> None:
        self.rest_key = rest_key
        self.timeout_seconds = timeout_seconds

    async def geocode(self, query: str) -> GeocodeResult:
        if not self.rest_key:
            raise AppError(503, "maps_not_configured", "MAPPLS_REST_KEY is not configured")
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    "https://atlas.mappls.com/api/places/geocode",
                    params={"address": query, "region": "IND"},
                    headers={"Authorization": f"bearer {self.rest_key}"},
                )
                resp.raise_for_status()
                payload = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(502, "mappls_error", "Mappls geocoding failed") from exc

        hits = payload.get("copResults") or []
        top = hits[0] if isinstance(hits, list) and hits else hits
        if not top or "latitude" not in top:
            raise AppError(422, "location_not_found", f"Mappls could not find '{query}'")
        return GeocodeResult(
            lat=float(top["latitude"]),
            lng=float(top["longitude"]),
            formatted_address=top.get("formattedAddress", query),
        )

    async def get_route(
        self,
        origin: tuple[float, float],
        destination: tuple[float, float],
    ) -> RouteResult:
        if not self.rest_key:
            raise AppError(503, "maps_not_configured", "MAPPLS_REST_KEY is not configured")
        o_lat, o_lng = origin
        d_lat, d_lng = destination
        coord_path = f"{o_lng},{o_lat};{d_lng},{d_lat}"
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                resp = await client.get(
                    f"https://apis.mappls.com/advancedmaps/v1/{self.rest_key}/route_adv/driving/{coord_path}",
                    params={"geometries": "geojson", "overview": "full"},
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPError as exc:
            raise AppError(502, "mappls_routing_error", "Mappls routing failed") from exc

        routes = data.get("routes") or []
        if not routes:
            raise AppError(422, "route_not_found", "No route found via Mappls")
        route = routes[0]
        coords = route.get("geometry", {}).get("coordinates") or [
            [o_lng, o_lat],
            [d_lng, d_lat],
        ]
        wkt = ", ".join(f"{lng} {lat}" for lng, lat in coords)
        return RouteResult(
            route_coords=coords,
            route_wkt=f"LINESTRING({wkt})",
            distance_meters=int(round(route["distance"])),
            duration_seconds=int(round(route["duration"])),
        )
