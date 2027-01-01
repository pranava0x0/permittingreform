#!/usr/bin/env python3
"""The generated pages: Home, Agencies (the deadline calendar and one page per agency), The law (its landing page
and one page per section), History, and the shared header that the earlier single page (site/tracker.html) sits under. tools/build.py calls write(); run alone, this
module rebuilds only these pages from data/agencies.json and data/projects/summary.json.

  python3 tools/pages.py

Every page is static HTML with a status worked out on the build day (tools/build.py BUILD_DAY; the Pages
workflow rebuilds daily). Styles: site/shell.css (tokens, header, bottom bar) and site/signal.css (page parts).
"""
from __future__ import annotations

import collections
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agencies  # noqa: E402
import federal_projects  # noqa: E402
import project_list  # noqa: E402
import s5848  # noqa: E402
import section_details  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
PROJECTS = ROOT / "data/projects/summary.json"
TIMELINE = ROOT / "data/timeline.json"
OVERVIEW = ROOT / "data/overview.json"
DRAFT = ROOT / "data/bill/sections.json"
PASSED = ROOT / "data/bill/passed_sections.json"
TAKES = ROOT / "data/takes.json"
DIFF = ROOT / "data/bill/substitute_diff.json"
APP_JS = SITE / "app.js"
LAW = "law.html"  # the law's landing page
APP = "tracker.html"  # the earlier single page; its #/<route> views live on behind the redirects
HISTORY = "history.html"
HISTORY_FROM = "2026-09-30"  # the bill's release: History lists the milestones from here on
SOON_DAYS = 30
HOME_ROWS = 2  # after the hero's own deadline
LATEST_ROWS = 3
OPEN_GROUPS = 2  # date groups open on the Agencies page
OPEN_ACTIONS = 4  # a section with no deadline shows this many undated actions without a tap
STRIP_FROM, STRIP_TO = (2026, 12), (2028, 12)
MONTHS = agencies.MONTHS
SITE_NAME = "Permitting Reform"
ICONS = {
    "Home": '<path d="M4 11l8-7 8 7v9h-5v-6h-6v6H4z"/>',
    "Agencies": '<path d="M3 9l9-5 9 5M5 10v8M10 10v8M14 10v8M19 10v8M3 20h18"/>',
    "Projects": '<path d="M4 6h3M10 6h10M4 12h3M10 12h10M4 18h3M10 18h10"/>',
    "The law": '<path d="M7 3h8l4 4v14H7zM15 3v4h4M10 12h6M10 16h6"/>',
}
PROJECTS_PAGE = "projects.html"
# Destinations in the bar. States joins when its page exists.
NAV = (("index.html", "Home"), ("agencies.html", "Agencies"), (PROJECTS_PAGE, "Projects"), (LAW, "The law"))
STATUS_WORD = {"ok": "Met", "soon": "Due soon", "late": "Late", "idle": "Not due"}
# A route the old single page served that now has a page of its own. Every other route stays in The law.
# A bare old route (#/<route>, nothing after it) whose view has a page of its own now. Every other route opens the
# same view in tracker.html, except the deep routes redirect() names (agencies, implementation and bill sections).
MOVED = {"deadlines": "agencies.html", "agencies": "agencies.html#by-agency", "overview": LAW, "bill": LAW,
         "implementation": LAW, "timeline": HISTORY}
SMALL = re.compile(r"(?<=\s)(Of|And|The|For|In|To|From)\b")
SEC = "law/{n}.html"  # one page per section of the signed text

e = lambda s: html.escape(str(s), quote=True)  # noqa: E731
CURRENT, YEAR = ' aria-current="page"', ' class="yr"'


# ---------------------------------------------------------------- dates

def fmt(d: dt.date, long: bool = True) -> str:
    m = MONTHS[d.month - 1]
    return f"{m if long else m[:3]} {d.day}, {d.year}"


def span_days(n: int) -> str:
    n = abs(n)
    return f"{n / 365:.1f} years" if n >= 365 else f"{n} day" + ("" if n == 1 else "s")


def rel(d: dt.date, today: dt.date) -> str:
    n = (d - today).days
    if n in (0, 1, -1):
        return ("today", "tomorrow", "yesterday")[n]
    return f"in {span_days(n)}" if n > 0 else f"{span_days(n)} ago"


def rel_tag(d: dt.date, today: dt.date) -> str:
    """How far off, as of the build day. site/shell.js works it out again on the reader's day from data-rel."""
    return f'<span class="rel" data-rel="{d.isoformat()}">{rel(d, today)}</span>'


def time_tag(d: dt.date, long: bool = True) -> str:
    return f'<time datetime="{d.isoformat()}">{fmt(d, long)}</time>'


def cal(d: dt.date) -> str:
    return f'<time datetime="{d.isoformat()}">{fmt(d, False)}</time>'


# ---------------------------------------------------------------- data

def due_of(a: dict) -> str | None:
    """The day an action is due: counted from enactment, or a calendar date in the text (as the law's Deadlines view reads it)."""
    c = a.get("clock") or {}
    return a.get("due") or (c.get("date") if c.get("type") == "date" else None)


def lead_order(actions: list[dict]) -> list[str]:
    """The agencies a section's text names to lead its actions, the one with the most actions first."""
    n = collections.Counter(x["agency"] for a in actions for x in a["lead"])
    return [k for k, _ in sorted(n.items(), key=lambda kv: -kv[1])]


