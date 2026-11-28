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
    if action in ("file", "audit_file"):
        max_bytes = 250000 if action == "audit_file" else 100000
        commit, path = payload.get("commit"), payload.get("path")
        if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit) or not regular_path(path):
            raise ValueError("Choose a regular file at a pinned commit.")
        item = get(root + "/contents/" + quote(path, safe="/") + "?ref=" + commit)
        if not isinstance(item, dict) or item.get("type") != "file" or item.get("encoding") != "base64" or item.get("size", max_bytes + 1) > max_bytes:
            raise ValueError(f"Choose a UTF-8 text file under {max_bytes // 1000} kB.")
        try:
            raw = base64.b64decode(item["content"].replace("\n", ""), validate=True)
            if len(raw)>max_bytes or b"\x00" in raw:
                raise ValueError()
            content = raw.decode("utf-8")
        except (ValueError, KeyError, UnicodeError):
            raise ValueError("File is not supported UTF-8 text.") from None
        result = {"repo":repo,"commit":commit,"path":path,"text":content}
        if action == "audit_file":
            result["facts"] = source_facts(path, content)
        return result
    raise ValueError("Unsupported repository operation.")


def source_facts(path, content):
    """Report directly observable declarations and parse results; never execute source."""
    import ast
    facts = {"syntax": "Not syntax checked", "declarations": [], "imports": []}
    if path.endswith(".py"):
        try:
            tree = ast.parse(content)
        except (SyntaxError, ValueError, RecursionError) as exc:
            facts["syntax"] = "Python parse failed: " + str(exc)[:200]
            return facts
        facts["syntax"] = "Python syntax parsed; behavior not tested"
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                facts["declarations"].append({"name":node.name[:120],"line":node.lineno})
            elif isinstance(node, ast.Import):
                facts["imports"].extend({"name":alias.name[:120],"line":node.lineno} for alias in node.names[:10])
            elif isinstance(node, ast.ImportFrom):
                facts["imports"].append({"name":("."*node.level+(node.module or ""))[:120],"line":node.lineno})
    elif re.search(r"\.(?:mjs|cjs|js|jsx|ts|tsx)$", path):
        for i,line in enumerate(content.splitlines(),1):
            match=re.match(r"^\s*(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function|class)\s+([A-Za-z_$][\w$]*)",line)
            if match:
                facts["declarations"].append({"name":match[1][:120],"line":i})
            match=re.match(r"^\s*import\b.*?['\"]([^'\"]{1,120})['\"]",line)
            if match:
                facts["imports"].append({"name":match[1],"line":i})
    facts["declarations"]=facts["declarations"][:40]
    facts["imports"]=facts["imports"][:30]
    return facts
