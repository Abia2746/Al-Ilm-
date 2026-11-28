"""Publish one reviewed Al-Ilm change through the user's authenticated GitHub CLI."""

import argparse
import ast
import base64
import json
from pathlib import Path
import secrets
import subprocess
import tempfile
import urllib.parse

from coding import git, REMOTES, ALLOWED

REPO = "Abia2746/Al-Ilm-"


def github(path, payload=None):
    cmd = ["gh", "api", "repos/" + REPO + "/" + path]
    if payload is not None:
        method = "PUT" if path.startswith("contents/") else "POST"
        cmd += ["--method", method, "--input", "-"]
    result = subprocess.run(
        cmd,
        input=json.dumps(payload) if payload is not None else None,
        text=True,
        check=True,
        capture_output=True,
        timeout=40,
    )
    return json.loads(result.stdout)


def publish(root, filename, patch, client=github):
    root = Path(root).resolve()
    if (
        git(root, "remote", "get-url", "origin").strip().removesuffix(".git")
        not in REMOTES
    ):
        raise ValueError("Only the Al-Ilm repository is authorised.")
    path = Path(filename)
    if (
        path.is_absolute()
        or ".." in path.parts
        or any(p.startswith((".", "-")) for p in path.parts)
        or path.suffix not in ALLOWED
    ):
        raise ValueError("Choose a source file.")
    head = git(root, "rev-parse", "HEAD").strip()
    if client("git/ref/heads/main")["object"]["sha"] != head:
        raise ValueError("Review the patch against the current main commit.")
    blob = git(root, "rev-parse", head + ":" + filename).strip()
    with tempfile.TemporaryDirectory() as directory:
        git(directory, "init", "-q")
        target = Path(directory) / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        original = subprocess.run(
            ["git", "-C", str(root), "cat-file", "blob", blob],
            capture_output=True,
            check=True,
        ).stdout
        target.write_bytes(original)
        git(directory, "add", "--", filename)
        git(directory, "apply", "--index", "--check", "-", stdin=patch)
        git(directory, "apply", "--index", "-", stdin=patch)
        if git(directory, "diff", "--cached", "--name-only", "-z").split("\0") != [
            filename,
            "",
        ]:
            raise ValueError("The patch must change exactly the selected file.")
        if (
            not target.is_file()
            or target.is_symlink()
            or target.stat().st_size > 200000
        ):
            raise ValueError("Invalid replacement.")
        content = target.read_bytes()
        if content == original:
            raise ValueError("No content change.")
        if path.suffix == ".py":
            ast.parse(content)
        if path.suffix in {".js", ".mjs"}:
            subprocess.run(
                ["node", "--check", str(target)],
                check=True,
                capture_output=True,
                timeout=15,
            )
    branch = "al-ilm/review-" + secrets.token_hex(8)
    client("git/refs", {"ref": "refs/heads/" + branch, "sha": head})
    try:
        client(
            "contents/" + urllib.parse.quote(filename),
            {
                "message": "Update " + filename,
                "content": base64.b64encode(content).decode(),
                "branch": branch,
                "sha": blob,
            },
        )
        return client(
            "pulls",
            {
                "title": "Review update to " + filename,
                "head": branch,
                "base": "main",
                "draft": True,
                "body": "Single-file change prepared in Al-ʿIlm. Patch application checked against main. Review behavior and run the project tests before merging.",
            },
        )["html_url"]
    except Exception as exc:
        raise RuntimeError(
            "Publication interrupted. Inspect branch " + branch + " before retrying."
        ) from exc


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("checkout")
    p.add_argument("file")
    p.add_argument("patch", type=Path)
    p.add_argument(
        "--approve-draft-pr",
        action="store_true",
        required=True,
        help="Explicitly authorise creating a branch, committing this patch and opening a draft PR",
    )
    a = p.parse_args()
    print(publish(a.checkout, a.file, a.patch.read_text()))
