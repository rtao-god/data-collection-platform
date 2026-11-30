from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from sources.address import normalized_address_key

SOURCE_CATEGORIES = frozenset(
    {
        "recording_and_rehearsal_studio",
        "photography_service",
        "event_photography_service",
        "boudoir_photography_service",
        "session_photography_service",
        "photo_booth_rental",
        "music_production",
        "music_production_service",
        "b2b_audio_visual_production",
        "broadcasting_media_production",
    }
)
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
    for address in properties.get("addresses") or []:
        if isinstance(address, dict) and isinstance(address.get("freeform"), str) and address["freeform"].strip():
            return normalized_address_key(address["freeform"]), address
    return None


def collect_overture_candidates(source_path: Path, boundary_path: Path, release: str) -> dict[str, Any]:
    boundary = json.loads(boundary_path.read_text(encoding="utf-8"))
    if boundary["type"] == "FeatureCollection":
        geometries = [item["geometry"] for item in boundary["features"]]
    elif boundary["type"] == "Feature":
        geometries = [boundary["geometry"]]
    else:
        geometries = [boundary]
    digest = hashlib.sha256()
    groups: dict[str, dict[str, Any]] = {}
    without_address: list[dict[str, Any]] = []
    unlocated: list[dict[str, Any]] = []
    seen_records: set[str] = set()
    category_count = 0
    outside_count = 0

    closed = False
    with source_path.open("rb") as source:
        header = source.readline()
        digest.update(header)
        try:
            header_text = header.decode("utf-8").strip()
        except UnicodeDecodeError as error:
            raise ValueError(f"Overture extract header is not UTF-8: {source_path}") from error
        empty_collection = None
        if len(header_text) <= 4096:
            try:
                empty_collection = json.loads(header_text)
            except json.JSONDecodeError:
                pass
        if isinstance(empty_collection, dict) and empty_collection.get("type") == "FeatureCollection" and empty_collection.get("features") == []:
            trailing = source.read()
            digest.update(trailing)
            if trailing.strip():
                raise ValueError(f"unexpected data after empty FeatureCollection: {source_path}")
            closed = True
        elif not re.fullmatch(r'\{\s*"type"\s*:\s*"FeatureCollection"\s*,\s*"features"\s*:\s*\[\s*', header_text):
            raise ValueError(f"expected line-oriented GeoJSON FeatureCollection: {source_path}")
        for line_number, raw_line in enumerate(source, start=2):
            digest.update(raw_line)
            line = raw_line.strip()
            if not line:
                if closed:
                    continue
                raise ValueError(f"unexpected blank line before FeatureCollection closure at line {line_number}")
            if closed:
                raise ValueError(f"unexpected data after FeatureCollection closure at line {line_number}")
            inline_close = line.endswith(b"]}")
            if inline_close:
                line = line[:-2].rstrip()
            elif line.endswith(b","):
                line = line[:-1].rstrip()
            else:
                raise ValueError(f"expected feature separator or FeatureCollection closure at line {line_number}")
            if not line.startswith(b"{"):
                raise ValueError(f"expected GeoJSON feature object at line {line_number}")
            try:
                feature = json.loads(line)
            except json.JSONDecodeError as error:
                raise ValueError(f"invalid Overture feature at line {line_number}: {error}") from error
            if not isinstance(feature, dict) or feature.get("type") != "Feature":
                raise ValueError(f"expected GeoJSON Feature at line {line_number}")
            properties = feature.get("properties") or {}
            if not isinstance(properties, dict):
                raise ValueError(f"invalid Overture properties at line {line_number}")
            taxonomy = properties.get("taxonomy") or {}
            if not isinstance(taxonomy, dict):
                raise ValueError(f"invalid Overture taxonomy at line {line_number}")
            primary = taxonomy.get("primary")
            alternates = taxonomy.get("alternates") or []
            if (primary is not None and not isinstance(primary, str)) or not isinstance(alternates, list) or any(
                not isinstance(category, str) for category in alternates
            ):
                raise ValueError(f"invalid Overture taxonomy categories at line {line_number}")
            if primary in SOURCE_CATEGORIES or SOURCE_CATEGORIES.intersection(alternates):
                category_count += 1
                source_id = feature.get("id")
                if not isinstance(source_id, str) or not source_id:
                    raise ValueError(f"Overture feature at line {line_number} has no source ID")
                exact_record = json.dumps(feature, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                if exact_record not in seen_records:
                    seen_records.add(exact_record)
                    geometry = feature.get("geometry") or {}
                    point = geometry.get("coordinates") if geometry.get("type") == "Point" else None
                    record = {"source_key": "overture", "source_record_id": source_id, "raw_record": feature}
                    if not isinstance(point, list) or len(point) < 2:
                        unlocated.append(record)
                    elif not any(_inside_berlin(point, item) for item in geometries):
                        outside_count += 1
                    else:
                        address = _address_key(properties)
                        if address is None:
                            without_address.append(record)
                        else:
                            key, original = address
                            group = groups.setdefault(key, {"address_key": key, "address": original, "source_records": []})
                            group["source_records"].append(record)
            if inline_close:
                closed = True
        if not closed:
            raise ValueError(f"unterminated Overture FeatureCollection: {source_path}")

    return {
        "campaign_key": "berlin_recording_services",
        "source_key": "overture",
        "dataset_release": release,
        "source_artifact": {"file_name": source_path.name, "sha256": digest.hexdigest()},
        "geography_revision": GEOGRAPHY_REVISION,
        "selection": {
            "taxonomy_fields": ["primary", "alternates"],
            "taxonomy_values": sorted(SOURCE_CATEGORIES),
            "boundary_file_sha256": hashlib.sha256(boundary_path.read_bytes()).hexdigest(),
        },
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
