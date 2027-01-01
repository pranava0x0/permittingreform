#!/usr/bin/env python3
"""Measure and photograph the built pages: Home, Agencies, one agency page and the law.

  python3 tools/measure_pages.py                 # every page, width and theme
  python3 tools/measure_pages.py index agency    # some pages
  python3 tools/measure_pages.py --shots-only

Serves site/ on a free local port and loads each page in headless Chromium at 375x812, 768x1024 and
1280x800, light and dark. For each view it records: screens (document height / window height),
sideways overflow (the document, every element, and each nav or row container's own scrollWidth),
touch targets under 44 px (links inside a sentence are exempt, WCAG 2.5.8), axe-core color-contrast
results, and whether the page's first answer ends above the bottom bar without a scroll (Home: the
next deadline in the hero; Agencies: the first row of the open date group; an agency: its next-deadline card).
tracker.html (the earlier single page) is checked for overflow, the shared header's targets and contrast only;
tracker.html#/bill/sec/1106 also
checks that its fixed step dock clears the bottom bar (no fixed element may overlap the fixed nav).

It then walks three reader paths by clicking, at each width and theme, and counts taps:
  next deadline:            Home, with the date in the hero above the fold (0 taps)
  an agency's next deadline: Home -> Agencies -> the agency (a link under the heading, or the By agency column)
  a project's steps:        Home -> Projects -> the first row, open in place with its steps loaded
Screenshots go to .test-artifacts/pages/ (not committed); numbers go to .test-artifacts/pages.json.
Needs Python Playwright with Chromium, and axe-core (AXE_PATH, or any axe.min.js under ~/.npm).
Exit 0 when every view passes, 1 when any fails, 2 when nothing was examined.
"""
from __future__ import annotations

import functools
import http.server
import json
import os
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
SHOTS = ROOT / ".test-artifacts/pages"
OUT = ROOT / ".test-artifacts/pages.json"
PAGES = {"index": "index.html", "agencies": "agencies.html", "agency": "agencies/doe.html", "projects": "projects.html", "federal": "federal-projects.html", "law": "law.html",
         "section": "law/1106.html", "history": "history.html", "tracker": "tracker.html",
         "tracker-section": "tracker.html#/bill/sec/1106"}
WAIT = {"tracker-section": ".step-dock"}  # a hash route renders after load
SIZES = ((375, 812), (768, 1024), (1280, 800))
THEMES = ("light", "dark")
AGENCY = "Department of Energy"

