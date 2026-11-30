import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from tools.normalize_saved_candidates import add_record, load_optional_musicbrainz, main, normalize, write_release


class NormalizeSavedCandidatesTests(unittest.TestCase):
    def test_same_normalized_address_merges_and_maps_categories(self):
        groups = {}
        add_record(groups, "one", "1", {"a": 1}, {}, [" Straße  1 "], ["photography_service"])
        add_record(groups, "two", "2", {"a": 2}, {}, ["STRASSE 1"], ["music_production"])
        self.assertEqual(1, len(groups))
        self.assertEqual({"photo_studio", "music_recording", "mixing_mastering"},
                         set(groups[next(iter(groups))]["purpose_categories"]))

    def test_same_name_at_different_addresses_stays_separate(self):
        groups = {}
        add_record(groups, "source", "same", {"name": "Studio"}, {}, ["A 1"], [])
        add_record(groups, "source", "same", {"name": "Studio"}, {}, ["B 1"], [])
        self.assertEqual(2, len(groups))

    def test_one_record_with_multiple_addresses_enters_each_group(self):
        groups = {}
        raw = {"addresses": ["A 1", "B 2"]}
        self.assertEqual(0, add_record(groups, "s", "r", raw, {}, raw["addresses"], []))
        self.assertEqual({"a 1", "b 2"}, set(groups))
        self.assertTrue(all(g["source_records"][0]["raw_record"] == raw for g in groups.values()))
        self.assertEqual("A 1", groups["a 1"]["address"]["freeform"])
        self.assertEqual("B 2", groups["b 2"]["address"]["freeform"])

    def test_addressless_record_is_skipped(self):
        groups = {}
        self.assertEqual(1, add_record(groups, "s", "r", {}, {}, ["", None], []))
        self.assertEqual({}, groups)

    def test_excluded_only_omitted_and_mixed_record_kept(self):
        allowed = {"id": "a", "properties": {"addresses": [{"freeform": "A 1"}], "taxonomy": {
            "primary": "photography_service", "alternates": ["event_photography_service"]}}}
        denied = {"id": "b", "properties": {"addresses": [{"freeform": "A 1"}], "taxonomy": {
            "primary": "event_photography_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [
                         {"source_record_id": "a", "raw_record": allowed},
                         {"source_record_id": "b", "raw_record": denied}]}]}
        historical = {"observations": [{"field_path": "canonical_name", "original_value": "excluded name",
                       "source": {"source_key": "overture_places", "source_record_id": "b"}}]}
        result = normalize(candidate, historical, release_date="test")
        records = result["studios"][0]["source_records"]
        self.assertEqual(["a"], [r["source_record_id"] for r in records])
        self.assertEqual(allowed, records[0]["raw_record"])
        self.assertEqual(["photo_studio"], records[0]["purpose_categories"])
        self.assertEqual({"event_photography_service": 1}, result["statistics"]["excluded_overture_records_by_category"])
        self.assertNotIn("overture_places", result["statistics"]["supplemental_records_attached_by_source"])

    def test_all_overture_category_mappings_and_exclusions(self):
        mappings = {"photography_service": {"photo_studio"}, "boudoir_photography_service": {"photo_studio"},
                    "recording_and_rehearsal_studio": {"music_recording"},
                    "music_production": {"music_recording", "mixing_mastering"},
                    "broadcasting_media_production": {"podcasts"}, "b2b_audio_visual_production": {"voice_over_adr"}}
        sources = [{"source_record_id": category, "raw_record": {"properties": {
            "addresses": [{"freeform": "A 1"}], "taxonomy": {"primary": category}}}} for category in mappings]
        sources.extend({"source_record_id": category, "raw_record": {"properties": {
            "addresses": [{"freeform": "A 1"}], "taxonomy": {"primary": category}}}}
                      for category in ("event_photography_service", "session_photography_service", "photo_booth_rental"))
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": sources}]}
        result = normalize(candidate, {"observations": []}, release_date="test")
        actual = {x["source_record_id"]: set(x["purpose_categories"])
                  for x in result["studios"][0]["source_records"]}
        self.assertEqual(mappings, actual)
        self.assertEqual({"event_photography_service": 1, "session_photography_service": 1,
                          "photo_booth_rental": 1}, result["statistics"]["excluded_overture_records_by_category"])

    def test_music_production_service_has_raw_category_but_no_purpose(self):
        raw = {"id": "x", "properties": {"addresses": [{"freeform": "A 1"}],
               "taxonomy": {"primary": "music_production_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "x", "raw_record": raw}]}]}
        item = normalize(candidate, {"observations": []}, release_date="test")["studios"][0]["source_records"][0]
        self.assertEqual(raw, item["raw_record"])
        self.assertNotIn("purpose_categories", item)
        self.assertIn("music_production_service", normalize(candidate, {"observations": []}, release_date="test")
                      ["retained_unmapped_source_categories"])

    def test_wikidata_uses_only_direct_mapped_instance_classes(self):
        entity = {"id": "Q1", "claims": {"P6375": [{"mainsnak": {"datavalue": {"value": {"text": "A 1"}}}}],
                   "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q672070"}}}}]}}
        candidate = {"campaign_key": "c", "source_runs": [{"source_key": "wikidata", "statistics": {"records_without_address": 0}}],
                     "studios": [{"address_key": "a 1", "address": {"freeform": "A 1"}, "source_records": [
                         {"source_record_id": "Q1", "raw_record": entity}]}]}
        result = normalize(candidate, {"observations": []}, release_date="test")
        self.assertEqual(["photo_studio"], result["studios"][0]["source_records"][0]["purpose_categories"])
        self.assertEqual(entity, result["studios"][0]["source_records"][0]["raw_record"])

    def test_all_wikidata_class_mappings_are_direct_only(self):
        mappings = {"Q672070": {"photo_studio"}, "Q746369": {"music_recording"},
                    "Q109352683": {"podcasts"}, "Q67605749": {"mixing_mastering"},
                    "Q67604973": {"mixing_mastering"}}
        records = []
        for index, (qid, _) in enumerate(mappings.items()):
            entity_id = f"Q{index + 1}"
            entity = {"id": entity_id, "claims": {
                "P6375": [{"mainsnak": {"datavalue": {"value": {"text": "A 1"}}}}],
                "P31": [{"mainsnak": {"datavalue": {"value": {"id": qid}}}}]}}
            records.append({"source_record_id": entity_id, "raw_record": entity})
        candidate = {"campaign_key": "c", "source_runs": [{"source_key": "wikidata"}],
                     "studios": [{"address_key": "a 1", "address": {"freeform": "A 1"},
                                  "source_records": records}]}
        result = normalize(candidate, {"observations": []}, release_date="test")
        actual = {x["raw_record"]["claims"]["P31"][0]["mainsnak"]["datavalue"]["value"]["id"]:
                  set(x["purpose_categories"]) for x in result["studios"][0]["source_records"]}
        self.assertEqual(mappings, actual)

    def test_serialization_is_stable_across_hash_seeds(self):
        raw = {"properties": {"addresses": [{"freeform": "A 1"}], "taxonomy": {
            "primary": "photography_service", "alternates": ["music_production", "event_photography_service"]}}}
        entity = {"id": "Q1", "claims": {"P6375": [{"mainsnak": {"datavalue": {"value": {"text": "A 1"}}}}],
                   "P31": [{"mainsnak": {"datavalue": {"value": {"id": qid}}}}
                           for qid in ("Q672070", "Q746369", "Q109352683")]}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [
                         {"source_record_id": "o-1", "raw_record": raw},
                         {"source_record_id": "Q1", "raw_record": entity}]}]}
        program = ("import json,sys; from tools.normalize_saved_candidates import normalize; "
                   "candidate,incoming=json.load(sys.stdin); "
                   "print(json.dumps(normalize(candidate,incoming,release_date='test'),ensure_ascii=False,indent=2))")
        outputs = []
        for seed in ("1", "77"):
            environment = os.environ.copy()
            environment["PYTHONHASHSEED"] = seed
            run = subprocess.run([sys.executable, "-c", program], input=json.dumps([candidate, {"observations": []}]),
                                 text=True, capture_output=True, check=True, cwd=Path(__file__).resolve().parents[2],
                                 env=environment)
            outputs.append(run.stdout)
        self.assertEqual(outputs[0], outputs[1])

    def test_unlisted_wikidata_class_and_label_are_not_mapped(self):
        entity = {"id": "Q9", "labels": {"en": {"value": "Q672070 photo studio"}}, "claims": {
            "P6375": [{"mainsnak": {"datavalue": {"value": {"text": "A 1"}}}}],
            "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q999"}}}}]}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "Q9",
                     "raw_record": entity}]}]}
        result = normalize(candidate, {"observations": []}, release_date="test")
        item = result["studios"][0]["source_records"][0]
        self.assertEqual(entity, item["raw_record"])
        self.assertNotIn("purpose_categories", item)
        self.assertEqual(["Q999"], result["retained_unmapped_source_categories"])

    def test_historical_observations_reconnect_by_source_identity(self):
        raw = {"id": "o-1", "properties": {"addresses": [{"freeform": "A 1"}],
               "taxonomy": {"primary": "photography_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "o-1", "raw_record": raw}]}]}
        rows = [{"field_path": "canonical_name", "original_value": "Different Name", "registry_id": "other",
                 "subject_match": {"registry_name": "Unrelated"}, "source_run_id": "run",
                 "source": {"source_key": "overture_places", "source_record_id": "o-1"}}]
        result = normalize(candidate, {"observations": rows, "source_runs": [{"run_id": "run", "source_key": "overture_places"}]}, release_date="test")
        self.assertEqual(1, len(result["studios"]))
        item = result["studios"][0]["source_records"][0]
        self.assertEqual(raw, item["raw_record"])
        self.assertEqual(rows, item["historical_observations"])
        self.assertEqual({"overture_places": 1}, result["statistics"]["supplemental_records_attached_by_source"])

    def test_historical_source_without_candidate_category_cannot_create_group(self):
        row = {"field_path": "address.street", "original_value": "New Place 3", "registry_id": "x",
               "source_run_id": "run", "source": {"source_key": "musicbrainz", "source_record_id": "mb-x",
               "source_url": "https://musicbrainz.org/?query=type%3APlace"}}
        result = normalize({"campaign_key": "c", "source_runs": [], "studios": []},
                           {"observations": [row], "source_runs": [{"run_id": "run", "source_key": "musicbrainz"}]}, release_date="test")
        self.assertEqual([], result["studios"])
        self.assertEqual({}, result["statistics"]["addressless_records_skipped_by_source"])
        self.assertEqual({"musicbrainz": 1}, result["statistics"]["unclassified_supplemental_records_not_admitted_by_source"])

    def test_musicbrainz_search_url_is_not_saved_type_evidence(self):
        raw = {"id": "o-1", "properties": {"addresses": [{"freeform": "A 1, 10115 Berlin"}],
               "taxonomy": {"primary": "photography_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1, 10115 berlin",
                     "address": {"freeform": "A 1, 10115 Berlin"}, "source_records": [{"source_record_id": "o-1", "raw_record": raw}]}]}
        rows = [{"field_path": "address.street", "original_value": "A 1, 10115 Berlin", "source_run_id": "run",
                 "source": {"source_key": "musicbrainz", "source_record_id": "mb-1",
                            "source_url": "https://musicbrainz.org/?query=type%3AStudio"}},
                {"field_path": "address.street_number", "original_value": "999 unrelated", "source_run_id": "run",
                 "source": {"source_key": "musicbrainz", "source_record_id": "mb-1",
                            "source_url": "https://musicbrainz.org/?query=type%3AStudio"}},
                {"field_path": "address.city", "original_value": "Other City", "source_run_id": "run",
                 "source": {"source_key": "musicbrainz", "source_record_id": "mb-1",
                            "source_url": "https://musicbrainz.org/?query=type%3AStudio"}}]
        result = normalize(candidate, {"observations": rows}, release_date="test")
        self.assertEqual(["a 1, 10115 berlin"], [g["address_key"] for g in result["studios"]])
        item = result["studios"][0]["source_records"][1]
        self.assertNotIn("purpose_categories", item)
        self.assertIsNone(item["raw_record"])
        self.assertEqual(rows, item["historical_observations"])

    def test_matched_identity_historical_address_adds_its_group(self):
        raw = {"id": "o-1", "properties": {"addresses": [{"freeform": "A 1"}],
               "taxonomy": {"primary": "photography_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "o-1", "raw_record": raw}]}]}
        observations = [{"field_path": "address.street", "original_value": "B 2", "source_run_id": "run",
                         "source": {"source_key": "overture_places", "source_record_id": "o-1"}},
                        {"field_path": "address.street", "original_value": "   ", "source_run_id": "run",
                         "source": {"source_key": "overture_places", "source_record_id": "o-1"}}]
        result = normalize(candidate, {"observations": observations}, release_date="test")
        self.assertEqual({"a 1", "b 2"}, {group["address_key"] for group in result["studios"]})
        added = next(group for group in result["studios"] if group["address_key"] == "b 2")
        self.assertEqual(raw, added["source_records"][0]["raw_record"])
        self.assertEqual(observations, added["source_records"][0]["historical_observations"])

    def test_other_historical_source_joins_existing_exact_address_only(self):
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "o-1",
                     "raw_record": {"id": "o-1", "properties": {"addresses": [{"freeform": "A 1"}],
                     "taxonomy": {"primary": "photography_service"}}}}]}]}
        row = {"field_path": "address.street", "original_value": "A 1", "source_run_id": "run",
               "source": {"source_key": "some_saved_source", "source_record_id": "s-1"}}
        result = normalize(candidate, {"observations": [row]}, release_date="test")
        self.assertEqual(1, len(result["studios"]))
        self.assertEqual({"photo_studio"}, set(result["studios"][0]["purpose_categories"]))
        self.assertEqual("some_saved_source", result["studios"][0]["source_records"][1]["source_key"])

    def test_invalid_optional_musicbrainz_capture_is_ignored(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.json"
            path.write_text("{broken", encoding="utf-8")
            self.assertIsNone(load_optional_musicbrainz(path))
            path.unlink()
            self.assertIsNone(load_optional_musicbrainz(path))

    def test_matched_musicbrainz_keeps_exact_saved_record(self):
        place = {"id": "mb-3", "type": "Studio", "address": "Saved Street 4", "name": "Name"}
        rows = [{"field_path": "address.street", "original_value": "Saved Street 4",
                 "source": {"source_key": "musicbrainz", "source_record_id": "mb-3"}}]
        result = normalize({"campaign_key": "c", "source_runs": [], "studios": []},
                           {"observations": rows}, {"places": [place]}, release_date="test")
        item = result["studios"][0]["source_records"][0]
        self.assertEqual(place, item["raw_record"])
        self.assertEqual(rows, item["historical_observations"])
        self.assertEqual(["music_recording"], item["purpose_categories"])

    def test_unclassified_multiple_addresses_attach_after_all_groups_exist(self):
        raw = {"id": "o-a", "properties": {"addresses": [{"freeform": "A 1"}],
               "taxonomy": {"primary": "photography_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "o-a", "raw_record": raw}]}]}
        rows = [{"field_path": "address.street", "original_value": address,
                 "source": {"source_key": "some_saved_source", "source_record_id": "s-1"}}
                for address in ("A 1", "B 2")]
        studio = {"id": "mb-studio", "type": "Studio", "address": "B 2"}
        result = normalize(candidate, {"observations": rows}, {"places": [studio]}, release_date="test")
        self.assertEqual({"a 1", "b 2"}, {g["address_key"] for g in result["studios"]})
        for group in result["studios"]:
            item = next(x for x in group["source_records"] if x["source_key"] == "some_saved_source")
            self.assertEqual(rows, item["historical_observations"])
        self.assertEqual({}, result["statistics"]["unclassified_supplemental_records_not_admitted_by_source"])

    def test_nonstudio_capture_record_joins_later_studio_group(self):
        nonstudio = {"id": "mb-label", "type": "Label", "address": "Capture Lane 8"}
        studio = {"id": "mb-studio", "type": "Studio", "address": "Capture Lane 8"}
        result = normalize({"campaign_key": "c", "source_runs": [], "studios": []},
                           {"observations": []}, {"places": [nonstudio, studio]}, release_date="test")
        self.assertEqual(["capture lane 8"], [group["address_key"] for group in result["studios"]])
        records = result["studios"][0]["source_records"]
        self.assertEqual({"mb-label", "mb-studio"}, {row["source_record_id"] for row in records})
        label = next(row for row in records if row["source_record_id"] == "mb-label")
        self.assertEqual(nonstudio, label["raw_record"])
        self.assertNotIn("purpose_categories", label)
        self.assertEqual({}, result["statistics"]["unclassified_supplemental_records_not_admitted_by_source"])

    def test_unclassified_observation_waits_for_later_studio_group(self):
        row = {"field_path": "address.street", "original_value": "New Studio 7",
               "source": {"source_key": "some_saved_source", "source_record_id": "s-1"}}
        place = {"id": "mb-9", "type": "Studio", "address": "New Studio 7"}
        result = normalize({"campaign_key": "c", "source_runs": [], "studios": []},
                           {"observations": [row]}, {"places": [place]}, release_date="test")
        self.assertEqual(["new studio 7"], [g["address_key"] for g in result["studios"]])
        group = result["studios"][0]
        self.assertEqual({"musicbrainz", "some_saved_source"}, {x["source_key"] for x in group["source_records"]})
        attached = next(x for x in group["source_records"] if x["source_key"] == "some_saved_source")
        self.assertEqual([row], attached["historical_observations"])
        self.assertEqual({}, result["statistics"]["unclassified_supplemental_records_not_admitted_by_source"])

    def test_saved_nonstudio_only_joins_exact_existing_group(self):
        raw = {"id": "o-1", "properties": {"addresses": [{"freeform": "A 1"}],
               "taxonomy": {"primary": "photography_service"}}}
        candidate = {"campaign_key": "c", "source_runs": [], "studios": [{"address_key": "a 1",
                     "address": {"freeform": "A 1"}, "source_records": [{"source_record_id": "o-1", "raw_record": raw}]}]}
        nearby = {"id": "mb-4", "type": "Label", "address": "A 1", "name": "Other type"}
        unrelated = {"id": "mb-5", "type": "Label", "address": "B 2"}
        result = normalize(candidate, {"observations": []}, {"places": [nearby, unrelated]}, release_date="test")
        self.assertEqual(["a 1"], [group["address_key"] for group in result["studios"]])
        item = result["studios"][0]["source_records"][1]
        self.assertEqual(nearby, item["raw_record"])
        self.assertNotIn("purpose_categories", item)
        self.assertEqual({"musicbrainz": 1}, result["statistics"]["unclassified_supplemental_records_not_admitted_by_source"])

    def test_saved_musicbrainz_string_address_is_retained(self):
        capture = {"places": [{"id": "mb-2", "type": "Studio", "address": "Saved Street 4"}]}
        result = normalize({"campaign_key": "c", "source_runs": [], "studios": []},
                           {"observations": []}, capture, release_date="test")
        group = result["studios"][0]
        item = group["source_records"][0]
        self.assertEqual("saved street 4", group["address_key"])
        self.assertEqual("Saved Street 4", item["raw_record"]["address"])
        self.assertEqual(["music_recording"], item["purpose_categories"])

    def test_main_stops_before_reading_inputs_when_release_exists(self):
        with tempfile.TemporaryDirectory() as directory:
            day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            Path(directory, f"normalized-{day}.0").mkdir()
            with patch("tools.normalize_saved_candidates.DISCOVERY", Path(directory)):
                with self.assertRaises(FileExistsError):
                    main()

    def test_existing_release_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            release = Path(directory, "normalized-test.0")
            release.mkdir()
            target = release / "source-candidates.json"
            target.write_text("existing release", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                write_release({"dataset_release": "normalized-test.0"}, Path(directory))
            self.assertEqual("existing release", target.read_text(encoding="utf-8"))

    def test_tempfile_creation_failure_removes_release_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("tools.normalize_saved_candidates.tempfile.mkstemp", side_effect=OSError("disk failure")):
                with self.assertRaises(OSError):
                    write_release({"dataset_release": "normalized-test.0"}, Path(directory))
            self.assertEqual([], list(Path(directory).iterdir()))

    def test_write_failure_removes_partial_release(self):
        with tempfile.TemporaryDirectory() as directory:
            result = {"dataset_release": "normalized-test.0"}
            with patch("tools.normalize_saved_candidates.os.replace", side_effect=OSError("disk failure")):
                with self.assertRaises(OSError):
                    write_release(result, Path(directory))
            self.assertEqual([], list(Path(directory).iterdir()))


if __name__ == "__main__":
    unittest.main()
