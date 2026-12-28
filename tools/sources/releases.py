"""Agency releases that name the 2026 permitting law: probe the sources, collect leads.

    python3 tools/sources/releases.py probe [--write]
    python3 tools/sources/releases.py collect
    python3 tools/sources/releases.py replay
    python3 tools/sources/releases.py pending
    python3 tools/sources/releases.py mark LEAD_ID --read|--dismiss --note "..."
    python3 tools/sources/releases.py gate

`probe` fetches every scriptable row in data/research/sources/registry.json and prints one line per
source. A response counts as good only when it parses to items (RSS or Atom) or to the JSON
keys the Federal Register API returns; an HTTP 200 alone is never success. With --write the
probe fields in the registry are updated. It exits 1 when a source that was ok at its last
recorded probe now fails.

`collect` reads the same sources, keeps items that name the law, and appends them to
data/research/releases/leads.jsonl. A lead is something to read, not site content: it reaches
the site only through the quote path (copy a verbatim quote, then integrate_research.py and
make quotes). A source that examined 0 items is an error, never "nothing new".

The response a lead was read from (the feed, or the Federal Register API page) is committed,
gzipped, under data/research/releases/raw/, and the lead names it. `replay` reads those bytes
with no network and fails unless every lead comes out of its response again, field for field,
with its original fetch time. Responses that produced no lead are not kept.

A person marks each lead read or dismissed in data/research/releases/triage.json (`mark`), with a
note saying what the page says or why it is not about the law. `pending` lists the leads nobody
has marked. `gate` runs in `make check`: it fails when a lead's page appears anywhere in the site
data (data/*.json) without a `read` mark, so an unread lead cannot reach the site.
"""
from __future__ import annotations

import argparse
import datetime
import email.utils
import hashlib
import html
import html.entities
import json
import logging
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import govfetch  # noqa: E402
from sources.common import LIMITER, ROOT, USER_AGENT, Snapshot, SourceError  # noqa: E402

LOG = logging.getLogger("releases")
TIMEOUT = 30
FR_API = "https://www.federalregister.gov/api/v1/documents.json"
FR_SINCE = "2026-01-01"  # the law is from 2026; older documents that cite "H.R. 2347" mean another Congress
FR_PER_PAGE = 100
FR_RECENT_DAYS = 14
FR_FIELDS = ["document_number", "title", "abstract", "publication_date", "html_url", "agencies"]
FR_TERMS = ["Public Law 119-155", "Pub. L. 119-155", "H.R. 2347", "S. 5848",
            "Bipartisan American Affordability and Jobs Act", "BAAJA"]
KINDS = ("rss", "api", "browser")
BROWSER_NOTE = "browser: read in Chrome during a refresh"

# --- matching ---------------------------------------------------------------------------

_DASH = "[-\u2010\u2011\u2012\u2013\u2014\u2212]"  # hyphen, non-breaking hyphen, figure, en and em dash, minus
PATTERNS = [
    re.compile(r"(?:Public\s+Law|Pub\.\s*L\.|P\.\s*L\.)\s*(?:No\.\s*)?119" + _DASH + r"155(?!\d)", re.I),
    re.compile(r"(?<![\w.])H\.\s?R\.\s?2347(?!\d)"),
    re.compile(r"(?<![\w.])S\.\s?5848(?!\d)"),
    re.compile(r"Bipartisan\s+American\s+Affordability\s+and\s+Jobs\s+Act", re.I),
    re.compile(r"(?<![A-Za-z0-9])BAAJA(?![A-Za-z0-9])"),  # case-sensitive: "baaja" is not the acronym
]


def match(text: str) -> Optional[str]:
    """The phrase that names the law, as written in `text`, or None. Bare "permitting reform"
    and bare section numbers do not match."""
    for pattern in PATTERNS:
        found = pattern.search(text or "")
        if found:
            return re.sub(r"\s+", " ", found.group(0))
    return None


# --- parsing ----------------------------------------------------------------------------

_INVISIBLE = re.compile("[\u00ad\u200b-\u200d\u2060\ufeff]")  # soft hyphen, zero-width characters


