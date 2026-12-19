"""The static site's contract: tokens, contrast, assets, and no unsafe HTML sinks."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import build  # noqa: E402

CSS = (ROOT / "site/styles.css").read_text(encoding="utf-8")
HTML = (ROOT / "site/tracker.html").read_text(encoding="utf-8")
JS = (ROOT / "site/app.js").read_text(encoding="utf-8")
HEX = re.compile(r"#[0-9A-Fa-f]{3,8}\b")


def block(selector: str) -> str:
    start = CSS.index(selector + " {")
    return CSS[start:CSS.index("}", start)]


def tokens(selector: str) -> dict:
    return {m.group(1): m.group(2) for m in re.finditer(r"--([a-z0-9-]+):\s*(#[0-9A-Fa-f]{6})\s*;", block(selector))}


def luminance(hex_color: str) -> float:
    chans = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in chans]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(fg: str, bg: str) -> float:
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# Every text-on-background pair the stylesheet renders.
PAIRS = [
    ("text", "bg"), ("text-muted", "bg"), ("accent", "bg"),
    ("text", "surface"), ("text-muted", "surface"), ("accent", "surface"),
    ("text", "accent-weak"), ("text-muted", "accent-weak"), ("accent", "accent-weak"),
    ("bg", "rule"), ("on-brand", "brand"), ("on-brand-muted", "brand"), ("on-mark", "mark"),
    ("stance-supports", "bg"), ("stance-opposes", "bg"), ("stance-mixed", "bg"), ("stance-neutral", "bg"),
    ("stance-supports", "surface"), ("stance-opposes", "surface"), ("stance-mixed", "surface"),
    ("stance-neutral", "surface"),
]
# Rules, focus rings and the current-tab underline: WCAG 1.4.11 asks 3:1 for these.
NON_TEXT = [("rule", "bg"), ("rule", "surface"), ("rule", "accent-weak"), ("mark", "brand"), ("on-brand-muted", "brand")]


class Tokens(unittest.TestCase):
    def test_both_themes_define_the_same_color_tokens(self):
        light, dark = tokens(":root"), tokens('[data-theme="dark"]')
        self.assertEqual(set(light), set(dark))
        self.assertGreaterEqual(len(light), 14)

    def test_every_rendered_pair_meets_wcag_aa_in_both_themes(self):
        for name, theme in (("light", tokens(":root")), ("dark", tokens('[data-theme="dark"]'))):
            for fg, bg in PAIRS:
                ratio = contrast(theme[fg], theme[bg])
                self.assertGreaterEqual(ratio, 4.5, f"{name}: --{fg} on --{bg} is {ratio:.2f}:1")

    def test_rules_and_focus_marks_meet_three_to_one_in_both_themes(self):
        for name, theme in (("light", tokens(":root")), ("dark", tokens('[data-theme="dark"]'))):
            for fg, bg in NON_TEXT:
                ratio = contrast(theme[fg], theme[bg])
                self.assertGreaterEqual(ratio, 3.0, f"{name}: --{fg} on --{bg} is {ratio:.2f}:1")

    def test_dark_secondary_text_and_controls_have_clear_contrast(self):
        dark = tokens('[data-theme="dark"]')
        for bg in ("bg", "surface", "accent-weak"):
            self.assertGreaterEqual(contrast(dark["text-muted"], dark[bg]), 7)
        self.assertGreaterEqual(contrast(dark["border"], dark["surface"]), 3)

    def test_every_color_token_is_used(self):
        for name in tokens(":root"):
            self.assertIn(f"var(--{name})", CSS, name)

    def test_the_contrast_function_knows_black_on_white(self):
        self.assertAlmostEqual(contrast("#000000", "#FFFFFF"), 21.0, places=1)
        self.assertLess(contrast("#777777", "#888888"), 1.5)

    def test_no_color_is_named_outside_the_token_blocks(self):
        rest = CSS.replace(block(":root"), "").replace(block('[data-theme="dark"]'), "")
        self.assertEqual(HEX.findall(rest), [])
        self.assertNotRegex(rest, r"\brgba?\(|\bhsla?\(")

    def test_every_custom_property_in_use_is_defined(self):
        defined = set(re.findall(r"--([a-z0-9-]+)\s*:", block(":root")))
        used = set(re.findall(r"var\(--([a-z0-9-]+)\)", CSS))
        self.assertEqual(used - defined, set())


class Page(unittest.TestCase):
    def test_local_assets_exist(self):
        refs = re.findall(r'(?:src|href)="([^"#]+?)(?:\?v=[0-9a-f]+)?"', HTML)
        local = [r for r in refs if not r.startswith(("http", "#"))]
        self.assertIn("styles.css", local)
        for ref in local:
            self.assertTrue((ROOT / "site" / ref).exists(), ref)

    def test_nothing_loads_from_another_origin(self):
        self.assertEqual(re.findall(r'<(?:script|link|img)[^>]+(?:src|href)="https?://[^"]+"[^>]*(?:rel="stylesheet"|\.js|\.css)', HTML), [])
        self.assertNotIn("fonts.googleapis", HTML + CSS)
        self.assertNotIn("@import", CSS)

    def test_named_links_point_at_the_source_they_name(self):
        # The Overview's "Senate EPW release" link once took the first status point's source, which became a roll call.
        self.assertIn('ext(o.summary.source.url, "Senate EPW release")', JS)
        self.assertNotRegex(JS, r'status\.points\[\d+\]\.source')

    def test_canonical_url_matches_the_build_setting(self):
        # The interactive tracker lives at tracker.html; Home (written by tools/pages.py) holds the site's own address.
        self.assertIn(f'<link rel="canonical" href="{build.SITE_URL}tracker.html">', HTML)
        home = (ROOT / "site/index.html").read_text(encoding="utf-8")
        self.assertIn(f'<link rel="canonical" href="{build.SITE_URL}">', home)
        self.assertIn(f'<link rel="canonical" href="{build.SITE_URL}agencies.html">', (ROOT / "site/agencies.html").read_text(encoding="utf-8"))

    def test_data_never_reaches_an_html_sink(self):
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(sink, JS, sink)

    def test_outbound_links_are_restricted_to_http(self):
        self.assertIn(r"/^https?:\/\//i.test", JS)

    def test_interface_text_has_no_em_dash(self):
        self.assertNotIn("—", JS)
        self.assertNotIn("—", HTML)

    def test_the_json_ld_date_follows_the_data(self):
        # It sat at 2026-10-02 after an Oct 20 data refresh (Codex, PR 8); build.py now writes it.
        self.assertIn('"dateModified":"' + build.DATA_AS_OF + '"', HTML)

    def test_a_failed_readings_or_news_load_names_that_resource(self):
        # The bill-text failure message once covered every lazy load, so a takes.js failure on the
        # Positions page said "The bill text did not load" and offered the PDF (Codex, PR 8).
        self.assertIn('failure(err, "The outside readings")', JS)
        self.assertIn('failure(err, "The timeline, people and coverage")', JS)
        self.assertNotIn("fill(host, failure(err)));\n    return el(\"section\", { class: \"block\", \"aria-labelledby\": \"h-disputes\" }", JS)

    def test_a_concerned_reading_is_not_counted_as_opposition(self):
        # NRDC's "concerns" take sat in "Opponents read it as" and counted as "against" (Codex, PR 8).
        self.assertIn('["against", "Critics"]', JS)
        self.assertIn('x === "concerns"', JS)
        self.assertIn('el("span", { class: "stance stance-" + t.stance }, T.stances[t.stance])', JS)

    def test_the_positions_page_runs_readings_letters_then_estimates(self):
        order = [JS.index(s, JS.index("function renderPositions()")) for s in ("disputesBlock(),", '"h-letters"', "estimatesBlock(),", '"h-issues"', '"h-sectors"')]
        self.assertEqual(order, sorted(order))
        self.assertIn('"None found yet."', JS)

    def test_votes_and_estimates_headings_name_the_category_only(self):
        # Headings carry no direction of change; whether a figure rises or falls is in the publisher's sentence.
        self.assertIn('el("h1", null, "Votes")', JS)
        self.assertIn('el("h2", { id: "h-house" }, "House: what members said before the vote")', JS)
        self.assertIn('el("h2", { id: "h-votes" }, "Senate roll calls")', JS)
        self.assertIn('el("h2", { id: "h-estimates" }, "Published estimates")', JS)
        news = json.loads((ROOT / "site/data/news.json").read_text(encoding="utf-8"))
        for m in news["estimates"]["metrics"]:
            self.assertNotRegex(m["title"].lower(), r"\b(cut|cuts|lower|higher|saving|savings|reduc\w*|increas\w*|gain\w*|loss\w*|faster|slower|benefit\w*|harm\w*)\b", m)

    def test_the_overview_cards_link_to_routes_the_router_lands_on(self):
        self.assertIn('card("#/votes", "House passage"', JS)
        self.assertIn('card("#/votes/senate", "Senate votes"', JS)
        self.assertIn('else if (tab === "votes") { nodes = renderVotes(); keepScroll = parts[1] === "senate"; }', JS)
        self.assertIn('tab === "votes" && parts[1] === "senate" && location.hash !== lastPath', JS)
        self.assertIn('card("#/positions/estimates"', JS)
        self.assertIn('id: "h-estimates"', JS)
        self.assertIn('parts[1] === "estimates" && location.hash !== lastPath', JS)
        # The old Debate link still lands on the votes.
        self.assertIn('tab === "positions" && parts[1] === "votes") { location.replace("#/votes")', JS)

    def test_votes_sit_in_the_bill_group_and_have_a_text_edition(self):
        index = (ROOT / "site/tracker.html").read_text(encoding="utf-8")
        self.assertIn('["amendments","Amendments"],["votes","Votes"],["compare","Compare bills"]', index)
        self.assertNotIn("votesBlock", JS)
        votes = (ROOT / "site/votes.html").read_text(encoding="utf-8")
        self.assertIn('<link rel="canonical" href="https://pranava0x0.github.io/permittingreform/votes.html">', votes)
        self.assertIn("votes.html", (ROOT / "site/sitemap.xml").read_text(encoding="utf-8"))
        self.assertIn("votes.html", (ROOT / "site/llms.txt").read_text(encoding="utf-8"))

    def test_a_vote_is_shown_beside_a_stated_position_and_never_recolored(self):
        css = (ROOT / "site/styles.css").read_text(encoding="utf-8")
        for cls in ("vote-party", "vote-stated", "vote-names", "estimate"):
            rules = [line for line in css.splitlines() if "." + cls in line]
            self.assertTrue(rules, cls)
            for rule in rules:
                self.assertNotRegex(rule, r"(?<![-\w])color:|background", rule)

    def test_the_sector_table_links_to_people_routes_the_router_reads(self):
        self.assertIn('"#/people/" + (rows[k].inside ? "inside" : "outside") + "/" + c[0] + "/" + k', JS)
        self.assertIn('pplSide = parts[1] === "outside" ? "outside" : "inside";', JS)
        self.assertIn('pplSector = SECTORS[parts[3]] ? parts[3] : "all";', JS)
        self.assertIn('(pplSector === "all" || sectorKey(p) === pplSector)', JS)

    def test_letters_and_stance_chips_follow_their_filters(self):
        self.assertIn('it.letter && it.date >= D.meta.released', JS)
        self.assertIn('pool.filter((p) => pplSector === "all" || sectorKey(p) === pplSector)', JS)
        self.assertIn('l.at_least ? num(l.signer_count) + "+ signers"', JS)

    def test_issue_voices_start_at_the_bill_release(self):
        """A statement about an earlier bill shares topics with the current one; the Positions page must not count it."""
        self.assertIn('it.date >= D.meta.released && POSITION_SIDES.some', JS)

    def test_the_bill_text_loader_caches_its_promise(self):
        self.assertIn("if (!billPromise)", JS)


    def test_crawlers_can_find_every_text_endpoint(self):
        # The sitemap listed only the two HTML pages; the per-section Markdown and the
        # llms files were reachable only through llms.txt (2026-10-22).
        sitemap = (ROOT / "site/sitemap.xml").read_text(encoding="utf-8")
        listed = set(re.findall(r"<loc>[^<]*/permittingreform/([^<]*)</loc>", sitemap))
        sections = {f"sections/{f.name}" for f in (ROOT / "site/sections").glob("*.md")}
        self.assertTrue(sections)
        self.assertLessEqual(sections | {"llms.txt", "llms-full.txt", "reading.html"}, listed)

    def test_the_disputes_reach_the_agent_text(self):
        full = (ROOT / "site/llms-full.txt").read_text(encoding="utf-8")
        self.assertIn("## Contested provisions", full)
        self.assertIn("- Critics: **", full)
        self.assertIn("Contested provisions", (ROOT / "site/llms.txt").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()


class GeneratedPages(unittest.TestCase):
    def test_an_agency_with_nothing_ahead_is_not_given_a_past_next_date(self):
        # The Pages workflow rebuilds daily with SITE_TODAY. From 2027-06-02 NRC's one deadline (2027-06-01) is past;
        # the By agency row then read "1 deadline, next Jun 1, 2027", a date already gone, because the row fell back to
        # the first deadline of any status.
        import datetime as dt
        import pages
        today = dt.date(2027, 6, 2)
        html = pages.agencies_page(pages.load(today), today)
        rows = re.findall(r'<li class="row arow (s-\w+)">.*?<span class="n">(.*?)</span>', html)
        self.assertTrue(rows)
        for status, text in rows:
            m = re.search(r'next <time datetime="([\d-]+)"', text)
            if m:
                self.assertGreaterEqual(dt.date.fromisoformat(m.group(1)), today, text)
        nrc = re.search(r'<span class="an">NRC</span>.*?<span class="n">(.*?)</span>', html).group(1)
        self.assertIn("last due", nrc)

    def test_the_theme_button_is_hidden_when_script_does_not_run(self):
        # Without script the generated pages (readable with no JS) showed a "Dark theme" button that did nothing.
        # The head script always sets data-theme, so its absence means no script ran.
        import pages
        shell = (ROOT / "site/shell.css").read_text(encoding="utf-8")
        self.assertIn('setAttribute("data-theme"', pages.THEME_SCRIPT)
        self.assertRegex(shell, r"html:not\(\[data-theme\]\) \[data-theme-toggle\] \{ display: none; \}")
        for rel in ("index.html", "agencies.html", "law.html", "history.html", "tracker.html"):
            self.assertIn("data-theme-toggle", (ROOT / "site" / rel).read_text(encoding="utf-8"), rel)
