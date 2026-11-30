"""Read crawl output whether or not crawl.jsonl was gzipped for the repo."""

from __future__ import annotations

import gzip
import json
from pathlib import Path


def crawl_records(crawl_dir: Path) -> list[dict]:
    plain, packed = crawl_dir / "crawl.jsonl", crawl_dir / "crawl.jsonl.gz"
    if plain.is_file():
        text = plain.read_text(encoding="utf-8")
    elif packed.is_file():
        text = gzip.decompress(packed.read_bytes()).decode("utf-8")
    else:
        raise FileNotFoundError(f"no crawl.jsonl or crawl.jsonl.gz in {crawl_dir}")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def crawl_meta(crawl_dir: Path) -> dict:
    f = crawl_dir / "crawl-meta.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
