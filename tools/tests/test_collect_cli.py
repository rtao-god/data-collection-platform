import json
import sys

import pytest

import collect


def test_cli_writes_batch_with_success_and_failure(tmp_path, monkeypatch):
    import photos

    urls = tmp_path / "urls.json"
    urls.write_text(
        json.dumps(
            [
                {"url": "https://source.example/p", "imageUrl": "https://cdn.example/good.jpg"},
                {"url": "https://source.example/q", "imageUrl": "https://cdn.example/bad.jpg"},
            ]
        ),
        encoding="utf-8",
    )

    def download(url):
        if url.endswith("bad.jpg"):
            raise RuntimeError("source denied access")
        return b"jpeg-data", "image/jpeg"

    monkeypatch.setattr(photos, "_download", download)
    output = tmp_path / "batch"
    monkeypatch.setattr(sys, "argv", ["collect.py", "--studio", "pilot-id", "--photo-urls", str(urls), "--out", str(output)])

    assert collect.main() == 0
    payload = json.loads((output / "batch.json").read_text(encoding="utf-8"))
    assert payload["studios"][0]["photos"][0]["sourcePageUrl"] == "https://source.example/p"
    assert len(payload["studios"][0]["photos"]) == 1
    assert payload["failures"] == [{"url": "https://cdn.example/bad.jpg", "error": "source denied access"}]


def test_cli_writes_overture_candidates_without_studio_id(tmp_path, monkeypatch, capsys):
    import sources.overture

    source_file = tmp_path / "overture.geojson"
    source_file.write_text("source", encoding="utf-8")
    expected = {
        "source_key": "overture",
        "studios": [{"address_key": "main street 1"}],
        "statistics": {"address_groups": 1, "records_without_address": 0},
    }
    monkeypatch.setattr(sources.overture, "collect_overture_candidates", lambda *_: expected)
    output = tmp_path / "incoming"
    monkeypatch.setattr(
        sys,
        "argv",
        ["collect.py", "--source", "overture", "--source-file", str(source_file), "--release", "test-release", "--out", str(output)],
    )

    assert collect.main() == 0

    target = output / "source-candidates.json"
    assert json.loads(target.read_text(encoding="utf-8")) == expected
    assert not (output / "batch.json").exists()

    with pytest.raises(SystemExit) as error:
        collect.main()
    assert error.value.code == 2
    assert "refusing to overwrite existing source candidates" in capsys.readouterr().err

    replacement = {
        "source_key": "overture",
        "studios": [{"address_key": "main street 2"}],
        "statistics": {"address_groups": 1, "records_without_address": 0},
    }
    monkeypatch.setattr(sources.overture, "collect_overture_candidates", lambda *_: replacement)
    monkeypatch.setattr(
        sys,
        "argv",
        ["collect.py", "--source", "overture", "--source-file", str(source_file), "--release", "test-release", "--out", str(output), "--replace-source-candidates"],
    )
    original_dump = json.dump

    def fail_dump(*_args, **_kwargs):
        raise OSError("simulated disk failure")

    monkeypatch.setattr(collect.json, "dump", fail_dump)
    with pytest.raises(OSError) as write_error:
        collect.main()
    assert str(target) in str(write_error.value)
    assert json.loads(target.read_text(encoding="utf-8")) == expected
    assert list(output.glob(".source-candidates.json.*.tmp")) == []

    monkeypatch.setattr(collect.json, "dump", original_dump)
    assert collect.main() == 0
    assert json.loads(target.read_text(encoding="utf-8")) == replacement


def test_source_merge_rejects_repeat_without_losing_records_and_blocks_overture_replace(tmp_path, monkeypatch, capsys):
    def source_record(source, identifier, raw):
        return {"source_key": source, "source_record_id": identifier, "raw_record": raw}

    def group(key, record):
        return {"address_key": key, "address": key, "source_records": [record]}

    document = {
        "campaign_key": "berlin_recording_services", "source_key": "overture", "dataset_release": "test",
        "source_artifact": {}, "geography_revision": "test", "selection": {}, "statistics": {},
        "studios": [group("shared", source_record("overture", "O1", {"name": "Same"})),
                    group("different", source_record("overture", "O2", {"name": "Same"}))],
        "records_without_address": [], "records_without_point": [],
    }
    payload = {
        "campaign_key": "berlin_recording_services", "source_key": "wikidata", "selection": {},
        "query": "query", "statistics": {"source_records": 3, "address_groups": 2},
        "studios": [group("shared", source_record("wikidata", "Q1", {"name": "Different"})),
                    group("third", source_record("wikidata", "Q2", {"name": "Same"}))],
        "records_without_address": [source_record("wikidata", "Q3", {"name": "Same"})],
        "records_without_point": [],
    }
    output = tmp_path / "incoming"
    output.mkdir()
    target = output / "source-candidates.json"
    target.write_text(json.dumps(document), encoding="utf-8")
    import sources.wikidata

    monkeypatch.setattr(sources.wikidata, "collect_wikidata_candidates", lambda: payload)
    monkeypatch.setattr(sys, "argv", ["collect.py", "--source", "wikidata", "--out", str(output)])
    assert collect.main() == 0
    result = json.loads(target.read_text(encoding="utf-8"))
    changed_payload = {**payload, "studios": [group("shared", source_record("wikidata", "Q1", {"name": "Updated"}))]}
    monkeypatch.setattr(sources.wikidata, "collect_wikidata_candidates", lambda: changed_payload)
    with pytest.raises(SystemExit) as repeated:
        collect.main()
    assert repeated.value.code == 2
    assert json.loads(target.read_text(encoding="utf-8")) == result
    shared = next(item for item in result["studios"] if item["address_key"] == "shared")
    assert len(result["studios"]) == 3
    assert len(shared["source_records"]) == 2
    assert len(result["records_without_address"]) == 1
    assert result["source_key"] == "overture"
    assert [run["source_key"] for run in result["source_runs"]] == ["wikidata"]
    source_file = tmp_path / "overture.geojson"
    source_file.write_text("source", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["collect.py", "--source", "overture", "--source-file", str(source_file), "--release", "test", "--out", str(output), "--replace-source-candidates"])
    with pytest.raises(SystemExit) as error:
        collect.main()
    assert error.value.code == 2
    assert "multi-source candidate file" in capsys.readouterr().err
    assert json.loads(target.read_text(encoding="utf-8")) == result


def test_cli_empty_wikidata_result_does_not_write_source_run(tmp_path, monkeypatch, capsys):
    import sources.wikidata

    output = tmp_path / "incoming"
    output.mkdir()
    target = output / "source-candidates.json"
    document = {
        "campaign_key": "berlin_recording_services",
        "source_key": "overture",
        "studios": [{"address_key": "same", "address": "same", "source_records": []}],
        "records_without_address": [],
        "records_without_point": [],
    }
    target.write_text(json.dumps(document), encoding="utf-8")
    original = target.read_bytes()
    monkeypatch.setattr(sources.wikidata, "_request_json", lambda *_: {"results": {"bindings": []}})
    monkeypatch.setattr(sys, "argv", ["collect.py", "--source", "wikidata", "--out", str(output)])

    with pytest.raises(SystemExit) as error:
        collect.main()

    assert error.value.code == 2
    assert target.read_bytes() == original
    assert "Wikidata SPARQL query returned no entities" in capsys.readouterr().err