PROBE = """(onlyShell) => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const scope = onlyShell ? '.sh-top *, .sh-nav *' : 'body *';
  const wide = [];
  for (const el of document.querySelectorAll(scope)) {
    const r = el.getBoundingClientRect();
    if (r.width && (r.right > vw + 0.5 || r.left < -0.5) && getComputedStyle(el).position !== 'fixed' && !el.closest('.vh,.sh-skip'))
      wide.push(el.tagName.toLowerCase() + '.' + el.className + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
  }
  // A container that scrolls its own children never shows up as document overflow.
  // On the tracker only the shared header and nav are this redesign's; its own scrolling rows (.jumps) predate it.
  const clipped = [];
  for (const el of document.querySelectorAll(onlyShell ? '.sh-nav, .sh-top' : 'nav, .sh-nav, .sh-top, .tiles, .seg, .chips, .filters, .dlist, .drow'))
    if (el.checkVisibility() && el.scrollWidth > el.clientWidth + 1) clipped.push(el.tagName.toLowerCase() + '.' + el.className + ' ' + el.scrollWidth + '>' + el.clientWidth);
  const small = [];
  const targets = onlyShell ? '.sh-top a[href], .sh-top button, .sh-top summary, .sh-nav a[href]' : 'a[href], button, summary, select, input';
  for (const el of document.querySelectorAll(targets)) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || !el.checkVisibility() || el.closest('.sh-skip')) continue;
    const inline = el.tagName === 'A' && getComputedStyle(el).display === 'inline';
    if (!inline && (r.width < 44 || r.height < 44))
      small.push(el.tagName.toLowerCase() + '.' + el.className + ' "' + el.textContent.trim().slice(0, 24) + '" ' + Math.round(r.width) + 'x' + Math.round(r.height));
  }
  const nav = document.querySelector('.sh-nav');
  // Any other fixed element that overlaps the fixed bottom bar takes taps meant for it (or loses its own).
  const covered = [];
  if (nav && getComputedStyle(nav).position === 'fixed') {
    const n = nav.getBoundingClientRect();
    for (const el of document.querySelectorAll('body *')) {
      if (nav.contains(el) || el.contains(nav) || getComputedStyle(el).position !== 'fixed' || !el.checkVisibility()) continue;
      const r = el.getBoundingClientRect();
      if (r.width && r.height && r.bottom > n.top + 0.5 && r.top < n.bottom && r.right > n.left && r.left < n.right)
        covered.push(el.tagName.toLowerCase() + '.' + el.className + ' bottom ' + Math.round(r.bottom) + ' > nav top ' + Math.round(n.top));
    }
  }
  const fold = Math.round(vh - (nav && getComputedStyle(nav).position === 'fixed' ? nav.getBoundingClientRect().height : 0));
  const ANSWER = { 'p-index': '.hero .lede', 'p-agencies': '.dgroup[open] .drow', 'p-agency': '.nextcard', 'p-projects': '.prow summary', 'p-law': '.groups .dgroup summary' };
  const sel = ANSWER[document.body.className];
  const ael = sel ? document.querySelector(sel) : null;
  const answer = ael ? Math.round(ael.getBoundingClientRect().bottom + scrollY) : null;
  let words = 0;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    const el = t.parentElement;
    if (!el.checkVisibility() || el.closest('.vh,.sh-skip,script,style')) continue;
    words += (t.nodeValue.match(/\\S+/g) || []).length;
  }
  return { vw, vh, docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight, wide: wide.slice(0, 8),
           clipped, covered, small: small.slice(0, 12), nSmall: small.length, fold, answer: sel ? answer : 'n/a', words,
           theme: document.documentElement.getAttribute('data-theme') };
}"""

AXE_RUN = """async () => {
  const r = await axe.run(document, { runOnly: ['color-contrast'] });
  return { violations: r.violations.flatMap(v => v.nodes.map(n => n.target.join(' ') + ' | ' + (n.any[0] ? n.any[0].message : ''))),
           passes: r.passes.reduce((a, p) => a + p.nodes.length, 0),
           incomplete: r.incomplete.reduce((a, p) => a + p.nodes.length, 0) };
}"""

ABOVE_FOLD = """(sel) => {
  const el = document.querySelector(sel); if (!el || !el.checkVisibility()) return false;
  const nav = document.querySelector('.sh-nav');
  const fold = innerHeight - (nav && getComputedStyle(nav).position === 'fixed' ? nav.getBoundingClientRect().height : 0);
  const r = el.getBoundingClientRect(); return r.top >= 0 && r.bottom <= fold;
}"""


def find_axe() -> str:
    if os.environ.get("AXE_PATH"):
        return Path(os.environ["AXE_PATH"]).read_text()
    for p in sorted((Path.home() / ".npm").rglob("axe-core/axe.min.js")):
        return p.read_text()
    raise SystemExit("axe-core not found: set AXE_PATH to an axe.min.js")


def serve() -> tuple[http.server.ThreadingHTTPServer, str]:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass
    handler = functools.partial(Quiet, directory=str(SITE))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/"


