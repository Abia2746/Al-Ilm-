"""Evaluate local copies of MIT OCW 9.00SC Fall 2011 exams 1 or 2 and their keys."""

import argparse
import json
from pathlib import Path
import re
import subprocess
from documents import extract_pdf


def evaluate(paper, scheme):
    import fitz

    questions = extract_pdf(paper.read_bytes())
    key = extract_pdf(scheme.read_bytes(), blue_key=True)
    script = """import fs from 'node:fs';import {indexPaper,keyedOptions} from './academic.mjs';
const d=JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(indexPaper(d.paper,d.scheme,{},d.keys).map(q=>[q.id,q.scheme,keyedOptions(q)?.key ?? null])));"""
    rows = json.loads(
        subprocess.run(
            ["node", "--input-type=module", "-e", script],
            cwd=Path(__file__).parent,
            input=json.dumps(
                {
                    "paper": questions["text"],
                    "scheme": key["text"],
                    "keys": key["blueChoices"],
                }
            ),
            text=True,
            capture_output=True,
            check=True,
        ).stdout
    )
    expected = []
    with fitz.open(scheme) as doc:
        for page in doc:
            spans = sorted(
                (
                    s
                    for b in page.get_text("dict")["blocks"]
                    if "lines" in b
                    for line in b["lines"]
                    for s in line["spans"]
                ),
                key=lambda s: (round(s["bbox"][1]), s["bbox"][0]),
            )
            for span in spans:
                m = re.match(r"^\s*([A-E])\)", span["text"])
                if m and span["color"] == 255:
                    expected.append(m[1])
    correct = sum(
        i < len(rows) and rows[i][:2] == [str(i + 1), "Correct option: " + letter]
        for i, letter in enumerate(expected)
    )
    return {
        "extracted": len(rows),
        "quiz_correct_id_and_option": sum(
            i < len(rows) and rows[i][0] == str(i + 1) and rows[i][2] == letter
            for i, letter in enumerate(expected)
        ),
        "reference_options": len(expected),
        "correct_id_and_option": correct,
        "extra_matches": sum(
            answer is not None for _, answer, _ in rows[len(expected) :]
        ),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paper", type=Path)
    ap.add_argument("scheme", type=Path)
    args = ap.parse_args()
    print(json.dumps(evaluate(args.paper, args.scheme)))
