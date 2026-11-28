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
    if route == "code/repair":
        from python_repair import repair_step
        payload = req.get("body")
        if not isinstance(payload, str) or len(payload) > 700000:
            raise ValueError("Repair request exceeds the size limit.")
        return {"json": repair_step(json.loads(payload))}
    if route == "code/test-snippet":
        from snippet_runner import run_cases
        payload = req.get("body")
        if not isinstance(payload, str) or len(payload) > 25000:
            raise ValueError("Test request exceeds the size limit.")
        return {"json": run_cases(json.loads(payload))}
    if route == "code/review":
        from source_change import prepare_source_change
        payload = req.get("body")
        if not isinstance(payload, str) or len(payload) > 1300000:
            raise ValueError("Invalid source change request.")
        return {"json": prepare_source_change(json.loads(payload))}
    if route == "github/read":
        from repository_reader import read_repository
        payload = req.get("body")
        if not isinstance(payload, str) or len(payload) > 4000:
            raise ValueError("Invalid repository request.")
        return {"json": read_repository(json.loads(payload))}
    if route == "web/read":
        from web_reader import read_website
        payload = req.get("body")
        if not isinstance(payload, str) or len(payload) > 4000:
            raise ValueError("Invalid website request.")
        return {"json": read_website(json.loads(payload))}
    if route == "search":
        payload = req.get("body")
        if not isinstance(payload, str) or len(payload) > 2000:
            raise ValueError("Invalid search request.")
        return {"json": public_search(json.loads(payload))}
    if route not in {"pdf", "ocr", "image/inspect", "office", "office/read"}:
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
    elif route == "image/inspect":
        from media import inspect_image

        out = inspect_image(data)
    elif route == "ocr":
        from media import ocr

        out = {"text": ocr(data)}
    elif route == "office/read":
        from office import extract_file

        extracted = extract_file(headers["X-Office-Format"], data, headers.get("X-Structured-Data") == "yes")
        out = extracted if isinstance(extracted, dict) else {"text": extracted}
    else:
        from office import export_file, MIMES

        args = json.loads(data)
        binary = export_file(args["format"], args["title"], args["body"])
        return {
            "mime": MIMES[args["format"]],
            "binary": base64.b64encode(binary).decode(),
        }
    return {"json": out}

# Fixed endpoints only: the client cannot supply a destination or credentials.
def public_search(payload, request_json=None):
    import os
    import re
    import html
    from urllib.parse import urlencode, urlsplit
    from urllib.request import Request, build_opener, HTTPRedirectHandler

    if not isinstance(payload, dict):
        raise ValueError("Invalid search request.")
    query = payload.get("query")
    provider = payload.get("provider")
    if not isinstance(query, str) or not 1 <= len(query.strip()) <= 300:
        raise ValueError("Enter a public search query of 1–300 characters.")
    query = query.strip()
    headers = {"Accept": "application/json", "User-Agent": "Al-Ilm/1.0"}
    if provider == "govuk":
        endpoint = "https://www.gov.uk/api/search.json"
        params = {"q": query, "count": 6, "fields": "title,description,link,public_timestamp"}
    elif provider == "brave":
        key = os.environ.get("ALILM_BRAVE_SEARCH_KEY")
        if not key or os.environ.get("ALILM_ENABLE_PAID_SEARCH") != "yes":
            raise ValueError("General web index is not configured by the app operator.")
        endpoint = "https://api.search.brave.com/res/v1/web/search"
        params = {"q": query, "count": 6, "safesearch": "strict", "text_decorations": "false"}
        headers["X-Subscription-Token"] = key
    else:
        raise ValueError("Unknown search provider.")

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    def fetch_json(url, request_headers):
        opener = build_opener(NoRedirect())
        with opener.open(Request(url, headers=request_headers), timeout=12) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("Search response too large.")
        return json.loads(raw)

    data = (request_json or fetch_json)(endpoint + "?" + urlencode(params), headers)
    items = data.get("results", []) if provider == "govuk" else data.get("web", {}).get("results", [])
    if not isinstance(items, list):
        raise ValueError("Invalid search response.")

    def clean(value, limit):
        if not isinstance(value, str):
            return ""
        return html.unescape(re.sub(r"<[^>]{1,500}>", "", value[:10000])).strip()[:limit]

    results = []
    for item in items[:6]:
        if not isinstance(item, dict):
            continue
        title = clean(item.get("title"), 300)
        snippet = clean(item.get("description"), 800)
        url = item.get("link") if provider == "govuk" else item.get("url")
        if not isinstance(url, str) or len(url) > 500 or any(ord(c) <= 32 for c in url):
            continue
        if provider == "govuk" and url.startswith("/") and not url.startswith("//"):
            url = "https://www.gov.uk" + url
        try:
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.port:
                continue
            if provider == "govuk" and parsed.hostname != "www.gov.uk":
                continue
        except ValueError:
            continue
        if title and snippet:
            results.append({"title": title, "text": snippet, "url": url, "provider": provider,
                            "date": clean(item.get("public_timestamp") or item.get("page_age"), 40)})
    return {"results": results}
