from __future__ import annotations

import mimetypes
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

MAX_IMAGE_BYTES = 30 * 1024 * 1024
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff"}


def _extension(url: str, content_type: str) -> str:
    suffix = Path(urlparse(url).path).suffix.lower()
    if suffix in ALLOWED_EXTENSIONS:
        return ".jpg" if suffix == ".jpeg" else suffix
    guessed = mimetypes.guess_extension(content_type.split(";", 1)[0].strip()) or ""
    if guessed in ALLOWED_EXTENSIONS:
        return ".jpg" if guessed == ".jpeg" else guessed
    raise ValueError(f"unsupported image type at {url}: {content_type}")


def _download(url: str) -> tuple[bytes, str]:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"image URL must be absolute HTTP(S): {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "BerlinStudioAggregator/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            content_type = response.headers.get("Content-Type", "")
            if not content_type.lower().startswith("image/"):
                raise ValueError(f"source did not return an image: {url} ({content_type})")
            data = response.read(MAX_IMAGE_BYTES + 1)
            if not data or len(data) > MAX_IMAGE_BYTES:
                raise ValueError(f"image is empty or exceeds {MAX_IMAGE_BYTES} bytes: {url}")
            return data, content_type
    except (urllib.error.URLError, TimeoutError) as error:
        raise RuntimeError(f"image download failed for {url}: {error}") from error


def _safe_name(index: int, url: str, extension: str) -> str:
    stem = Path(urlparse(url).path).stem
    stem = re.sub(r"[^A-Za-z0-9_-]+", "-", stem).strip("-_")[:48] or "photo"
    return f"{index:03d}-{stem}{extension}"


def collect_photo_urls(records: list[Any], output_dir: Path) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    photos: list[dict[str, Any]] = []
    failures: list[dict[str, str]] = []
    for index, record in enumerate(records, start=1):
        if not isinstance(record, dict) or not isinstance(record.get("imageUrl"), str):
            failures.append({"url": "", "error": f"photo URL record {index} needs an imageUrl"})
            continue
        image_url = record["imageUrl"]
        try:
            data, content_type = _download(image_url)
            extension = _extension(image_url, content_type)
            file_name = _safe_name(index, image_url, extension)
            (output_dir / file_name).write_bytes(data)
            photos.append(
                {
                    "fileName": file_name,
                    "imageUrl": image_url,
                    "sourcePageUrl": record.get("url") or record.get("sourcePageUrl"),
                    "author": record.get("author"),
                    "license": record.get("license"),
                    "licenseVersion": record.get("licenseVersion"),
                    "licenseUrl": record.get("licenseUrl"),
                    "sourceUpdatedAt": record.get("sourceUpdatedAt"),
                    "collectedAt": datetime.now(timezone.utc).isoformat(),
                    "caption": record.get("caption"),
                }
            )
        except (OSError, ValueError, RuntimeError) as error:
            failures.append({"url": image_url, "error": str(error)})
    return photos, failures
