from __future__ import annotations

import os

import pytest
import requests

from venue_finder.config import CATEGORIES
from venue_finder.core import geocode_city_state, normalize_venues, overpass_search


RUN_INTEGRATION = os.getenv("VENUE_FINDER_RUN_INTEGRATION") == "1"
pytestmark = pytest.mark.integration


@pytest.mark.skipif(
    not RUN_INTEGRATION,
    reason="Set VENUE_FINDER_RUN_INTEGRATION=1 to run live integration tests.",
)
@pytest.mark.parametrize(
    ("city", "state"),
    [("Davis", "CA"), ("Sacramento", "CA"), ("Reno", "NV")],
)
def test_live_search_returns_at_least_one_library_or_community_center(
    city: str,
    state: str,
) -> None:
    with requests.Session() as session:
        geocode = geocode_city_state(city, state, session=session, use_cache=False)
        assert geocode.display_name

        total = 0
        for category_id in ("public_library", "community_center"):
            payload = overpass_search(
                geocode.lat,
                geocode.lon,
                16093,
                category_id=category_id,
                osm_filters=CATEGORIES[category_id]["osm_filters"],
                session=session,
                use_cache=False,
            )
            total += len(normalize_venues(payload.get("elements", []), category_id))

        assert total >= 1
