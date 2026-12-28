#!/usr/bin/env python3
"""Look for coverage on the sites that refuse the cloud run. Run this from an address they accept.

  NODE_PATH=<dir with playwright> python3 tools/blocked_reads.py              # every site below
  python3 tools/blocked_reads.py --only utilitydive.com --no-browser          # one site, plain fetches

For each site it reads the listing pages, opens every article link it has not opened before (up to
--limit a site), and keeps the ones whose text names the law. A page is fetched plainly first and
in a scripted Chrome window only if that is refused. It never signs in and does nothing to get past
a paywall or a "verify you are human" screen: a site that shows one is reported as not read.

The report goes to data/cache/blocked/report.json and the text of each hit to data/cache/blocked/.
Both are ignored by git, and so is the list of addresses already opened, which stays on the machine.
An article is a lead until a person or an agent has read it and copied its quotes from the page.

Exit code: 0 when every site was read, 1 when any was not, 2 when nothing could be read at all.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import webfetch  # noqa: E402

ROOT = webfetch.ROOT
OUT = ROOT / "data/cache/blocked"
LAW = re.compile(r"\bBAAJA\b|Bipartisan American Affordability|\bS\. ?5848\b|\bH\.? ?R\.? ?2347\b|Public Law 119-155"
                 r"|(?:new|federal|bipartisan) permitting (?:reform )?law|permitting (?:reform|overhaul) law", re.I)
WALL = re.compile(r"just a moment|verify you are (?:a )?human|are you a robot|unusual activity|access denied|enable javascript and cookies", re.I)

# Listing pages, per site. These refused the cloud's address on December 27, 2026 (REFRESH.md).
LISTINGS: dict[str, list[str]] = {
    "utilitydive.com": ["https://www.utilitydive.com/", "https://www.utilitydive.com/topic/transmission-distribution/"],
    "thehill.com": ["https://thehill.com/policy/energy-environment/"],
    "ferc.gov": ["https://www.ferc.gov/news-events/news"],
    "usda.gov": ["https://www.usda.gov/about-usda/news/press-releases"],
    "transportation.gov": ["https://www.transportation.gov/newsroom/press-releases"],
    "epa.gov": ["https://www.epa.gov/newsreleases/search"],
    "usace.army.mil": ["https://www.usace.army.mil/Media/News-Releases/"],
    "blm.gov": ["https://www.blm.gov/press-release"],
    "axios.com": ["https://www.axios.com/energy-climate"],
    "upi.com": ["https://www.upi.com/Energy-News/"],
    "washingtontimes.com": ["https://www.washingtontimes.com/policy/energy-environment/"],
    "planetizen.com": ["https://www.planetizen.com/news"],
    "smartcitiesdive.com": ["https://www.smartcitiesdive.com/"],
    "wastedive.com": ["https://www.wastedive.com/"],
    "multifamilydive.com": ["https://www.multifamilydive.com/"],
    "kosu.org": ["https://www.kosu.org/energy-environment"],
    "okenergytoday.com": ["https://www.okenergytoday.com/"],
    "missoulian.com": ["https://missoulian.com/news/"],
    "uschamber.com": ["https://www.uschamber.com/energy"],
    "publicpower.org": ["https://www.publicpower.org/periodical"],
    "apta.com": ["https://www.apta.com/news-publications/press-releases/"],
    "sierraclub.org": ["https://www.sierraclub.org/press-releases"],
    "westernpriorities.org": ["https://westernpriorities.org/"],
    "nationalforestadvocates.org": ["https://nationalforestadvocates.org/"],
    "sbecouncil.org": ["https://sbecouncil.org/"],
    "swacca.org": ["https://swacca.org/"],
    "whitecase.com": ["https://www.whitecase.com/insights"],
    "jenner.com": ["https://www.jenner.com/en/news-insights"],
    "akingump.com": ["https://www.akingump.com/en/insights"],
}
# Single pages whose own text matters: reported as changed or unchanged since the last run.
WATCHED: dict[str, str] = {
    "FERC's page on the law": "https://www.ferc.gov/BAAJA",
    "S. 5848 actions": "https://www.congress.gov/bill/119th-congress/senate-bill/5848/all-actions",
}


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.found.append((self._href, " ".join("".join(self._text).split())))
            self._href = None


def bare(url: str) -> str:
    return url.split("#")[0].split("?")[0].rstrip("/")


def host(url: str) -> str:
    return urlsplit(url).netloc.lower().removeprefix("www.")


def article_links(site: str, base: str, pairs: list) -> dict[str, str]:
    """{address: headline} for links on this site that look like articles: a headline-length text."""
    out: dict[str, str] = {}
    for href, text in pairs:
        url = bare(urljoin(base, href or ""))
        if host(url) == site and len(text.split()) >= 4 and url != bare(base):
            out.setdefault(url, text)
    return out


def refused(text: str) -> bool:
    return len(text) < 200 or (len(text) < 4000 and bool(WALL.search(text)))


def in_browser(urls: list[str]) -> dict[str, dict]:
    """Four browsers at a time. One site's pages all go to the same browser, one after another."""
    sites = sorted({host(u) for u in urls})
    groups = [g for g in ([u for u in urls if sites.index(host(u)) % 4 == n] for n in range(4)) if g]
    out: dict[str, dict] = {}
    with ThreadPoolExecutor(4) as pool:
        for rows in pool.map(one_browser, groups):
            out.update(rows)
    return out


