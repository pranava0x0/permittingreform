#!/usr/bin/env python3
"""Measure and photograph the phase 0 mockups.

  python3 docs/mockups/measure.py                 # every direction, page, width and theme
  python3 docs/mockups/measure.py ledger          # one direction
  python3 docs/mockups/measure.py --shots-only ledger index

For each direction x page x width x theme it loads the page from disk in headless Chromium and records:
screen-heights (document height / viewport height), sideways overflow (the document and every element),
touch targets under 44px, the words a reader can see, axe-core's color-contrast results, and whether the page's first answer ends above
the bottom bar without a scroll (Home: the count tiles; Agencies: the first deadline; Projects: the first project;
a project: its next step). Screenshots go to
.test-artifacts/mockups/ (not committed); numbers go to docs/mockups/measurements.json.
Needs Python Playwright with Chromium, and axe-core (AXE_PATH, or any axe.min.js under ~/.npm).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SHOTS = ROOT / ".test-artifacts/mockups"
DIRECTIONS = ("ledger", "board", "signal")
PAGES = ("index", "agencies", "projects", "project")
SIZES = ((375, 812), (768, 1024), (1280, 800))
THEMES = ("light", "dark")

PROBE = """() => {
  const vw = document.documentElement.clientWidth, vh = window.innerHeight;
  const wide = [];
  for (const el of document.querySelectorAll('body *')) {
    const r = el.getBoundingClientRect();
    if (r.width && (r.right > vw + 0.5 || r.left < -0.5) && getComputedStyle(el).position !== 'fixed' && !el.closest('.vh,.skip'))
      wide.push(el.tagName.toLowerCase() + '.' + el.className + ' ' + Math.round(r.left) + '..' + Math.round(r.right));
  }
  // Scrollable containers that clip their own children never show up as document overflow.
  const clipped = [];
  for (const el of document.querySelectorAll('nav, .chips, .tiles, .seg, .filters, .strip'))
    if (el.scrollWidth > el.clientWidth + 1) clipped.push(el.className + ' ' + el.scrollWidth + '>' + el.clientWidth);
  const small = [];
  for (const el of document.querySelectorAll('a[href], button, summary, select, input')) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || el.closest('[hidden]') || el.closest('.skip')) continue;
    // WCAG 2.5.8 exempts a link inside a sentence.
    const inline = el.tagName === 'A' && getComputedStyle(el).display === 'inline';
    if (!inline && (r.width < 44 || r.height < 44))
      small.push(el.tagName.toLowerCase() + '.' + el.className + ' "' + el.textContent.trim().slice(0, 24) + '" ' + Math.round(r.width) + 'x' + Math.round(r.height));
  }
  // The first answer of each page has to end above the bottom bar (or the bottom of the window) without a scroll.
  const nav = document.querySelector('.nav');
  const fold = Math.round(vh - (getComputedStyle(nav).position === 'fixed' ? nav.getBoundingClientRect().height : 0));
  const ANSWER = { 'p-index': '.tiles', 'p-agencies': '.dgroup .drow', 'p-projects': '.plist .prow', 'p-project': '.nextcard' };
  const ael = document.querySelector(ANSWER[document.body.className]);
  const answer = ael ? Math.round(ael.getBoundingClientRect().bottom + scrollY) : null;
  // Words a reader can see: text in rendered boxes, so closed folds and filtered rows do not count. Clamped lines still do.
  let words = 0;
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    const el = t.parentElement;
    if (!el.checkVisibility() || el.closest('.vh,.skip,script,style')) continue;
    words += (t.nodeValue.match(/\S+/g) || []).length;
  }
  const first = (sel) => { const el = document.querySelector(sel); return el ? Math.round(el.getBoundingClientRect().top + scrollY) : null; };
  return { vw, vh, docW: document.documentElement.scrollWidth, docH: document.documentElement.scrollHeight, wide: wide.slice(0, 8),
           clipped, small: small.slice(0, 12), nSmall: small.length, fold, answer, words,
           firstRow: first('.rows .row'), nextStep: first('.nextcard'), firstAgency: first('.arow') };
}"""

AXE_RUN = """async () => {
  const r = await axe.run(document, { runOnly: ['color-contrast'] });
  return { violations: r.violations.flatMap(v => v.nodes.map(n => n.target.join(' ') + ' | ' + (n.any[0] ? n.any[0].message : ''))),
           passes: r.passes.reduce((a, p) => a + p.nodes.length, 0),
           incomplete: r.incomplete.reduce((a, p) => a + p.nodes.length, 0) };
}"""


def find_axe() -> str:
    if os.environ.get("AXE_PATH"):
        return Path(os.environ["AXE_PATH"]).read_text()
    for p in sorted((Path.home() / ".npm").rglob("axe-core/axe.min.js")):
        return p.read_text()
    raise SystemExit("axe-core not found: set AXE_PATH to an axe.min.js")


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    shots_only = "--shots-only" in sys.argv
    directions = [a for a in args if a in DIRECTIONS] or list(DIRECTIONS)
    pages = [a for a in args if a in PAGES] or list(PAGES)
    axe = "" if shots_only else find_axe()
    SHOTS.mkdir(parents=True, exist_ok=True)
    out_path = HERE / "measurements.json"
    results = json.loads(out_path.read_text()) if out_path.exists() else {}
    examined = failures = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for d in directions:
            for w, h in SIZES:
                for theme in THEMES:
                    ctx = browser.new_context(viewport={"width": w, "height": h}, color_scheme=theme, device_scale_factor=2 if w == 375 else 1)
                    page = ctx.new_page()
                    for name in pages:
                        url = (HERE / d / f"{name}.html").as_uri() + f"?theme={theme}"
                        page.goto(url)
                        if page.title() == "" or not page.query_selector("main h1"):
                            raise SystemExit(f"{url}: not the mockup page")
                        examined += 1
                        key = f"{d}/{name}/{w}/{theme}"
                        page.screenshot(path=str(SHOTS / f"{d}-{name}-{w}-{theme}.png"))
                        page.screenshot(path=str(SHOTS / f"{d}-{name}-{w}-{theme}-full.png"), full_page=True)
                        if shots_only:
                            continue
                        m = page.evaluate(PROBE)
                        page.add_script_tag(content=axe)
                        m["contrast"] = page.evaluate(AXE_RUN)
                        m["screens"] = round(m["docH"] / m["vh"], 1)
                        results[key] = m
                        below = m["answer"] is None or m["answer"] > m["fold"]
                        bad = m["docW"] > m["vw"] or m["wide"] or m["clipped"] or m["nSmall"] or m["contrast"]["violations"] or below
                        failures += bool(bad)
                        flag = "FAIL" if bad else "ok  "
                        print(f"{flag} {key:34} screens {m['screens']:>5}  overflow {m['docW'] - m['vw']:>3}  wide {len(m['wide'])}  clipped {len(m['clipped'])}  "
                              f"small {m['nSmall']:>2}  words {m['words']:>4}  answer {m['answer']}/{m['fold']}  contrast fail {len(m['contrast']['violations']):>2} pass {m['contrast']['passes']:>3} unsure {m['contrast']['incomplete']}")
                        for line in (m["wide"] + m["clipped"] + m["small"] + m["contrast"]["violations"])[:6]:
                            print("       ", line[:170])
                    ctx.close()
        browser.close()
    if not shots_only:
        out_path.write_text(json.dumps(results, indent=1, sort_keys=True) + "\n")
    print(f"examined {examined} page views; {failures} with a failure")
    if examined == 0:
        return 2
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
