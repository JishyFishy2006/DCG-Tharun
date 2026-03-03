"""Static configuration for venue categories and HTTP settings."""

from __future__ import annotations

CACHE_DIRNAME = ".cache"
DEFAULT_OUTPUT_PATH = "venues.json"
DEFAULT_RADIUS_MILES = 10.0
DEFAULT_LIMIT = 50
DEFAULT_REQUEST_TIMEOUT = 20
DEFAULT_REQUEST_DELAY_SECONDS = 1.0
DEFAULT_USER_AGENT = (
    "venue_finder/0.1 (+https://openstreetmap.org; local-cli-for-community-venues)"
)

NOMINATIM_ENDPOINT = "https://nominatim.openstreetmap.org/search"
OVERPASS_ENDPOINT = "https://overpass-api.de/api/interpreter"

CATEGORIES = {
    "public_library": {
        "label": "Public Library",
        "osm_filters": [{"amenity": "library"}],
    },
    "community_center": {
        "label": "Community Center",
        "osm_filters": [{"amenity": "community_centre"}],
    },
    "school": {
        "label": "School",
        "osm_filters": [{"amenity": "school"}],
    },
    "university": {
        "label": "University",
        "osm_filters": [
            {"amenity": "university"},
            {"amenity": "college"},
        ],
    },
    "faith_center": {
        "label": "Faith Center",
        "osm_filters": [{"amenity": "place_of_worship"}],
    },
    "stem_center": {
        "label": "STEM Center",
        "osm_filters": [
            {"tourism": "museum"},
            {"amenity": "arts_centre"},
        ],
    },
}

ADDRESS_CITY_KEYS = ("addr:city", "addr:town", "addr:village", "is_in:city")
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
