"""Test a reviewed patch in a disposable, network-isolated local Node container."""

import io
import os
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from coding import ALLOWED, REMOTES, git


def prepared_tree(root, patch, directory):
    root = Path(root).resolve()
    if (
        git(root, "remote", "get-url", "origin").strip().removesuffix(".git")
        not in REMOTES
    ):
        raise ValueError("Only Al-Ilm is authorised.")
    # Read only committed source and tests. Exclude worktree secrets, links and the Git directory.
    names = git(root, "ls-tree", "-r", "--name-only", "-z", "HEAD").split("\0")
    for name in filter(None, names):
        path = Path(name)
        if any(p.startswith(".") for p in path.parts):
            continue
        if path.suffix not in ALLOWED and name != "package.json":
            continue
        mode = git(root, "ls-tree", "HEAD", "--", name).split()[0]
        if mode not in ("100644", "100755"):
            continue
        out = directory / path
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_bytes(
            subprocess.run(
                ["git", "-C", str(root), "show", "HEAD:" + name],
                check=True,
                capture_output=True,
            ).stdout
        )
    git(directory, "init", "-q")
    git(directory, "add", ".")
    git(directory, "apply", "--index", "--check", "-", stdin=patch)
    git(directory, "apply", "--index", "-", stdin=patch)
    changed = git(directory, "diff", "--cached", "--name-only", "-z").split("\0")
    for n in filter(None, changed):
        f = directory / n
        if f.is_symlink():
            raise ValueError("Links are excluded from test execution.")


def sandbox_tests(root, patch):
    image = os.getenv("ALILM_TEST_IMAGE", "")
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
        raise ValueError(
            "Configure an already-installed Node container image by its local SHA-256 ID."
        )
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        prepared_tree(root, patch, directory)
        tests = sorted(
            p.name
            for p in directory.glob("*.test.mjs")
            if p.is_file() and not p.name.startswith("-")
        )
        if not tests:
            raise ValueError("No Node test files found.")
        # Stream only ordinary files into the isolated filesystem. No host mounts or credentials.
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w") as tar:
            for f in directory.rglob("*"):
                if ".git" in f.relative_to(directory).parts or not f.is_file():
                    continue
                tar.add(f, arcname=str(f.relative_to(directory)), recursive=False)
        cmd = [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--pids-limit=64",
            "--memory=256m",
            "--cpus=1",
            "--tmpfs",
            "/work:rw,noexec,nosuid,size=16m,mode=1777",
            "--user",
            "65534:65534",
            "-i",
            "--workdir",
            "/work",
            "--entrypoint",
            "/bin/sh",
            image,
            "-c",
            'tar -xf - && timeout 45 node --test "$@"',
            "al-ilm-tests",
            *tests,
        ]
        with tempfile.TemporaryFile() as log:
            proc = subprocess.run(
                cmd,
                input=archive.getvalue(),
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=65,
            )
            log.seek(0)
            reported = log.read(64000).decode(errors="replace")
        return {
            "passed": proc.returncode == 0,
            "exit": proc.returncode,
            "output": reported,
            "files": tests,
        }