def load(today: dt.date, doc: dict | None = None) -> dict:
    """Deadlines with a status on `today`, the registry, the agencies that lead an action, the dates for States."""
    if doc is None:
        errors: list[str] = []
        doc = agencies.build(errors)
        if errors or doc is None:
            raise SystemExit("pages: agencies.build failed: " + "; ".join(errors[:3]))
    reg = doc["registry"]
    done = {k for k, v in doc["implementation"].get("status", {}).items() if v.get("status") == "done"}
    deadlines, state_dates = [], []
    for s in doc["sections"]:
        for d in s.get("state_dates", []):
            state_dates.append({**d, "section": s["section"], "heading": s["heading"], "day": dt.date.fromisoformat(d["on"])})
        for a in s["actions"]:
            due = due_of(a)
            if not due:
                continue
            leads: list[str] = []
            for x in a["lead"]:
                key = reg[x["agency"]].get("parent", x["agency"])
                if key not in leads:
                    leads.append(key)
            d = dt.date.fromisoformat(due)
            left = (d - today).days
            status = "ok" if a["id"] in done else "late" if left < 0 else "soon" if left <= SOON_DAYS else "idle"
            deadlines.append({"id": a["id"], "section": s["section"], "title": a["title"], "action": a["action"],
                              "due": d, "leads": leads, "status": status})
    if not deadlines:
        raise SystemExit("pages: no action has a due date; check data/implementation.json enacted")
    dated = {d["id"]: d for d in deadlines}
    sections = [{"n": s["section"], "heading": s["heading"], "title": s.get("title", ""), "none": s.get("none"),
                 "leads": lead_order(s["actions"]),
                 "dated": sorted((dated[a["id"]] for a in s["actions"] if a["id"] in dated), key=lambda x: (x["due"], x["id"])),
                 "other": [a for a in s["actions"] if a["id"] not in dated]} for s in doc["sections"]]
    deadlines.sort(key=lambda x: (x["due"], x["id"]))
    state_dates.sort(key=lambda x: x["day"])
    # A page for every agency (or parent) that leads a dated deadline. Any other agency, and a role ("Every agency",
    # "The lead agency"), keeps its full view in The law, where its old address still lands.
    lead_keys = sorted({k for d in deadlines for k in d["leads"] if reg[k].get("kind") != "role"})
    return {"sections": sections, "deadlines": deadlines, "registry": reg, "index": doc["index"], "lead_keys": lead_keys,
            "state_dates": state_dates, "enacted": doc["implementation"]["enacted"]["date"]}


def counts(deadlines: list[dict]) -> collections.Counter:
    return collections.Counter(d["status"] for d in deadlines)


def project_summary() -> dict:
    s = json.loads(PROJECTS.read_text(encoding="utf-8"))
    for key in ("projects", "projects open", "projects open by status", "law clock results", "as_of"):
        if key not in s:
            raise SystemExit(f"pages: data/projects/summary.json has no {key!r}; run make projects")
    return s


def law_routes(js: str | None = None) -> list[str]:
    """The routes the law's router knows: the keys of TITLES in site/app.js."""
    js = js if js is not None else APP_JS.read_text(encoding="utf-8")
    m = re.search(r"const TITLES = \{([^}]*)\}", js)
    if not m:
        raise SystemExit("pages: no TITLES in site/app.js")
    return re.findall(r"(\w+):", m[1])


def redirect_script(pages: list[str], sections: list[str], draft: dict[str, str]) -> str:
    """Runs before first paint on Home and on The law: an old #/<route> address (the single page answered them at
    index.html and then at law.html) goes to the page that holds its view now.

    agencies/<key> opens the agency's page; implementation/<n> the signed section's page; bill/sec/<n> (a section of
    the September 30 draft, with no passage anchor after it) the signed section that carries that provision, through
    the same draft map the section pages link back with. A bare route in MOVED opens its page. Anything else opens
    the same view in tracker.html, so a deep link keeps its whole address."""
    data = ",".join(f"{k}={json.dumps(v, separators=(',', ':'))}" for k, v in
                    (("M", MOVED), ("A", pages), ("S", sections), ("D", draft), ("T", APP)))
    return ("<script>/* Old addresses: #/<route> */(function(){var h=location.hash;if(h.indexOf(\"#/\")!==0)return;"
            "var p=h.slice(2).split(\"/\")," + data + ",o=function(m,k){return Object.prototype.hasOwnProperty.call(m,k)},"
            "ag=function(k){return A.indexOf(k)>=0?\"agencies/\"+k+\".html\":T+\"#/agencies/\"+k},go;"
            "if(p[0]===\"agencies\"&&p[1])go=ag(p[1]);"
            "else if(p[0]===\"implementation\"&&p[1])go=/^\\d+$/.test(p[1])?(S.indexOf(p[1])>=0?\"law/\"+p[1]+\".html\":T+h):ag(p[1]);"
            "else if(p[0]===\"bill\"&&p[1]===\"sec\"&&p.length===3&&o(D,p[2]))go=\"law/\"+D[p[2]]+\".html\";"
            "else if(p.length===1&&o(M,p[0]))go=M[p[0]];"
            "else go=T+h;location.replace(go)})();</script>\n")


# ---------------------------------------------------------------- shell

