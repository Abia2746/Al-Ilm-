"""Prepare a reviewable text-only unified diff. Never execute or publish source."""
import ast
import difflib
import json
import re

def prepare_source_change(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid change request.")
    path, original, revised = (payload.get(k) for k in ("path", "original", "revised"))
    if not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_/-]+(?:\.[A-Za-z0-9_-]+)+", path) or any(p in ("", ".", "..") or p.startswith("-") for p in path.split("/")):
        raise ValueError("Choose a regular relative source path.")
    if not all(isinstance(s, str) and len(s) <= 250000 and "\x00" not in s and "\r" not in s for s in (original, revised)):
        raise ValueError("Use LF-normalized text files up to 250,000 characters.")
    if original == revised:
        raise ValueError("No changes to review.")
    if not revised.strip():
        raise ValueError("An empty replacement is not supported.")
    # difflib cannot add the standard no-newline marker. Refuse rather than emit a broken patch.
    if any(s and not s.endswith("\n") for s in (original, revised)):
        raise ValueError("Both source versions must end with a newline.")
    check = "Not syntax checked"
    if path.endswith(".py"):
        try:
            ast.parse(revised, filename=path)
        except SyntaxError as exc:
            raise ValueError(f"Python syntax error at line {exc.lineno}: {exc.msg}") from None
        check = "Python syntax parsed; behavior not tested"
    if path.endswith(".json"):
        try:
            json.loads(revised, parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Invalid JSON constant")))
        except (ValueError, RecursionError):
            raise ValueError("Invalid JSON document.") from None
        check = "JSON syntax parsed; behavior not tested"
    patch = "".join(difflib.unified_diff(original.splitlines(keepends=True), revised.splitlines(keepends=True),
                                       fromfile="a/" + path, tofile="b/" + path, n=3))
    if len(patch) > 200000:
        raise ValueError("Patch exceeds the review limit.")
    return {"patch": patch, "check": check, "path": path}