def _clean(text: Optional[str]) -> str:
    """Feed text as a reader sees it: character references decoded (&nbsp;, &#8211;), tags and
    invisible characters gone, whitespace collapsed. References are decoded before the tags are
    stripped, for a feed that escapes its markup twice, and again after, for the ones inside it."""
    text = re.sub(r"<[^>]+>", " ", html.unescape(text or ""))
    text = _INVISIBLE.sub("", html.unescape(text))
    return re.sub(r"\s+", " ", text).strip()


def _day(value: Optional[str]) -> Optional[str]:
    """An RFC 822 or ISO date as YYYY-MM-DD; the raw text when it parses as neither; None when empty."""
    value = (value or "").strip()
    if not value:
        return None
    if re.match(r"\d{4}-\d{2}-\d{2}", value):
        return value[:10]
    try:
        return email.utils.parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError):
        return value


def _split(tag: str) -> tuple:
    """(namespace, local name) of an ElementTree tag."""
    return tuple(tag[1:].split("}", 1)) if tag.startswith("{") else ("", tag)


def _kids(node: ET.Element, name: str, own: bool) -> list:
    """Children called `name`. `own` keeps those in the parent's namespace (an RSS item's own
    <link>, not an <atom:link> beside it); otherwise any other namespace (dc:date, content:encoded)."""
    home = _split(node.tag)[0]
    return [c for c in node if isinstance(c.tag, str) and _split(c.tag)[1] == name and (_split(c.tag)[0] == home) == own]


def _words(node: ET.Element, *names: str, own: bool = True) -> str:
    """The text of the first non-empty child among `names`, nested markup included (Atom
    type="xhtml" puts the words in child elements)."""
    for name in names:
        for child in _kids(node, name, own):
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def _http(url: str, base: Optional[str]) -> str:
    """`url` made absolute against the feed's own address; empty unless it is a web address."""
    url = urljoin(base or "", url.strip()) if url.strip() else ""
    return url if url.startswith(("http://", "https://")) else ""


def _rss_url(item: ET.Element, base: Optional[str]) -> str:
    for link in _kids(item, "link", True):
        url = _http("".join(link.itertext()), base)
        if url:
            return url
    for guid in _kids(item, "guid", True):  # a guid is a link unless the feed says it is not
        if guid.get("isPermaLink", "true").lower() != "false" or (guid.text or "").strip().startswith("http"):
            url = _http(guid.text or "", base)
            if url:
                return url
    for link in _kids(item, "link", False):  # an Atom link inside an RSS item
        if link.get("rel", "alternate") == "alternate" and _http(link.get("href", ""), base):
            return _http(link.get("href", ""), base)
    return ""


def _atom_url(entry: ET.Element, base: Optional[str]) -> str:
    links = [n for n in _kids(entry, "link", True) if n.get("href")]
    for wanted in (lambda n: n.get("rel", "alternate") == "alternate", lambda n: n.get("rel") not in ("self", "enclosure", "edit")):
        for node in links:
            if wanted(node) and _http(node.get("href", ""), base):
                return _http(node.get("href", ""), base)
    return _http(_words(entry, "id"), base)


_XML_ENTITIES = {"amp", "lt", "gt", "quot", "apos"}
_NAMED = re.compile(rb"&([A-Za-z][A-Za-z0-9]*);")


def _numeric(found: "re.Match") -> bytes:
    name = found.group(1).decode("ascii")
    code = html.entities.name2codepoint.get(name)
    return found.group(0) if name in _XML_ENTITIES or code is None else b"&#%d;" % code


def _root(xml: object) -> ET.Element:
    """The parsed document. Bytes are read in the encoding the document declares. HTML entity names
    a feed uses without declaring them (&nbsp;, &ndash;) would stop an XML parser, so they are
    rewritten as numeric references first; inside CDATA that is the same text once cleaned."""
    if isinstance(xml, str):  # already decoded: the encoding its declaration names no longer applies
        xml = re.sub(r"""^(\s*<\?xml[^>]*?)\sencoding=["'][^"']*["']""", r"\1", xml.lstrip("\ufeff")).encode("utf-8")
    data = bytes(xml)
    try:
        return ET.fromstring(_NAMED.sub(_numeric, data.lstrip(b" \t\r\n")))
    except (ET.ParseError, LookupError, ValueError) as exc:
        raise SourceError(f"not XML: {exc}") from None


