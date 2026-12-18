"""Agency releases that name the 2026 permitting law: probe the sources, collect leads.

    python3 tools/sources/releases.py probe [--write]
    python3 tools/sources/releases.py collect
    python3 tools/sources/releases.py replay

`probe` fetches every scriptable row in data/sources/registry.json and prints one line per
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
"""
from __future__ import annotations

import argparse
import datetime
import email.utils
import hashlib
import html
import json
import logging
import re
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import parse_qs, urlencode, urlsplit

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


def _text(node: Optional[ET.Element], *tags: str) -> str:
    for tag in tags:
        child = node.find(tag) if node is not None else None
        if child is not None and (child.text or "").strip():
            return child.text.strip()
    return ""


def _body(node: ET.Element, tag: str) -> str:
    """The full text an item carries beside its summary (RSS content:encoded, Atom content), nested
    XHTML included. It is searched for the law's name and never stored: a feed whose summary is
    generic can still name the law in the body."""
    child = node.find(tag)
    return _clean("".join(child.itertext())) if child is not None else ""


def parse_feed(xml_text: str) -> list:
    """Items of an RSS 2.0 or Atom feed: dicts with title, url, published, description, body.
    Raises SourceError when the text is not XML or is not a feed."""
    try:
        root = ET.fromstring(govfetch.strip_xml_namespaces(xml_text.lstrip("﻿")))
    except ET.ParseError as exc:
        raise SourceError(f"not XML: {exc}") from None
    items = []
    if root.tag == "rss" or root.find("channel") is not None:
        for item in root.iter("item"):
            items.append({
                "title": _clean(_text(item, "title")),
                "url": _text(item, "link", "guid"),
                "published": _day(_text(item, "pubDate", "date")),
                "description": _clean(_text(item, "description", "encoded")),
                "body": _body(item, "encoded"),
            })
    elif root.tag == "feed":
        for entry in root.iter("entry"):
            link = ""
            for node in entry.findall("link"):
                if node.get("rel", "alternate") == "alternate" and node.get("href"):
                    link = node.get("href", "")
                    break
            items.append({
                "title": _clean(_text(entry, "title")),
                "url": link or _text(entry, "id"),
                "published": _day(_text(entry, "published", "updated")),
                "description": _clean(_text(entry, "summary", "content")),
                "body": _body(entry, "content"),
            })
    else:
        raise SourceError(f"XML root <{root.tag}> is neither RSS nor Atom")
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
        items = parse_feed(text)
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
    return ROOT / "data/sources/registry.json"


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
        pairs = [(dict(item, response=row["url"]), None) for item in parse_feed(body.decode("utf-8", "replace"))]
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
        if phrase and item["url"]:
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
        text = snapshot.get(key).decode("utf-8", "replace")
        api = by_id[lead["source"]]["kind"] == "api"
        items = parse_fr(json.loads(text)) if api else parse_feed(text)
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


def main(argv: Optional[list] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    probe = sub.add_parser("probe", help="fetch every scriptable source and print a table")
    probe.add_argument("--write", action="store_true", help="record the results in the registry")
    sub.add_parser("collect", help="append leads that name the law to the leads file")
    sub.add_parser("replay", help="re-derive every lead from its stored response, offline")
    args = parser.parse_args(argv)
    return {"probe": lambda: cmd_probe(args.write), "collect": cmd_collect, "replay": cmd_replay}[args.command]()


if __name__ == "__main__":
    sys.exit(main())
