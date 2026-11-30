from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from sources.address import normalized_address_key

CLASSES = ("Q672070", "Q746369", "Q109352683", "Q67605749", "Q67604973")
ENTITY_PROPS = "info|sitelinks|aliases|labels|descriptions|claims"
USER_AGENT = "AggregatorDCPF/1.0 (https://github.com/rtao-god/data-collection-platform)"
CLASS_FILTER = " ".join(f"wd:{item}" for item in CLASSES)
QUERY = f"""SELECT DISTINCT ?item WHERE {{
  VALUES ?class {{ {CLASS_FILTER} }}
  ?item wdt:P31/wdt:P279* ?class; wdt:P131* wd:Q64.
}}"""


def _request_json(endpoint: str, params: dict[str, str], accept: str) -> dict[str, Any]:
    request = Request(f"{endpoint}?{urlencode(params)}", headers={"Accept": accept, "User-Agent": USER_AGENT})
    with urlopen(request, timeout=60) as response:
        return json.load(response)


def _addresses(entity: dict[str, Any]) -> list[str]:
    addresses = []
    for statement in entity.get("claims", {}).get("P6375", []):
        value = statement.get("mainsnak", {}).get("datavalue", {}).get("value")
        address = value.get("text") if isinstance(value, dict) else value
        if isinstance(address, str):
            addresses.append(address)
    return addresses


def collect_wikidata_candidates() -> dict[str, Any]:
    result = _request_json("https://query.wikidata.org/sparql", {"query": QUERY, "format": "json"}, "application/sparql-results+json")
    ids = sorted({row["item"]["value"].rsplit("/", 1)[-1] for row in result["results"]["bindings"]})
    if not ids:
        raise ValueError("Wikidata SPARQL query returned no entities; refusing an empty capture")
    entities: dict[str, dict[str, Any]] = {}
    for offset in range(0, len(ids), 50):
        if offset:
            time.sleep(1.1)
        page = _request_json(
            "https://www.wikidata.org/w/api.php",
            {"action": "wbgetentities", "format": "json", "props": ENTITY_PROPS, "ids": "|".join(ids[offset : offset + 50])},
            "application/json",
        )
        entities.update(page.get("entities", {}))
    missing = [item for item in ids if item not in entities or "missing" in entities[item]]
    if missing:
        raise ValueError(f"Wikidata entity response is incomplete: {missing}")

    groups: dict[str, dict[str, Any]] = {}
    without_address: list[dict[str, Any]] = []
    for entity_id in ids:
        raw_record = entities[entity_id]
        record = {"source_key": "wikidata", "source_record_id": entity_id, "raw_record": raw_record}
        addresses = {}
        for value in _addresses(raw_record):
            key = normalized_address_key(value)
            if key:
                addresses.setdefault(key, value.strip())
        if not addresses:
            without_address.append(record)
        for key, address in addresses.items():
            group = groups.setdefault(key, {"address_key": key, "address": address, "source_records": []})
            group["source_records"].append(record)
    return {
        "campaign_key": "berlin_recording_services",
        "source_key": "wikidata",
        "query": QUERY,
        "statistics": {"source_records": len(ids), "address_groups": len(groups), "records_without_address": len(without_address)},
        "studios": list(groups.values()),
        "records_without_address": without_address,
        "records_without_point": [],
    }