def one_browser(urls: list[str]) -> dict[str, dict]:
    proc = subprocess.run(["node", str(ROOT / "tools/browser_text.cjs"), "--links"], cwd=ROOT, input="\n".join(urls) + "\n",
                          capture_output=True, text=True, encoding="utf-8")
    if proc.returncode:
        print("blocked_reads: the browser stopped early: " + (proc.stderr.strip().splitlines() or ["no message"])[-1], file=sys.stderr)
    return {row["url"]: row for row in map(json.loads, proc.stdout.splitlines())}


def fetch_all(urls: list[str], browser: bool) -> dict[str, dict]:
    """{url: {"text", "links", "how"} or {"why"}}: plain fetch, then a scripted browser for the refused."""
    def plain(url: str) -> dict:
        page = webfetch.read(url, refresh=True)
        if page.cls != "ok" or refused(page.text):
            return {"why": page.note or "too little text"}
        parser = _Links()
        content, ctype = webfetch._cache_get(webfetch.route(url)[1])
        if page.kind == "page" and content:
            parser.feed(webfetch.govfetch.decode_text(content, ctype))
        return {"text": page.text, "links": parser.found, "how": "plain fetch"}

    with ThreadPoolExecutor(8) as pool:
        out = dict(zip(urls, pool.map(plain, urls)))
    if browser:
        for url, row in in_browser([u for u in urls if "why" in out[u]]).items():
            text = row.get("text", "")
            if row.get("error") or (row.get("status") or 0) >= 400 or refused(text):
                out[url] = {"why": row.get("error") or f"HTTP {row.get('status')} in a browser, page titled \"{row.get('title', '')}\", {len(text)} characters"}
            else:
                out[url] = {"text": text, "links": row.get("links", []), "how": "browser"}
    return out


