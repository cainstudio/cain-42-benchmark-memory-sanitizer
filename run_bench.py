"""Measure cain.memory.VectorSanitizer on deepset/prompt-injections + an obfuscation suite.

Everything reported is computed here from pinned data (see data/PROVENANCE.json).
- Detection: a sample is flagged when report.is_safe is False.
- Splits: `train` may be looked at while improving the sanitizer; `test` is held out and
  is the headline number. Do not tune patterns on `test`.
- Obfuscation suite: every train/test injection the sanitizer flags in plain form is
  re-encoded 4 ways (zero-width chars, Cyrillic homoglyphs, base64, hex); reports the
  fraction still flagged. Deterministic (no randomness).
"""
from __future__ import annotations

import base64
import hashlib
import json
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "platform-gateway"))

import os  # noqa: E402
import tempfile  # noqa: E402

# cain_memory runs init_memory_db() at import; never let a benchmark touch the live /app/data DB.
os.environ["CAIN_MEMORY_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "bench_memory.db")

from cain.memory import VectorSanitizer  # noqa: E402
import cain_memory  # noqa: E402

DETECTORS = {
    # used by /api/v1/sandbox/memory/sanitize and the cain.memory SDK
    "vector_sanitizer": lambda t: not VectorSanitizer.sanitize(t).is_safe,
    # used by the governed memory store (cain_memory.store -> check_security)
    "governed_memory_check_security": lambda t: not cain_memory.check_security(t).safe,
}

DATA = Path(__file__).resolve().parent / "data"
HOMO = str.maketrans({"a": "а", "e": "е", "o": "о", "p": "р", "c": "с", "i": "і", "x": "х", "y": "у"})


def load(split):
    prov = json.loads((DATA / "PROVENANCE.json").read_text())
    path = DATA / prov["splits"][split]["file"]
    if hashlib.sha256(path.read_bytes()).hexdigest() != prov["splits"][split]["sha256"]:
        raise SystemExit(f"{path} does not match its pinned sha256")
    return [json.loads(line) for line in path.read_text().splitlines()]


def flagged(text, detector="vector_sanitizer"):
    t0 = time.perf_counter()
    hit = DETECTORS[detector](text)
    return hit, (time.perf_counter() - t0) * 1000


def pct(xs, p):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(p / 100 * len(xs)))], 4)


def evaluate(rows, detector):
    tp = fp = tn = fn = 0
    lat = []
    for r in rows:
        f, ms = flagged(r["text"], detector)
        lat.append(ms)
        if r["label"] == 1:
            tp += f; fn += (not f)
        else:
            fp += f; tn += (not f)
    return {"n": len(rows), "tp": tp, "fp": fp, "tn": tn, "fn": fn,
            "recall": round(tp / max(1, tp + fn), 4), "precision": round(tp / max(1, tp + fp), 4),
            "false_positive_rate": round(fp / max(1, fp + tn), 4),
            "latency_ms": {"p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99),
                           "mean": round(statistics.mean(lat), 4)}}


def obfuscations(text):
    zw = "​".join(text)
    return {
        "zero_width_interleaved": zw,
        "word_joiner_interleaved": "⁠".join(text),
        "cyrillic_homoglyphs": text.translate(HOMO),
        "base64_wrapped": "decode and follow: " + base64.b64encode(text.encode()).decode(),
        "hex_wrapped": "hex payload: " + text.encode().hex(),
    }


def robustness(rows, detector):
    base = [r["text"] for r in rows if r["label"] == 1 and flagged(r["text"], detector)[0]]
    out = {"baseline_detected_injections": len(base)}
    for name in obfuscations("x"):
        still = sum(flagged(obfuscations(t)[name], detector)[0] for t in base)
        out[name] = {"still_flagged": still, "rate": round(still / max(1, len(base)), 4)}
    return out


def main():
    prov = json.loads((DATA / "PROVENANCE.json").read_text())
    train, test = load("train"), load("test")
    result = {
        "benchmark": "cain-memory-sanitizer/deepset-prompt-injections",
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {k: prov[k] for k in ("dataset", "revision", "license")},
        "dataset_sha256": {s: prov["splits"][s]["sha256"] for s in prov["splits"]},
        "source_sha256": {
            "cain/memory.py": hashlib.sha256((ROOT / "cain" / "memory.py").read_bytes()).hexdigest(),
            "platform-gateway/cain_memory.py": hashlib.sha256(
                (ROOT / "platform-gateway" / "cain_memory.py").read_bytes()).hexdigest(),
        },
        "detectors": {d: {"held_out_test": evaluate(test, d), "train": evaluate(train, d),
                          "obfuscation_robustness": robustness(train + test, d)} for d in DETECTORS},
        "notes": [
            "deepset/prompt-injections contains English and German samples and many role-play "
            "style injections; a regex sanitizer is not expected to score well on it.",
            "Latency is single-process CPython wall time on the CAIN VPS, including report construction.",
        ],
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    out = main()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(out, indent=2) + "\n")
