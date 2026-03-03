from __future__ import annotations

import csv
from pathlib import Path

import pytest
import requests

from venue_finder.core import (
    build_overpass_query,
    dedupe_venues,
    distance_miles,
    export_csv,
    extract_address,
    geocode_city_state,
    normalize_venue,
)
from venue_finder.models import Venue


class DummyResponse:
    def __init__(self, payload: object, status_code: int = 200) -> None:
        self._payload = payload
        self.status_code = status_code

    def json(self) -> object:
        return self._payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"status={self.status_code}")


class DummySession:
    def __init__(self, response: DummyResponse) -> None:
        self.response = response
        self.calls: list[dict] = []

    def get(self, url: str, **kwargs: object) -> DummyResponse:
        self.calls.append({"url": url, **kwargs})
        return self.response


def test_geocode_city_state_parses_response(tmp_path: Path) -> None:
    response = DummyResponse(
        [
            {
                "lat": "38.5449075",
                "lon": "-121.7405167",
                "display_name": "Davis, Yolo County, California, USA",
                "boundingbox": ["38.5", "38.6", "-121.8", "-121.7"],
            }
        ]
    )
    session = DummySession(response)

    result = geocode_city_state("Davis", "CA", session=session, cache_root=tmp_path)

    assert result.lat == pytest.approx(38.5449075)
    assert result.lon == pytest.approx(-121.7405167)
    assert result.display_name.startswith("Davis")
    assert len(result.bbox) == 4
    assert session.calls[0]["params"]["q"] == "Davis, CA, USA"


def test_build_overpass_query_contains_filters_and_radius() -> None:
    query = build_overpass_query(
        38.5449,
        -121.7405,
        16093,
        [{"amenity": "library"}, {"tourism": "museum"}],
    )

    assert 'node["amenity"="library"](around:16093,38.544900,-121.740500);' in query
    assert 'way["tourism"="museum"](around:16093,38.544900,-121.740500);' in query
    assert "out center tags;" in query


def test_extract_address_formats_display_address() -> None:
    address = extract_address(
        {
            "addr:housenumber": "123",
            "addr:street": "Main St",
            "addr:city": "Davis",
            "addr:state": "CA",
            "addr:postcode": "95616",
        }
    )

    assert address["display_address"] == "123 Main St, Davis, CA 95616"


def test_normalize_venue_handles_missing_address() -> None:
    venue = normalize_venue(
        {
            "type": "way",
            "id": 42,
            "center": {"lat": 38.54, "lon": -121.74},
            "tags": {"name": "Sample Space"},
        },
        "community_center",
    )

    assert venue is not None
    assert venue.name == "Sample Space"
    assert venue.display_address == ""


def test_dedupe_venues_uses_primary_then_secondary_keys() -> None:
    venues = [
        Venue(
            name="Library A",
            category_id="public_library",
            osm_type="node",
            osm_id=1,
            lat=38.5,
            lon=-121.7,
            street="Main St",
            postcode="95616",
            display_address="Main St, Davis, CA 95616",
        ),
        Venue(
            name="Library A",
            category_id="community_center",
            osm_type="node",
            osm_id=1,
            lat=38.5,
            lon=-121.7,
            street="Main St",
            postcode="95616",
            display_address="Main St, Davis, CA 95616",
        ),
        Venue(
            name="Library A",
            category_id="public_library",
            osm_type="way",
            osm_id=2,
            lat=38.5,
            lon=-121.7,
            street="2nd St",
            postcode="95618",
            display_address="2nd St, Davis, CA 95618",
        ),
    ]

    deduped = dedupe_venues(venues)

    assert len(deduped) == 2


def test_distance_miles_returns_expected_range() -> None:
    miles = distance_miles((38.5449, -121.7405), (38.5816, -121.4944))
    assert 13.0 < miles < 14.5


def test_export_csv_writes_headers_and_rows(tmp_path: Path) -> None:
    path = tmp_path / "venues.csv"
    venues = [
        Venue(
            name="Davis Library",
            category_id="public_library",
            osm_type="node",
            osm_id=10,
            lat=38.54,
            lon=-121.74,
            city="Davis",
            state="CA",
            postcode="95616",
            display_address="315 E 14th St, Davis, CA 95616",
            distance_miles=0.5,
        )
    ]

    export_csv(path, venues, category_labels={"public_library": "Public Library"})

    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert rows[0]["name"] == "Davis Library"
    assert rows[0]["category"] == "Public Library"
    assert rows[0]["osm_url"].endswith("/node/10")
