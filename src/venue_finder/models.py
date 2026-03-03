"""Core dataclasses used by the CLI."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass
class GeocodeResult:
    lat: float
    lon: float
    display_name: str
    bbox: list[float]

    @classmethod
    def from_mapping(cls, payload: dict) -> "GeocodeResult":
        return cls(
            lat=float(payload["lat"]),
            lon=float(payload["lon"]),
            display_name=str(payload.get("display_name", "")),
            bbox=[float(value) for value in payload.get("bbox", payload.get("boundingbox", []))],
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Venue:
    name: str | None
    category_id: str
    osm_type: str
    osm_id: int
    lat: float
    lon: float
    housenumber: str | None = None
    street: str | None = None
    city: str | None = None
    state: str | None = None
    postcode: str | None = None
    display_address: str = ""
    distance_miles: float | None = None

    @property
    def osm_url(self) -> str:
        return f"https://www.openstreetmap.org/{self.osm_type}/{self.osm_id}"

    def to_dict(self, category_label: str | None = None) -> dict:
        payload = asdict(self)
        payload["category"] = category_label or self.category_id
        payload["osm_url"] = self.osm_url
        return payload