THEME_SCRIPT = ('<script>(function(){var t=null;try{t=sessionStorage.getItem("pr-theme")}catch(x){}'
                'if(t!=="dark"&&t!=="light")t=matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light";'
                'document.documentElement.setAttribute("data-theme",t)})();</script>\n')


def header(current: str, up: str = "") -> str:
    """The shared header. On phones the nav is a bar fixed to the bottom; from 768px it sits in the header."""
    links = "".join(
        f'<a href="{up}{href}"{CURRENT if name == current else ""}>'
        f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>'
        f"<span>{name}</span></a>" for href, name in NAV)
    return (f'<header class="sh-top"><a class="sh-brand" href="{up}index.html"><span class="sh-mark" aria-hidden="true"></span>'
            f'<span class="sh-name">{SITE_NAME}</span><span class="sh-sub">H.R. 2347</span></a>'
            f'<nav class="sh-nav" aria-label="Sections">{links}</nav>'
            f'<details class="sh-more"><summary>More</summary><div class="sh-menu">'
            f'<a href="{up}{HISTORY}">History</a><a href="{up}{APP}#/method">Method</a>'
            f'<button type="button" id="theme-toggle" data-theme-toggle>Dark theme</button></div></details></header>')


def page(*, site_url: str, path: str, title: str, description: str, body: str, current: str, body_class: str, as_of: str,
         sources: list[str], v: dict[str, str], head_extra: str = "", script: str = "") -> str:
    up = "../" * path.count("/")
    url = site_url + ("" if path == "index.html" else path)
    foot = " · ".join(sources + [f"Updated {fmt(dt.date.fromisoformat(as_of))}"])
    return f"""<!doctype html>
<html lang="en" class="signal">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
{head_extra}<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_NAME}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{url}">
<meta name="color-scheme" content="light dark">
{THEME_SCRIPT}<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="{up}shell.css?v={v['shell.css']}">
<link rel="stylesheet" href="{up}signal.css?v={v['signal.css']}">
</head>
<body class="p-{body_class}">
<a class="sh-skip" href="#main">Skip to content</a>
{header(current, up)}
<main id="main">
{body}
</main>
<footer class="sh-foot"><p>{foot}</p></footer>
<script src="{up}shell.js?v={v['shell.js']}"></script>
{f'<script src="{up}{script}?v={v[script]}"></script>' + chr(10) if script else ""}
</body>
</html>
"""


# ---------------------------------------------------------------- parts

def who(d: dict, reg: dict) -> str:
    return ", ".join(reg[k]["short"] for k in d["leads"])


def pill(d: dict) -> str:
    """The status word, except "Not due": the date and how far off it is already say that."""
    return "" if d["status"] == "idle" else f'<span class="st">{STATUS_WORD[d["status"]]}</span>'


def deadline_row(d: dict, reg: dict, today: dt.date, up: str = "", page_of: str = "") -> str:
    """Two lines, all of it one link: the action, then the date, how far off and the agency (left out on that
    agency's own page, `page_of`, unless another agency shares the deadline)."""
    lead = "" if d["leads"] == [page_of] else f'<span class="who">{e(who(d, reg))}</span>'
    return (f'<li class="row drow s-{d["status"]}" id="d-{e(d["id"])}">'
            f'<a class="rl" href="{up}{SEC.format(n=e(d["section"]))}#d-{e(d["id"])}"><span class="act">{e(d["title"])}</span>'
            f'<span class="meta"><span class="when">{cal(d["due"])} {rel_tag(d["due"], today)}</span>{lead}</span></a>'
            f'{pill(d)}</li>')


def block_head(hid: str, title: str, href: str, link: str) -> str:
    """A section heading with its "see all" link on the same line."""
    return f'<div class="bh"><h2 id="{hid}">{title}</h2><a class="all" href="{href}">{link}</a></div>'


def strip(deadlines: list[dict]) -> str:
    """One column a month from the month of signing to December 2028, one dot a deadline."""
    by_month: dict[tuple[int, int], list[dict]] = collections.defaultdict(list)
    for d in deadlines:
        by_month[(d["due"].year, d["due"].month)].append(d)
    cols = []
    y, m = STRIP_FROM
    while (y, m) <= STRIP_TO:
        marks = "".join(f'<i class="s-{d["status"]}"></i>' for d in by_month.get((y, m), []))
        cols.append(f'<li{YEAR if m == 1 else ""}><span class="stack">{marks}</span><span class="ml">{MONTHS[m - 1][0]}</span></li>')
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    later = [d for d in deadlines if (d["due"].year, d["due"].month) > STRIP_TO]
    label = "; ".join(f"{MONTHS[k[1] - 1]} {k[0]}: {len(v)}" for k, v in sorted(by_month.items()))
    tail = f'<p class="strip-tail">{len(later)} more by {later[-1]["due"].year}</p>' if later else ""
    return (f'<figure class="strip-fig"><ol class="strip" role="img" aria-label="Deadlines each month. {e(label)}">{"".join(cols)}</ol>'
            f'<figcaption><span class="axis"><span>Dec 2026</span><span>2027</span><span>2028</span></span>{tail}</figcaption></figure>')


