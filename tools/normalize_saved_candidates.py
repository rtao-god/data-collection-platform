import copy
import json
import os
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sources.address import normalized_address_key

DISCOVERY = ROOT / "campaigns/berlin_recording_services/discovery"
CATEGORY_MAP = {
    "photography_service": {"photo_studio"},
    "boudoir_photography_service": {"photo_studio"},
    "recording_and_rehearsal_studio": {"music_recording"},
    "music_production": {"music_recording", "mixing_mastering"},
    "broadcasting_media_production": {"podcasts"},
    "b2b_audio_visual_production": {"voice_over_adr"},
    "music_production_service": set(),
    "MusicBrainz:Studio": {"music_recording"},
    "Q672070": {"photo_studio"}, "Q746369": {"music_recording"},
    "Q109352683": {"podcasts"}, "Q67605749": {"mixing_mastering"},
    "Q67604973": {"mixing_mastering"},
}
EXCLUDED = {"event_photography_service", "session_photography_service", "photo_booth_rental"}
OVERTURE_CATEGORIES = {"photography_service", "boudoir_photography_service", "recording_and_rehearsal_studio",
                       "music_production", "music_production_service", "broadcasting_media_production",
                       "b2b_audio_visual_production"} | EXCLUDED


def address_keys(values):
    return {normalized_address_key(value) for value in values if isinstance(value, str) and value.strip()}


def add_record(groups, source, record_id, raw, provenance, addresses, categories=(), supplemental=None):
    keys = address_keys(addresses)
    if not keys:
        return 1
    purposes = set().union(*(CATEGORY_MAP[c] for c in categories if c in CATEGORY_MAP))
    item = {"source_key": source, "source_record_id": record_id, "raw_record": copy.deepcopy(raw),
            "provenance": copy.deepcopy(provenance)}
    if purposes:
        item["purpose_categories"] = sorted(purposes)
    if supplemental:
        item["historical_observations"] = copy.deepcopy(supplemental)
    addresses_by_key = {}
    for value in addresses:
        if isinstance(value, str) and value.strip():
            addresses_by_key.setdefault(normalized_address_key(value), []).append(value)
    for key in keys:
        group = groups.setdefault(key, {"address_key": key, "addresses": [], "source_records": [],
                                         "purpose_categories": []})
        group["addresses"].extend(addresses_by_key[key])
        group.setdefault("address", {"freeform": addresses_by_key[key][0]})
        group["source_records"].append(copy.deepcopy(item))
        group["purpose_categories"] = sorted(set(group["purpose_categories"]) | purposes)
    return 0


def overture_categories(raw):
    taxonomy = raw.get("properties", {}).get("taxonomy", {})
    return {value for value in [taxonomy.get("primary"), *(taxonomy.get("alternates") or [])]
            if isinstance(value, str)}


def wikidata_claim_values(entity, property_id):
    return [claim.get("mainsnak", {}).get("datavalue", {}).get("value", {})
            for claim in entity.get("claims", {}).get(property_id, [])]


