# Incoming studio research

Local collection gathers and processes incoming studio facts and original photo bytes. DCPF may keep temporary source-data copies, but it does not own the canonical or public catalog. The backend imports curated batches, owns canonical records and the current published API release; the frontend consumes that API and contains no catalog files.

## Supported collection

Run from this repository root. Choose one mode per command:

```powershell
python collect.py --studio <explicit-studio-id> --source commons --name "Studio Name" --out <new-batch-dir>
python collect.py --studio <explicit-studio-id> --photo-urls <urls.json> --out <new-batch-dir>
```

The Commons mode performs a bounded Commons search. The explicit URL mode accepts a JSON array with `imageUrl` and optional `sourcePageUrl`/`url`, `author`, reported `license`, `licenseVersion`, `licenseUrl`, `sourceUpdatedAt`, and `caption`. It downloads accessible originals only; access restrictions are not bypassed. HTTP, size, and image-format errors are kept per URL so other downloads continue. Reported license is stored as metadata, never as a collection gate.

Output is a new directory containing `batch.json` and downloaded originals in `photos/`. Facts may be entered directly in `batch.json` with their source URL, source record ID, supplied source update date, and actual collection date when known. Keep different observations and source wording; do not invent values. Catalog ID and registry ID are distinct: without an explicit binding, preserve a source record under its registry identity in incoming material and do not merge by name.

## Tests

```powershell
uv run python -m pytest tools/tests/test_collect.py tools/tests/test_collect_cli.py
```
