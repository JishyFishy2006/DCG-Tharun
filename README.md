# venue-finder

CLI for geocoding a US city/state and finding nearby community venues with
Nominatim and Overpass.

## Requirements

- Python 3.9+
- Internet access to:
  - `nominatim.openstreetmap.org`
  - `overpass-api.de`

## Install

Install the dependencies from the repo root:

```bash
python3 -m pip install -r requirements.txt
```

## How To Run

Recommended form with explicit flags:

```bash
python3 -m venue_finder --city "Davis" --state "CA" --radius-miles 10 --out venues.json
```

If you also want CSV output:

```bash
python3 -m venue_finder --city "Davis" --state "CA" --radius-miles 10 --out venues.json --csv-out venues.csv
```

For a city with multiple words:

```bash
python3 -m venue_finder --city "San Francisco" --state "CA" --dry-run
```

The older positional form still works, but the explicit `--city` and `--state`
flags are clearer:

```bash
python3 -m venue_finder "San Francisco" "CA" --dry-run
```

## Useful Options

- `--city`: city name
- `--state`: state abbreviation or full state name
- `--radius-miles`: search radius in miles
- `--categories`: comma-separated category ids
- `--out`: JSON output path
- `--csv-out`: optional CSV output path
- `--limit`: maximum number of venues returned
- `--dry-run`: only geocode the city/state and print lat/lon
- `--debug`: save raw Overpass responses to `debug_overpass.json`
- `--no-cache`: disable `.cache/` usage

## Category IDs

Available categories:

- `public_library`
- `community_center`
- `school`
- `university`
- `faith_center`
- `stem_center`

Example with category filtering:

```bash
python3 -m venue_finder --city "Davis" --state "CA" --categories public_library,community_center --csv-out venues.csv
```

## Output

- JSON output contains normalized venue records
- CSV output contains:
  - `name`
  - `category`
  - `display_address`
  - `city`
  - `state`
  - `postcode`
  - `lat`
  - `lon`
  - `distance_miles`
  - `osm_url`

## Notes

- The tool caches geocoding and Overpass responses under `.cache/` by default.
- OpenStreetMap coverage varies by area, so some venues may be missing or may
  not include full address data.