def tally(deadlines: list[dict], today: dt.date) -> str:
    """The count line under the hero. Met is counted against deadlines that have come due, never against all of them."""
    due = [d for d in deadlines if d["status"] == "ok" or d["due"] < today]
    n = f'{len(deadlines)} deadlines in the law'
    if not due:
        return f"{n} · 0 due yet"
    return f'{n} · {sum(d["status"] == "ok" for d in due)} of {len(due)} due so far met'


def latest(today: dt.date, path: Path | None = None) -> list[dict]:
    """The newest timeline events dated on or before `today`, newest first (a later entry in the file wins a tie)."""
    events = json.loads((path or TIMELINE).read_text(encoding="utf-8"))["events"]
    past = [(x["date"], i, x) for i, x in enumerate(events) if x["date"] <= today.isoformat()]
    if not past:
        raise SystemExit("pages: data/timeline.json has no event on or before the build day")
    return [x for _, _, x in sorted(past, key=lambda r: r[:2], reverse=True)[:LATEST_ROWS]]


def latest_rows(events: list[dict]) -> str:
    out = []
    for x in events:
        d = dt.date.fromisoformat(x["date"])
        out.append(f'<li class="nrow"><time datetime="{x["date"]}">{MONTHS[d.month - 1][:3]} {d.day}</time>'
                   f'<a class="act" href="{APP}#/timeline/{x["date"][:7]}/{e(x["id"])}">{e(x["title"])}</a></li>')
    return "".join(out)


def state_rows(data: dict, today: dt.date, up: str = "") -> str:
    return "".join(
        f'<li class="row drow srow"><a class="rl" href="{up}{SEC.format(n=e(x["section"]))}"><span class="act">{e(x["what"])}</span>'
        f'<span class="meta"><span class="when">{cal(x["day"])} {rel_tag(x["day"], today)}</span><span class="who">Sec. {e(x["section"])}</span></span></a></li>'
        for x in data["state_dates"])


# ---------------------------------------------------------------- pages

def home(data: dict, proj: dict, today: dt.date, news: list[dict], late_steps: int = 0) -> str:
    ds, reg = data["deadlines"], data["registry"]
    c = counts(ds)
    ahead = [d for d in ds if d["status"] != "ok" and d["due"] >= today]
    if ahead:
        day = ahead[0]["due"]
        first = [d for d in ahead if d["due"] == day]
        what = (f'<a href="agencies.html#d-{e(first[0]["id"])}">{e(first[0]["title"])}</a>, {e(who(first[0], reg))}' if len(first) == 1
                else f'<a href="agencies.html#g-{day.isoformat()}">{len(first)} deadlines</a> that day')
        head = f'<h1>Due {cal(day)}, {rel_tag(day, today)}</h1>\n<p class="lede">{what}</p>'
        after = [d for d in ahead if d["due"] > day][:HOME_ROWS]
    else:
        head, after = '<h1>No deadline ahead</h1>', []
    late = (f'<section class="tiles" aria-label="Late"><a class="tile s-late" href="agencies.html"><b>{c["late"]}</b><span>late</span></a></section>\n'
            if c["late"] else "")
    coming = (f'<section class="block b-coming" aria-labelledby="h-coming">'
              f'{block_head("h-coming", "After that" if after else "Deadlines", "agencies.html", "All deadlines")}'
              + (f'<ol class="rows">{"".join(deadline_row(d, reg, today) for d in after)}</ol>' if after else "") + "</section>")
    by = proj["projects open by status"]
    law = proj["law clock results"]
    clock_tiles = "".join(f'<div class="tile s-{k}"><b>{law.get("law_2023:" + r, 0)}</b><span>{w}</span></div>'
                          for k, r, w in (("ok", "met", "met"), ("late", "missed", "missed"), ("late", "overdue", "overdue"), ("idle", "running", "running")))
    return f"""<section class="hero"><div class="hero-in">{head}</div>{strip(ds)}</section>
<p class="tally">{tally(ds, today)}</p>
{late}{coming}
<section class="block b-latest" aria-labelledby="h-latest">{block_head("h-latest", "Latest", HISTORY, "History")}
<ol class="rows">{latest_rows(news)}</ol></section>
<section class="block b-projects" aria-labelledby="h-proj">{block_head("h-proj", "Projects in review", PROJECTS_PAGE, "All projects")}
<div class="tiles t-proj"><a class="tile" href="{PROJECTS_PAGE}"><b>{proj["projects open"]}</b><span>open</span></a>
<a class="tile" href="{PROJECTS_PAGE}?status=late"><b>{late_steps}</b><span>step overdue</span></a>
<a class="tile s-idle" href="{PROJECTS_PAGE}?status=paused"><b>{by.get("Paused", 0)}</b><span>paused</span></a></div>
<h3 class="sub">Reviews held to the 2023 time limits</h3>
<div class="tiles t-clock">{clock_tiles}</div></section>"""