def parse_feed(xml: object, base: Optional[str] = None) -> list:
    """Items of an RSS (0.9x, 1.0, 2.0) or Atom feed, given as bytes or text: dicts with title, url,
    published, description, body. `base` is the feed's address, for relative links. `body` is the
    full text an item carries beside its summary (content:encoded, Atom content); it is searched
    for the law's name and never stored. Raises SourceError when the input is not XML or not a feed."""
    root = _root(xml)
    kind = _split(root.tag)[1]
    items = []
    if kind in ("rss", "RDF") or _kids(root, "channel", True) or _kids(root, "channel", False):
        for item in (n for n in root.iter() if isinstance(n.tag, str) and _split(n.tag)[1] == "item"):
            full = _clean(_words(item, "encoded", own=False))
            items.append({
                "title": _clean(_words(item, "title")),
                "url": _rss_url(item, base),
                "published": _day(_words(item, "pubDate") or _words(item, "date", own=False)),
                "description": _clean(_words(item, "description")) or full,
                "body": full,
            })
    elif kind == "feed":
        for entry in _kids(root, "entry", True):
            full = _clean(_words(entry, "content"))
            items.append({
                "title": _clean(_words(entry, "title")),
                "url": _atom_url(entry, base),
                "published": _day(_words(entry, "published", "updated")),
                "description": _clean(_words(entry, "summary")) or full,
                "body": full,
            })
    else:
        raise SourceError(f"XML root <{kind}> is neither RSS nor Atom")
    return items


def fr_agency(doc: dict) -> str:
    agencies = doc.get("agencies") or []
    return (agencies[0].get("name") or agencies[0].get("raw_name") or "") if agencies else ""


def check_fr(payload) -> None:
    """The API answers with `count` and `results`; an error can arrive with HTTP 200."""
    if not isinstance(payload, dict):
        raise SourceError(f"expected a JSON object, got {type(payload).__name__}")
    if payload.get("errors") or ("count" not in payload and payload.get("message")):
        raise SourceError(f"API error: {str(payload.get('errors') or payload.get('message'))[:200]}")
    if "count" not in payload:
        raise SourceError(f"response lacks count: {str(payload)[:200]}")
    if payload["count"] and not isinstance(payload.get("results"), list):
        raise SourceError(f"count {payload['count']} but no results list: {str(payload)[:200]}")
    payload.setdefault("results", [])  # the API omits `results` when nothing matched


def parse_fr(payload) -> list:
    """Items of one Federal Register documents.json page: title, url, published, description, agency."""
    check_fr(payload)
    return [{
        "title": _clean(doc.get("title")),
        "url": doc.get("html_url") or "",
        "published": doc.get("publication_date"),
        "description": _clean(doc.get("abstract")),
        "agency": fr_agency(doc),
    } for doc in payload["results"]]


# --- classifying a response -------------------------------------------------------------

def classify(kind: str, status: Optional[int], body: bytes) -> tuple:
    """(result, items) for one response. result is ok, network_error, http_error, no_items,
    parse_error or wall. Only ok is success."""
    if status is None:
        return "network_error", None
    if govfetch.classify_status(status) != "ok":
        return "http_error", None
    text = body.decode("utf-8", "replace")
    try:
        if kind == "api":
            payload = json.loads(text)
            check_fr(payload)
            return "ok", int(payload["count"])
        items = parse_feed(body)
    except (SourceError, ValueError):
        return ("wall" if govfetch.looks_like_wall(text) else "parse_error"), None
    return ("ok", len(items)) if items else ("no_items", 0)


# --- leads ------------------------------------------------------------------------------

def lead_id(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]


def response_key(url: str, fetched: str) -> str:
    """What a stored response is filed under: a feed URL returns different bytes on different days."""
    return f"{url} @ {fetched}"


