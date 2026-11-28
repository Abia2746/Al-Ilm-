"""Compare one- and two-pass GGUF answers on short, reproducible reasoning probes."""

import argparse
import json
import os
import tempfile
from pathlib import Path
import statistics
import time
from local_model import run, configured

CASES = [
    (
        "Exactly one of Ava and Ben brought a pen. Ben did not bring a pen. Give only the name of the person who did.",
        "ava",
    ),
    (
        "A library has 40 seats. A quarter are occupied, then six readers leave. How many occupied seats remain? Return only the number.",
        "4",
    ),
    (
        "All wugs are blue. Some blue things are round. Must any wug be round? Answer only yes or no.",
        "no",
    ),
    (
        "A researcher randomly allocates people to a quiet or noisy room, then measures recall. Is room condition the independent or dependent variable? Give only independent or dependent.",
        "independent",
    ),
    (
        "Sort these numbers in ascending order: 0.5, 0.05, 0.55. Answer only as a comma-separated list.",
        "0.05,0.5,0.55",
    ),
    ("A is before B. C is before A. Which is last? Give only its letter.", "b"),
]


def score(text, expected):
    return text.casefold().strip().strip(".").replace(" ", "") == expected


def measure(file):
    modes = {}
    for mode in ["High", "Extra High"]:
        records = []
        for prompt, expected in CASES:
            start = time.monotonic()
            out = run([{"role": "user", "content": prompt}], mode, name=file.name)
            answer = json.loads(out["response"])["blocks"][0]["text"]
            records.append(
                {
                    "answer": answer,
                    "correct": score(answer, expected),
                    "seconds": round(time.monotonic() - start, 2),
                }
            )
        modes[mode] = {
            "n": len(records),
            "exact": sum(r["correct"] for r in records),
            "median_seconds": statistics.median(r["seconds"] for r in records),
        }
        print(
            json.dumps(
                {
                    "file": file.name,
                    "mode": mode,
                    "n": len(records),
                    "exact": sum(r["correct"] for r in records),
                    "median_seconds": statistics.median(r["seconds"] for r in records),
                    "rows": records,
                }
            ),
            flush=True,
        )

    stat = file.stat()
    return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns, "modes": modes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile", type=Path, help="Save a measured high-budget routing profile."
    )
    args = parser.parse_args()
    files = configured()
    if not files or len({f.name for f in files}) != len(files):
        parser.error("Configure local GGUF models with distinct filenames.")
    report = {
        "benchmark": "reasoning-six-v1",
        "context_tokens": int(os.getenv("ALILM_CONTEXT_TOKENS", "2048")),
        "files": {str(f.resolve()): measure(f) for f in files},
    }
    if args.profile:
        with tempfile.NamedTemporaryFile(
            "w", dir=args.profile.parent, delete=False
        ) as handle:
            json.dump(report, handle)
        os.replace(handle.name, args.profile)