def agencies_page(data: dict, today: dt.date) -> str:
    ds, reg = data["deadlines"], data["registry"]
    groups: dict[dt.date, list[dict]] = collections.defaultdict(list)
    for d in ds:
        groups[d["due"]].append(d)
    first_open = next((i for i, (due, _) in enumerate(sorted(groups.items())) if due >= today), 0)
    by_date = []
    for i, (due, g) in enumerate(sorted(groups.items())):
        n = len(g)
        by_date.append(
            f'<details class="dgroup"{" open" if first_open <= i < first_open + OPEN_GROUPS else ""} id="g-{due.isoformat()}"><summary>'
            f'<span class="gd">{time_tag(due)}</span>{rel_tag(due, today)}'
            f'<span class="n">{n}<span class="vh"> deadline{"" if n == 1 else "s"}</span></span></summary>'
            f'<ol class="rows">{"".join(deadline_row(d, reg, today) for d in g)}</ol></details>')
    per: dict[str, list[dict]] = collections.defaultdict(list)
    for d in ds:
        for k in d["leads"]:
            per[k].append(d)
    by_agency = []
    for k, g in sorted(per.items(), key=lambda kv: (-len(kv[1]), reg[kv[0]]["short"])):
        # Once every deadline is met or past, there is no "next": the row names the last one and takes the colour of
        # the worst status (a late deadline outranks a met one).
        ahead = [d for d in g if d["status"] != "ok" and d["due"] >= today]
        if ahead:
            lead, when = ahead[0]["status"], f'next {time_tag(ahead[0]["due"], False)}'
        else:
            lead, when = ("late" if any(d["status"] == "late" for d in g) else "ok"), f'last due {time_tag(g[-1]["due"], False)}'
        n = len(g)
        tag = f'a href="agencies/{e(k)}.html"' if k in data["lead_keys"] else "div"
        by_agency.append(
            f'<li class="row arow s-{lead}"><{tag}>'
            f'<span class="an">{e(reg[k]["short"])}</span><span class="af">{e(reg[k]["name"])}</span>'
            f'<span class="n">{n} deadline{"" if n == 1 else "s"}, {when}</span></{tag.split()[0]}></li>')
    # Below 1100px the by-agency list is hidden, so its pages sit one tap away as links under the heading.
    chips = "".join(f'<a href="agencies/{e(k)}.html">{e(reg[k]["short"])}</a>'
                    for k in sorted(data["lead_keys"], key=lambda k: (-len(per[k]), reg[k]["short"])))
    return f"""<section class="phead"><h1>Agency deadlines</h1></section>
<nav class="chips" aria-label="Agencies">{chips}<a href="{APP}#/agencies">Every agency</a><a href="{LAW}">By section</a></nav>
<section class="block by-date" id="by-date" aria-label="By date">
{strip(ds)}
<div class="groups">{"".join(by_date)}</div>
<details class="dgroup sgroup" id="states"><summary><span class="gd">Dates for States</span><span class="n">{len(data["state_dates"])}</span></summary>
<ol class="rows">{state_rows(data, today)}</ol></details></section>
<section class="block by-agency" id="by-agency" aria-label="By agency">
<ol class="rows">{"".join(by_agency)}</ol>
<a class="all" href="{APP}#/agencies">Every agency and action</a></section>"""


def agency_page(k: str, data: dict, today: dt.date) -> str:
    reg, ds = data["registry"], data["deadlines"]
    mine = [d for d in ds if k in d["leads"]]
    ahead = [d for d in mine if d["status"] != "ok" and d["due"] >= today]
    n_lead = len(data["index"][k]["lead"])
    parts = [f'<p class="crumb"><a href="../agencies.html#by-agency">Agencies</a></p>',
             f'<section class="phead"><h1>{e(reg[k]["name"])}</h1></section>']
    if ahead:
        nx = ahead[0]
        parts.append(f'<section class="nextcard"><h2>{e(nx["title"])}</h2>'
                     f'<p class="nc-when">Due {time_tag(nx["due"])} {rel_tag(nx["due"], today)} <a href="../{SEC.format(n=e(nx["section"]))}#d-{e(nx["id"])}">Sec. {e(nx["section"])}</a></p></section>')
    rest = [d for d in mine if not ahead or d is not ahead[0]]
    if rest:
        parts.append(f'<section class="block" aria-labelledby="h-more"><h2 id="h-more">{"More deadlines" if ahead else "Deadlines"}</h2>'
                     f'<ol class="rows">{"".join(deadline_row(d, reg, today, "../", k) for d in rest)}</ol></section>')
    parts.append(f'<a class="all" href="../{APP}#/agencies/{e(k)}">All {n_lead} action{"" if n_lead == 1 else "s"}</a>')
    return "\n".join(parts)


def section_extras(errors: list[str] | None = None) -> dict:
    """What a section page shows beside its obligations, all read against the signed text: S. 5848's changes, the
    first page in the signed PDF, and the September 30 draft's number for the same provision (where the summaries,
    quoted passages and outside readings still live). The draft was renumbered on the way to the signed text
    (draft 2243 is signed 2242; draft 2115 is signed 2118), so the number comes from the section-by-section
    comparison in substitute_diff.json, whose numbering a test holds to the signed text. A section with no draft
    counterpart is absent from the map. `details` holds the folds tools/section_details.py describes."""
    errs: list[str] = [] if errors is None else errors
    bill = s5848.build(errs)
    if errs or bill is None:
        raise SystemExit("pages: s5848.build failed: " + "; ".join(errs[:3]))
    passed = json.loads(PASSED.read_text(encoding="utf-8"))["sections"]
    takes = collections.Counter(n for x in json.loads(TAKES.read_text(encoding="utf-8"))["takes"] for n in x["sections"])
    details = section_details.load(errs)
    if errs:
        raise SystemExit("pages: section_details.load failed: " + "; ".join(errs[:3]))
    changes: dict[str, list[dict]] = collections.defaultdict(list)
    for c in bill["changes"]:
        for n in c["sections"]:
            changes[n].append(c)
    return {"s5848": changes, "s5848_verb": bill["verb"], "s5848_status": bill["status_text"], "takes": takes, "details": details,
            "page": {s["number"]: s["page_start"] for s in passed},
            "division": {s["number"]: (s["division"], s["division_heading"]) for s in passed},
            "draft": {r["new"]["n"]: r["old"]["n"] for r in json.loads(DIFF.read_text(encoding="utf-8"))["rows"]
                      if r.get("old") and r.get("new")},
            "draft_route": {r["old"]["n"]: r["new"]["n"] for r in json.loads(DIFF.read_text(encoding="utf-8"))["rows"]
                            if r.get("old") and r.get("new")}}


