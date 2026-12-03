"""Location lookup, pedestrian routing, and route-obstacle matching for SafeRoute.

Geocoding and routing are user-triggered network services. Results are not saved
in the reports database; only a small local geocoding cache is maintained.
"""
from __future__ import annotations

import json
import math
import threading
import time
from pathlib import Path
from typing import Any

import requests

from accessibility import calculate_profile_scores, priority_level
from config import (
    GEOCODING_CACHE_PATH,
    IMPACT_MATRIX,
    NOMINATIM_URL,
    PROFILES,
    ROUTING_FOOT_URL,
    ROUTE_OBSTACLE_CORRIDOR_M,
    ROUTE_PROFILE_IMPACT_MIN,
)

APP_USER_AGENT = "SafeRoute-University-Prototype/1.0 (user-triggered place lookup)"
REQUEST_TIMEOUT = (6, 25)

_geocode_lock = threading.Lock()
_route_lock = threading.Lock()
_last_geocode_request = 0.0
_last_route_request = 0.0


class RouteServiceError(RuntimeError):
    """Raised when a place lookup or walking-route request cannot be completed."""


def _pace_request(lock: threading.Lock, last_name: str, minimum_interval: float = 1.05) -> None:
    """Keep requests to public OSM services at or below one request per second."""
    global _last_geocode_request, _last_route_request
    with lock:
        previous = _last_geocode_request if last_name == "geocode" else _last_route_request
        wait_for = minimum_interval - (time.monotonic() - previous)
        if wait_for > 0:
            time.sleep(wait_for)
        now = time.monotonic()
        if last_name == "geocode":
            _last_geocode_request = now
        else:
            _last_route_request = now


def _load_geocode_cache(cache_path: Path) -> dict[str, list[dict[str, Any]]]:
    try:
        if cache_path.exists():
            data = json.loads(cache_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}
    return {}


def _write_geocode_cache(cache_path: Path, cache: dict[str, list[dict[str, Any]]]) -> None:
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = cache_path.with_suffix(cache_path.suffix + ".tmp")
    temporary.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(cache_path)


