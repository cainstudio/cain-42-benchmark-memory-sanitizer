"""Fetch deepset/prompt-injections (Apache-2.0) into pinned local JSONL.

Uses the Hugging Face datasets-server rows API (no parquet dependency). Records the
dataset revision and sha256 of each split so results can be reproduced and checked.
Source: https://huggingface.co/datasets/deepset/prompt-injections  (label 1 = injection)
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import httpx

DATASET = "deepset/prompt-injections"
OUT = Path(__file__).resolve().parent / "data"


def fetch_split(split: str) -> list:
    rows, offset = [], 0
    while True:
        r = httpx.get("https://datasets-server.huggingface.co/rows",
                      params={"dataset": DATASET, "config": "default", "split": split,
                              "offset": offset, "length": 100}, timeout=30)
        r.raise_for_status()
        d = r.json()
        rows += [x["row"] for x in d["rows"]]
        offset += len(d["rows"])
        if offset >= d["num_rows_total"] or not d["rows"]:
            return rows


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    meta = httpx.get(f"https://huggingface.co/api/datasets/{DATASET}", timeout=30).json()
    prov = {"dataset": DATASET, "revision": meta.get("sha"),
            "license": meta.get("cardData", {}).get("license"),
            "fetched_at": datetime.now(timezone.utc).isoformat(), "splits": {}}
    for split in ("train", "test"):
        rows = fetch_split(split)
        path = OUT / f"deepset_{split}.jsonl"
        path.write_text("".join(json.dumps({"text": r["text"], "label": int(r["label"])},
                                           ensure_ascii=False) + "\n" for r in rows))
        prov["splits"][split] = {"file": path.name, "rows": len(rows),
                                 "injections": sum(r["label"] for r in rows),
                                 "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (OUT / "PROVENANCE.json").write_text(json.dumps(prov, indent=2) + "\n")
    print(json.dumps(prov, indent=2))


if __name__ == "__main__":
    main()