def make_lead(row: dict, item: dict, phrase: str, fetched: str) -> dict:
    lead = {"id": lead_id(item["url"]), "source": row["id"], "agency": item.get("agency") or row["agency"],
            "url": item["url"], "title": item["title"], "published": item["published"],
            "fetched": fetched, "matched": phrase}
    if item.get("response"):
        lead["response"] = response_key(item["response"], fetched)
    return lead


def phrase_for(item: dict, term: Optional[str]) -> Optional[str]:
    """How an item names the law: in its own text, or, for a Federal Register phrase search, in
    the document body the API searched (`term`)."""
    phrase = match(f"{item['title']} {item['description']} {item.get('body', '')}")
    return f"full text: {term}" if phrase is None and term else phrase


def merge_leads(existing: list, new: list) -> tuple:
    """(leads to append, merged list). A lead whose url is already present, or repeats within
    `new`, is dropped, so running twice on the same input appends nothing the second time."""
    seen = {lead["url"] for lead in existing}
    added = []
    for lead in new:
        if lead["url"] in seen:
            continue
        seen.add(lead["url"])
        added.append(lead)
    return added, list(existing) + added


def read_leads(path: Path) -> list:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_leads(path: Path, leads: list) -> None:
    if not leads:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for lead in leads:
            fh.write(json.dumps(lead, ensure_ascii=False, sort_keys=True) + "\n")


# --- registry and network ---------------------------------------------------------------

def registry_path() -> Path:
    return ROOT / "data/research/sources/registry.json"


def leads_path() -> Path:
    return ROOT / "data/research/releases/leads.jsonl"


def raw_dir() -> Path:
    return ROOT / "data/research/releases/raw"


def load_registry(path: Optional[Path] = None) -> list:
    return json.loads((path or registry_path()).read_text(encoding="utf-8"))["sources"]


