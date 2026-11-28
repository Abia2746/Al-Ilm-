"""Evaluate the first N rows of a supplied LibriSpeech validation parquet."""

import argparse
import json
import os
import re
import subprocess
import time
from media import transcribe


def words(text):
    return re.findall(r"[a-z]+(?:'[a-z]+)?", text.lower())


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, word in enumerate(a, 1):
        curr = [i]
        for j, other in enumerate(b, 1):
            curr.append(
                min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + (word != other))
            )
        prev = curr
    return prev[-1]


if __name__ == "__main__":
    import pyarrow.parquet as parquet

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parquet")
    parser.add_argument("--count", type=int, default=5)
    args = parser.parse_args()
    total = errors = 0
    t = time.monotonic()
    table = parquet.read_table(args.parquet, columns=["id", "text", "audio"]).slice(
        0, args.count
    )
    for row in table.to_pylist():
        data = subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                "pipe:0",
                "-c:a",
                "libopus",
                "-f",
                "webm",
                "pipe:1",
            ],
            input=row["audio"]["bytes"],
            capture_output=True,
            check=True,
        ).stdout
        actual = transcribe(data, "audio/webm", os.environ["ALILM_WHISPER_MODEL"])
        reference = words(row["text"])
        n = distance(reference, words(actual))
        errors += n
        total += len(reference)
        print(
            json.dumps({"id": row["id"], "words": len(reference), "errors": n}),
            flush=True,
        )
    print(
        json.dumps(
            {
                "clips": len(table),
                "reference_words": total,
                "edits": errors,
                "wer": errors / total,
                "seconds": time.monotonic() - t,
            }
        )
    )
