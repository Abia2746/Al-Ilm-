"""Publish one reviewed Al-Ilm change through the user's authenticated GitHub CLI."""

import argparse
import ast
import json
from pathlib import Path
import secrets
import subprocess
import tempfile

from coding import git, REMOTES, selected_paths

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
    files = selected_paths(filename)
    head = git(root, "rev-parse", "HEAD").strip()
    if client("git/ref/heads/main")["object"]["sha"] != head:
        raise ValueError("Review the patch against the current main commit.")
    entries = []
    with tempfile.TemporaryDirectory() as directory:
        git(directory, "init", "-q")
        modes = {}
        for file in files:
            line = git(root, "ls-tree", head, "--", file)
            if not line:
                raise ValueError("Select tracked files from the base commit.")
            mode, kind, blob = line.split("\t")[0].split()
            if kind != "blob" or mode not in ("100644", "100755"):
                raise ValueError("Select regular files.")
            modes[file] = mode
            target = Path(directory) / file
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(
                subprocess.run(
                    ["git", "-C", str(root), "cat-file", "blob", blob],
                    capture_output=True,
                    check=True,
                ).stdout
            )
            if mode == "100755":
                target.chmod(0o755)
        git(directory, "add", ".")
        base = git(directory, "write-tree").strip()
        git(directory, "apply", "--index", "--check", "-", stdin=patch)
        git(directory, "apply", "--index", "-", stdin=patch)
        changed = git(directory, "diff", "--cached", base, "--name-only", "-z").split(
            "\0"
        )[:-1]
        if not changed or set(changed) - set(files):
            raise ValueError("Patch exceeds the selected file scope.")
        for file in changed:
            target = Path(directory) / file
            if (
                target.is_symlink()
                or not target.is_file()
                or target.stat().st_size > 200000
            ):
                raise ValueError("Invalid replacement.")
            content = target.read_bytes()
            if target.suffix == ".py":
                ast.parse(content)
            if target.suffix in {".js", ".mjs"}:
                subprocess.run(
                    ["node", "--check", str(target)],
                    check=True,
                    capture_output=True,
                    timeout=15,
                )
            entries.append(
                {
                    "path": file,
                    "mode": modes[file],
                    "type": "blob",
                    "content": content.decode(),
                }
            )
    branch = "al-ilm/review-" + secrets.token_hex(8)
    title = "Update " + ", ".join(changed)
    base_tree = git(root, "rev-parse", head + "^{tree}").strip()
    tree = client("git/trees", {"base_tree": base_tree, "tree": entries})
    commit = client(
        "git/commits", {"message": title, "tree": tree["sha"], "parents": [head]}
    )
    client("git/refs", {"ref": "refs/heads/" + branch, "sha": commit["sha"]})
    try:
        return client(
            "pulls",
            {
                "title": title[:240],
                "head": branch,
                "base": "main",
                "draft": True,
                "body": "Reviewed scoped patch prepared in Al-ʿIlm. Patch application and applicable syntax checks passed. Verify behavior before merging.",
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