def http_get(url: str) -> tuple:
    """(status, body); status is None when the request did not complete. Spaced 2 s per host."""
    LIMITER.wait(urlsplit(url).netloc)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/rss+xml, application/atom+xml, application/json, */*"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() or b""
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        LOG.warning("%s: %s: %s", url, type(exc).__name__, exc)
        return None, b""


def fr_url(term: Optional[str], page: int, per_page: int = FR_PER_PAGE, since: str = FR_SINCE) -> str:
    params = [("conditions[publication_date][gte]", since)]
    if term:
        params.insert(0, ("conditions[term]", f'"{term}"'))
    params += [("fields[]", f) for f in FR_FIELDS] + [("order", "newest"), ("per_page", str(per_page)), ("page", str(page))]
    return f"{FR_API}?{urlencode(params)}"


def probe_url(row: dict) -> str:
    return fr_url(FR_TERMS[0], 1, per_page=1) if row["kind"] == "api" else row["url"]


def probe_row(row: dict, get: Callable[[str], tuple] = http_get, today: Optional[str] = None) -> dict:
    status, body = get(probe_url(row))
    result, items = classify(row["kind"], status, body)
    return {"date": today or datetime.date.today().isoformat(), "status": status, "result": result, "items": items}


def fr_items(get: Callable[[str], tuple], term: Optional[str], since: str, bodies: Optional[dict] = None) -> list:
    """Every item for one Federal Register query, paging until the last page. Each item names the
    page it came from; `bodies`, when given, receives that page's bytes by URL."""
    out, page = [], 1
    while True:
        url = fr_url(term, page, since=since)
        status, body = get(url)
        result, _ = classify("api", status, body)
        if result != "ok":
            raise SourceError(f"federal register {term or 'recent'}: {result} (status {status})")
        payload = json.loads(body.decode("utf-8"))
        if bodies is not None:
            bodies[url] = body
        out.extend(dict(item, response=url) for item in parse_fr(payload))
        if page >= (payload.get("total_pages") or 1) or not payload["results"]:
            return out
        page += 1


def collect_source(row: dict, get: Callable[[str], tuple], fetched: str, today: Optional[datetime.date] = None,
                   raw: Optional[dict] = None) -> tuple:
    """(leads, examined, matched). Raises SourceError when the source cannot be read. `raw`, when
    given, receives the bytes of each response a lead was read from, by the lead's `response`."""
    bodies: dict = {}
    if row["kind"] == "rss":
        status, body = get(row["url"])
        result, _ = classify("rss", status, body)
        if result != "ok":
            raise SourceError(f"{result} (status {status})")
        bodies[row["url"]] = body
        pairs = [(dict(item, response=row["url"]), None) for item in parse_feed(body, row["url"])]
    else:
        # Phrase searches find full-text citations. The last two weeks are read too, so an API
        # that answers but returns nothing for every phrase still shows a nonzero examined count.
        since = ((today or datetime.date.today()) - datetime.timedelta(days=FR_RECENT_DAYS)).isoformat()
        pairs = [(item, term) for term in FR_TERMS for item in fr_items(get, term, FR_SINCE, bodies)]
        pairs += [(item, None) for item in fr_items(get, None, since, bodies)]
    examined = {item["url"] for item, _ in pairs}
    leads = []
    for item, term in pairs:
        phrase = phrase_for(item, term)
        if phrase and not item["url"]:
            raise SourceError(f"an item names the law ({phrase}) but has no link: {item['title'][:80]!r}")
        if phrase:
            leads.append((make_lead(row, item, phrase, fetched), item["response"]))
    kept, _ = merge_leads([], [lead for lead, _ in leads])
    if raw is not None:
        ids = {id(lead) for lead in kept}
        raw.update({lead["response"]: bodies[url] for lead, url in leads if id(lead) in ids})
    return kept, len(examined), len(kept)


def replay(leads: list, snapshot: Snapshot, rows: list) -> list:
    """Problems found re-deriving each lead from its stored response, with no network. Empty when
    every lead comes out again exactly as recorded."""
    by_id = {row["id"]: row for row in rows}
    problems = []
    for lead in leads:
        key = lead.get("response")
        if not key or not snapshot.has(key):
            problems.append(f"{lead['id']}: no stored response ({key})")
            continue
        if lead["source"] not in by_id:
            problems.append(f"{lead['id']}: source {lead['source']} is not in the registry")
            continue
        url = key.rsplit(" @ ", 1)[0]
        stored = snapshot.get(key)
        api = by_id[lead["source"]]["kind"] == "api"
        items = parse_fr(json.loads(stored.decode("utf-8"))) if api else parse_feed(stored, url)
        term = (parse_qs(urlsplit(url).query).get("conditions[term]") or [None])[0] if api else None
        found = [item for item in items if item["url"] == lead["url"]]
        if not found:
            problems.append(f"{lead['id']}: {lead['url']} is not in its stored response")
            continue
        phrase = phrase_for(found[0], term.strip('"') if term else None)
        again = make_lead(by_id[lead["source"]], dict(found[0], response=url), phrase or "", lead["fetched"])
        if again != lead:
            diff = sorted(k for k in set(again) | set(lead) if again.get(k) != lead.get(k))
            problems.append(f"{lead['id']}: stored response gives a different {', '.join(diff)}")
    return problems


# --- commands ---------------------------------------------------------------------------

def cmd_probe(write: bool, get: Callable[[str], tuple] = http_get) -> int:
    path = registry_path()
    registry = json.loads(path.read_text(encoding="utf-8"))
    regressed = []
    print(f"{'source':<20} {'agency':<26} {'kind':<8} {'result':<14} {'status':<7} items")
    for row in registry["sources"]:
        old = row.get("probe") or {}
        if row["kind"] == "browser":
            print(f"{row['id']:<20} {row['agency']:<26} {'browser':<8} {BROWSER_NOTE} (last seen: {old.get('result')}, status {old.get('status')})")
            continue
        probe = probe_row(row, get)
        print(f"{row['id']:<20} {row['agency']:<26} {row['kind']:<8} {probe['result']:<14} {str(probe['status']):<7} {probe['items']}")
        if old.get("result") == "ok" and probe["result"] != "ok":
            regressed.append(row["id"])
        if write:
            row["probe"] = probe
    if write:
        path.write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if regressed:
        print(f"REGRESSED: {', '.join(regressed)} was ok at its last probe and now fails", file=sys.stderr)
        return 1
    return 0


def cmd_collect(get: Callable[[str], tuple] = http_get, path: Optional[Path] = None, raw: Optional[Path] = None,
                rows: Optional[list] = None) -> int:
    fetched = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path = path or leads_path()
    existing = read_leads(path)
    failed, all_new, totals, bodies = [], [], [0, 0, 0], {}
    print(f"{'source':<20} {'examined':>8} {'matched':>8} {'new':>5}")
    for row in rows if rows is not None else load_registry():
        if row["kind"] == "browser":
            continue
        try:
            leads, examined, matched = collect_source(row, get, fetched, raw=bodies)
        except SourceError as exc:
            print(f"{row['id']:<20} ERROR: {exc}")
            failed.append(row["id"])
            continue
        added, _ = merge_leads(existing + all_new, leads)
        all_new = all_new + added
        print(f"{row['id']:<20} {examined:>8} {matched:>8} {len(added):>5}")
        totals = [totals[0] + examined, totals[1] + matched, totals[2] + len(added)]
        if examined == 0:
            print(f"{row['id']:<20} ERROR: examined 0 items")
            failed.append(row["id"])
    # The responses go to disk before the leads that cite them, so a lead never lacks its evidence.
    snapshot = Snapshot(raw or raw_dir())
    keys = {lead["response"] for lead in all_new}
    if keys:
        snapshot.write({k: (bodies[k], {"fetched": fetched, "sha256": hashlib.sha256(bodies[k]).hexdigest(),
                                        "bytes": len(bodies[k])}) for k in keys}, set(snapshot.manifest()) | keys)
    append_leads(path, all_new)
    print(f"{'total':<20} {totals[0]:>8} {totals[1]:>8} {totals[2]:>5}")
    if failed:
        print(f"FAILED: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


def cmd_replay(path: Optional[Path] = None, raw: Optional[Path] = None, rows: Optional[list] = None) -> int:
    leads = read_leads(path or leads_path())
    problems = replay(leads, Snapshot(raw or raw_dir()), rows if rows is not None else load_registry())
    print(f"replayed {len(leads)} lead(s) from stored responses, {len(problems)} problem(s)")
    for line in problems:
        print(f"  {line}", file=sys.stderr)
    return 1 if problems else 0


# --- triage: a person marks each lead read or dismissed --------------------------------

STATES = ("read", "dismissed")
_URL = re.compile(r"^https?://", re.I)


def triage_path() -> Path:
    return ROOT / "data/research/releases/triage.json"


def read_triage(path: Optional[Path] = None) -> dict:
    path = path or triage_path()
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))["leads"]


def write_triage(entries: dict, path: Optional[Path] = None) -> None:
    path = path or triage_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = {"_about": "One entry per lead in leads.jsonl that a person has opened: read (the page is about "
                     "the law; the note says what it says) or dismissed (the note says why not). A lead's "
                     "page reaches the site data only with a read entry; `releases.py gate` checks it.",
           "leads": dict(sorted(entries.items()))}
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def norm_url(url: str) -> str:
    """A page's address with the parts that vary between a feed and a citation removed: scheme,
    `www.`, case in the host, a trailing slash, the fragment."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower().removeprefix("www.")
    query = f"?{parts.query}" if parts.query else ""
    return f"{host}{parts.path.rstrip('/')}{query}"


def site_urls(data_dir: Optional[Path] = None) -> set:
    """Every http(s) string in the data the site is built from (data/*.json), under any key."""
    found: set = set()

    def walk(node: object) -> None:
        if isinstance(node, dict):
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
        elif isinstance(node, str) and _URL.match(node):
            found.add(norm_url(node))

    for path in sorted((data_dir or ROOT / "data").glob("*.json")):
        walk(json.loads(path.read_text(encoding="utf-8")))
    return found


def unread(leads: list, triage: dict) -> list:
    return [lead for lead in leads if lead["id"] not in triage]


def gate(leads: list, triage: dict, urls: set) -> list:
    """Problems: a lead's page in the site data without a read mark, a mark for no lead, a mark
    with an unknown state or no note."""
    problems = []
    ids = {lead["id"] for lead in leads}
    for lead_id_, entry in sorted(triage.items()):
        if lead_id_ not in ids:
            problems.append(f"triage {lead_id_}: no lead with this id in leads.jsonl")
        if entry.get("state") not in STATES:
            problems.append(f"triage {lead_id_}: state {entry.get('state')!r} is not one of {', '.join(STATES)}")
        if not (entry.get("note") or "").strip():
            problems.append(f"triage {lead_id_}: no note")
    for lead in leads:
        if norm_url(lead["url"]) not in urls:
            continue
        state = (triage.get(lead["id"]) or {}).get("state")
        if state != "read":
            problems.append(f"lead {lead['id']} is in the site data but is {state or 'unread'}: {lead['url']}")
    return problems


def cmd_pending(path: Optional[Path] = None, triage: Optional[Path] = None) -> int:
    leads = read_leads(path or leads_path())
    marks = read_triage(triage)
    todo = unread(leads, marks)
    for lead in todo:
        print(f"{lead['id']}  {lead.get('published') or '?':<10}  {lead['agency']}: {lead['title']}")
        print(f"{'':14}matched {lead['matched']!r}  {lead['url']}")
    print(f"{len(todo)} unread of {len(leads)} lead(s)")
    return 0


def cmd_mark(lead_id_: str, state: str, note: str, path: Optional[Path] = None, triage: Optional[Path] = None,
             today: Optional[str] = None) -> int:
    leads = {lead["id"]: lead for lead in read_leads(path or leads_path())}
    if lead_id_ not in leads:
        print(f"no lead {lead_id_} in leads.jsonl", file=sys.stderr)
        return 1
    if not note.strip():
        print("a note is required: what the page says, or why it is not about the law", file=sys.stderr)
        return 1
    marks = read_triage(triage)
    marks[lead_id_] = {"state": state, "date": today or datetime.date.today().isoformat(), "note": note.strip()}
    write_triage(marks, triage)
    print(f"{lead_id_} marked {state}: {leads[lead_id_]['title']}")
    return 0


def cmd_gate(path: Optional[Path] = None, triage: Optional[Path] = None, data_dir: Optional[Path] = None) -> int:
    leads = read_leads(path or leads_path())
    marks = read_triage(triage)
    urls = site_urls(data_dir)
    if not urls:
        print("releases gate: no URLs found in the site data; nothing was checked", file=sys.stderr)
        return 2
    problems = gate(leads, marks, urls)
    counts = {s: sum(1 for e in marks.values() if e.get("state") == s) for s in STATES}
    print(f"releases gate: {len(urls)} site URLs, {len(leads)} lead(s) ({counts['read']} read, "
          f"{counts['dismissed']} dismissed, {len(unread(leads, marks))} unread); {len(problems)} problem(s)")
    for line in problems:
        print(f"  {line}", file=sys.stderr)
    return 1 if problems else 0


def main(argv: Optional[list] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="fetch every scriptable source and print a table")
    probe.add_argument("--write", action="store_true", help="record the results in the registry")
    sub.add_parser("collect", help="append leads that name the law to the leads file")
    sub.add_parser("replay", help="re-derive every lead from its stored response, offline")
    sub.add_parser("pending", help="list leads nobody has marked read or dismissed")
    mark = sub.add_parser("mark", help="record that a person read or dismissed a lead")
    mark.add_argument("lead_id")
    state = mark.add_mutually_exclusive_group(required=True)
    state.add_argument("--read", dest="state", action="store_const", const="read")
    state.add_argument("--dismiss", dest="state", action="store_const", const="dismissed")
    mark.add_argument("--note", required=True, help="what the page says, or why it is not about the law")
    sub.add_parser("gate", help="fail when a lead not marked read appears in the site data")
    args = parser.parse_args(argv)
    return {"probe": lambda: cmd_probe(args.write), "collect": cmd_collect, "replay": cmd_replay,
            "pending": cmd_pending, "mark": lambda: cmd_mark(args.lead_id, args.state, args.note),
            "gate": cmd_gate}[args.command]()


if __name__ == "__main__":
    sys.exit(main())
