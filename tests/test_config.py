from __future__ import annotations

from venue_finder.config import CATEGORIES


def test_categories_have_expected_schema() -> None:
    for category_id, category in CATEGORIES.items():
        assert category_id
        assert isinstance(category["label"], str)
        assert category["label"]
        assert isinstance(category["osm_filters"], list)
        assert category["osm_filters"]
        for osm_filter in category["osm_filters"]:
            assert isinstance(osm_filter, dict)
            assert osm_filter
