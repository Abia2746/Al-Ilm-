"""Package only public frontend assets and dispatch explicitly shared file operations."""

import base64
import hashlib
import io
import json
import shutil
import tarfile
from pathlib import Path
from urllib.request import urlopen

from server import STATIC

ROOT = Path(__file__).parent
RUNTIME = [
    (
        "wllama",
        "fIDWRlHPT9J+kLQouL0PPSVYfrnNz3WkKRA2QvJCW+gd8Fk50MNfe1tj/per7EG60CQwd8gFvaK/DoHHzttnJA==",
        {
            "esm/index.min.js": "wllama.js",
            "esm/wasm/wllama.wasm": "wllama.wasm",
            "LICENCE": "LICENCE",
        },
    ),
    (
        "wllama-compat",
        "bE6VOBRrDhpU11gfMfQ2Xsf7DJSWtiqJeRPt1mZq0EAov4LoJ0Z3ZnYP9eRFMAIcDo6BJW6ek0vAMtUE6QjVIQ==",
        {"wasm/wllama.wasm": "compat.wasm"},
    ),
]


PUBLIC_FILES = sorted(
    name for name in set(STATIC.values()) | {"cloud-bridge.mjs"} if "/" not in name
)


def frontend_version():
    digest = hashlib.sha256()
    for name in PUBLIC_FILES:
        digest.update(name.encode())
        digest.update((ROOT / name).read_bytes())
    return digest.hexdigest()[:16]


def frontend(dest):
    for name in PUBLIC_FILES:
        shutil.copyfile(ROOT / name, dest / name)
    index = dest / "index.html"
    index.write_text(
        index.read_text().replace('src="./workspace.mjs"', 'src="./cloud-bridge.mjs"')
    )


def prepare_runtime(dest):
    target = dest / "device-runtime"
    target.mkdir(exist_ok=True)
    for package, digest, files in RUNTIME:
        with urlopen(
            f"https://registry.npmjs.org/@wllama/{package}/-/{package}-4.0.0.tgz",
            timeout=25,
        ) as response:
            blob = response.read(18_000_001)
        if base64.b64encode(hashlib.sha512(blob).digest()).decode() != digest:
            raise ValueError("Browser runtime integrity check failed.")
        with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as archive:
            for src, name in files.items():
                (target / name).write_bytes(
                    archive.extractfile("package/" + src).read()
                )


def dispatch(req):
    route = req["path"]
    if route not in {"pdf", "ocr", "office", "office/read"}:
        raise ValueError("This action requires the personal-host edition.")
    payload = req["body"]
    if not isinstance(payload, str) or len(payload) > 10_700_000:
        raise ValueError("Choose a smaller file.")
    data = base64.b64decode(payload, validate=True)
    if len(data) > 8_000_000:
        raise ValueError("Choose a file under 8 MB.")
    headers = req.get("headers", {})
    if route == "pdf":
        from documents import extract_pdf

        out = extract_pdf(
            data,
            int(headers.get("X-First-Page", "1")),
            headers.get("X-Read-Scan") == "yes",
            headers.get("X-Blue-Key") == "yes",
        )
    elif route == "ocr":
        from media import ocr

        out = {"text": ocr(data)}
    elif route == "office/read":
        from office import extract_file

        out = {"text": extract_file(headers["X-Office-Format"], data)}
    else:
        from office import export_file, MIMES

        args = json.loads(data)
        binary = export_file(args["format"], args["title"], args["body"])
        return {
            "mime": MIMES[args["format"]],
            "binary": base64.b64encode(binary).decode(),
        }
    return {"json": out}
