# External datasets and source evidence

## Evidence scope

Evidence files: `campaigns/berlin_recording_services/discovery/studios-incoming.json` and `campaigns/berlin_recording_services/discovery/studios.json`. Incoming observations are unapproved evidence, not canonical/public facts. Counts describe saved field observations, not unique studios.

| Source | Saved observations | Current evidence |
| --- | ---: | --- |
| Overture Places | 4,235 | 4,147 `canonical_name`, 88 `contacts` |
| MusicBrainz | 542 | Names, aliases, address components, coordinates |
| Wikidata | 2 | `contacts` |
| Official Berlin address register | 1 | `address.coordinate` |
| Wikimedia Commons | 5 | Photo metadata candidates; no image bytes downloaded |
| OpenStreetMap / Overpass | 0 | One attempt failed with HTTP 502 |
| Foursquare Open Source Places | 0 | No data files accessed; gated access not bypassed |

These counts total 4,785 historical field observations. They exclude the separate raw Overture and Wikidata candidate captures described below. Overture's local extract contains 266,539 bounding-box features; it is neither the whole Overture dataset nor Berlin-only coverage.

## Overture Places

**Provider:** [Overture Maps](https://overturemaps.org/), Places theme. Captured release: `2026-11-18.0`; source-run metadata points to Places/Place Parquet objects.

**Fields evidenced in raw extract:** point geometry; `names.primary/common/rules`; `websites`, `emails`, `phones`; `addresses` (`freeform`, `locality`, `postcode`, `region`, `country`); `confidence`; `basic_category`; `taxonomy.primary/hierarchy/alternates`; and `sources[]` lineage fields such as provider, dataset, license, record ID, update time, version, and confidence. This is the observed extract shape, not a complete Overture schema or a guarantee that every row has every field.

Raw taxonomy contains photo-related values including `photography_service`, `event_photography_service`, `boudoir_photography_service`, `session_photography_service`, `camera_and_photography_store`, and `photo_booth_rental`. Candidate collection preserves source categories verbatim and does not assign internal studio categories.

**Historical field observations:** 4,147 `canonical_name` and 88 `contacts` observations. That earlier mapping did not retain taxonomy as a studio category; its business rationale is not recorded.

**Raw candidate capture:** The Overture contribution to `campaigns/berlin_recording_services/discovery/overture-2026-11-18.0/source-candidates.json` stores full features whose `taxonomy.primary` or `taxonomy.alternates` contains one of these exact values: `recording_and_rehearsal_studio`, `photography_service`, `event_photography_service`, `boudoir_photography_service`, `session_photography_service`, `photo_booth_rental`, `music_production`, `music_production_service`, `b2b_audio_visual_production`, and `broadcasting_media_production`. The capture had 3,859 matching source rows, 240 outside the official Berlin boundary, and 3,619 retained records grouped into 3,163 addresses; 13 retained records lack an address and none lack a point. No selected category occurred in `taxonomy.alternates` in this particular extract. Grouping uses only NFKC-normalized, case-folded `addresses[].freeform` with repeated whitespace collapsed; names are ignored. Exact repeated raw records are stored once. Each feature retains every observed property and its `sources[]` lineage; the envelope records release, source artifact hash, and boundary hash. These are internal candidates, not curated category assignments.

**Collector input format:** non-empty extracts must be line-oriented GeoJSON: a first-line `FeatureCollection` header, one complete `Feature` object per following line, and the collection close `]}` appended to the final feature line. A valid empty `FeatureCollection`, such as `{"type":"FeatureCollection","features":[]}`, is also accepted. Other GeoJSON layouts are not accepted by this collector.

**Not covered by this capture:** other Overture categories and other datasets. No `podcast`, `mixing`, `mastering`, `voice-over`, or `ADR` label occurs anywhere in this extract's taxonomy fields; those distinctions are not available in this captured taxonomy. The capture does not include top-level description, image, or photo properties in the observed `properties` fields. Provider update times remain in raw lineage; no field-level update time is inferred. Collection does not gate records on license metadata.

## MusicBrainz Places

**Provider:** [MusicBrainz Web Service v2](https://musicbrainz.org/doc/MusicBrainz_API). Captured query: `type:Studio AND area:Berlin`.

**Fields evidenced:** stable place ID, name, generic type `Studio`, area, aliases, street, street number, postal code, city, and coordinates where present. Saved observations contain 283 names, 24 aliases, 51 street values, 51 street numbers, 45 postal codes, 44 city values, and 44 coordinates. Generic `Studio` does not distinguish recording studios from photo studios.

The service reported 530 results. Pages at offsets 0, 100, 200, and 300 were obtained; offset 400 returned HTTP 503, and offset 500 was rejected because the service caps retrieval at 500. Captured results are incomplete.

**Retained:** observed fields above when present. No studio-category field appears in incoming observations. No MusicBrainz source binding exists in campaign configuration; run metadata says candidates are unapproved for public use.

**Omitted and reason:** the captured mapping does not state why additional provider fields were not retained. Absence from incoming observations does not establish absence from MusicBrainz.

## Wikidata

**Provider:** [Wikidata](https://www.wikidata.org/), queried through WDQS and full entity API. Earlier historical evidence separately contains two `contacts` observations; raw candidate capture below is not part of that historical count.

**Candidate query:** five source classes (`Q672070`, `Q746369`, `Q109352683`, `Q67605749`, `Q67604973`) and Berlin administrative ancestry `P131* Q64`; class membership includes subclass chains (`P31/P279*`). The capture returned 316 unique entities. `Q672070` is Wikidata's photo-studio class; the source class assertion is retained as raw `P31`, not converted to an internal category.

**Fields retrieved and retained:** full entity JSON (`info|sitelinks|aliases|labels|descriptions|claims`) is preserved in `source_records[].raw_record`; no entity properties are projected away. Present fields vary by entity. In the saved capture: 316 entities have descriptions, 213 have address claims (`P6375`), 104 have coordinates (`P625`), 21 have image references (`P18`), and 4 have websites (`P856`). All other returned labels, aliases, statements, and sitelinks remain in each raw entity.

**Address grouping:** `P6375` claim text is the only studio-grouping input. Address keys use NFKC, case-folding, and whitespace collapse. Equal normalized addresses share one group regardless of source labels or names; different addresses stay separate. The capture has 208 Wikidata address groups and 103 records without an address; addressless entities remain separate. Six Wikidata groups overlap Overture groups by normalized address. The merged candidate file has 3,365 address groups; all 3,619 prior Overture source records remain present.

**Stored candidate:** `campaigns/berlin_recording_services/discovery/overture-2026-11-18.0/source-candidates.json`. Full entities are retained; source-run metadata stores the query, counts, and SHA-256 of the captured entity artifact (`52f6c2955815b442d1fa05040c2e9d83adb0293bb63f418acf055531d3a0ebe1`). The source capture file name and digest are recorded in JSON. No API key is required.

**Fresh verification:** the broad WDQS request timed out. The same query through the public [QLever Wikidata endpoint](https://qlever.cs.uni-freiburg.de/api/wikidata) returned 316 IDs, exactly matching the saved capture. All 316 full entities were then fetched from the official Wikidata API in batches and their JSON structures matched the capture exactly. This was read-only verification; the candidate JSON was not rewritten. The capture itself has no authoritative acquisition timestamp, so its filesystem timestamp is not treated as one. Coverage remains limited to the five configured classes and `P131* Q64`; coordinate-only Berlin entities are not included. A fresh zero-binding response is rejected, not recorded as a successful empty source run.

**Images:** `P18` filenames/references are retained in raw claims. Binary image files were not downloaded: entity responses provide file references, while image bytes require a separate Wikimedia Commons file request. This is not a missing entity field, but media-file acquisition remains separate work.

## OpenStreetMap / Overpass

**Provider:** [OpenStreetMap](https://www.openstreetmap.org/) queried through [Overpass API](https://overpass-api.de/).

**Current configuration:** `source_bindings.yaml` contains an Overpass query for `amenity=studio|recording_studio` and `craft=recording_studio`. It has no field projection; collected OSM elements must be retained as full raw records. This query is recording-focused and does not establish coverage of all five catalog purposes.

Previous Overpass requests failed with HTTP 502, HTTP 406, or timeout. None returned source data; full-Berlin coverage was not established.

**Omitted and reason:** no OSM response was obtained, so no fields or tags could be captured. The provider's actual tags and photo-studio coverage remain unknown; the configured query is not a source-schema audit.

## Official Berlin address register

**Provider:** Berlin's official address-register WFS, [Adressen Berlin](https://gdi.berlin.de/services/wfs/adressen_berlin).

**Fields evidenced:** one exact address lookup resolved; evidence includes street, house number, postal code, address-record date and ID, and coordinates transformed from EPSG:25833, with reported precision of about one metre.

**Retained:** one `address.coordinate` observation. The run states its purpose is address-point coordinate verification only; it does not authorize canonical updates or public publication. Address text and record metadata remain lookup evidence, not studio categories.

**Omitted and reason:** the artifact does not provide the complete WFS schema or reasons for every unrequested field. Do not describe observed fields as the register's exhaustive schema.

## Wikimedia Commons

**Provider:** [Wikimedia Commons API](https://commons.wikimedia.org/w/api.php). One bounded search for Hansa Studios returned five file metadata candidates.

**Fields evidenced:** file title and description, source-page and image URLs, MIME type, dimensions, byte size, creator/credit, license name/version/URL, image metadata timestamps, subject-match status, and rights-review status.

**Retained:** five `photo_candidates` observations. Image bytes were not downloaded in this search; metadata candidates are not imported studio photos.

**Omitted from publication and reason:** all candidates remain `candidate_unreviewed`; subject match and publication permission are unverified. Three describe the Meistersaal but do not establish its relation to Hansa Studios. None was imported as a studio photo. Separately supplied image URLs are not a Commons dataset.

## Foursquare Open Source Places

**Provider:** [Foursquare Open Source Places](https://docs.foursquare.com/data-products/docs/access-fsq-os-places). The source-run record is a documentation example and says the actual latest release was not verified.

**Fields evidenced:** none. Repository records zero obtained records and zero data files read. Full provider schema is unknown from project evidence.

**Current status and reason:** access requires a gated repository or portal token. No account/token was available; recorded work stopped rather than bypassing access or accepting organizational terms. Do not claim this dataset was used or characterize fields as absent.

## Direct studio-site evidence

Studio-controlled websites are direct sources, not third-party place datasets. Do not conflate their evidence with Overture, MusicBrainz, or other external datasets.

`studios.json` contains 99 records and 944 field-evidence entries; every saved entry is marked `official_site`. All 195 saved service/category claims reference official-site evidence. Category-claim counts: `recording-studio` 92, `mastering-studio` 29, `mixing-studio` 35, `voice-over-adr-studio` 20, `band-recording-studio` 2, `podcast-studio` 16, and `rehearsal-recording-space` 1. Counts are claims, not unique studio counts.

A literal search of stored descriptions for `Fotostudio`, `Foto Studio`, `photo studio`, `photography`, and `Fotografie` found no matches. This is not semantic classification and does not prove no source text describes photography using other wording. Do not assign a photo-studio category from a name or loose keyword match.

## Local manual seeds

`campaigns/berlin_recording_services/discovery/manual_seeds.csv` is a locally maintained seed list, not a third-party dataset. Columns include entity kind, name, category, website, OSM ID, reference URLs, note, and provenance. Its three current rows are manually supplied recording-studio seeds; do not count them as provider coverage.

## Current stored address groups (not a studio count)

Using the collector's NFKC, case-folding, and whitespace-collapse normalization, the merged raw candidate JSON contains **3,365 unique address groups**: 3,619 Overture source records and 316 Wikidata entities, with six addresses shared across the sources. Its 116 records without addresses remain separate and are not included. This is a count of address keys in a candidate capture, **not 3,365 confirmed studios or a count for the five public categories**.

The Overture part of that capture intentionally contains ten source-native categories. Counts below are source records with an address / distinct address groups carrying that category. Group counts overlap because one address group can carry multiple source categories; they must not be summed as a studio total.

| Overture source category | Records | Address groups |
| --- | ---: | ---: |
| `photography_service` | 1,994 | 1,870 |
| `event_photography_service` | 311 | 302 |
| `boudoir_photography_service` | 1 | 1 |
| `session_photography_service` | 26 | 25 |
| `photo_booth_rental` | 86 | 83 |
| `recording_and_rehearsal_studio` | 422 | 379 |
| `music_production` | 553 | 486 |
| `music_production_service` | 8 | 8 |
| `broadcasting_media_production` | 197 | 187 |
| `b2b_audio_visual_production` | 8 | 8 |

In particular, Overture's `photography_service` is a photography-service label, not a confirmed `photo_studio` category. The candidate file preserves these labels as source data; it has not assigned records to the frontend's purpose categories.

The historical `campaigns/berlin_recording_services/discovery/studios-incoming.json` contains 191 MusicBrainz `address.*` field observations: 51 street, 51 house-number, 45 postal-code, and 44 city observations. These are not counted as 191 addresses. They belong to 51 distinct MusicBrainz source record IDs; for each ID, every stored address component observation repeats exactly one `original_value` from the source's full address string, and all 51 records include street and house number. Normalizing those original strings directly (without rebuilding addresses from components) gives 49 distinct address keys. Four exactly match candidate keys, adding 45 and making **3,410 distinct normalized address keys across currently stored candidate and historical source data**. The count ignores `registry_id` and `subject_match`; IDs are used only to verify repeated component observations share one raw source value, never to group studios. This remains a count of stored address keys, not confirmed studios or a complete all-source total: MusicBrainz is represented here only by historical field observations, and OSM/Foursquare candidate data is still absent.

## Cross-source conclusion

Raw candidate captures preserve Overture's photo-related taxonomy and Wikidata's source class `Q672070` for photo studios. These source assertions do not establish a public website category; the separate normalized candidate release applies only the explicit candidate-stage mappings below and preserves the raw assertions for later review. MusicBrainz supplies generic `Studio`; the OSM attempt failed before returning data; the address register is not a studio classifier; Commons supplied image metadata only; Foursquare supplied no data. Current registry category claims remain backed by direct studio-site evidence, not these candidate captures.

For every field or omission whose reason is marked unknown, repository evidence does not establish why it was omitted. Do not convert uncertainty into a claim that a provider lacks the field or that omission was a deliberate business decision. Resolve with the source/data owner before changing collection scope.

## Normalized saved candidates (2026-11-30)

This offline release derives candidate/address-group records only from saved captures: `overture-2026-11-18.0/source-candidates.json`, `studios-incoming.json`, and the optional saved MusicBrainz capture `C:\tmp\aggregator\musicbrainz-berlin-studios-2026-11-26-fba35fd14db8.json` when present and parseable. Embedded full Wikidata entities in the Overture candidate envelope are used; the separate Wikidata capture is only a consistency fallback when embedded entities are absent. No source requests, photo downloads, site evidence, or manual seeds are used. The MusicBrainz capture is saved, incomplete coverage, not a complete provider result.

Grouping uses only `sources/address.py:normalized_address_key` (NFKC, case-folding, whitespace collapse) on non-empty full text addresses. Equal keys merge records; distinct keys remain separate regardless of names or other attributes. Decomposed street-number, city, and postal-code values are not separate addresses. One source record with several distinct text addresses enters every corresponding group, with each group retaining its matching text address and the source record unchanged. Records without a non-empty text address are omitted and counted by source; originals remain untouched. Addressful supplemental records with no approved category and no exact existing group are counted separately from addressless skips. Historical `registry_id` and `subject_match` are preserved only as raw evidence and never used for identity/grouping. Source key and source record ID reconnect observations to an existing saved source record; otherwise an observation may join only an exact existing address key. A new group requires a source record meeting an approved candidate-category rule.

Candidate-stage `purpose_categories` mapping: Overture `photography_service` and `boudoir_photography_service` → `photo_studio`; `recording_and_rehearsal_studio` → `music_recording`; `music_production` → `music_recording` + `mixing_mastering`; `broadcasting_media_production` → `podcasts`; `b2b_audio_visual_production` → `voice_over_adr`; a saved MusicBrainz record whose `type` field is exactly `Studio` → `music_recording`; Wikidata `Q672070` → `photo_studio`, `Q746369` → `music_recording`, `Q109352683` → `podcasts`, `Q67605749` and `Q67604973` → `mixing_mastering`. A MusicBrainz query URL is provenance, not type evidence. A saved MusicBrainz record with another `type` may join an exact existing address group without a category, but cannot create a group. Retained raw category values without a purpose mapping are listed in `retained_unmapped_source_categories`; unlisted Wikidata `P31` values remain raw and unassigned. `music_production_service` is retained as an unmapped source category for later manual selection. Overture `event_photography_service`, `session_photography_service`, and `photo_booth_rental` are excluded only when the same source record has no included or manual-review category; only the excluded source record is removed. Category values are read from the source record, not inferred from names, descriptions, coordinates, or website.

| Saved source fields | Future catalog concept |
| --- | --- |
| Names and aliases | Candidate name values |
| Text addresses | Address |
| Geometry and Wikidata `P625` | Coordinates/location |
| Descriptions and labels | Description candidates, preserving language and source |
| Websites, emails, phones | Contact candidates |
| Source-native category values | Candidate `purpose_categories` via mapping above |
| Wikidata `P18` and existing photo metadata | Photo references/metadata only; no image bytes downloaded |
| Rating and physical area | Map only with an interpretable saved scale/unit; no rating or measured-area value was observed. MusicBrainz `area` is a geographic label, not a studio-area measurement. |
| All other source fields | Retained in raw source record for later review |

This map describes fields present in these saved records only. A field not observed here is not evidence that the provider lacks it. All output counts are candidate-record/address-group diagnostics, never confirmed studio totals or final website category counts. Verified input audit: 3,606 address-grouped Overture features and 13 addressless Overture records; 316 Wikidata entities, 103 addressless. Selected allowed taxonomy values did not co-occur with excluded values in a single Overture record. Sixty-three address groups contain separate allowed and excluded Overture records (62 with `event_photography_service`, one with `session_photography_service`); retain allowed records and omit only excluded records.