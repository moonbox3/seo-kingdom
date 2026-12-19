"""Fetching and HTML parsing shared by the site checks (stdlib only)."""
from __future__ import annotations

import gzip
import io
import re
import urllib.error
import xml.etree.ElementTree as ET
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

BROWSER_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
SPA_ROOTS = ("root", "app", "__next", "__nuxt", "svelte", "q-app")
SKIP_TEXT = ("script", "style", "noscript", "template", "svg")
VOID_TAGS = ("area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr")


class Response:
    def __init__(self, status, body="", headers=None, url="", raw=b""):
        self.status = status          # int, or "ERR <name>" on a network error
        self.body = body              # decoded text
        self.raw = raw                # first bytes, for binary checks (favicons)
        self.headers = headers or {}  # lower-cased header name -> value (repeated headers joined with ", ")
        self.url = url                # final URL after redirects (when following them)

    @property
    def ok(self) -> bool:
        return self.status == 200


def _headers(msg) -> dict:
    """Repeated headers are joined with ", ", except X-Robots-Tag, joined with newlines so a crawler
    prefix on one header ("otherbot: nofollow") doesn't carry over to the next ("noindex")."""
    out = {}
    for k, v in msg.items():
        k = k.lower()
        sep = "\n" if k == "x-robots-tag" else ", "
        out[k] = f"{out[k]}{sep}{v}" if k in out else v
    return out


def fetch(url: str, ua: str = BROWSER_UA, timeout: int = 20, limit: int = 3_000_000) -> Response:
    """GET, following redirects."""
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(limit)
            return Response(r.status, raw.decode("utf-8", "replace"), _headers(r.headers), r.geturl(), raw[:4096])
    except urllib.error.HTTPError as e:
        return Response(e.code, "", _headers(e.headers or {}), url)
    except Exception as e:  # network, TLS, timeout
        return Response(f"ERR {type(e).__name__}", "", {}, url)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


_NO_REDIRECT = urllib.request.build_opener(_NoRedirect)


def redirect_chain(url: str, ua: str = BROWSER_UA, max_hops: int = 6, timeout: int = 20) -> list[tuple]:
    """Follow redirects one hop at a time. Returns [(url, status, location), ...]; the last entry is the end."""
    hops = []
    for _ in range(max_hops):
        req = urllib.request.Request(url, headers={"User-Agent": ua}, method="GET")
        try:
            with _NO_REDIRECT.open(req, timeout=timeout) as r:
                hops.append((url, r.status, ""))
                return hops
        except urllib.error.HTTPError as e:
            loc = e.headers.get("Location", "") if e.headers else ""
            if e.code in (301, 302, 303, 307, 308) and loc:
                hops.append((url, e.code, urljoin(url, loc)))
                url = urljoin(url, loc)
                continue
            hops.append((url, e.code, ""))
            return hops
        except Exception as e:
            hops.append((url, f"ERR {type(e).__name__}", ""))
            return hops
    hops.append((url, "TOO MANY REDIRECTS", ""))
    return hops


class PageParser(HTMLParser):
    """One pass over raw HTML: visible text, tag counts, robots meta, canonical, links, JSON-LD, icons."""

    def __init__(self, base_url: str = ""):
        super().__init__(convert_charrefs=True)
        self.base = base_url
        self._skip_tags: list[str] = []
        self._time_date = ""
        self.visible_time_date = ""
        self.text: list[str] = []
        self.tags: dict[str, int] = {}
        self.spa_root = False
        self.robots_meta: list[str] = []   # "robots: noindex, follow", "googlebot: noindex"
        self.canonicals: list[str] = []    # raw href values, as written
        self.links: list[str] = []         # resolved <a href> targets
        self.jsonld: list[str] = []
        self.icons: list[dict] = []        # {"href": resolved, "sizes": "...", "rel": "..."}
        self._in_jsonld = False
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        self.tags[tag] = self.tags.get(tag, 0) + 1
        if tag == "div" and a.get("id", "") in SPA_ROOTS:
            self.spa_root = True
        if tag == "meta" and a.get("name", "").lower() in ("robots", "googlebot", "bingbot"):
            self.robots_meta.append(f"{a['name'].lower()}: {a.get('content', '')}")
        if tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonicals.append(a.get("href", ""))
            if "icon" in rel or "apple-touch-icon" in rel:
                self.icons.append({"href": urljoin(self.base, a.get("href", "")), "sizes": a.get("sizes", ""),
                                   "rel": " ".join(rel)})
        if tag == "a" and a.get("href"):
            href = a["href"].strip()
            if not href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
                self.links.append(urljoin(self.base, href).split("#", 1)[0])
        if tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in_jsonld, self._buf = True, []
        if self._skip_tags:
            # A nested tag of the same name must not close the hidden subtree early.
            if tag == self._skip_tags[-1]:
                self._skip_tags.append(tag)
        elif tag in SKIP_TEXT or ("hidden" in a and tag not in VOID_TAGS):
            self._skip_tags.append(tag)
        elif tag == "time":
            date = re.match(r"\d{4}-\d{2}-\d{2}", a.get("datetime", ""))
            self._time_date = date.group() if date else ""

    def handle_endtag(self, tag):
        if tag == "script" and self._in_jsonld:
            self.jsonld.append("".join(self._buf))
            self._in_jsonld = False
        if self._skip_tags:
            if tag == self._skip_tags[-1]:
                self._skip_tags.pop()
        elif tag == "time":
            self._time_date = ""

    def handle_data(self, data):
        if self._in_jsonld:
            self._buf.append(data)
        elif not self._skip_tags and data.strip():
            self.text.append(data.strip())
            if self._time_date and not self.visible_time_date:
                self.visible_time_date = self._time_date


