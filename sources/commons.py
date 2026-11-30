from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from photos import collect_photo_urls

API_URL = "https://commons.wikimedia.org/w/api.php"


def _request_json(params: dict[str, str]) -> dict[str, Any]:
    url = f"{API_URL}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": "BerlinStudioAggregator/1.0 (local research)"})
    with urllib.request.urlopen(request, timeout=25) as response:
        if response.status != 200:
            raise RuntimeError(f"Commons API returned HTTP {response.status}")
        return json.load(response)


def collect_commons(studio_name: str, output_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    search = _request_json(
        {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrsearch": f'intitle:"{studio_name}" filetype:bitmap',
            "gsrnamespace": "6",
            "gsrlimit": "15",
            "prop": "imageinfo",
            "iiprop": "url|extmetadata|timestamp|size|mime",
        }
    )
    pages = search.get("query", {}).get("pages", {})
    candidates: list[dict[str, Any]] = []
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        metadata = info.get("extmetadata", {})
        image_url = info.get("url")
        if not image_url or not str(info.get("mime", "")).startswith("image/"):
            continue
        page_title = page.get("title", "")
        page_url = "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page_title.replace(" ", "_"), safe="()_-:")
        candidates.append(
            {
                "imageUrl": image_url,
                "url": page_url,
                "author": metadata.get("Artist", {}).get("value"),
                "license": metadata.get("LicenseShortName", {}).get("value"),
                "licenseVersion": metadata.get("LicenseVersion", {}).get("value"),
                "licenseUrl": metadata.get("LicenseUrl", {}).get("value"),
                "sourceUpdatedAt": info.get("timestamp"),
                "caption": metadata.get("ImageDescription", {}).get("value"),
            }
        )
    downloaded, failures = collect_photo_urls(candidates, output_dir)
    captured_at = datetime.now(timezone.utc).isoformat()
    for record in downloaded:
        record["collectedAt"] = captured_at
    return downloaded, failures
