import json
import sys

import collect


def test_cli_writes_batch_with_success_and_failure(tmp_path, monkeypatch):
    import photos

    urls = tmp_path / "urls.json"
    urls.write_text(
        json.dumps(
            [
                {"url": "https://source.example/p", "imageUrl": "https://cdn.example/good.jpg"},
                {"url": "https://source.example/q", "imageUrl": "https://cdn.example/bad.jpg"},
            ]
        ),
        encoding="utf-8",
    )

    def download(url):
        if url.endswith("bad.jpg"):
            raise RuntimeError("source denied access")
        return b"jpeg-data", "image/jpeg"

    monkeypatch.setattr(photos, "_download", download)
    output = tmp_path / "batch"
    monkeypatch.setattr(sys, "argv", ["collect.py", "--studio", "pilot-id", "--photo-urls", str(urls), "--out", str(output)])

    assert collect.main() == 0
    payload = json.loads((output / "batch.json").read_text(encoding="utf-8"))
    assert payload["studios"][0]["photos"][0]["sourcePageUrl"] == "https://source.example/p"
    assert len(payload["studios"][0]["photos"]) == 1
    assert payload["failures"] == [{"url": "https://cdn.example/bad.jpg", "error": "source denied access"}]