def parse(html: str, base_url: str = "") -> PageParser:
    p = PageParser(base_url)
    p.feed(html)
    return p


# robots directives that take a value after a colon; anything else before a colon names a crawler
_VALUED = ("max-snippet", "max-image-preview", "max-video-preview", "unavailable_after")
_INDEX_AGENTS = ("", "*", "robots", "googlebot", "bingbot")


def robots_directives(value: str, agent: str = "") -> list[tuple[str, str]]:
    """'googlebot: noindex, nofollow' -> [('googlebot', 'noindex'), ('googlebot', 'nofollow')].
    Values like max-image-preview:none are directives, not crawler names. Each line (one header) starts
    again with the default agent."""
    out = []
    for line in value.splitlines() or [""]:
        line_agent = agent
        for part in line.split(","):
            p = part.strip().lower()
            if ":" in p:
                k, v = (s.strip() for s in p.split(":", 1))
                if k not in _VALUED:
                    line_agent, p = k, v
            if p:
                out.append((line_agent, p))
    return out


def noindex_sources(resp: Response, page: PageParser) -> list[str]:
    """Where a whole-page noindex (or `none`) comes from, if anywhere, for search crawlers."""
    out = []
    for agent, d in robots_directives(resp.headers.get("x-robots-tag", "")):
        if d in ("noindex", "none") and agent in _INDEX_AGENTS:
            out.append(f"X-Robots-Tag{f' ({agent})' if agent else ''}: {d}")
    for m in page.robots_meta:
        name, content = m.split(":", 1)
        if any(d in ("noindex", "none") for _, d in robots_directives(content, name)):
            out.append(f"<meta name=\"{name}\" content=\"{content.strip()}\">")
    return out


def read_sitemap(url: str, timeout: int = 30):
    """(root element, error). Handles gzip, enforces the 50 MB uncompressed limit, checks the root element."""
    limit = 50 * 1024 * 1024
    req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA, "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read(limit + 1)
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, f"{type(e).__name__}"
    if data[:2] == b"\x1f\x8b":
        try:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as g:
                data = g.read(limit + 1)
        except OSError as e:
            return None, f"bad gzip ({e})"
    if len(data) > limit:
        return None, "larger than 50 MB uncompressed (the sitemap limit)"
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        return None, f"not valid XML ({e})"
    if root.tag.rsplit("}", 1)[-1] not in ("urlset", "sitemapindex"):
        return None, f"not a sitemap (root element <{root.tag}>)"
    return root, ""


def sitemap_ns(root) -> str:
    """The root's namespace in ElementTree form ('{http://www.sitemaps.org/schemas/sitemap/0.9}'), or ''."""
    return root.tag[:root.tag.rfind("}") + 1] if root.tag.startswith("{") else ""


def variant_key(url: str) -> str:
    """Same page modulo scheme, www, trailing slash and host case. For matching, never for rewriting URLs."""
    u = urlparse(url)
    host = (u.hostname or "").lower().removeprefix("www.")
    path = u.path.rstrip("/") or "/"
    return f"{host}{path}" + (f"?{u.query}" if u.query else "")


def canonical_problems(page_url: str, page: PageParser) -> list[str]:
    """A canonical should be one absolute https URL with no query string, pointing at this page."""
    if not page.canonicals:
        return ["no canonical tag"]
    probs = []
    if len(set(page.canonicals)) > 1:
        probs.append(f"{len(page.canonicals)} different canonical tags")
    c = page.canonicals[0]
    u = urlparse(c)
    if not u.scheme or not u.netloc:
        probs.append(f"canonical is relative ({c})")
    elif u.scheme != "https":
        probs.append(f"canonical is not https ({c})")
    if u.query:
        probs.append(f"canonical has a query string ({c})")
    if u.netloc and c != page_url:
        probs.append(f"canonical points elsewhere ({c})")
    return probs
