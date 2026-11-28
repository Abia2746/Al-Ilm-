"""Small reproducible CPU smoke benchmark. Requires ALILM_GGUF."""

import argparse
import json
import os
import re
import statistics
import time
from local_model import run
from server import generate

CASES = [
    ("What is 17 plus 26? Give only the number.", "43"),
    ("What is the capital of France? Give only the name.", "Paris"),
    ("Which is larger, 0.9 or 0.11? Give only the larger number.", "0.9"),
    (
        "A box contains 3 red and 5 blue counters. How many counters are in the box? Give only the number.",
        "8",
    ),
    (
        "Read this note: The seminar moved from Tuesday to Thursday. On which day is the seminar now? Give only the day.",
        "Thursday",
    ),
    (
        "Alphabetise these words: zebra, apple, pear. Reply with only the three words in order.",
        "apple, pear, zebra",
    ),
]

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--routed", action="store_true")
    ap.add_argument("--mode", default="Instant")
    args = ap.parse_args()
    if not os.getenv("ALILM_GGUF"):
        ap.error("Supply an installed GGUF model using ALILM_GGUF.")
    results = []
    for question, expected in CASES:
        messages = [{"role": "user", "content": question}]
        start = time.monotonic()
        out = (
            generate({"messages": messages, "mode": args.mode})
            if args.routed
            else run(messages, args.mode)
        )
        answer = json.loads(out["response"])["blocks"][0]["text"]
        normalize = lambda x: re.sub(r"\s+", " ", x.strip().rstrip(".").lower())
        result = {
            "question": question,
            "expected": expected,
            "answer": answer,
            "model": out["model"],
            "exact": normalize(answer) == normalize(expected),
            "seconds": round(time.monotonic() - start, 2),
        }
        results.append(result)
        print(json.dumps(result), flush=True)
    print(
        json.dumps(
            {
                "exact": sum(r["exact"] for r in results),
                "total": len(results),
                "median_seconds": statistics.median(r["seconds"] for r in results),
            }
        )
    )