def action_row(a: dict, reg: dict) -> str:
    lead = ", ".join(dict.fromkeys(reg[x["agency"]]["short"] for x in a["lead"]))
    when = f'<span class="oclock">{e(a["deadline"])}</span>' if a.get("deadline") else ""
    return f'<li class="orow" id="d-{e(a["id"])}"><span class="who">{e(lead)}</span><span class="otext">{e(a["action"])}</span>{when}</li>'


def section_page(i: int, data: dict, extra: dict, today: dt.date) -> str:
    secs, reg = data["sections"], data["registry"]
    s = secs[i]
    n = s["n"]
    det = extra["details"][n]
    parts = [f'<p class="crumb"><a href="../{LAW}">The law</a></p>',
             f'<section class="phead"><h1>Sec. {e(n)}. {e(s["heading"])}</h1>{section_details.lede(det)}</section>']
    if s["dated"]:
        parts.append(f'<section class="block" aria-label="Deadlines"><ol class="rows">{"".join(dated_row(d, reg, today) for d in s["dated"])}</ol></section>')
    if s["other"]:
        k = len(s["other"])
        label = f'{k} {"more " if s["dated"] else ""}action{"" if k == 1 else "s"} with no calendar date'
        parts.append(f'<details class="dgroup ogroup"{"" if s["dated"] or k > OPEN_ACTIONS else " open"}><summary><span class="gd">{label}</span></summary>'
                     f'<ol class="orows">{"".join(action_row(a, reg) for a in s["other"])}</ol></details>')
    if not s["dated"] and not s["other"]:
        parts.append(f'<p class="empty">{e(s["none"] or "This section orders no agency to act.")}</p>')
    for c in extra["s5848"].get(n, []):
        parts.append(f'<section class="note"><h2>S. 5848 {e(extra["s5848_verb"])} this section</h2><p>{e(c["note"])}</p></section>')
    parts.append(section_details.folds(det, APP, n))
    links = [f'<a href="../passed.pdf#page={extra["page"][n]}">Signed text, page {extra["page"][n]}</a>']
    old = extra["draft"].get(n)
    if old:
        k = extra["takes"].get(old, 0)
        was = "" if old == n else f" (Sec. {old} there)"
        links.append(f'<a href="../{APP}#/bill/sec/{e(old)}">September 30 draft{was}'
                     + (f': {k} outside reading{"" if k == 1 else "s"}' if k else "") + "</a>")
    parts.append(f'<nav class="chips" aria-label="Read more">{"".join(links)}</nav>')
    step = "".join(f'<a href="{e(secs[j]["n"])}.html" rel="{r}"><span class="vh">{w}: </span>Sec. {e(secs[j]["n"])}</a>'
                   for j, r, w in ((i - 1, "prev", "Previous"), (i + 1, "next", "Next")) if 0 <= j < len(secs))
    parts.append(f'<nav class="chips step" aria-label="Sections">{step}</nav>')
    return "\n".join(parts)


def dated_row(d: dict, reg: dict, today: dt.date) -> str:
    """A deadline on its own section's page: the full action, since this is the page a deadline row opens."""
    return (f'<li class="row drow s-{d["status"]}" id="d-{e(d["id"])}">'
            f'<div class="rl"><span class="act">{e(d["title"])}</span>'
            f'<span class="meta"><span class="when">{cal(d["due"])} {rel_tag(d["due"], today)}</span><span class="who">{e(who(d, reg))}</span></span>'
            f'<span class="otext">{e(d["action"])}</span></div>{pill(d)}</li>')


def plain(words: str) -> str:
    """An all-caps heading from the text in title case, short words lower ("Act of 1969", not "Act Of 1969")."""
    return SMALL.sub(lambda w: w[0].lower(), words.title())


