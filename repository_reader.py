"""Read public GitHub repositories without credentials, execution or writes."""
import base64
import json
import re
from urllib.parse import quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def request_json(path):
    if not path.startswith("/repos/"):
        raise ValueError("Invalid GitHub API path.")
    request = Request("https://api.github.com" + path, headers={
        "Accept": "application/vnd.github+json", "User-Agent": "AlIlmRepositoryReader/1",
        "X-GitHub-Api-Version": "2022-11-28"})
    try:
        with build_opener(NoRedirect()).open(request, timeout=10) as response:
            raw = response.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ValueError("Repository response exceeds the read limit.")
            return json.loads(raw)
    except HTTPError as exc:
        if exc.code in (403, 429):
            raise ValueError("GitHub public API access or rate limit reached.") from None
        raise ValueError("Public GitHub resource unavailable (HTTP %d)." % exc.code) from None
    except (URLError, TimeoutError):
        raise ValueError("GitHub could not be reached.") from None

def repository_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", value) or value.split("/")[1] in (".", ".."):
        raise ValueError("Use a GitHub owner/repository name.")
    return value

def regular_path(value):
    return isinstance(value, str) and 0 < len(value) <= 300 and all(
        p and p not in (".", "..") and not p.startswith(".") and not re.search(r"[\x00-\x1f\\]", p)
        for p in value.split("/"))

def read_repository(payload, get=request_json):
    if not isinstance(payload, dict):
        raise ValueError("Invalid repository request.")
    repo = repository_name(payload.get("repo"))
    root = "/repos/" + repo
    action = payload.get("action")
    if action == "inspect":
        info = get(root)
        if info.get("private") or info.get("visibility") not in (None, "public"):
            raise ValueError("Only public repositories are supported.")
        branch = info.get("default_branch")
        if not isinstance(branch, str) or not branch:
            raise ValueError("Repository has no default branch.")
        commit = get(root + "/commits/" + quote(branch, safe=""))
        sha = commit.get("sha", "")
        tree = commit.get("commit", {}).get("tree", {}).get("sha", "")
        if not re.fullmatch(r"[0-9a-f]{40}", sha) or not re.fullmatch(r"[0-9a-f]{40}", tree):
            raise ValueError("GitHub did not provide a valid commit.")
        listing = get(root + "/git/trees/" + tree + "?recursive=1")
        entries = []
        for item in listing.get("tree", []):
            path = item.get("path")
            if item.get("type") == "blob" and item.get("mode") in ("100644", "100755") and regular_path(path):
                entries.append({"path": path, "size": item.get("size", 0)})
        entries.sort(key=lambda x: x["path"])
        return {"repo": repo, "branch": branch, "commit": sha, "description": str(info.get("description") or "")[:500],
                "files": entries[:300], "truncated": bool(listing.get("truncated") or len(entries)>300)}
    if action == "file":
        commit, path = payload.get("commit"), payload.get("path")
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit) or not regular_path(path):
            raise ValueError("Choose a regular file at a pinned commit.")
        item = get(root + "/contents/" + quote(path, safe="/") + "?ref=" + commit)
        if not isinstance(item, dict) or item.get("type") != "file" or item.get("encoding") != "base64" or item.get("size", 100001) > 100000:
            raise ValueError("Choose a UTF-8 text file under 100 kB.")
        try:
            raw = base64.b64decode(item["content"].replace("\n", ""), validate=True)
            if len(raw)>100000 or b"\x00" in raw:
                raise ValueError()
            content = raw.decode("utf-8")
        except (ValueError, KeyError, UnicodeError):
            raise ValueError("File is not supported UTF-8 text.") from None
        return {"repo":repo,"commit":commit,"path":path,"text":content}
    raise ValueError("Unsupported repository operation.")
