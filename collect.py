from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from photos import collect_photo_urls


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect an incoming Berlin studio batch.")
    parser.add_argument("--studio", required=True, help="Explicit existing studio ID.")
    parser.add_argument("--out", required=True, type=Path, help="New incoming batch directory.")
    parser.add_argument("--source", choices=("commons",), help="Structured photo source to query.")
    parser.add_argument("--name", help="Studio name for a bounded Commons search.")
    parser.add_argument("--photo-urls", type=Path, help="JSON array of explicit image URL records.")
    args = parser.parse_args()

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