def walk_paths(page, base: str) -> dict:
    """Click the two reader paths and count taps; each step must land on the page it names."""
    page.goto(base)
    home_deadline = page.evaluate(ABOVE_FOLD, ".hero .lede")
    taps = 0
    page.locator(".sh-nav a", has_text="Agencies").first.click()
    taps += 1
    page.wait_for_url("**/agencies.html*")
    link = page.locator('.chips a[href="agencies/doe.html"]').first
    if not link.is_visible():
        link = page.locator("#by-agency a", has_text=AGENCY).first
    link.click()
    taps += 1
    page.wait_for_url("**/agencies/doe.html")
    agency_card = page.evaluate(ABOVE_FOLD, ".nextcard")
    page.goto(base)
    ptaps = 0
    page.locator(".sh-nav a", has_text="Projects").first.click()
    ptaps += 1
    page.wait_for_url("**/projects.html*")
    page.locator(".prow summary").first.click()
    ptaps += 1
    try:
        page.wait_for_selector(".prow details[open] .pbody[data-filled] .pstep", timeout=5000)
        steps = True
    except Exception:  # noqa: BLE001  (a timeout is the failure being measured)
        steps = False
    return {"next_deadline_taps": 0 if home_deadline else None, "agency_deadline_taps": taps if agency_card else None,
            "agency_card_above_fold": agency_card, "project_steps_taps": ptaps if steps else None}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    shots_only = "--shots-only" in sys.argv
    names = [a for a in args if a in PAGES] or list(PAGES)
    axe = "" if shots_only else find_axe()
    SHOTS.mkdir(parents=True, exist_ok=True)
    results = json.loads(OUT.read_text()) if OUT.exists() else {}
    examined = failures = 0
    srv, base = serve()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            for w, h in SIZES:
                for theme in THEMES:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, color_scheme=theme, device_scale_factor=2 if w == 375 else 1)
                    page = ctx.new_page()
                    errors: list[str] = []
                    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                    page.on("pageerror", lambda e: errors.append(str(e)))
                    for name in names:
                        url = base + PAGES[name]
                        if "#" in url:
                            page.goto("about:blank")  # tracker.html -> tracker.html#/... is same-document and returns no response
                        resp = page.goto(url)
                        if not resp or resp.status != 200 or "Permitting Reform" not in page.title():
                            raise SystemExit(f"{url}: not the expected page ({resp.status if resp else 'no response'}, {page.title()!r})")
                        if page.evaluate("document.documentElement.clientWidth") < 300:
                            raise SystemExit(f"{url}: viewport too narrow to measure")
                        if name in WAIT:
                            page.wait_for_selector(WAIT[name], state="attached")
                        examined += 1
                        key = f"{name}/{w}/{theme}"
                        page.screenshot(path=str(SHOTS / f"{name}-{w}-{theme}.png"))
                        page.screenshot(path=str(SHOTS / f"{name}-{w}-{theme}-full.png"), full_page=True)
                        if shots_only:
                            continue
                        m = page.evaluate(PROBE, name.startswith("tracker"))
                        page.add_script_tag(content=axe)
                        m["contrast"] = page.evaluate(AXE_RUN)
                        m["screens"] = round(m["docH"] / m["vh"], 1)
                        m["console_errors"] = list(errors)
                        errors.clear()
                        results[key] = m
                        below = m["answer"] != "n/a" and (m["answer"] is None or m["answer"] > m["fold"])
                        bad = (m["docW"] > m["vw"] or m["wide"] or m["clipped"] or m["covered"] or m["nSmall"] or m["contrast"]["violations"]
                               or below or m["theme"] != theme or m["console_errors"])
                        failures += bool(bad)
                        print(f"{'FAIL' if bad else 'ok  '} {key:22} screens {m['screens']:>5}  overflow {m['docW'] - m['vw']:>3}  wide {len(m['wide'])}  "
                              f"clipped {len(m['clipped'])}  covered {len(m['covered'])}  small {m['nSmall']:>2}  words {m['words']:>4}  answer {m['answer']}/{m['fold']}  "
                              f"contrast fail {len(m['contrast']['violations']):>2} pass {m['contrast']['passes']:>3} unsure {m['contrast']['incomplete']}  "
                              f"theme {m['theme']}  console {len(m['console_errors'])}")
                        for line in (m["wide"] + m["clipped"] + m["covered"] + m["small"] + m["contrast"]["violations"] + m["console_errors"])[:6]:
                            print("       ", line[:170])
                    if not shots_only:
                        p = walk_paths(page, base)
                        results[f"paths/{w}/{theme}"] = p
                        bad = p["next_deadline_taps"] is None or p["agency_deadline_taps"] is None or p["project_steps_taps"] is None
                        failures += bad
                        print(f"{'FAIL' if bad else 'ok  '} paths/{w}/{theme:14} next deadline {p['next_deadline_taps']} taps  "
                              f"{AGENCY}'s next deadline {p['agency_deadline_taps']} taps  a project's steps {p['project_steps_taps']} taps")
                    ctx.close()
            browser.close()
    finally:
        srv.shutdown()
    if not shots_only:
        OUT.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")
    print(f"examined {examined} page views; {failures} with a failure")
    if examined == 0:
        return 2
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
