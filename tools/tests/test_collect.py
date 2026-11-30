import json

import pytest

from photos import collect_photo_urls
from sources.overture import collect_overture_candidates


def test_source_page_uses_url_and_failed_download_does_not_abort_batch(tmp_path, monkeypatch):
    import photos

    calls = []

    def download(url):
        calls.append(url)
        if url.endswith("bad.jpg"):
            raise RuntimeError("denied")
        return b"image-bytes", "image/jpeg"

    monkeypatch.setattr(photos, "_download", download)
    collected, failures = collect_photo_urls(
        [
            {"url": "https://source.example/page", "imageUrl": "https://cdn.example/good.jpg"},
            {"url": "https://source.example/blocked", "imageUrl": "https://cdn.example/bad.jpg"},
        ],
        tmp_path / "photos",
    )

    assert collected[0]["sourcePageUrl"] == "https://source.example/page"
    assert len(collected) == 1
    assert len(failures) == 1
    assert failures[0]["url"] == "https://cdn.example/bad.jpg"
    assert calls == ["https://cdn.example/good.jpg", "https://cdn.example/bad.jpg"]


def _feature(record_id, name, address, coordinates, category="recording_and_rehearsal_studio"):
    return {
        "id": record_id,
        "type": "Feature",
        "geometry": {"type": "Point", "coordinates": coordinates} if coordinates else None,
        "properties": {
            "names": {"primary": name},
            "taxonomy": {"primary": category},
            "addresses": [{"freeform": address}] if address else [],
            "sources": [{"provider": "example", "record_id": record_id}],
        },
    }


def _write_extract(path, features):
    with path.open("w", encoding="utf-8") as target:
        target.write('{"type":"FeatureCollection","features":[\n')
        for feature in features[:-1]:
            target.write(json.dumps(feature) + ",\n")
        target.write(json.dumps(features[-1]) + "]}\n")


def test_overture_preserves_records_and_groups_only_by_address(tmp_path):
    features = [
        _feature("one", "Same name", "Main Street 1", [5, 5]),
        _feature("two", "Different name", " main   street 1 ", [6, 6]),
        _feature("three", "Same name", "Main Street 2", [7, 7]),
        _feature("four", "No address", None, [8, 8]),
        _feature("outside", "Outside Berlin", "Outer Street 1", [12, 5]),
        _feature("unlocated", "No point", "Unknown Street 1", None),
        _feature("photo-service", "Photo service", "Main Street 3", [5, 5], "photography_service"),
        _feature("photo-alternate", "Photo alternate", "Main Street 3", [6, 6], "restaurant"),
        _feature("wrong-category", "Camera shop", "Main Street 4", [5, 5], "camera_and_photography_store"),
    ]
    features[7]["properties"]["taxonomy"]["alternates"] = ["photography_service"]
    features.insert(1, features[0])
    source = tmp_path / "overture.geojson"
    _write_extract(source, features)
    boundary = tmp_path / "berlin.geojson"
    boundary.write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": {
        "type": "Polygon", "coordinates": [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]]
    }}]}), encoding="utf-8")

    result = collect_overture_candidates(source, boundary, "test-release")

    assert result["statistics"]["source_category_records"] == 9
    assert result["statistics"]["address_groups"] == 3
    assert result["statistics"]["outside_berlin"] == 1
    assert result["statistics"]["records_without_address"] == 1
    assert result["statistics"]["records_without_point"] == 1
    first, second, third = result["studios"]
    assert first["address_key"] == "main street 1"
    assert [item["source_record_id"] for item in first["source_records"]] == ["one", "two"]
    assert first["source_records"][0]["raw_record"] == features[0]
    assert second["source_records"][0]["raw_record"]["properties"]["names"]["primary"] == "Same name"
    assert [item["source_record_id"] for item in third["source_records"]] == ["photo-service", "photo-alternate"]
    assert third["source_records"][1]["raw_record"]["properties"]["taxonomy"]["alternates"] == ["photography_service"]
    assert result["selection"]["taxonomy_fields"] == ["primary", "alternates"]
    assert result["records_without_address"][0]["raw_record"] == features[4]
    assert result["records_without_point"][0]["source_record_id"] == "unlocated"


def test_overture_rejects_malformed_taxonomy_alternates(tmp_path):
    feature = _feature("invalid", "Studio", "Main Street 1", [5, 5])
    feature["properties"]["taxonomy"]["alternates"] = ["photography_service", None]
    source = tmp_path / "invalid-taxonomy.geojson"
    _write_extract(source, [feature])
    boundary = tmp_path / "berlin.geojson"
    boundary.write_text(
        '{"type":"MultiPolygon","coordinates":[[[[0,0],[10,0],[10,10],[0,10],[0,0]]]]}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="invalid Overture taxonomy categories at line 2"):
        collect_overture_candidates(source, boundary, "test-release")


def test_overture_rejects_truncated_feature_collection(tmp_path):
    feature = _feature("incomplete", "Studio", "Main Street 1", [5, 5])
    source = tmp_path / "truncated.geojson"
    source.write_text(
        '{"type":"FeatureCollection","features":[\n' + json.dumps(feature) + ",\n",
        encoding="utf-8",
    )
    boundary = tmp_path / "berlin.geojson"
    boundary.write_text(
        '{"type":"MultiPolygon","coordinates":[[[[0,0],[10,0],[10,10],[0,10],[0,0]]]]}',
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unterminated Overture FeatureCollection"):
        collect_overture_candidates(source, boundary, "test-release")


def test_overture_accepts_empty_feature_collection(tmp_path):
    source = tmp_path / "empty.geojson"
    source.write_text('{"type":"FeatureCollection","features":[]}\n', encoding="utf-8")
    boundary = tmp_path / "berlin.geojson"
    boundary.write_text(
        '{"type":"MultiPolygon","coordinates":[[[[0,0],[10,0],[10,10],[0,10],[0,0]]]]}',
        encoding="utf-8",
    )

    result = collect_overture_candidates(source, boundary, "test-release")

    assert result["statistics"] == {
        "source_category_records": 0,
        "outside_berlin": 0,
        "address_groups": 0,
        "records_without_address": 0,
        "records_without_point": 0,
    }
    assert result["studios"] == []
    assert result["records_without_address"] == []
    assert result["records_without_point"] == []
