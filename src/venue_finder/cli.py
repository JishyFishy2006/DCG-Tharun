"""Command-line interface for venue finding."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import requests

from .config import (
    CATEGORIES,
    DEFAULT_LIMIT,
    DEFAULT_OUTPUT_PATH,
    DEFAULT_RADIUS_MILES,
    DEFAULT_REQUEST_DELAY_SECONDS,
)
from .core import (
    add_distances,
    dedupe_venues,
    export_csv,
    export_json,
    geocode_city_state,
    normalize_venues,
    overpass_search,
    sort_and_limit_venues,
    write_json,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="venue_finder",
        description="Geocode a city/state and find nearby venues from OpenStreetMap.",
        epilog=(
            'Examples: python -m venue_finder --city "Davis" --state "CA" '
            'or python -m venue_finder "San Francisco" "CA"'
        ),
    )
    parser.add_argument(
        "city_positional",
        nargs="?",
        help="City to search from (legacy positional form)",
    )
    parser.add_argument(
        "state_positional",
        nargs="?",
        help="US state or abbreviation (legacy positional form)",
    )
    parser.add_argument(
        "--city",
        dest="city",
        help='City to search from, for example "Davis" or "San Francisco"',
    )
    parser.add_argument(
        "--state",
        dest="state",
        help='US state or abbreviation, for example "CA" or "New Mexico"',
    )
    parser.add_argument(
        "--radius-miles",
        type=float,
        default=DEFAULT_RADIUS_MILES,
        help="Search radius in miles",
    )
    parser.add_argument(
        "--categories",
        default=",".join(CATEGORIES.keys()),
        help="Comma-separated category ids to search",
    )
    parser.add_argument(
        "--out",
        default=DEFAULT_OUTPUT_PATH,
        help="JSON output path",
    )
    parser.add_argument(
        "--csv-out",
        help="Optional CSV output path",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_LIMIT,
        help="Maximum number of venues to output after sorting",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only geocode the input and print the center point",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Write combined raw Overpass payloads to debug_overpass.json",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Disable local file caching under .cache/",
    )
    return parser


def parse_category_ids(raw_value: str) -> list[str]:
    category_ids = [item.strip() for item in raw_value.split(",") if item.strip()]
    invalid = [item for item in category_ids if item not in CATEGORIES]
    if invalid:
        valid = ", ".join(sorted(CATEGORIES))
        raise ValueError(f"Unknown categories: {', '.join(invalid)}. Valid categories: {valid}")
    return category_ids


def resolve_location_args(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
) -> tuple[str, str]:
    city = (args.city or args.city_positional or "").strip()
    state = (args.state or args.state_positional or "").strip()

    if not city or not state:
        parser.error("both city and state are required; prefer --city and --state")

    return city, state


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    city, state = resolve_location_args(parser, args)

    try:
        category_ids = parse_category_ids(args.categories)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    use_cache = not args.no_cache
    radius_m = max(1, round(args.radius_miles * 1609.344))
    print(
        "OK: parsed inputs city/state/radius/out "
        f"-> {city}/{state}/{args.radius_miles}/{args.out}"
    )

    try:
        with requests.Session() as session:
            geocode = geocode_city_state(
                city,
                state,
                session=session,
                use_cache=use_cache,
            )
            print(
                f"Geocoded {city}, {state} -> "
                f"{geocode.lat:.6f}, {geocode.lon:.6f}"
            )
            print(f"Display name: {geocode.display_name}")
            if args.dry_run:
                return 0

            raw_payloads: dict[str, dict] = {}
            raw_venues = []
            for index, category_id in enumerate(category_ids):
                if index > 0:
                    time.sleep(DEFAULT_REQUEST_DELAY_SECONDS)
                category = CATEGORIES[category_id]
                payload = overpass_search(
                    geocode.lat,
                    geocode.lon,
                    radius_m,
                    category_id=category_id,
                    osm_filters=category["osm_filters"],
                    session=session,
                    use_cache=use_cache,
                )
                raw_payloads[category_id] = payload
                raw_venues.extend(
                    normalize_venues(payload.get("elements", []), category_id)
                )
    except LookupError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Request failed: {exc}", file=sys.stderr)
        return 1

    deduped = dedupe_venues(raw_venues)
    add_distances(deduped, (geocode.lat, geocode.lon))
    ordered = sort_and_limit_venues(deduped, args.limit)
    category_labels = {category_id: CATEGORIES[category_id]["label"] for category_id in category_ids}

    export_json(Path(args.out), ordered, category_labels=category_labels)
    if args.csv_out:
        export_csv(Path(args.csv_out), ordered, category_labels=category_labels)
    if args.debug:
        write_json(Path("debug_overpass.json"), raw_payloads)

    print(f"Found {len(raw_venues)} raw -> {len(deduped)} deduped")
    print(f"Wrote {len(ordered)} venues to {args.out}")
    if args.csv_out:
        print(f"Wrote CSV to {args.csv_out}")
    print("Warning: OSM coverage varies; some venues may be missing addresses.")
    return 0


def main(argv: list[str] | None = None) -> int:
    return run(argv)