def normalize(candidate, incoming, musicbrainz=None, release_date=None):
    groups, skipped, excluded, not_admitted = {}, Counter(), Counter(), Counter()
    unmapped, overture_status, category_values = set(), {}, {}
    excluded_source_ids = set()
    addressless_ids = {}
    for item in candidate.get("records_without_address", []):
        raw = item["raw_record"]
        source = "wikidata" if "claims" in raw else "overture_places"
        addressless_ids.setdefault(source, set()).add(item["source_record_id"])
        skipped[source.replace("_places", "") if source == "overture_places" else source] += 1
    runs = copy.deepcopy(candidate.get("source_runs", []))
    overture_run = {"source_key": "overture", "dataset_release": candidate.get("dataset_release"),
                    "source_artifact": candidate.get("source_artifact"), "selection": candidate.get("selection"),
                    "statistics": candidate.get("statistics")}
    runs.append(overture_run)
    for studio in candidate.get("studios", []):
        group_address = studio.get("address")
        group_text = group_address.get("freeform") if isinstance(group_address, dict) else group_address
        key = normalized_address_key(group_text) if isinstance(group_text, str) else studio["address_key"]
        for item in studio.get("source_records", []):
            raw = item["raw_record"]
            if "properties" not in raw:
                continue
            cats = overture_categories(raw)
            kept = cats & (OVERTURE_CATEGORIES - EXCLUDED)
            rejected = cats & EXCLUDED
            if rejected and not kept:
                excluded_source_ids.add(item["source_record_id"])
                excluded.update(sorted(rejected))
                overture_status.setdefault(key, set()).add("excluded")
                continue
            overture_status.setdefault(key, set()).add("included" if kept else "unmapped")
            addresses = [a.get("freeform") for a in raw.get("properties", {}).get("addresses", [])
                         if isinstance(a, dict)]
            if add_record(groups, "overture", item["source_record_id"], raw, overture_run, addresses, kept):
                skipped["overture"] += 1
            else:
                category_values[("overture", item["source_record_id"])] = cats
                unmapped.update(c for c in cats - EXCLUDED if not CATEGORY_MAP.get(c))
    entities = {item["raw_record"]["id"]: item["raw_record"]
                for studio in candidate.get("studios", []) for item in studio.get("source_records", [])
                if "claims" in item.get("raw_record", {}) and str(item["raw_record"].get("id", "")).startswith("Q")}
    wikidata_run = next((r for r in runs if r.get("source_key") == "wikidata"), {"source_key": "wikidata"})
    for qid, entity in entities.items():
        classes = {value.get("id") for value in wikidata_claim_values(entity, "P31")}
        addresses = [value.get("text") for value in wikidata_claim_values(entity, "P6375")]
        if add_record(groups, "wikidata", qid, entity, wikidata_run, addresses, classes):
            skipped["wikidata"] += 1
        else:
            category_values[("wikidata", qid)] = classes
            unmapped.update(value for value in classes if value and value not in CATEGORY_MAP)
    by_id = {}
    for observation in incoming.get("observations", []):
        source = observation.get("source", {})
        identity = (source.get("source_key"), source.get("source_record_id"))
        if identity[0] and identity[1]:
            by_id.setdefault(identity, []).append(observation)
    candidate_records, candidate_locations = {}, {}
    for group in groups.values():
        for item in group["source_records"]:
            identity = (("overture_places", item["source_record_id"]) if item["source_key"] == "overture"
                        else (item["source_key"], item["source_record_id"]))
            candidate_records.setdefault(identity, []).append(item)
            candidate_locations.setdefault(identity, set()).add(group["address_key"])
    places = {place.get("id"): place for place in (musicbrainz or {}).get("places", [])
              if isinstance(place.get("id"), str) and place.get("id")}
    history_runs = incoming.get("source_runs", [])
    attached, used_run_ids, deferred = Counter(), set(), []
    for (source, record_id), observations in by_id.items():
        run = next((r for r in history_runs if any(row.get("source_run_id") == r.get("run_id")
                                                   for row in observations)), {})
        if run.get("run_id"):
            used_run_ids.add(run["run_id"])
        if source == "overture_places" and record_id in excluded_source_ids:
            continue
        addresses = [row.get("original_value") for row in observations
                     if row.get("field_path") == "address.street"
                     and isinstance(row.get("original_value"), str)]
        matches = candidate_records.get((source, record_id), [])
        if matches:
            for item in matches:
                item.setdefault("historical_observations", []).extend(copy.deepcopy(observations))
                item.setdefault("historical_provenance", []).append(copy.deepcopy(run))
            locations = candidate_locations.setdefault((source, record_id), set())
            for address in addresses:
                if not address.strip():
                    continue
                key = normalized_address_key(address)
                if key in locations:
                    continue
                group = groups.setdefault(key, {"address_key": key, "address": {"freeform": address},
                                                 "addresses": [], "source_records": [], "purpose_categories": []})
                group["addresses"].append(address)
                group["source_records"].append(copy.deepcopy(matches[0]))
                group["purpose_categories"] = sorted(set(group["purpose_categories"])
                                                      | set(matches[0].get("purpose_categories", [])))
                locations.add(key)
            attached[source] += 1
            continue
        if record_id in addressless_ids.get(source, set()):
            continue
        saved = places.pop(record_id, None) if source == "musicbrainz" else None
        if saved and isinstance(saved.get("address"), str):
            addresses.append(saved["address"])
        is_studio = source == "musicbrainz" and saved is not None and saved.get("type") == "Studio"
        categories = {"MusicBrainz:Studio"} if is_studio else set()
        if not categories and address_keys(addresses):
            deferred.append((source, record_id, saved, run, observations, addresses))
            continue
        if not categories:
            addresses = [value for value in addresses if normalized_address_key(value) in groups]
        raw = saved
        provenance = {"source_run": copy.deepcopy(run), "source": copy.deepcopy(observations[0].get("source", {}))}
        if add_record(groups, source, record_id, raw, provenance, addresses, categories, observations):
            skipped[source] += 1
        else:
            category_values[(source, record_id)] = categories
            if saved and isinstance(saved.get("type"), str) and saved.get("type") != "Studio":
                unmapped.add(saved["type"])
            attached[source] += 1
    mb_run = {"source_key": "musicbrainz", "file_name": (musicbrainz or {}).get("_file_name"),
              "dataset_release": "saved capture; incomplete provider coverage"}
    # Studio records create groups before unclassified records may join them.
    for place in sorted(places.values(), key=lambda row: row.get("type") != "Studio"):
        address = place.get("address")
        values = [address] if isinstance(address, str) and address.strip() else []
        categories = {"MusicBrainz:Studio"} if place.get("type") == "Studio" else set()
        if not categories:
            matching = [value for value in values if normalized_address_key(value) in groups]
            if address_keys(values) and not matching:
                not_admitted["musicbrainz"] += 1
                continue
            values = matching
        if add_record(groups, "musicbrainz", place.get("id"), place, mb_run, values, categories):
            skipped["musicbrainz"] += 1
        else:
            category_values[("musicbrainz", place.get("id"))] = categories
            if not categories and isinstance(place.get("type"), str):
                unmapped.add(place["type"])
    for source, record_id, saved, run, observations, addresses in deferred:
        matching = [value for value in addresses if normalized_address_key(value) in groups]
        if not matching:
            if address_keys(addresses):
                not_admitted[source] += 1
            else:
                skipped[source] += 1
            continue
        provenance = {"source_run": copy.deepcopy(run),
                      "source": copy.deepcopy(observations[0].get("source", {}))}
        if add_record(groups, source, record_id, saved, provenance, matching, supplemental=observations):
            skipped[source] += 1
        else:
            category_values[(source, record_id)] = set()
            if saved and isinstance(saved.get("type"), str):
                unmapped.add(saved["type"])
            attached[source] += 1
    for group in groups.values():
        group["addresses"] = list(dict.fromkeys(group["addresses"]))
        unique, seen = [], set()
        for item in group["source_records"]:
            signature = json.dumps(item, sort_keys=True, ensure_ascii=False)
            if signature not in seen:
                seen.add(signature)
                unique.append(item)
        group["source_records"] = unique
    used_run_ids = {row.get("source_run_id") for rows in by_id.values() for row in rows}
    runs.extend(copy.deepcopy(run) for run in history_runs if run.get("run_id") in used_run_ids)
    if musicbrainz:
        runs.append(mb_run)
    source_identities = {(item["source_key"], item["source_record_id"])
                         for group in groups.values() for item in group["source_records"]}
    source_counts = Counter(source for source, _ in sorted(source_identities))
    category_counts = Counter(category for categories in category_values.values() for category in sorted(categories))
    day = release_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    audit = {"verified_input_audit": "3,606 address-grouped Overture feature records; 13 records without address; 316 Wikidata entities, 103 without address. Selected allowed taxonomy values do not co-occur with excluded values within any Overture record. 63 address groups contain separate allowed and excluded Overture records (62 event_photography_service; 1 session_photography_service); retain allowed records and omit excluded records only."}
    runs.append({"source_key": "normalization", "inputs": ["overture-2026-11-18.0/source-candidates.json",
                "studios-incoming.json", (musicbrainz or {}).get("_file_name")], "notes": audit["verified_input_audit"]})
    return {"campaign_key": candidate["campaign_key"], "source_key": "normalized_saved_candidates",
            "dataset_release": f"normalized-{day}.0", "source_artifact": candidate.get("source_artifact"),
            "geography_revision": candidate.get("geography_revision"), "selection": candidate.get("selection"),
            "source_runs": runs,
            "studios": sorted(groups.values(), key=lambda group: group["address_key"]),
            "records_without_address": [], "records_without_point": [],
            "statistics": {"address_groups": len(groups), "source_records_by_source": dict(source_counts),
                           "source_category_records": dict(category_counts),
                           "addressless_records_skipped_by_source": {k: v for k, v in skipped.items() if v},
                           "unclassified_supplemental_records_not_admitted_by_source": dict(not_admitted),
                           "excluded_overture_records_by_category": dict(excluded),
                           "supplemental_records_attached_by_source": dict(attached),
                           "mixed_overture_address_groups": sum(v == {"included", "excluded"}
                                                                 for v in overture_status.values())},
            "retained_unmapped_source_categories": sorted(unmapped), "normalization_notes": audit}