def section_index(data: dict, today: dt.date, divisions: dict[str, tuple[str, str]] | None = None) -> str:
    """The law's titles, each a fold listing its sections with the agencies the text names to lead them, their
    deadline count and the next date still ahead.
    With `divisions` (section -> division and its heading), each division opens with its own heading, since titles
    restart at I in each one."""
    groups: dict[tuple[str, str], list[dict]] = {}
    for s in data["sections"]:
        div = (divisions or {}).get(s["n"], ("", ""))
        groups.setdefault((div, s["title"]), []).append(s)
    out, last = [], None
    for (div, title), secs in groups.items():
        if div[0] and div != last:
            m = re.match(r"DIVISION (\S+)", div[0])
            name = plain(re.sub(r"^COMMITTEE ON ", "", div[1]))
            out.append(f'<h2 class="div-h">{e(name)} (Division {m[1] if m else e(div[0])})</h2>')
        last = div
        nd = sum(len(s["dated"]) for s in secs)
        rows = []
        for s in secs:
            k = len(s["dated"])
            n_act = k + len(s["other"])
            ahead = [d["due"] for d in s["dated"] if d["status"] != "ok" and d["due"] >= today]
            tail = (f'{k} deadline{"" if k == 1 else "s"}' + (f', next {cal(min(ahead))}' if ahead else "") if k
                    else f'{n_act} action{"" if n_act == 1 else "s"}' if n_act else "")
            tail = " · ".join(filter(None, [", ".join(e(data["registry"][a]["short"]) for a in s.get("leads", [])), tail]))
            rows.append(f'<li class="srowx"><a href="{SEC.format(n=e(s["n"]))}"><span class="an">Sec. {e(s["n"])}</span>'
                        f'<span class="af">{e(s["heading"])}</span>' + (f'<span class="n">{tail}</span>' if tail else "") + "</a></li>")
        m = re.match(r"(TITLE|DIVISION) (\S+) (.+)", title)
        label = f"{m[1].title()} {m[2]}: {plain(m[3])}" if m else title or (plain(div[1]) if div[1] else "Other sections")
        out.append(f'<details class="dgroup"><summary><span class="gd">{e(label)}</span>'
                   f'<span class="rel">{len(secs)} section{"" if len(secs) == 1 else "s"}'
                   + (f' · {nd} deadline{"" if nd == 1 else "s"}' if nd else "") + "</span></summary>"
                   f'<ol class="orows">{"".join(rows)}</ol></details>')
    return "\n".join(out)


def law_page(data: dict, extra: dict, today: dt.date, overview: dict | None = None) -> str:
    """The law's landing page: what it is, S. 5848's pending changes, then the titles, each opening its sections."""
    ov = overview if overview is not None else json.loads(OVERVIEW.read_text(encoding="utf-8"))
    law = ov["law"]
    secs = data["sections"]
    with_dates = sum(bool(s["dated"]) for s in secs)
    changed = [s["n"] for s in secs if s["n"] in extra["s5848"]]
    note = ""
    if changed:
        links = ", ".join(f'<a href="{SEC.format(n=e(n))}">{e(n)}</a>' for n in changed)
        verb = extra["s5848_verb"]
        pending = ", vetoed" if "vetoed" in extra["s5848_status"] else ", not yet law" if verb.startswith("would") else ""
        note = (f'<details class="dgroup note-fold"><summary><span class="gd">S. 5848{pending}</span>'
                f'<span class="rel">{e(verb)} {len(changed)} section{"" if len(changed) == 1 else "s"}</span></summary>'
                f'<p>{e(extra["s5848_status"])}</p><p>Sections: {links}.</p></details>')
    more = "".join(f'<a href="{href}">{w}</a>' for href, w in (
        (f"{APP}#/bill", "September 30 draft"), (f"{APP}#/datacenters", "Key issues"), (f"{APP}#/compare", "Compare bills"),
        (HISTORY, "History"), ("data/implementation.csv", "Every action (CSV)")))
    return f"""<section class="phead"><h1>The law</h1>
<p class="lede">{e(law["text"])} <a href="{e(law["source"]["url"])}">{e(law["source"]["label"])}</a></p></section>
<p class="tally">{len(secs)} sections · {len(data["deadlines"])} deadlines in {with_dates} of them</p>
{note}
<section class="block" aria-label="Sections by title"><div class="groups">{section_index(data, today, extra["division"])}</div></section>
<nav class="chips" aria-label="More on the law">{more}</nav>"""


def history_events(path: Path | None = None) -> list[dict]:
    """The milestones on the law's path, from the bill's release on, newest first (the timeline file runs oldest first)."""
    events = json.loads((path or TIMELINE).read_text(encoding="utf-8"))["events"]
    rows = [x for x in events if x.get("milestone") and x["date"] >= HISTORY_FROM]
    if not rows:
        raise SystemExit(f"pages: data/timeline.json has no milestone on or after {HISTORY_FROM}")
    return list(reversed(rows))


def history_page(events: list[dict]) -> str:
    years: dict[str, list[dict]] = {}
    for x in events:
        years.setdefault(x["date"][:4], []).append(x)
    lists = "".join(f'<h2 class="div-h">{y}</h2><ol class="rows">{latest_rows(xs)}</ol>' for y, xs in years.items())
    more = "".join(f'<a href="{href}">{w}</a>' for href, w in (
        (f"{APP}#/timeline", "Full timeline"), (f"{APP}#/votes", "Votes"), (f"{APP}#/amendments", "Amendments"),
        (f"{APP}#/media", "Coverage")))
    return f"""<section class="phead"><h1>History of H.R. 2347</h1></section>
<section class="block" aria-label="Milestones">{lists}</section>
<nav class="chips" aria-label="More history">{more}</nav>"""


# ---------------------------------------------------------------- write

def asset_versions(site: Path) -> dict[str, str]:
    import hashlib
    return {name: hashlib.sha256((site / name).read_bytes()).hexdigest()[:8] for name in ("shell.css", "signal.css", "shell.js", "projects.js", "federal.js", "federal.css")}


