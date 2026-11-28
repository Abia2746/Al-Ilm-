"""Optional local GGUF execution and constrained output schemas."""

import json
import math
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
DIAGRAM = record(
    title=SHORT, stages={"type": "array", "minItems": 2, "maxItems": 6, "items": SHORT}
)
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


def measured_model(files, mode, profile):
    """Use comparable completed runs only. A replaced weight file needs remeasurement."""
    if (
        mode not in ("High", "Extra High")
        or profile.get("benchmark") != "reasoning-six-v1"
    ):
        return None
    if profile.get("context_tokens") != int(os.getenv("ALILM_CONTEXT_TOKENS", "2048")):
        return None
    choices = []
    for file in files:
        entry = profile.get("files", {}).get(str(file.resolve()), {})
        stat = file.stat()
        if (
            entry.get("size") != stat.st_size
            or entry.get("mtime_ns") != stat.st_mtime_ns
        ):
            return None
        run = entry.get("modes", {}).get(mode, {})
        exact = run.get("exact")
        seconds = run.get("median_seconds")
        if (
            run.get("n") != 6
            or type(exact) is not int
            or not 0 <= exact <= 6
            or not isinstance(seconds, (int, float))
            or not math.isfinite(seconds)
            or seconds <= 0
        ):
            return None
        choices.append((-exact, seconds, str(file), file))
    return min(choices)[-1] if choices else None


def model_path(mode, name=None):
    files = configured()
    if not files:
        raise ValueError("No configured GGUF models.")
    level = ["Instant", "Medium", "High", "Extra High"].index(mode)
    file = files[round(level * (len(files) - 1) / 3)]
    if name:
        file = next((f for f in files if f.name == name), None)
        if file is None:
            raise ValueError("Requested local model is unavailable.")
    elif profile_path := os.getenv("ALILM_ROUTING_PROFILE"):
        try:
            profile = json.loads(Path(profile_path).read_text())
            file = measured_model(files, mode, profile) or file
        except (OSError, ValueError, AttributeError, TypeError) as error:
            raise ValueError("The local routing profile is unreadable.") from error
    return file


def chat_candidates(file, allow_fallback):
    smaller = [
        f
        for f in configured()
        if allow_fallback and f.stat().st_size < file.stat().st_size
    ]
    return [file, smaller[0]] if smaller else [file]


def run(messages, mode, schema=None, name=None):
    files = chat_candidates(model_path(mode, name), not schema and not name)
    if not slots.acquire(timeout=5):
        raise ValueError("Local model is busy. Try again after the current response.")
    try:
        for i, file in enumerate(files):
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
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                if i + 1 == len(files):
                    raise
    finally:
        slots.release()


def _stream_file(file, messages, mode):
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


def stream_chat(messages, mode):
    files = chat_candidates(model_path(mode), True)
    if not slots.acquire(timeout=5):
        raise ValueError("Local model is busy.")
    try:
        for i, file in enumerate(files):
            emitted = False
            try:
                for event in _stream_file(file, messages, mode):
                    emitted = True
                    yield event
                return
            except (BrokenPipeError, ValueError, subprocess.SubprocessError):
                if emitted or i + 1 == len(files):
                    raise
    finally:
        slots.release()
