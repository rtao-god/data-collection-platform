from __future__ import annotations

import argparse
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from photos import collect_photo_urls


def _write_json_atomically(target: Path, payload: Any) -> None:
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=target.parent,
            prefix=f".{target.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            json.dump(payload, temporary, ensure_ascii=False, indent=2)
            temporary.write("\n")
        os.replace(temporary_path, target)
    except OSError as error:
        raise OSError(f"failed to atomically write {target}: {error}") from error
    finally:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()


def _merge_source_candidates(document: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    if document.get("campaign_key") != payload.get("campaign_key"):
        raise ValueError("source candidate campaign does not match")
    content_keys = {"campaign_key", "studios", "records_without_address", "records_without_point"}
    source_runs = document.setdefault("source_runs", [])
    if any(run["source_key"] == payload["source_key"] for run in source_runs):
        raise ValueError("source already captured; use a new candidate release to preserve the prior capture")
    groups = {group["address_key"]: group for group in document["studios"]}
    for incoming in payload["studios"]:
        group = groups.get(incoming["address_key"])
        if group is None:
            groups[incoming["address_key"]] = incoming
            document["studios"].append(incoming)
        else:
            group["source_records"].extend(incoming["source_records"])
    for field in ("records_without_address", "records_without_point"):
        document[field].extend(payload[field])
    source_runs.append({key: value for key, value in payload.items() if key not in content_keys})
    return document


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect incoming studio records or photo batches.")
    parser.add_argument("--studio", help="Explicit existing studio ID for a photo batch.")
    parser.add_argument("--out", required=True, type=Path, help="New incoming output directory.")
    parser.add_argument("--source", choices=("commons", "overture", "wikidata"), help="Structured source to query or process.")
    parser.add_argument("--name", help="Studio name for a bounded Commons search.")
    parser.add_argument("--photo-urls", type=Path, help="JSON array of explicit image URL records.")
    parser.add_argument(
        "--source-file",
        type=Path,
        help="Overture line-oriented GeoJSON: one Feature per line; an empty FeatureCollection is also accepted.",
    )
    parser.add_argument("--release", help="Dataset release for an Overture extract.")
    parser.add_argument(
        "--replace-source-candidates",
        action="store_true",
        help="Explicitly replace existing generated Overture candidates.",
    )
    args = parser.parse_args()

    if args.replace_source_candidates and args.source != "overture":
        parser.error("--replace-source-candidates is only valid with --source overture")

    if args.source == "overture":
        if args.studio or args.name or args.photo_urls:
            parser.error("Overture candidate collection does not accept photo-batch arguments")
        if args.source_file is None or not args.source_file.is_file():
            parser.error("--source-file must name an existing Overture GeoJSON extract")
        if not args.release:
            parser.error("--release is required with --source overture")
        output_dir = args.out.resolve()
        target = output_dir / "source-candidates.json"
        if target.exists() and not args.replace_source_candidates:
            parser.error(
                f"refusing to overwrite existing source candidates without --replace-source-candidates: {target}"
            )
        if target.exists() and args.replace_source_candidates:
            existing = json.loads(target.read_text(encoding="utf-8"))
            if existing.get("source_runs"):
                parser.error(f"refusing to replace a multi-source candidate file; use a new release directory: {target}")
        from sources.overture import collect_overture_candidates

        root = Path(__file__).resolve().parent
        boundary = root / "campaigns" / "berlin_recording_services" / "geography" / "berlin-boundary.geojson"
        try:
            payload = collect_overture_candidates(args.source_file, boundary, args.release)
        except (OSError, ValueError) as error:
            parser.error(str(error))
        output_dir.mkdir(parents=True, exist_ok=True)
        _write_json_atomically(target, payload)
        print(
            f"Wrote {payload['statistics']['address_groups']} address groups and "
            f"{payload['statistics']['records_without_address']} records without address to {target}"
        )
        return 0

    if args.source == "wikidata":
        if args.studio or args.name or args.photo_urls or args.source_file or args.release:
            parser.error("Wikidata candidate collection does not accept photo-batch or Overture arguments")
        target = args.out.resolve() / "source-candidates.json"
        if not target.is_file():
            parser.error(f"run Overture collection first; candidate file does not exist: {target}")
        try:
            document = json.loads(target.read_text(encoding="utf-8"))
            from sources.wikidata import collect_wikidata_candidates

            payload = collect_wikidata_candidates()
            merged = _merge_source_candidates(document, payload)
        except (OSError, ValueError, KeyError, TypeError) as error:
            parser.error(str(error))
        _write_json_atomically(target, merged)
        print(
            f"Merged {payload['statistics']['source_records']} Wikidata records into "
            f"{payload['statistics']['address_groups']} address groups in {target}"
        )
        return 0

    if args.source_file or args.release:
        parser.error("--source-file and --release are only valid with --source overture")
    if not args.studio:
        parser.error("--studio is required for photo batches")
    if bool(args.source) == bool(args.photo_urls):
        parser.error("choose exactly one of --source or --photo-urls")
    if args.source == "commons" and not args.name:
        parser.error("--name is required with --source commons")
    if args.photo_urls and not args.photo_urls.is_file():
        parser.error(f"photo URL file does not exist: {args.photo_urls}")

    batch_dir = args.out.resolve()
    batch_dir.mkdir(parents=True, exist_ok=True)
    if (batch_dir / "batch.json").exists():
        parser.error(f"refusing to overwrite an existing batch: {batch_dir / 'batch.json'}")

    if args.source == "commons":
        from sources.commons import collect_commons

        photos, failures = collect_commons(args.name, batch_dir / "photos")
    else:
        records: Any = json.loads(args.photo_urls.read_text(encoding="utf-8"))
        if not isinstance(records, list):
            parser.error("photo URL input must be a JSON array")
        photos, failures = collect_photo_urls(records, batch_dir / "photos")

    payload = {"studios": [{"id": args.studio, "photos": photos}], "failures": failures}
    target = batch_dir / "batch.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(photos)} photo records and {len(failures)} acquisition failures to {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
