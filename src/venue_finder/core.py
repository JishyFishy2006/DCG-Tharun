"""Core operations for geocoding, venue search, normalization, and export."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import time
from pathlib import Path
from typing import Any

import requests

from .config import (
    ADDRESS_CITY_KEYS,
    CACHE_DIRNAME,
    DEFAULT_REQUEST_TIMEOUT,
    DEFAULT_USER_AGENT,
    NOMINATIM_ENDPOINT,
    OVERPASS_ENDPOINT,
    RETRYABLE_STATUS_CODES,
)
from .models import GeocodeResult, Venue


def slugify(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")
    return normalized or "value"


def ensure_cache_dir(cache_root: Path | None = None) -> Path:
    root = cache_root or Path.cwd() / CACHE_DIRNAME
    root.mkdir(parents=True, exist_ok=True)
    return root


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def request_with_retry(
    method: str,
    url: str,
    *,
    session: requests.Session | None = None,
    retries: int = 1,
    backoff_seconds: float = 1.0,
    timeout: int = DEFAULT_REQUEST_TIMEOUT,
    **kwargs: Any,
) -> requests.Response:
    client: Any = session or requests
    last_error: Exception | None = None

    for attempt in range(retries + 1):
        try:
            response = getattr(client, method.lower())(url, timeout=timeout, **kwargs)
        except requests.RequestException as exc:
            last_error = exc
            if attempt >= retries:
                break
            time.sleep(backoff_seconds * (attempt + 1))
            continue

        if response.status_code in RETRYABLE_STATUS_CODES and attempt < retries:
            time.sleep(backoff_seconds * (attempt + 1))
            continue

        response.raise_for_status()
        return response

    if last_error is not None:
        raise RuntimeError(f"Request failed for {url}: {last_error}") from last_error
    raise RuntimeError(f"Request failed for {url} after {retries + 1} attempts")


def geocode_city_state(
    city: str,
    state: str,
    *,
    session: requests.Session | None = None,
    cache_root: Path | None = None,
    use_cache: bool = True,
    user_agent: str = DEFAULT_USER_AGENT,
) -> GeocodeResult:
    cache_path = ensure_cache_dir(cache_root) / f"geocode_{slugify(city)}_{slugify(state)}.json"
    if use_cache and cache_path.exists():
        return GeocodeResult.from_mapping(read_json(cache_path))

    query = f"{city}, {state}, USA"
    response = request_with_retry(
        "get",
        NOMINATIM_ENDPOINT,
        session=session,
        retries=1,
        backoff_seconds=1.0,
        headers={"User-Agent": user_agent, "Accept": "application/json"},
        params={"q": query, "format": "json", "limit": 1},
    )
    payload = response.json()
    if not payload:
        raise LookupError(f"No geocoding result found for {city}, {state}.")

    result = GeocodeResult.from_mapping(payload[0])
    if use_cache:
        write_json(cache_path, result.to_dict())
    return result


def build_overpass_query(
    lat: float,
    lon: float,
    radius_m: int,
    osm_filters: list[dict[str, str]],
) -> str:
    clauses: list[str] = []
    for osm_filter in osm_filters:
        filter_expr = "".join(
            f'["{key}"="{value}"]' for key, value in sorted(osm_filter.items())
        )
        for osm_type in ("node", "way", "relation"):
            clauses.append(
                f"  {osm_type}{filter_expr}(around:{radius_m},{lat:.6f},{lon:.6f});"
            )
    return "\n".join(
        [
            "[out:json][timeout:25];",
            "(",
            *clauses,
            ");",
            "out center tags;",
        ]
    )


def overpass_search(
    lat: float,
    lon: float,
    radius_m: int,
    *,
    category_id: str,
    osm_filters: list[dict[str, str]],
    session: requests.Session | None = None,
    cache_root: Path | None = None,
    use_cache: bool = True,
    user_agent: str = DEFAULT_USER_AGENT,
) -> dict[str, Any]:
    query = build_overpass_query(lat, lon, radius_m, osm_filters)
    query_hash = hashlib.sha1(query.encode("utf-8")).hexdigest()[:12]
    cache_path = ensure_cache_dir(cache_root) / (
        f"overpass_{slugify(category_id)}_{slugify(f'{lat:.4f}_{lon:.4f}_{radius_m}')}_{query_hash}.json"
    )
    if use_cache and cache_path.exists():
        return read_json(cache_path)

    response = request_with_retry(
        "post",
        OVERPASS_ENDPOINT,
        session=session,
        retries=2,
        backoff_seconds=1.5,
        headers={"User-Agent": user_agent, "Accept": "application/json"},
        data={"data": query},
    )
    payload = response.json()
    if use_cache:
        write_json(cache_path, payload)
    return payload


def extract_address(tags: dict[str, Any]) -> dict[str, str | None]:
    housenumber = _clean_str(tags.get("addr:housenumber"))
    street = _clean_str(tags.get("addr:street"))
    city = _first_nonempty(tags, ADDRESS_CITY_KEYS)
    state = _clean_str(tags.get("addr:state"))
    postcode = _clean_str(tags.get("addr:postcode"))

    street_line = " ".join(part for part in (housenumber, street) if part)
    state_postcode = " ".join(part for part in (state, postcode) if part)
    display_parts = [part for part in (street_line, city, state_postcode) if part]

    return {
        "housenumber": housenumber,
        "street": street,
        "city": city,
        "state": state,
        "postcode": postcode,
        "display_address": ", ".join(display_parts),
    }


def normalize_venue(element: dict[str, Any], category_id: str) -> Venue | None:
    tags = element.get("tags", {})
    lat = element.get("lat")
    lon = element.get("lon")
    if lat is None or lon is None:
        center = element.get("center", {})
        lat = center.get("lat")
        lon = center.get("lon")
    if lat is None or lon is None:
        return None

    address = extract_address(tags)
    return Venue(
        name=_clean_str(tags.get("name")),
        category_id=category_id,
        osm_type=str(element["type"]),
        osm_id=int(element["id"]),
        lat=float(lat),
        lon=float(lon),
        housenumber=address["housenumber"],
        street=address["street"],
        city=address["city"],
        state=address["state"],
        postcode=address["postcode"],
        display_address=str(address["display_address"]),
    )


def normalize_venues(elements: list[dict[str, Any]], category_id: str) -> list[Venue]:
    venues: list[Venue] = []
    for element in elements:
        venue = normalize_venue(element, category_id)
        if venue is not None:
            venues.append(venue)
    return venues


def dedupe_venues(venues: list[Venue]) -> list[Venue]:
    deduped: list[Venue] = []
    seen_primary: set[tuple[str, int]] = set()
    seen_secondary: set[str] = set()

    for venue in venues:
        primary_key = (venue.osm_type, venue.osm_id)
        if primary_key in seen_primary:
            continue

        secondary_key = _secondary_dedupe_key(venue)
        if secondary_key and secondary_key in seen_secondary:
            continue

        seen_primary.add(primary_key)
        if secondary_key:
            seen_secondary.add(secondary_key)
        deduped.append(venue)

    return deduped


def distance_miles(
    center_latlon: tuple[float, float],
    venue_latlon: tuple[float, float],
) -> float:
    radius_earth_miles = 3958.7613
    lat1, lon1 = map(math.radians, center_latlon)
    lat2, lon2 = map(math.radians, venue_latlon)
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    hav = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    )
    return radius_earth_miles * 2 * math.asin(math.sqrt(hav))


def add_distances(
    venues: list[Venue],
    center_latlon: tuple[float, float],
) -> list[Venue]:
    for venue in venues:
        venue.distance_miles = distance_miles(center_latlon, (venue.lat, venue.lon))
    return venues


def sort_and_limit_venues(venues: list[Venue], limit: int | None = None) -> list[Venue]:
    ordered = sorted(
        venues,
        key=lambda venue: (
            venue.distance_miles is None,
            venue.distance_miles if venue.distance_miles is not None else float("inf"),
            (venue.name or "").lower(),
        ),
    )
    if limit is None:
        return ordered
    return ordered[:limit]


def export_json(
    path: Path,
    venues: list[Venue],
    *,
    category_labels: dict[str, str],
) -> None:
    records = [venue.to_dict(category_labels.get(venue.category_id)) for venue in venues]
    write_json(path, records)


def export_csv(
    path: Path,
    venues: list[Venue],
    *,
    category_labels: dict[str, str],
) -> None:
    fieldnames = [
        "name",
        "category",
        "display_address",
        "city",
        "state",
        "postcode",
        "lat",
        "lon",
        "distance_miles",
        "osm_url",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for venue in venues:
            writer.writerow(
                {
                    "name": venue.name or "",
                    "category": category_labels.get(venue.category_id, venue.category_id),
                    "display_address": venue.display_address,
                    "city": venue.city or "",
                    "state": venue.state or "",
                    "postcode": venue.postcode or "",
                    "lat": venue.lat,
                    "lon": venue.lon,
                    "distance_miles": (
                        round(venue.distance_miles, 3)
                        if venue.distance_miles is not None
                        else ""
                    ),
                    "osm_url": venue.osm_url,
                }
            )


def _clean_str(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _first_nonempty(tags: dict[str, Any], keys: tuple[str, ...]) -> str | None:
    for key in keys:
        value = _clean_str(tags.get(key))
        if value:
            return value
    return None


def _secondary_dedupe_key(venue: Venue) -> str | None:
    if not venue.name:
        return None
    street_key = (venue.street or venue.display_address or "").strip().lower()
    postcode_key = (venue.postcode or "").strip().lower()
    if not street_key and not postcode_key:
        return None
    return "|".join((venue.name.strip().lower(), street_key, postcode_key))
