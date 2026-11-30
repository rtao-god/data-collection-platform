from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any

SOURCE_CATEGORY = "recording_and_rehearsal_studio"
GEOGRAPHY_REVISION = "berlin_official_boundary_v1"


def _inside_ring(point: list[float], ring: list[list[float]]) -> bool:
    x, y = point
    inside = False
    for index, start in enumerate(ring):
        end = ring[(index + 1) % len(ring)]
        if (start[1] > y) != (end[1] > y) and x < (end[0] - start[0]) * (y - start[1]) / (end[1] - start[1]) + start[0]:
            inside = not inside
    return inside


def _inside_berlin(point: list[float], geometry: dict[str, Any]) -> bool:
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    return any(
        _inside_ring(point, polygon[0]) and not any(_inside_ring(point, hole) for hole in polygon[1:])
        for polygon in polygons
    )


def _address_key(properties: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    for address in properties.get("addresses", []):
        value = address.get("freeform")
        if isinstance(value, str) and value.strip():
            normalized = unicodedata.normalize("NFKC", value).casefold()
            return re.sub(r"\s+", " ", normalized).strip(), address
    return None


def collect_overture_candidates(source_path: Path, boundary_path: Path, release: str) -> dict[str, Any]:
    boundary = json.loads(boundary_path.read_text(encoding="utf-8"))
    geometries = [item["geometry"] for item in boundary["features"]] if boundary["type"] == "FeatureCollection" else [boundary["geometry"]]
    digest = hashlib.sha256()
    groups: dict[str, dict[str, Any]] = {}
    without_address: list[dict[str, Any]] = []
    unlocated: list[dict[str, Any]] = []
    seen: dict[str, dict[str, Any]] = {}
    category_count = 0
    outside_count = 0

    with source_path.open("rb") as source:
        header = source.readline()
        digest.update(header)
        if b'"features"' not in header:
            raise ValueError(f"expected line-oriented GeoJSON FeatureCollection: {source_path}")
        for line_number, raw_line in enumerate(source, start=2):
            digest.update(raw_line)
            line = raw_line.strip().removesuffix(b"]}").rstrip(b",")
            if not line.startswith(b"{"):
                continue
            try:
                feature = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid Overture feature at line {line_number}: {error}") from error
            properties = feature.get("properties") or {}
            if (properties.get("taxonomy") or {}).get("primary") != SOURCE_CATEGORY:
                continue
            category_count += 1
            source_id = feature.get("id")
            if not isinstance(source_id, str) or not source_id:
                raise ValueError(f"Overture feature at line {line_number} has no source ID")
            previous = seen.get(source_id)
            if previous is not None:
                if previous != feature:
                    raise ValueError(f"Overture source ID {source_id} has conflicting rows in release {release}")
                continue
            seen[source_id] = feature
            geometry = feature.get("geometry") or {}
            point = geometry.get("coordinates") if geometry.get("type") == "Point" else None
            record = {"source_record_id": source_id, "raw_record": feature}
            if not isinstance(point, list) or len(point) < 2:
                unlocated.append(record)
                continue
            if not any(_inside_berlin(point, item) for item in geometries):
                outside_count += 1
                continue
            address = _address_key(properties)
            if address is None:
                without_address.append(record)
                continue
            key, original = address
            group = groups.setdefault(key, {"address": original, "source_records": []})
            group["source_records"].append(record)

    return {
        "campaign_key": "berlin_recording_services",
        "source_key": "overture",
        "dataset_release": release,
        "source_artifact": {"file_name": source_path.name, "sha256": digest.hexdigest()},
        "geography_revision": GEOGRAPHY_REVISION,
        "selection": {"taxonomy_primary": SOURCE_CATEGORY, "boundary_file_sha256": hashlib.sha256(boundary_path.read_bytes()).hexdigest()},
        "statistics": {
            "source_category_records": category_count,
            "outside_berlin": outside_count,
            "address_groups": len(groups),
            "records_without_address": len(without_address),
            "records_without_point": len(unlocated),
        },
        "studios": list(groups.values()),
        "records_without_address": without_address,
        "records_without_point": unlocated,
    }