def held_urls() -> set[str]:
    media = json.loads((ROOT / "data/media.json").read_text(encoding="utf-8"))
    return {bare(m["url"]) for m in (media if isinstance(media, list) else media["items"])}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", action="append", help="only this site, as written in LISTINGS; repeat for more")
    ap.add_argument("--limit", type=int, default=25, help="most new articles to open per site (default 25)")
    ap.add_argument("--no-browser", action="store_true", help="plain fetches only")
    args = ap.parse_args()
    unknown = set(args.only or []) - set(LISTINGS)
    if unknown:
        sys.exit("blocked_reads: not in LISTINGS: " + ", ".join(sorted(unknown)))
    browser = not args.no_browser
    if browser and not os.environ.get("NODE_PATH"):
        sys.exit("blocked_reads: set NODE_PATH to a node_modules directory that holds playwright, or pass --no-browser")

    OUT.mkdir(parents=True, exist_ok=True)
    seen_path = OUT / "seen.json"
    seen = json.loads(seen_path.read_text(encoding="utf-8")) if seen_path.exists() else {"opened": [], "watched": {}}
    skip = set(seen["opened"]) | held_urls()
    sites = {s: LISTINGS[s] for s in (args.only or LISTINGS)}
    watched = {} if args.only else WATCHED

    listing = fetch_all([u for pages in sites.values() for u in pages] + list(watched.values()), browser)
    report: dict = {"run": time.strftime("%Y-%m-%d %H:%M %Z"), "sites": {}, "watched": {}, "hits": []}
    todo: dict[str, str] = {}
    for site, pages in sites.items():
        links: dict[str, str] = {}
        for page in pages:
            links.update(article_links(site, page, listing[page].get("links", [])))
        new = [u for u in links if u not in skip]
        why = "; ".join(sorted({listing[p]["why"] for p in pages if "why" in listing[p]}))
        if not links and not why:
            why = "the listing page shows no article links"
        report["sites"][site] = {"read": bool(links), "why": why, "how": sorted({listing[p]["how"] for p in pages if "how" in listing[p]}), "links": len(links), "new": len(new), "left_for_next_run": max(0, len(new) - args.limit)}
        todo.update({u: links[u] for u in new[:args.limit]})

    pages = fetch_all(list(todo), browser)
    for url, row in pages.items():
        site = report["sites"][host(url)]
        if "why" in row:
            site.setdefault("articles_not_read", []).append([url, row["why"]])
            continue
        site["opened"] = site.get("opened", 0) + 1
        seen["opened"].append(url)
        named = len(LAW.findall(row["text"]))
        if named:
            name = hashlib.sha256(url.encode()).hexdigest()[:12] + ".txt"
            (OUT / name).write_text(row["text"], encoding="utf-8")
            report["hits"].append({"url": url, "headline": todo[url], "times_named": named, "how": row["how"], "text": f"data/cache/blocked/{name}"})
    for name, url in watched.items():
        row = listing[url]
        if "why" in row:
            report["watched"][name] = {"url": url, "read": False, "why": row["why"]}
            continue
        digest = hashlib.sha256(" ".join(row["text"].split()).encode()).hexdigest()[:16]
        report["watched"][name] = {"url": url, "read": True, "changed": seen["watched"].get(url) not in (None, digest), "first_read": url not in seen["watched"]}
        seen["watched"][url] = digest
        (OUT / (hashlib.sha256(url.encode()).hexdigest()[:12] + ".txt")).write_text(row["text"], encoding="utf-8")

    seen_path.write_text(json.dumps(seen, indent=1) + "\n", encoding="utf-8")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    unread = {s: r["why"] for s, r in report["sites"].items() if not r["read"]}
    unread.update({n: r["why"] for n, r in report["watched"].items() if not r["read"]})
    for site, r in report["sites"].items():
        if r["read"]:
            print(f"  {site} ({', '.join(r['how'])}): {r['links']} links, {r['new']} new, {r.get('opened', 0)} opened, {len(r.get('articles_not_read', []))} refused, {r['left_for_next_run']} left for the next run")
    for name, why in unread.items():
        print(f"  NOT READ {name}: {why}")
    for hit in report["hits"]:
        print(f"  NAMES THE LAW ({hit['times_named']}x) {hit['headline'][:90]}\n      {hit['url']}\n      {hit['text']}")
    asked = len(sites) + len(watched)
    print(f"blocked_reads: {asked - len(unread)} of {asked} sites and pages read, {sum(r.get('opened', 0) for r in report['sites'].values())} articles opened, {len(report['hits'])} name the law; report in data/cache/blocked/report.json")
    return 2 if len(unread) == asked else 1 if unread else 0


if __name__ == "__main__":
    sys.exit(main())
