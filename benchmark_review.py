"""Compare one- and two-pass GGUF answers on short, reproducible reasoning probes."""

import json
import statistics
import time
from local_model import run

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


if __name__ == "__main__":
    for mode in ["High", "Extra High"]:
        records = []
        for prompt, expected in CASES:
            start = time.monotonic()
            out = run([{"role": "user", "content": prompt}], mode)
            answer = json.loads(out["response"])["blocks"][0]["text"]
            records.append(
                {
                    "answer": answer,
                    "correct": score(answer, expected),
                    "seconds": round(time.monotonic() - start, 2),
                }
            )
        print(
            json.dumps(
                {
                    "mode": mode,
                    "n": len(records),
                    "exact": sum(r["correct"] for r in records),
                    "median_seconds": statistics.median(r["seconds"] for r in records),
                    "rows": records,
                }
            ),
            flush=True,
        )
