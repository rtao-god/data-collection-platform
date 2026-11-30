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

These counts total 4,785 observations. Overture's local extract contains 266,539 bounding-box features; it is neither the whole Overture dataset nor Berlin-only coverage.

## Overture Places

**Provider:** [Overture Maps](https://overturemaps.org/), Places theme. Captured release: `2026-11-18.0`; source-run metadata points to Places/Place Parquet objects.

**Fields evidenced in raw extract:** point geometry; `names.primary/common/rules`; `websites`, `emails`, `phones`; `addresses` (`freeform`, `locality`, `postcode`, `region`, `country`); `confidence`; `basic_category`; `taxonomy.primary/hierarchy/alternates`; and `sources[]` lineage fields such as provider, dataset, license, record ID, update time, version, and confidence. This is the observed extract shape, not a complete Overture schema or a guarantee that every row has every field.

Raw taxonomy contains photo-related values including `photography_service`, `event_photography_service`, `camera_and_photography_store`, `photo_booth_rental`, and `session_photography_service`. These broad categories do not alone establish a photo studio.

**Retained:** 4,147 `canonical_name` and 88 `contacts` observations. Taxonomy was not retained as a studio category. Extraction metadata says lead selection targeted recording/music-production taxonomy or recording/studio-like names.

**Omitted and reason:** photo-related categories fall outside the recorded lead predicate. The artifact does not state the business reason for this scope. Do not infer that Overture lacks photo-related categories. Provider update times are not assigned to individual facts unless provenance binds the time to that fact; the run says field-specific update dates were not verified. Public-use permission was not inferred; the run notes say no canonical values were changed.

## MusicBrainz Places

**Provider:** [MusicBrainz Web Service v2](https://musicbrainz.org/doc/MusicBrainz_API). Captured query: `type:Studio AND area:Berlin`.

**Fields evidenced:** stable place ID, name, generic type `Studio`, area, aliases, street, street number, postal code, city, and coordinates where present. Saved observations contain 283 names, 24 aliases, 51 street values, 51 street numbers, 45 postal codes, 44 city values, and 44 coordinates. Generic `Studio` does not distinguish recording studios from photo studios.

The service reported 530 results. Pages at offsets 0, 100, 200, and 300 were obtained; offset 400 returned HTTP 503, and offset 500 was rejected because the service caps retrieval at 500. Captured results are incomplete.

**Retained:** observed fields above when present. No studio-category field appears in incoming observations. No MusicBrainz source binding exists in campaign configuration; run metadata says candidates are unapproved for public use.

**Omitted and reason:** the captured mapping does not state why additional provider fields were not retained. Absence from incoming observations does not establish absence from MusicBrainz.

## Wikidata

**Provider:** [Wikidata](https://www.wikidata.org/), accessed through structured entity data. Captured entity revisions: `Q56298345@1902801798` and `Q667023@2465661990`.

**Fields evidenced in declared binding:** filter by `instance of` recording studio (`Q746369`); project display name, website, address, and coordinates. The saved incoming file contains two `contacts` observations. Configured projection does not prove those fields were saved or approved.

This query uses a recording-studio class, not a photo-studio classification. It does not establish whether Wikidata has a photo-studio class.

**Current status:** campaign does not enable the Wikidata binding; incoming observations are not approved for public use. Fields outside the declared projection are not mapped. The repository does not record a field-by-field reason for omitting them.

## OpenStreetMap / Overpass

**Provider:** [OpenStreetMap](https://www.openstreetmap.org/) queried through [Overpass API](https://overpass-api.de/).

**Fields in configuration:** recording-studio candidate query; projected names, website, phone, email, and coordinates. Configuration only: the captured request returned no source data.

One bounded attempt failed with HTTP 502 (`OVERPASS_TEMPORARILY_UNAVAILABLE`). No raw response or observations were saved; full-Berlin coverage was not established.

**Omitted and reason:** source policy marks OSM `research_only` and prohibits redistribution/export pending the required rights decision. Tags outside configured projection are not passed through; no separate omission rationale is recorded per tag. Because the request failed, no claim is made about actual OSM tags or photo-studio coverage.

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

## Cross-source conclusion

Captured external data do not provide an approved, saved `photo-studio` category for the current registry. Overture contains broad photo-related taxonomy, but it was not retained as a studio category and does not alone identify a photo studio. MusicBrainz supplies generic `Studio`; Wikidata's configured query targets recording studios; the OSM attempt failed; the address register is not a studio classifier; Commons supplied image metadata only; Foursquare supplied no data. Current registry category claims are backed by direct studio-site evidence, not those datasets.

For every field or omission whose reason is marked unknown, repository evidence does not establish why it was omitted. Do not convert uncertainty into a claim that a provider lacks the field or that omission was a deliberate business decision. Resolve with the source/data owner before changing collection scope.