def write(today: dt.date, as_of: str, site_url: str, site: Path | None = None) -> list[str]:
    """Writes Home, Agencies, one page per agency, The law, one page per section and History. Returns the paths
    written, relative to site/."""
    site = site or SITE
    data = load(today)
    proj = project_summary()
    plist, psum = project_list.load()
    v = asset_versions(site)
    dash_as_of = fmt(dt.date.fromisoformat(proj["as_of"]["dashboard"]))
    law_src = '<a href="{up}' + APP + '#/method">Passed text of H.R. 2347, Public Law 119-155</a>'
    written = []

    def put(path: str, **kw) -> None:
        up = "../" * path.count("/")
        out = page(site_url=site_url, path=path, as_of=as_of, v=v, sources=[law_src.format(up=up)] + kw.pop("extra_sources", []), **kw)
        target = site / path
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_text(encoding="utf-8") != out:
            target.write_text(out, encoding="utf-8")
        written.append(path)

    extra = section_extras()
    old_routes = redirect_script(data["lead_keys"], [s["n"] for s in data["sections"]], extra["draft_route"])
    ahead = [d for d in data["deadlines"] if d["status"] != "ok" and d["due"] >= today]
    put("index.html", title=f"{SITE_NAME}: is the permitting law on schedule?",
        description=f'The 2026 permitting law (H.R. 2347) sets {len(data["deadlines"])} deadlines for federal agencies'
                    + (f', the next on {fmt(ahead[0]["due"])}. ' if ahead else ". ")
                    + f'{proj["projects open"]} projects are open in federal environmental review.',
        body=home(data, proj, today, latest(today), sum(p["status"] == "late" for p in plist)), current="Home", body_class="index",
        extra_sources=[f"Permitting Dashboard, {dash_as_of}"], head_extra=old_routes)
    put("agencies.html", title=f"Agency deadlines · {SITE_NAME}",
        description="Every deadline H.R. 2347 sets for a federal agency, by date and by agency, with what is due and whether it is met.",
        body=agencies_page(data, today), current="Agencies", body_class="agencies")
    for k in data["lead_keys"]:
        name = data["registry"][k]["name"]
        put(f"agencies/{k}.html", title=f"{name} · {SITE_NAME}",
            description=f"What H.R. 2347 orders {name} to do and by when.",
            body=agency_page(k, data, today), current="Agencies", body_class="agency")
    put(PROJECTS_PAGE, title=f"Projects in federal review · {SITE_NAME}",
        description=f"The {len(plist)} projects open in federal environmental review, each with its next step, the steps "
                    "the lead agency reports and the 2023 time limit where one applies. Filter by agency, state and status.",
        body=project_list.body(plist, psum), current="Projects", body_class="projects", script="projects.js",
        head_extra='<script>document.documentElement.classList.add("js")</script>\n')
    project_list.write_payload(plist, psum, site)
    fed, fed_sum, cover = federal_projects.load()
    put(federal_projects.PATH, title=f"Federal projects before and after signing · {SITE_NAME}",
        description=f"{len(fed):,} projects a federal agency reviewed, led or permitted, sorted by whether their records fall before or after the 2026 "
                    "permitting law was signed. Search by name, agency, state and source.",
        body=federal_projects.body(fed, fed_sum, cover), current="Projects", body_class="projects", script="federal.js",
        head_extra=f'<script>document.documentElement.classList.add("js")</script>\n<link rel="stylesheet" href="federal.css?v={v["federal.css"]}">\n')
    federal_projects.write_data(fed, cover, site)
    put(LAW, title=f"The law · {SITE_NAME}",
        description=f'The {len(data["sections"])} sections of Public Law 119-155 (H.R. 2347), each with what it orders agencies to do and by when.',
        body=law_page(data, extra, today), current="The law", body_class="law", head_extra=old_routes)
    for i, s in enumerate(data["sections"]):
        put(f'law/{s["n"]}.html', title=f'Sec. {s["n"]}. {s["heading"]} · {SITE_NAME}',
            description=f'What section {s["n"]} of the 2026 permitting law (H.R. 2347) orders agencies to do, and by when.',
            body=section_page(i, data, extra, today), current="The law", body_class="section")
    put(HISTORY, title=f"History · {SITE_NAME}", description="How H.R. 2347 became law: the Senate and House votes, from the bill's release to the signing.",
        body=history_page(history_events()), current="", body_class="history")
    wanted = {f'law/{s["n"]}.html' for s in data["sections"]}
    for old in (site / "law").glob("*.html"):
        if f"law/{old.name}" not in wanted:
            old.unlink()
    keep = {f"agencies/{k}.html" for k in data["lead_keys"]}
    for old in (site / "agencies").glob("*.html"):
        if f"agencies/{old.name}" not in keep:
            old.unlink()
    return written


def main() -> int:
    sys.path.insert(0, str(ROOT / "tools"))
    import build  # noqa: E402  (BUILD_DAY and DATA_AS_OF)
    written = write(dt.date.fromisoformat(build.BUILD_DAY), build.DATA_AS_OF, build.SITE_URL)
    n_law = sum(p.startswith("law/") for p in written)
    print(f"pages: {len(written)} pages -> site/ (index.html, agencies.html, {len(written) - 6 - n_law} agency pages, projects.html, federal-projects.html, law.html, "
          f"{n_law} section pages, history.html)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
