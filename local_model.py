"""Optional local GGUF execution and constrained output schemas."""

import json
import os
from pathlib import Path
import subprocess
import threading

slots = threading.BoundedSemaphore(1)
STR = {"type": "string"}


def record(**fields):
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


def array(item):
    return {"type": "array", "items": item, "minItems": 1, "maxItems": 8}


FINDINGS = record(
    findings=array(record(claim=STR, source={"type": "integer"}, quote=STR))
)
SHORT = {"type": "string", "minLength": 1, "maxLength": 100}
APP = record(
    title=SHORT,
    sections={
        "type": "array",
        "minItems": 1,
        "maxItems": 2,
        "items": record(
            kind={"enum": ["checklist", "recall", "notes"]},
            title=SHORT,
            items={
                "type": "array",
                "minItems": 1,
                "maxItems": 3,
                "items": record(label=SHORT, detail=SHORT),
            },
        ),
    },
)


def finding_schema(count):
    return record(
        findings={
            "type": "array",
            "minItems": 1,
            "maxItems": min(count, 3),
            "items": record(
                claim={"type": "string", "minLength": 1, "maxLength": 400},
                source={"enum": list(range(1, count + 1))},
            ),
        }
    )


REPLACEMENT = record(replacement=STR)
CARDS = record(blocks=array(record(type={"const": "recall"}, question=STR, answer=STR)))


def configured():
    values = os.getenv("ALILM_GGUF", "").split(os.pathsep)
    files = [Path(v) for v in values if v]
    if any(not f.is_file() for f in files):
        raise ValueError("Configured GGUF file is unavailable.")
    return sorted(files, key=lambda f: f.stat().st_size)


def model_path(mode, name=None):
    files = configured()
    if not files:
        raise ValueError("No configured GGUF models.")
    level = ["Instant", "Medium", "High", "Extra High"].index(mode)
    file = files[round(level * (len(files) - 1) / 3)]
    if name:
        file = next((f for f in files if f.name == name), file)
    return file


def run(messages, mode, schema=None, name=None):
    file = model_path(mode, name)
    if not slots.acquire(timeout=5):
        raise ValueError("Local model is busy. Try again after the current response.")
    try:
        proc = subprocess.run(
            ["node", str(Path(__file__).with_name("gguf.mjs"))],
            input=json.dumps(
                {
                    "messages": messages,
                    "mode": mode,
                    "modelPath": str(file.resolve()),
                    "schema": schema,
                }
            ),
            text=True,
            capture_output=True,
            timeout=240,
            check=True,
        )
        return json.loads(proc.stdout)
    finally:
        slots.release()


def stream_chat(messages, mode):
    file = model_path(mode)
    if not slots.acquire(timeout=5):
        raise ValueError("Local model is busy.")
    try:
        with subprocess.Popen(
            ["node", str(Path(__file__).with_name("gguf.mjs"))],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        ) as proc:
            timer = threading.Timer(240, proc.kill)
            timer.start()
            try:
                proc.stdin.write(
                    json.dumps(
                        {
                            "messages": messages,
                            "mode": mode,
                            "modelPath": str(file.resolve()),
                            "stream": True,
                        }
                    )
                )
                proc.stdin.close()
                final = False
                for line in proc.stdout:
                    event = json.loads(line)
                    final = final or "final" in event
                    yield event
                if proc.wait() != 0 or not final:
                    raise ValueError("Local generation ended before a full response.")
            finally:
                timer.cancel()
                if proc.poll() is None:
                    proc.kill()
    finally:
        slots.release()
