from photos import collect_photo_urls


def test_source_page_uses_url_and_failed_download_does_not_abort_batch(tmp_path, monkeypatch):
    import photos

    calls = []

    def download(url):
        calls.append(url)
        if url.endswith("bad.jpg"):
            raise RuntimeError("denied")
        return b"image-bytes", "image/jpeg"

    monkeypatch.setattr(photos, "_download", download)
    collected, failures = collect_photo_urls(
        [
            {"url": "https://source.example/page", "imageUrl": "https://cdn.example/good.jpg"},
            {"url": "https://source.example/blocked", "imageUrl": "https://cdn.example/bad.jpg"},
        ],
        tmp_path / "photos",
    )

    assert collected[0]["sourcePageUrl"] == "https://source.example/page"
    assert len(collected) == 1
    assert len(failures) == 1
    assert failures[0]["url"] == "https://cdn.example/bad.jpg"
    assert calls == ["https://cdn.example/good.jpg", "https://cdn.example/bad.jpg"]