def geocode_place(query: str, cache_path: Path | None = None, http_session=None) -> list[dict[str, Any]]:
    """Resolve a user-entered place/landmark to up to three OSM candidates.

    This is deliberately not an autocomplete function. It is called only after
    a user submits the Journey Planner form. Results are cached locally.
    """
    cleaned = " ".join(str(query or "").split())
    if len(cleaned) < 3:
        raise RouteServiceError("Enter a more specific place name or landmark (at least 3 characters).")

    cache_path = Path(cache_path or GEOCODING_CACHE_PATH)
    cache_key = cleaned.casefold()
    cache = _load_geocode_cache(cache_path)
    if cache_key in cache:
        return cache[cache_key]

    _pace_request(_geocode_lock, "geocode")
    client = http_session or requests
    try:
        response = client.get(
            NOMINATIM_URL,
            params={"q": cleaned, "format": "jsonv2", "limit": 3},
            headers={"User-Agent": APP_USER_AGENT, "Accept-Language": "en"},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise RouteServiceError(
            "The place lookup service is unavailable. Check your internet connection and try again."
        ) from exc
    except (ValueError, TypeError) as exc:
        raise RouteServiceError("The place lookup service returned an unreadable response.") from exc

    candidates: list[dict[str, Any]] = []
    for item in payload if isinstance(payload, list) else []:
        try:
            lat, lon = float(item["lat"]), float(item["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        candidates.append({
            "label": str(item.get("display_name") or item.get("name") or cleaned),
            "name": str(item.get("name") or cleaned),
            "latitude": lat,
            "longitude": lon,
        })

    cache[cache_key] = candidates
    try:
        _write_geocode_cache(cache_path, cache)
    except OSError:
        # Cache failure should not block a user-triggered place lookup.
        pass
    return candidates


def get_walking_route(start: dict[str, Any], end: dict[str, Any], http_session=None) -> dict[str, Any]:
    """Request a pedestrian route from the FOSSGIS OSRM foot-profile service."""
    try:
        start_lat, start_lon = float(start["latitude"]), float(start["longitude"])
        end_lat, end_lon = float(end["latitude"]), float(end["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise RouteServiceError("The selected starting point or destination is invalid.") from exc

    coordinates = f"{start_lon:.6f},{start_lat:.6f};{end_lon:.6f},{end_lat:.6f}"
    url = f"{ROUTING_FOOT_URL.rstrip('/')}/{coordinates}"
    _pace_request(_route_lock, "route")
    client = http_session or requests
    try:
        response = client.get(
            url,
            params={"overview": "full", "geometries": "geojson", "steps": "true", "alternatives": "false"},
            headers={"User-Agent": APP_USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.RequestException as exc:
        raise RouteServiceError(
            "The walking-route service is unavailable. Check your internet connection and try again."
        ) from exc
    except (ValueError, TypeError) as exc:
        raise RouteServiceError("The routing service returned an unreadable response.") from exc

    if payload.get("code") != "Ok" or not payload.get("routes"):
        code = payload.get("code", "Unknown error")
        raise RouteServiceError(f"No pedestrian route could be calculated ({code}). Try more precise nearby landmarks.")

    route = payload["routes"][0]
    coordinates_geojson = route.get("geometry", {}).get("coordinates", [])
    if len(coordinates_geojson) < 2:
        raise RouteServiceError("The routing service did not return enough route geometry to display.")

    return {
        "coordinates": coordinates_geojson,  # GeoJSON order: [longitude, latitude]
        "distance_m": float(route.get("distance", 0.0)),
        "duration_s": float(route.get("duration", 0.0)),
        "provider": "FOSSGIS OSRM pedestrian profile",
        "attribution": "© OpenStreetMap contributors · Routing: FOSSGIS OSRM",
    }


def point_to_segment_distance_m(point_lat: float, point_lon: float, a: list[float], b: list[float]) -> float:
    """Approximate point-to-segment distance in metres using a local projection."""
    radius = 6_371_000.0
    reference_lat = math.radians(float(point_lat))
    cos_lat = max(1e-8, math.cos(reference_lat))

    def xy(lon: float, lat: float) -> tuple[float, float]:
        x = math.radians(float(lon) - float(point_lon)) * radius * cos_lat
        y = math.radians(float(lat) - float(point_lat)) * radius
        return x, y

    ax, ay = xy(a[0], a[1])
    bx, by = xy(b[0], b[1])
    dx, dy = bx - ax, by - ay
    denominator = dx * dx + dy * dy
    if denominator <= 1e-12:
        return math.hypot(ax, ay)
    t = max(0.0, min(1.0, -(ax * dx + ay * dy) / denominator))
    nearest_x, nearest_y = ax + t * dx, ay + t * dy
    return math.hypot(nearest_x, nearest_y)


def point_to_route_distance_m(point_lat: float, point_lon: float, route_coordinates: list[list[float]]) -> float:
    """Return the minimum distance from a point to a GeoJSON route polyline."""
    if not route_coordinates:
        return math.inf
    if len(route_coordinates) == 1:
        return point_to_segment_distance_m(point_lat, point_lon, route_coordinates[0], route_coordinates[0])
    return min(
        point_to_segment_distance_m(point_lat, point_lon, route_coordinates[index], route_coordinates[index + 1])
        for index in range(len(route_coordinates) - 1)
    )


def find_profile_route_obstacles(
    route_coordinates: list[list[float]],
    reports: list[dict[str, Any]],
    profile_label: str,
    corridor_m: float = ROUTE_OBSTACLE_CORRIDOR_M,
    minimum_impact: int = ROUTE_PROFILE_IMPACT_MIN,
) -> list[dict[str, Any]]:
    """Find active, profile-relevant reports within the route corridor."""
    profile_key = PROFILES.get(profile_label)
    if profile_key is None:
        raise ValueError("Choose a supported pedestrian profile.")

    matches = []
    active_reports = [r for r in reports if r.get("status") != "Resolved"]
    for report in active_reports:
        impact = IMPACT_MATRIX.get(report.get("category"), {}).get(profile_key, 0)
        if impact < minimum_impact:
            continue
        distance = point_to_route_distance_m(
            float(report["latitude"]), float(report["longitude"]), route_coordinates
        )
        if distance <= corridor_m:
            assessment = calculate_profile_scores(report, reports)
            matches.append({
                **report,
                "route_distance_m": round(distance, 1),
                "profile_impact": impact,
                "profile_score": assessment["profile_scores"][profile_label],
                "priority": priority_level(assessment["profile_scores"][profile_label]),
            })
    matches.sort(key=lambda item: (item["route_distance_m"], -item["profile_score"]))
    return matches


def format_duration(duration_s: float) -> str:
    minutes = max(1, round(float(duration_s) / 60))
    hours, remaining = divmod(minutes, 60)
    if hours:
        return f"{hours} hr {remaining} min" if remaining else f"{hours} hr"
    return f"{remaining} min"
