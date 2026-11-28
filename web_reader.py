"""Bounded public HTTPS reader. No cookies, proxy, scripts or private-network access."""
import http.client
import ipaddress
import re
import socket
import ssl
import threading
import time
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin, urlunsplit
from urllib.robotparser import RobotFileParser

SLOT = threading.BoundedSemaphore(2)
AGENT = "AlIlmReader/1.0"
MAX_BYTES = 8_000_000

def public_target(value, resolver=socket.getaddrinfo):
    if not isinstance(value, str) or len(value) > 1800 or re.search(r"[\s\\\x00-\x1f]", value):
        raise ValueError("Enter a valid public HTTPS URL.")
    try:
        p = urlsplit(value)
        if p.scheme != "https" or not p.hostname or p.username or p.password or p.port not in (None, 443):
            raise ValueError()
        host = p.hostname.encode("idna").decode("ascii").lower().rstrip(".")
        if "." not in host or not re.fullmatch(r"[a-z0-9.-]+", host):
            raise ValueError()
        try:
            ipaddress.ip_address(host)
        except ValueError:
            pass
        else:
            raise ValueError()
    except (ValueError, UnicodeError):
        raise ValueError("Only public HTTPS hostnames are supported.") from None
    try:
        records = resolver(host, 443, type=socket.SOCK_STREAM)
        ips = [ipaddress.ip_address(row[4][0]) for row in records]
    except (OSError, ValueError):
        raise ValueError("Website hostname could not be resolved.") from None
    if not ips or any(not ip.is_global or ip.is_multicast or ip.is_reserved or
                      getattr(ip, "ipv4_mapped", None) or getattr(ip, "is_site_local", False) for ip in ips):
        raise ValueError("Private or special network addresses are blocked.")
    path = urlunsplit(("", "", p.path or "/", p.query, ""))
    ipv4 = [ip for ip in ips if ip.version == 4]
    if not ipv4:
        raise ValueError("Website has no supported public IPv4 address.")
    return host, str(ipv4[0]), path

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, ip, timeout):
        super().__init__(host, 443, timeout=timeout, context=ssl.create_default_context())
        self.ip = ip
    def connect(self):
        raw = socket.create_connection((self.ip, 443), self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise

def fetch_public(url, limit, deadline, allowed_host=None, allowed_path=None):
    # Every redirect is independently resolved and the connection pins the checked address.
    for _ in range(4):
        left = deadline - time.monotonic()
        if left <= 0:
            raise ValueError("Website read timed out.")
        host, ip, path = public_target(url)
        if allowed_host and host != allowed_host:
            raise ValueError("Cross-host redirect blocked. Open the destination directly.")
        if allowed_path and not allowed_path(url):
            raise ValueError("Website robots rules disallow this read.")
        conn = PinnedHTTPS(host, ip, min(left, 8))
        try:
            conn.request("GET", path, headers={"User-Agent": AGENT, "Accept-Encoding": "identity",
                                               "Accept": "text/html,application/pdf,text/plain,text/csv,application/json,application/xml"})
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader("Location")
                if not location:
                    raise ValueError("Invalid website redirect.")
                url = urljoin(url, location)
                continue
            if response.status != 200:
                raise ValueError("Website returned HTTP " + str(response.status) + ".")
            if response.getheader("Content-Encoding", "identity").lower() != "identity":
                raise ValueError("Compressed response is unsupported.")
            declared = response.getheader("Content-Length")
            if declared and int(declared) > limit:
                raise ValueError("Website or file exceeds the size limit.")
            chunks, size = [], 0
            while True:
                if time.monotonic() >= deadline:
                    raise ValueError("Website read timed out.")
                data = response.read1(min(65536, limit + 1 - size))
                if not data:
                    break
                size += len(data)
                if size > limit:
                    raise ValueError("Website or file exceeds the size limit.")
                chunks.append(data)
            return url, response.getheader("Content-Type", "").split(";")[0].lower(), b"".join(chunks)
        finally:
            conn.close()
    raise ValueError("Too many website redirects.")

class PageParser(HTMLParser):
    def __init__(self, url):
        super().__init__(convert_charrefs=True)
        self.url, self.parts, self.links = url, [], []
        self.hidden, self.anchor, self.title = [], None, []
        self.in_title = False
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript", "template", "svg", "iframe"):
            self.hidden.append(tag)
        if self.hidden:
            return
        if tag == "title":
            self.in_title = True
        if tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "tr", "br", "section", "article"):
            self.parts.append("\n")
        if tag in ("td", "th"):
            self.parts.append(" | ")
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.anchor = [urljoin(self.url, href), []]
    def handle_endtag(self, tag):
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == "title":
            self.in_title = False
        if tag == "a" and self.anchor:
            url, parts = self.anchor
            if url.startswith("https://") and len(url) <= 1800 and len(self.links) < 250:
                self.links.append({"url": url.split("#")[0], "title": " ".join(" ".join(parts).split())[:250]})
            self.anchor = None
        if tag in ("p", "div", "li", "h1", "h2", "h3", "h4", "tr"):
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)
            if self.in_title:
                self.title.append(data)
            if self.anchor:
                self.anchor[1].append(data)
    def result(self):
        text = "\n".join(" ".join(line.split()) for line in "".join(self.parts).splitlines() if line.strip())
        seen, links = set(), []
        for link in self.links:
            if link["url"] not in seen:
                seen.add(link["url"])
                links.append(link)
        return {"url": self.url, "title": " ".join(" ".join(self.title).split())[:300] or self.url[:300],
                "text": text[:200000], "links": links, "kind": "html", "truncated": len(text)>200000}

