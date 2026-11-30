# Data Collection Platform

Purpose: local Python scripts for collecting incoming studio facts and photo bytes. This repository does not own canonical records or public catalog output.

# Navigation

Read `.codex/Providers/external-datasets.md` before changing source acquisition, field mapping, source evidence, manual seeds, or studio category classification.

## Ownership

- Collector commands: `collect.py`, `photos.py`, and `sources/commons.py`.
- Output is one incoming `batch.json` plus `photos/` beside it. The backend imports this batch into canonical JSON; the frontend only consumes generated static files.
- Preserve `campaigns/`, `datasets/`, captured source material, incoming records, and protected external backups until data transfer is verified. Do not infer Catalog IDs from registry IDs or merge records by similar names.

## Constraints

- Authored collection code, executable scripts, and configuration together: at most 500 physical lines. Exclude tests, documentation, source data, generated output, and lockfiles. Count the full surviving implementation once after cleanup.
- Prefer the Python standard library. Add a source-specific script only when existing structured data cannot be consumed directly and it serves a concrete collection need.
- Collection is offline batch preparation only. No database, crawler framework, service, auth, worker, proxy, licensing gate, source ranking, or background work.
- Record reported photo metadata without approving or rejecting by license. Report technical download failures and preserve any available originals.
- No production deployment, commit, or push.

## Commands

Run from this repository root:

```powershell
python collect.py --studio <studio-id> --source commons --name "Studio Name" --out <incoming-batch-dir>
python collect.py --studio <studio-id> --photo-urls <urls.json> --out <incoming-batch-dir>
uv run pytest tools/tests/test_collect.py tools/tests/test_collect_cli.py
```

Do not run removed collection services or worker infrastructure.
