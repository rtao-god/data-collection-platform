import pytest

import sources.wikidata as wikidata


def test_wikidata_fetches_full_entities_in_batches_and_groups_only_by_address(monkeypatch):
    ids = [f"Q{number}" for number in range(1, 52)]
    entities = {
        "Q1": {
            "id": "Q1",
            "labels": {"de": {"value": "Studio"}},
            "descriptions": {"de": {"value": "Recording studio"}},
            "claims": {
                "P6375": [{"mainsnak": {"datavalue": {"value": {"text": "Straße 1"}}}}],
                "P18": [{"mainsnak": {"datavalue": {"value": "studio.jpg"}}}],
            },
            "sitelinks": {"dewiki": {"title": "Studio"}},
            "lastrevid": 12,
        },
        "Q2": {"id": "Q2", "claims": {"P6375": [{"mainsnak": {"datavalue": {"value": {"text": "STRASSE   1"}}}}]}},
        **{item: {"id": item, "claims": {"P856": [{"value": "https://example.test"}]}} for item in ids[2:]},
    }
    batch_sizes = []

    def request(endpoint, params, accept):
        if endpoint.endswith("sparql"):
            return {"results": {"bindings": [{"item": {"value": f"https://www.wikidata.org/entity/{item}"}} for item in ids]}}
        assert params["props"] == wikidata.ENTITY_PROPS
        requested = params["ids"].split("|")
        batch_sizes.append(len(requested))
        return {"entities": {item: entities[item] for item in requested}}

    monkeypatch.setattr(wikidata, "_request_json", request)
    monkeypatch.setattr(wikidata.time, "sleep", lambda _: None)

    result = wikidata.collect_wikidata_candidates()

    assert batch_sizes == [50, 1]
    assert result["statistics"] == {"source_records": 51, "address_groups": 1, "records_without_address": 49}
    group = result["studios"][0]
    assert group["address_key"] == "strasse 1"
    assert [record["source_record_id"] for record in group["source_records"]] == ["Q1", "Q2"]
    assert group["source_records"][0]["raw_record"] == entities["Q1"]
    addressless = next(record for record in result["records_without_address"] if record["source_record_id"] == "Q3")
    assert addressless["raw_record"] == entities["Q3"]
    assert result["query"] == wikidata.QUERY


def test_wikidata_rejects_incomplete_entity_response(monkeypatch):
    def request(endpoint, params, accept):
        if endpoint.endswith("sparql"):
            return {"results": {"bindings": [{"item": {"value": "https://www.wikidata.org/entity/Q1"}}]}}
        return {"entities": {}}

    monkeypatch.setattr(wikidata, "_request_json", request)

    with pytest.raises(ValueError, match="response is incomplete"):
        wikidata.collect_wikidata_candidates()


def test_wikidata_rejects_empty_query_result(monkeypatch):
    calls = []

    def request(endpoint, params, accept):
        calls.append(endpoint)
        return {"results": {"bindings": []}}

    monkeypatch.setattr(wikidata, "_request_json", request)

    with pytest.raises(ValueError, match="Wikidata SPARQL query returned no entities"):
        wikidata.collect_wikidata_candidates()

    assert len(calls) == 1
