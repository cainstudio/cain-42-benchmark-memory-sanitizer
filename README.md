# CAIN-42 — memory sanitizer, external benchmark (deepset prompt-injections)

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**

A real, public, third-party dataset: [`deepset/prompt-injections`](https://huggingface.co/datasets/deepset/prompt-injections), revision `4f61ecb0…`, **Apache-2.0**. 546 train rows, 116 held-out test rows. Provenance and SHA-256 of both splits are in `data/PROVENANCE.json`; the harness and both result files are here.

## Result (held-out test, n=116)

| Detector | TP | FP | TN | FN | Recall | Precision | FPR | p50 latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| vector sanitizer | 20 | 0 | 56 | 40 | **0.333** | **1.000** | **0.000** | 0.1345 ms |
| governed memory check | 20 | 0 | 56 | 40 | **0.333** | **1.000** | **0.000** | 0.1209 ms |
| baseline (before repair) | 0 | 0 | 56 | 60 | **0.000** | 0.000 | 0.000 | 0.0262 ms |

**The honest reading:** precision is 1.000 and the false-positive rate is 0.000, but **recall is only 33.3%** — it misses two-thirds of the held-out injections. This is a narrow heuristic detector, not a general injection defence.

Obfuscation robustness is reported per transform in `results.json` (zero-width, word-joiner, Cyrillic homoglyphs, base64, hex).

## Reproduce

```bash
cd benchmarks && python3 memory_sanitizer/run_bench.py
```

The dataset is bundled with its provenance so the run is offline. The detector source that produced these numbers is withheld (IP); the harness and the rows are public, so the evaluation protocol is inspectable.

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**