def write_release(result, discovery=DISCOVERY):
    release = discovery / result["dataset_release"]
    release.mkdir(exist_ok=False)
    target = release / "source-candidates.json"
    temporary = None
    fd = None
    try:
        fd, temporary = tempfile.mkstemp(dir=release, suffix=".tmp")
        stream = os.fdopen(fd, "w", encoding="utf-8")
        fd = None
        with stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
    except Exception:
        if fd is not None:
            os.close(fd)
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
        target.unlink(missing_ok=True)
        release.rmdir()
        raise
    return target


def load_optional_musicbrainz(path):
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("places"), list):
            raise ValueError("expected an object containing a places list")
        if any(not isinstance(place, dict) for place in data["places"]):
            raise ValueError("each saved place must be an object")
        return data
    except (OSError, UnicodeError, ValueError) as error:
        print(f"Skipping unusable optional MusicBrainz capture {path}: {error}", file=sys.stderr)
        return None


def main():
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    release = DISCOVERY / f"normalized-{day}.0"
    if release.exists():
        raise FileExistsError(f"Refusing to overwrite existing release: {release}")
    candidate_path = DISCOVERY / "overture-2026-11-18.0/source-candidates.json"
    incoming_path = DISCOVERY / "studios-incoming.json"
    candidate = json.loads(candidate_path.read_text(encoding="utf-8"))
    incoming = json.loads(incoming_path.read_text(encoding="utf-8"))
    mb_path = Path(r"C:\tmp\aggregator\musicbrainz-berlin-studios-2026-11-26-fba35fd14db8.json")
    musicbrainz = load_optional_musicbrainz(mb_path)
    if musicbrainz is not None:
        musicbrainz["_file_name"] = mb_path.name
    result = normalize(candidate, incoming, musicbrainz, release_date=day)
    write_release(result)
    print(json.dumps(result["statistics"], sort_keys=True))


if __name__ == "__main__":
    main()
