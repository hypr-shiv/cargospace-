import math


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r_km = 6371.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r_km * math.asin(min(1.0, math.sqrt(a)))


def project_point_onto_route(
    route_coords: list[list[float]],
    lat: float,
    lng: float,
) -> tuple[float, float]:
    """
    Returns (min_distance_km, fraction_along_route in [0, 1]).
    route_coords is [[lng, lat], ...].
    """
    if len(route_coords) < 2:
        if not route_coords:
            return float("inf"), 0.0
        r_lng, r_lat = route_coords[0]
        return haversine_km(lat, lng, r_lat, r_lng), 0.0

    seg_lengths: list[float] = []
    for i in range(len(route_coords) - 1):
        lng1, lat1 = route_coords[i]
        lng2, lat2 = route_coords[i + 1]
        seg_lengths.append(haversine_km(lat1, lng1, lat2, lng2))

    total_len = sum(seg_lengths)
    if total_len <= 1e-6:
        r_lng, r_lat = route_coords[0]
        return haversine_km(lat, lng, r_lat, r_lng), 0.0

    best_dist = float("inf")
    best_cum_km = 0.0
    cum_km = 0.0

    for i in range(len(route_coords) - 1):
        lng1, lat1 = route_coords[i]
        lng2, lat2 = route_coords[i + 1]
        seg_km = seg_lengths[i]

        cos_lat = math.cos(math.radians((lat1 + lat2) / 2))
        ax, ay = lng1 * cos_lat, lat1
        bx, by = lng2 * cos_lat, lat2
        px, py = lng * cos_lat, lat

        dx, dy = bx - ax, by - ay
        denom = dx * dx + dy * dy
        t = 0.0 if denom <= 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))

        proj_lat = lat1 + t * (lat2 - lat1)
        proj_lng = lng1 + t * (lng2 - lng1)
        dist_km = haversine_km(lat, lng, proj_lat, proj_lng)

        if dist_km < best_dist:
            best_dist = dist_km
            best_cum_km = cum_km + t * seg_km

        cum_km += seg_km

    return best_dist, best_cum_km / total_len


def matches_corridor(
    route_coords: list[list[float]],
    pickup_lat: float,
    pickup_lng: float,
    drop_lat: float,
    drop_lng: float,
    pickup_radius_km: float,
    drop_radius_km: float,
) -> tuple[bool, float, float]:
    p_dist, p_frac = project_point_onto_route(route_coords, pickup_lat, pickup_lng)
    d_dist, d_frac = project_point_onto_route(route_coords, drop_lat, drop_lng)
    ok = p_dist <= pickup_radius_km and d_dist <= drop_radius_km and p_frac < d_frac
    return ok, p_dist, d_dist