def read_website(payload):
    if not isinstance(payload, dict):
        raise ValueError("Invalid website request.")
    url = payload.get("url")
    public_target(url)
    if not SLOT.acquire(blocking=False):
        raise ValueError("Website reader is busy. Try again later.")
    try:
        deadline = time.monotonic() + 25
        # Check crawling permissions for every origin before following a redirect.
        # The robots request itself uses the same pinned-public-address transport.
        policies = {}
        def permitted(target):
            parts = urlsplit(target)
            origin = (parts.scheme, parts.netloc.lower())
            if origin not in policies:
                robots_url = urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", ""))
                try:
                    _, _, robots = fetch_public(robots_url, 250000, deadline)
                except ValueError as exc:
                    if str(exc) not in ("Website returned HTTP 404.", "Website returned HTTP 410."):
                        raise ValueError("Could not establish website crawling permissions.") from None
                    policies[origin] = None
                else:
                    policy = RobotFileParser()
                    policy.parse(robots.decode("utf-8", "replace").splitlines())
                    policies[origin] = policy
            policy = policies[origin]
            return policy is None or policy.can_fetch(AGENT, target)
        final, kind, body = fetch_public(url, MAX_BYTES, deadline, allowed_path=permitted)
        if body.startswith(b"%PDF-") and kind in ("application/pdf", "application/octet-stream"):
            from documents import extract_pdf
            extracted = extract_pdf(body)
            return {"url": final, "title": final.rsplit("/", 1)[-1][:300],
                    "text": extracted["text"][:200000], "kind": "pdf", "links": [],
                    "pages": extracted["pages"], "last": extracted["last"],
                    "truncated": extracted["last"] < extracted["pages"] or len(extracted["text"])>200000}
        text_types = ("text/plain", "text/csv", "text/tab-separated-values", "application/json", "application/xml", "text/xml")
        if kind not in ("text/html", "application/xhtml+xml", *text_types):
            raise ValueError("Only HTML, plain text, CSV, JSON, XML and PDF documents are supported.")
        if kind in text_types:
            text = body.decode("utf-8", "replace")
            return {"url": final,"title": final[:300],"kind":"text","text":text[:200000],"links":[],"truncated":len(text)>200000}
        parser = PageParser(final)
        parser.feed(body.decode("utf-8", "replace"))
        return parser.result()
    finally:
        SLOT.release()
