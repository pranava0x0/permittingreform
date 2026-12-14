#!/usr/bin/env python3
"""Phase 0 mockups: three design directions, four screens each, from real data.

  python3 docs/mockups/make.py

Reads data/agencies.json (through tools/agencies.py, so due dates match the build) and data/projects/
(the open projects, their steps and the review clocks). Writes docs/mockups/<direction>/{index,agencies,
projects,project}.html, style.css and app.js, and docs/mockups/index.html, the page that compares them.
The pages are a dated snapshot: TODAY is fixed so the screens do not change between runs.
"""
from __future__ import annotations

import collections
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import agencies  # noqa: E402

TODAY = dt.date(2026, 12, 13)
DIRECTIONS = {"ledger": "Ledger", "board": "Board", "signal": "Signal"}
FEATURE = "dashboard:103366"  # Seminoe Pumped Storage Project
OPEN = ("In Progress", "Paused", "Planned")
LIVE = ("In Progress", "Planned")  # a review in one of these can have a step due or overdue
HOME_ROWS = 3
LIST_ROWS = 8
SOON_DAYS = 30
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
LEAD_SHORT = {
    "Department of the Interior": "Interior", "Department of the Army": "Army", "Department of Agriculture": "USDA",
    "Federal Energy Regulatory Commission": "FERC", "Department of Energy": "DOE", "Department of Commerce": "Commerce",
    "Nuclear Regulatory Commission": "NRC", "Department of War": "War Department", "Department of Transportation": "DOT",
    "California": "California",
}
STATES = {
    "AK": "Alaska", "AL": "Alabama", "AR": "Arkansas", "AZ": "Arizona", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
    "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "IA": "Iowa", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MA": "Massachusetts", "MD": "Maryland", "ME": "Maine", "MI": "Michigan",
    "MN": "Minnesota", "MO": "Missouri", "MS": "Mississippi", "MT": "Montana", "NC": "North Carolina", "ND": "North Dakota",
    "NE": "Nebraska", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NV": "Nevada", "NY": "New York", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VA": "Virginia", "VT": "Vermont", "WA": "Washington", "WI": "Wisconsin",
    "WV": "West Virginia", "WY": "Wyoming", "DC": "District of Columbia", "PR": "Puerto Rico",
}
STEP_NAMES = (
    (r"Issuance of Notice of Intent.*", "Notice of intent"),
    (r"Official Notice of Availability of a Supplemental Draft EIS.*", "Supplemental draft EIS notice"),
    (r"Official Notice of Availability of a Supplemental Final EIS.*", "Supplemental final EIS notice"),
    (r"Official Notice of Availability of a Draft EIS.*", "Draft EIS notice"),
    (r"Official Notice of Availability of a Final EIS.*", "Final EIS notice"),
    (r"Issuance of Lead Agency Record of Decision.*", "Record of decision"),
    (r"Issuance of (a )?Finding of No Significant Impact.*", "Finding of no significant impact"),
    (r"Pre-construction Notification.*", "Application submitted"),
    (r"Complete Pre-Construction Notification.*", "Application complete"),
    (r"Final Verification/Permit Decision Rendered", "Permit decision"),
    (r"Final decision/agency action", "Final decision"),
    (r"FWS determines ESA Consultation Package is Complete.*", "Consultation package complete"),
    (r"ESA Consultation Request Package Submitted", "Consultation request submitted"),
    (r"ESA Consultation Concludes", "Consultation concludes"),
    (r"Consultation initiated with SHPO/THPO", "Consultation opened with the state or tribal preservation office"),
    (r"Section 106 consultation concluded", "Consultation concluded"),
    (r"Publication of Public Notice", "Public notice published"),
)
ACTION_NAMES = {
    "Environmental Impact Statement (EIS)": "Environmental impact statement",
    "Environmental Assessment (EA)": "Environmental assessment",
    "Endangered Species Act Consultation (DOI-FWS)": "Endangered Species Act consultation",
    "Endangered Species Act Consultation (NOAA-NMFS)": "Endangered Species Act consultation (NOAA)",
    "Section 106 Review": "Historic preservation review (Section 106)",
    "Section 404 Clean Water Act": "Clean Water Act permit (Section 404)",
    "Non-Federal Hydropower Licenses": "Hydropower license",
    "Right-of-Way Authorization (DOI-BLM)": "Right-of-way on public land",
    "Lease of Power Privilege (DOI-BOR)": "Lease of power privilege",
}
ICONS = {
    "Home": '<path d="M4 11l8-7 8 7v9h-5v-6h-6v6H4z"/>',
    "Agencies": '<path d="M3 9l9-5 9 5M5 10v8M10 10v8M14 10v8M19 10v8M3 20h18"/>',
    "Projects": '<path d="M4 6h3M10 6h10M4 12h3M10 12h10M4 18h3M10 18h10"/>',
    "States": '<path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/>',
    "The law": '<path d="M7 3h8l4 4v14H7zM15 3v4h4M10 12h6M10 16h6"/>',
}
CUR_PAGE = ' aria-current="page"'
CUR = ' aria-current="true"'
YR = ' class="yr"'
NAV = (("index.html", "Home"), ("agencies.html", "Agencies"), ("projects.html", "Projects"), ("#states", "States"), ("#law", "The law"))


def e(s: object) -> str:
    return html.escape(str(s), quote=True)


def day(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def fmt(d: dt.date, long: bool = False) -> str:
    m = MONTHS[d.month - 1]
    return f"{m if long else m[:3]} {d.day}, {d.year}"


def rel(d: dt.date) -> str:
    n = (d - TODAY).days
    if n == 0:
        return "today"
    if n == 1:
        return "tomorrow"
    if n == -1:
        return "yesterday"
    return f"in {n} days" if n > 0 else f"{-n} days ago"


def span_days(n: int) -> str:
    """A length of time in the largest unit that keeps one decimal honest."""
    n = abs(n)
    if n >= 365:
        return f"{n / 365:.1f} years"
    return f"{n} day" + ("" if n == 1 else "s")


def time_tag(d: dt.date, long: bool = False) -> str:
    return f'<time datetime="{d.isoformat()}">{fmt(d, long)}</time>'


def cal(d: dt.date) -> str:
    """A date in parts, so a direction can set it as a line of text or as a calendar block."""
    return (f'<time class="cal" datetime="{d.isoformat()}"><span class="cm">{MONTHS[d.month - 1][:3]}</span> '
            f'<span class="cd">{d.day}</span><span class="cc">, </span><span class="cy">{d.year}</span></time>')


def money(n: object) -> str:
    if not n:
        return ""
    n = float(n)
    if n >= 1e9:
        return f"${n / 1e9:.1f} billion"
    if n >= 1e6:
        return f"${n / 1e6:.0f} million"
    return f"${n:,.0f}"


# ---------------------------------------------------------------- data

def load_deadlines() -> tuple[list[dict], dict]:
    errors: list[str] = []
    doc = agencies.build(errors)
    if errors or doc is None:
        raise SystemExit("agencies.build failed: " + "; ".join(errors[:3]))
    reg = doc["registry"]
    out = []
    n_actions = n_deadline = 0
    for s in doc["sections"]:
        for a in s["actions"]:
            n_actions += 1
            n_deadline += bool(a.get("deadline"))
            if not a.get("due"):
                continue
            leads = []
            for x in a["lead"]:
                key = reg[x["agency"]].get("parent", x["agency"])
                if key not in leads:
                    leads.append(key)
            d = day(a["due"])
            left = (d - TODAY).days
            out.append({
                "id": a["id"], "section": s["section"], "heading": s["heading"], "action": a["action"], "kind": a["kind"],
                "due": d, "left": left, "leads": leads,
                "status": "late" if left < 0 else "soon" if left <= SOON_DAYS else "idle",
            })
    out.sort(key=lambda x: (x["due"], x["id"]))
    if not out:
        raise SystemExit("no deadlines with a due date: check data/implementation.json enacted")
    return out, {"actions": n_actions, "with_deadline": n_deadline, "registry": reg, "enacted": day(doc["implementation"]["enacted"]["date"])}


TYPE_NAMES = {
    "notice_of_intent": "Notice of intent", "scoping": "Scoping", "draft_eis": "Draft impact statement",
    "final_eis": "Final impact statement", "supplemental_draft_eis": "Supplemental draft impact statement",
    "supplemental_final_eis": "Supplemental final impact statement", "record_of_decision": "Record of decision",
    "amended_record_of_decision": "Amended record of decision", "additional_record_of_decision": "Additional record of decision",
    "draft_ea": "Draft environmental assessment", "final_ea": "Final environmental assessment",
    "supplemental_ea": "Supplemental environmental assessment", "ea_determination": "Decision on the assessment",
    "ea_concluded": "Assessment concluded", "final_ea_fonsi": "Finding of no significant impact",
    "draft_fonsi": "Draft finding of no significant impact", "supplemental_fonsi": "Supplemental finding of no significant impact",
    "notice_amended": "Amended notice",
}


def step_name(ev: dict) -> str:
    if ev["type"] in TYPE_NAMES:
        return TYPE_NAMES[ev["type"]]
    raw = re.sub(r"\s*\((Agency|Applicant) Action\)$", "", ev.get("name") or ev["type"].replace("_", " ").capitalize())
    for pat, name in STEP_NAMES:
        if re.fullmatch(pat, raw):
            return name
    return raw


def load_projects() -> tuple[list[dict], dict]:
    src = ROOT / "data/projects"

    def recs(name: str) -> list[dict]:
        return json.loads((src / name).read_text())["records"]

    summary = json.loads((src / "summary.json").read_text())
    procs = {x["id"]: x for x in recs("processes.json")}
    events: dict[str, list[dict]] = collections.defaultdict(list)
    for ev in recs("events.json"):
        events[ev.get("project_id")].append(ev)
    clocks: dict[str, list[dict]] = collections.defaultdict(list)
    for c in recs("clocks.json"):
        clocks[c["project_id"]].append(c)
    out = []
    for p in recs("projects.json"):
        if p["current_status"] not in OPEN:
            continue
        steps = []
        for ev in events.get(p["id"], []):
            proc = procs.get(ev["parent_process_id"])
            base, target, actual = (day(ev[k]) if ev.get(k) else None for k in ("baseline", "target", "datetime"))
            if proc is None or not (base or target or actual):
                continue
            done = actual is not None and actual <= TODAY
            now = actual if done else target
            live = proc["status"] in LIVE
            if done:
                status, word = "ok", "Done"
            elif not live:
                status, word = "idle", "Paused" if proc["status"] == "Paused" else "Not recorded"
            elif now is None:
                status, word = "idle", "No date"
            elif now < TODAY:
                status, word = "late", "Overdue"
            elif (now - TODAY).days <= SOON_DAYS:
                status, word = "soon", "Due soon"
            else:
                status, word = "idle", "Scheduled"
            steps.append({"proc": proc["id"], "action": ACTION_NAMES.get(proc["type_label"], proc["type_label"]), "agency": proc["lead_agency"],
                          "name": step_name(ev), "base": base, "now": now, "done": done, "open": live and not done and now is not None,
                          "status": status, "word": word, "slip": (now - base).days if (now and base) else None})
        open_steps = [s for s in steps if s["open"]]
        overdue = sorted((s for s in open_steps if s["now"] < TODAY), key=lambda s: s["now"])
        ahead = sorted((s for s in open_steps if s["now"] >= TODAY), key=lambda s: s["now"])
        if p["current_status"] == "Paused":
            status, word = "paused", "Paused"
        elif p["current_status"] == "Planned":
            status, word = "planned", "Planned"
        elif overdue:
            status, word = "late", "Step overdue"
        else:
            status, word = "ok", "On schedule"
        out.append({"id": p["id"], "title": p["title"], "lead": p["lead_agency"], "lead_short": LEAD_SHORT.get(p["lead_agency"], p["lead_agency"]),
                    "category": p["category"], "sector": p["sector"] or "", "state": p["state"] or "", "sponsor": p["sponsor"] or "",
                    "cost": money(p["estimated_cost"]), "url": p["url"], "steps": steps, "status": status, "word": word,
                    # the step to watch: the next one ahead, or the one the project is stuck on
                    "next": ahead[0] if ahead else overdue[-1] if overdue else None,
                    "n_done": sum(s["done"] for s in steps), "clocks": [c for c in clocks.get(p["id"], []) if c["law"].get("basis")]})
    if not out:
        raise SystemExit("data/projects holds no open project")
    return out, summary


# ---------------------------------------------------------------- shared pieces

def shell(direction: str, page: str, title: str, body: str, current: str) -> str:
    links = "".join(
        f'<a href="{href}"{CUR_PAGE if name == current else ""}>'
        f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>'
        f"<span>{name}</span></a>" for href, name in NAV)
    return f"""<!doctype html>
<html lang="en" data-direction="{direction}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)} · Permitting tracker mockup ({DIRECTIONS[direction]})</title>
<script>document.documentElement.classList.add("js");try{{var t=new URLSearchParams(location.search).get("theme")||localStorage.getItem("mock-theme");if(t)document.documentElement.dataset.theme=t}}catch(x){{}}</script>
<link rel="stylesheet" href="style.css">
</head>
<body class="p-{page}">
<a class="skip" href="#main">Skip to content</a>
<header class="top">
<a class="brand" href="index.html"><span class="mark" aria-hidden="true"></span><span class="bname">Permitting Tracker</span><span class="bsub">H.R. 2347</span></a>
<nav class="nav" aria-label="Sections">{links}</nav>
<details class="more"><summary><span>More</span></summary>
<div class="menu"><a href="#tools">Tools</a><a href="#method">Method</a><button type="button" data-theme-toggle>Dark theme</button></div></details>
</header>
<main id="main">
{body}
</main>
<footer class="foot">
<p>Mockup dated {fmt(TODAY, True)}, drawn from the repository's data. States, The law, Tools and Method are not drawn. <a href="../index.html">Compare the three directions</a></p>
</footer>
<script src="app.js"></script>
</body>
</html>
"""


STATUS_WORD = {"ok": "Done", "soon": "Due soon", "late": "Late", "idle": "Not due"}


def who(d: dict, reg: dict, long: bool = False) -> str:
    return ", ".join(reg[k]["name" if long else "short"] for k in d["leads"])


def deadline_row(d: dict, reg: dict) -> str:
    return (f'<li class="row drow s-{d["status"]}" id="d-{d["id"]}">'
            f'<span class="when">{cal(d["due"])}<span class="rel">{rel(d["due"])}</span></span>'
            f'<span class="what"><span class="who">{e(who(d, reg))}</span><span class="act">{e(d["action"])}</span>'
            f'<span class="sec">Section {d["section"]}</span></span>'
            f'<span class="st">{STATUS_WORD[d["status"]]}</span></li>')


def strip(deadlines: list[dict]) -> str:
    """One column a month from the month of signing to December 2028, one mark a deadline."""
    by_month: dict[tuple[int, int], list[dict]] = collections.defaultdict(list)
    for d in deadlines:
        by_month[(d["due"].year, d["due"].month)].append(d)
    cols = []
    y, m = 2026, 12
    while (y, m) <= (2028, 12):
        marks = "".join(f'<i class="s-{d["status"]}"></i>' for d in by_month.get((y, m), []))
        cols.append(f'<li{YR if m == 1 else ""}><span class="stack">{marks}</span><span class="ml">{MONTHS[m - 1][0]}</span></li>')
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    later = [d for d in deadlines if d["due"].year > 2028]
    summary = "; ".join(f"{MONTHS[k[1] - 1]} {k[0]}: {len(v)}" for k, v in sorted(by_month.items()))
    tail = f'<p class="strip-tail">{len(later)} more falls on {fmt(later[0]["due"], True)}.</p>' if later else ""
    return (f'<figure class="strip-fig"><ol class="strip" role="img" aria-label="Deadlines in each month. {e(summary)}">{"".join(cols)}</ol>'
            f'<figcaption><span class="axis"><span>Dec 2026</span><span>2027</span><span>2028</span></span>{tail}</figcaption></figure>')


LEGEND = """<details class="legend"><summary><span class="lg-t">Status words</span>
<span class="lg-k"><i class="s-ok">Done</i><i class="s-soon">Due soon</i><i class="s-late">Late</i><i class="s-idle">Not due</i></span></summary>
<dl>
<div class="s-ok"><dt>Done</dt><dd>The agency did it, and a public source says so.</dd></div>
<div class="s-soon"><dt>Due soon</dt><dd>Due within 30 days and not done.</dd></div>
<div class="s-late"><dt>Late</dt><dd>The due date has passed with no public record that it was done.</dd></div>
<div class="s-idle"><dt>Not due</dt><dd>The due date is more than 30 days away.</dd></div>
</dl></details>"""


def state_name(code: str) -> str:
    return STATES.get(code, code) if code else "No state listed"


def project_row(p: dict, hidden: bool = False) -> str:
    n = p["next"]
    if n:
        late = n["now"] < TODAY
        nxt = (f'<span class="next{" is-late" if late else ""}"><span class="nl">{"Overdue" if late else "Next"}</span> '
               f'<span class="nn">{e(n["name"])}</span> <span class="nd">{time_tag(n["now"])} <span class="rel">{rel(n["now"])}</span></span></span>')
    else:
        nxt = '<span class="next none"><span class="nl">Next</span> <span class="nn">No dated step ahead</span></span>'
    text = " ".join((p["title"], p["lead"], p["sponsor"], p["sector"], state_name(p["state"]))).lower()
    href = "project.html" if p["id"] == FEATURE else "#p-" + p["id"].split(":")[1]
    return (f'<li class="row prow s-{p["status"]}" data-status="{p["status"]}" data-agency="{e(p["lead_short"])}" data-state="{e(p["state"])}" '
            f'data-sector="{e(p["sector"])}" data-text="{e(text)}"{" data-more" if hidden else ""}>'
            f'<a href="{href}"><span class="pt">{e(p["title"])}</span>'
            f'<span class="pm">{e(p["lead_short"])} · {e(state_name(p["state"]))} · {e(p["sector"])}</span>'
            f'{nxt}<span class="st">{p["word"]}</span></a></li>')


def by_next(p: dict) -> tuple:
    """Soonest step ahead first, then the projects stuck on an overdue step (most recent first), then the rest."""
    n = p["next"]
    if n and n["now"] >= TODAY:
        return (0, n["now"].toordinal(), p["title"])
    if n:
        return (1, -n["now"].toordinal(), p["title"])
    return (2, 0, p["title"])


# ---------------------------------------------------------------- pages

def hero(direction: str, deadlines: list[dict], meta: dict) -> str:
    first = deadlines[0]
    reg = meta["registry"]
    n = len(deadlines)
    met = sum(d["status"] == "ok" for d in deadlines)
    soon = sum(d["status"] == "soon" for d in deadlines)
    lede = (f'The first is <a href="agencies.html#d-{first["id"]}">{fmt(first["due"], True)}</a>, {rel(first["due"])}, '
            f'and it falls to {e(who(first, reg, True).lower())}.')
    if direction == "board":
        digits = "".join(f"<b>{c}</b>" for c in f'{first["left"]:02d}')
        return (f'<section class="hero"><p class="count" aria-hidden="true"><span class="cl">First deadline in</span>'
                f'<span class="digits">{digits}</span><span class="cu">days</span></p>'
                f'<h1>No deadline has come due yet.</h1><p class="lede">{lede}</p></section>')
    if direction == "signal":
        dots = "".join(f'<i class="s-{d["status"]}"></i>' for d in deadlines)
        return (f'<section class="hero"><div class="hero-in"><h1><span class="big">{met}<small> of {n}</small></span> deadlines met so far</h1>'
                f'<p class="lede">None has come due yet. {lede}</p></div>'
                f'<div class="matrix" role="img" aria-label="{n} deadlines: {met} met, {soon} due within 30 days, {n - met - soon} not due yet">{dots}</div></section>')
    return f'<section class="hero"><h1>No deadline has come due yet.</h1><p class="lede">{lede}</p></section>'


def home(direction: str, deadlines: list[dict], meta: dict, projects: list[dict], summary: dict) -> str:
    reg = meta["registry"]
    horizon = TODAY + dt.timedelta(days=90)
    in90 = sum(TODAY <= d["due"] <= horizon for d in deadlines)
    met = sum(d["status"] == "ok" for d in deadlines)
    late = sum(d["status"] == "late" for d in deadlines)
    coming = "".join(deadline_row(d, reg) for d in deadlines[:HOME_ROWS])
    c = collections.Counter(p["status"] for p in projects)
    upcoming = sorted(projects, key=by_next)[:HOME_ROWS]
    law = summary["law clock results"]
    return f"""{hero(direction, deadlines, meta)}
<section class="tiles" aria-label="Deadlines at a glance">
<a class="tile" href="agencies.html"><b>{len(deadlines)}</b><span>deadlines set</span></a>
<a class="tile s-soon" href="agencies.html"><b>{in90}</b><span>due by {fmt(horizon)}</span></a>
<a class="tile s-ok" href="agencies.html"><b>{met}</b><span>met</span></a>
<a class="tile s-late" href="agencies.html"><b>{late}</b><span>late</span></a>
</section>
<section class="block b-coming" aria-labelledby="h-coming"><h2 id="h-coming">Coming due</h2>
<ol class="rows">{coming}</ol>
<a class="all" href="agencies.html">All {len(deadlines)} deadlines</a></section>
<section class="block b-strip" aria-labelledby="h-strip"><h2 id="h-strip">Deadline calendar</h2>
{strip(deadlines)}</section>
<section class="block b-projects" aria-labelledby="h-proj"><h2 id="h-proj">Projects in federal review</h2>
<div class="tiles t-proj">
<a class="tile" href="projects.html"><b>{len(projects)}</b><span>open projects</span></a>
<a class="tile s-ok" href="projects.html?status=ok"><b>{c["ok"]}</b><span>on schedule</span></a>
<a class="tile s-late" href="projects.html?status=late"><b>{c["late"]}</b><span>with a step overdue</span></a>
<a class="tile s-idle" href="projects.html?status=paused"><b>{c["paused"]}</b><span>paused</span></a>
</div>
<p class="clockline">{law["law_2023:overdue"]} open environmental reviews have run past the time limit in the 2023 law. {law["law_2023:running"]} are still inside it.</p>
<ol class="rows">{"".join(project_row(p) for p in upcoming)}</ol>
<a class="all" href="projects.html">All {len(projects)} projects</a></section>
<section class="block b-actions" aria-labelledby="h-act"><h2 id="h-act">Agency actions under the law</h2>
<p class="empty">None on the public record yet. Last checked {fmt(TODAY, True)}.</p></section>
{LEGEND}"""


def agencies_page(deadlines: list[dict], meta: dict) -> str:
    reg = meta["registry"]
    groups: dict[dt.date, list[dict]] = collections.defaultdict(list)
    for d in deadlines:
        groups[d["due"]].append(d)
    by_date = []
    for i, (due, ds) in enumerate(sorted(groups.items())):
        n = len(ds)
        by_date.append(
            f'<details class="dgroup"{" open" if i < 2 else ""} id="g-{due.isoformat()}"><summary>'
            f'<span class="gd">{time_tag(due, True)}</span><span class="rel">{rel(due)}</span>'
            f'<span class="n">{n} deadline{"" if n == 1 else "s"}</span></summary>'
            f'<ol class="rows">{"".join(deadline_row(d, reg) for d in ds)}</ol></details>')
    per: dict[str, list[dict]] = collections.defaultdict(list)
    for d in deadlines:
        for k in d["leads"]:
            per[k].append(d)
    by_agency = []
    for k, ds in sorted(per.items(), key=lambda kv: (-len(kv[1]), reg[kv[0]]["short"])):
        nxt = ds[0]
        n = len(ds)
        by_agency.append(
            f'<li class="row arow s-{nxt["status"]}"><a href="#a-{k}">'
            f'<span class="an">{e(reg[k]["short"])}</span><span class="af">{e(reg[k]["name"])}</span>'
            f'<span class="n">{n} deadline{"" if n == 1 else "s"}</span>'
            f'<span class="next"><span class="nl">Next</span> <span class="nd">{time_tag(nxt["due"])} <span class="rel">{rel(nxt["due"])}</span></span>'
            f'<span class="nn">{e(nxt["action"])}</span></span></a></li>')
    return f"""<section class="phead"><h1>Agency deadlines</h1>
<p class="lede">{len(deadlines)} deadlines count from the signing on {fmt(meta["enacted"], True)}. The law gives federal actors {meta["actions"]} actions in all.</p></section>
<div class="seg" role="group" aria-label="Arrange deadlines"><a href="?by=date" data-by="date" aria-current="true">By date</a><a href="?by=agency" data-by="agency">By agency</a></div>
<section class="block by-date" id="by-date" aria-labelledby="h-cal"><h2 id="h-cal">Deadline calendar</h2>
{strip(deadlines)}
<div class="groups">{"".join(by_date)}</div></section>
<section class="block by-agency" id="by-agency" aria-labelledby="h-ag"><h2 id="h-ag">Agencies</h2>
<ol class="rows">{"".join(by_agency)}</ol></section>
{LEGEND}"""


def projects_page(projects: list[dict], summary: dict) -> str:
    c = collections.Counter(p["status"] for p in projects)
    ranked = sorted(projects, key=by_next)

    def opts(key: str, label) -> str:
        counts = collections.Counter(p[key] for p in projects if p[key])
        return "".join(f'<option value="{e(v)}">{e(label(v))} ({n})</option>' for v, n in sorted(counts.items(), key=lambda kv: label(kv[0])))

    tiles = (("", "All", len(projects), ""), ("late", "Step overdue", c["late"], " s-late"), ("ok", "On schedule", c["ok"], " s-ok"),
             ("paused", "Paused", c["paused"], " s-idle"), ("planned", "Planned", c["planned"], " s-idle"))
    tile_html = "".join(f'<a class="chip{cls}" href="?status={k}" data-status="{k}"{CUR if not k else ""}><b>{n}</b><span>{w}</span></a>'
                        for k, w, n, cls in tiles)
    rows = "".join(project_row(p, hidden=i >= LIST_ROWS) for i, p in enumerate(ranked))
    return f"""<section class="phead"><h1>Projects in federal review</h1>
<p class="lede">{len(projects)} open projects on the federal Permitting Dashboard, of {summary["projects"]:,} it has listed.</p></section>
<div class="chips" role="group" aria-label="Filter by status">{tile_html}</div>
<form class="filters" role="search" aria-label="Filter projects">
<label class="f-q"><span class="vh">Search projects</span><input type="search" name="q" placeholder="Search name, sponsor or state" autocomplete="off"></label>
<button type="button" class="f-toggle" aria-expanded="false" aria-controls="f-sel">Filters</button><div class="f-sel" id="f-sel">
<label><span>Agency</span><select name="agency"><option value="">Any agency</option>{opts("lead_short", lambda v: v)}</select></label>
<label><span>State</span><select name="state"><option value="">Any state</option>{opts("state", lambda v: STATES.get(v, v))}</select></label>
<label><span>Sector</span><select name="sector"><option value="">Any sector</option>{opts("sector", lambda v: v)}</select></label>
</div>
</form>
<p class="readout" aria-live="polite"><span data-count>Showing {len(projects)} of {len(projects)}</span> <button type="button" data-clear hidden>Clear filters</button></p>
<ol class="rows plist">{rows}</ol>
<button type="button" class="all" data-show-all>Show all {len(projects)}</button>
<p class="src">Source: Permitting Dashboard open data as of {fmt(day(summary["as_of"]["dashboard"]), True)}. Soonest step first.</p>"""


CLOCK_WORD = {"met": ("ok", "Limit met"), "missed": ("late", "Limit missed"), "running": ("idle", "Inside the limit"),
              "overdue": ("late", "Past the limit"), "ended": ("idle", "Review ended")}
CLOCK_BASIS = {
    "law_2023": "from the 2023 text of the National Environmental Policy Act, which governs reviews begun before H.R. 2347 was signed",
    "law_2026": "from section 1106 of H.R. 2347",
}
REVIEW_WORD = {"eis": "impact statement", "ea": "environmental assessment"}


def clock_block(c: dict) -> str:
    law = c["law"]
    used, limit = c.get("days_used"), law["limit_days"]
    if used is None or not c.get("start"):
        return ""
    cls, word = CLOCK_WORD[law["result"]]
    start = day(c["start"]["date"])
    start_name = TYPE_NAMES.get(c["start"]["event"], c["start"]["event"]).lower()
    end = c.get("end") or {}
    if c["status"] == "complete" and end.get("date"):
        span = f'from the {start_name} on {fmt(start, True)} to the {TYPE_NAMES.get(end["event"], end["event"]).lower()} on {fmt(day(end["date"]), True)}'
    else:
        span = f"since the {start_name} on {fmt(start, True)}"
    return (f'<section class="block clock s-{cls}" aria-labelledby="h-clock"><h2 id="h-clock">Time limit for the {REVIEW_WORD.get(c["review"], "review")}</h2>'
            f'<div class="meter" style="--u:{min(used / limit * 100, 100):.1f}%" role="img" aria-label="{used} of {limit} days used"><i></i></div>'
            f'<p class="clock-fig"><b>{used} of {limit} days</b> used <span class="st">{word}</span></p>'
            f'<p class="fine">Counted {span}. The limit of {law["limit"]} is {CLOCK_BASIS[law["basis"]]}; for this review it falls on {fmt(day(law["due"]), True)}.</p></section>')


def project_page(p: dict, summary: dict) -> str:
    steps = p["steps"]
    dates = [d for s in steps for d in (s["base"], s["now"]) if d] + [TODAY]
    lo, hi = min(dates), max(dates)
    total = (hi - lo).days or 1

    def pos(d: dt.date) -> str:
        return f"{(d - lo).days / total * 100:.1f}%"

    by_proc: dict[str, list[dict]] = collections.defaultdict(list)
    for s in steps:
        by_proc[s["proc"]].append(s)
    n = p["next"]

    def rank(kv):  # the review that holds the next step, then the environmental review, then by when each began
        ss = kv[1]
        return (0 if n and n["proc"] == kv[0] else 1, 0 if "Environmental" in ss[0]["action"] else 1, min((s["base"] or s["now"]) for s in ss))

    reviews = []
    for proc, ss in sorted(by_proc.items(), key=rank):
        ss.sort(key=lambda s: (s["now"] or s["base"]))
        items = []
        for s in ss:
            slip = s["slip"]
            if slip is None:
                note = ""
            elif s["done"]:
                note = "on the planned day" if slip == 0 else f"{span_days(slip)} {'late' if slip > 0 else 'early'}"
            else:
                note = "date unchanged" if slip == 0 else f"moved {span_days(slip)} {'later' if slip > 0 else 'earlier'}"
            cls = " slipped" if slip and slip > 0 else ""
            planned = f'<span class="pl"><i>Planned</i> {time_tag(s["base"])}</span>' if s["base"] else '<span class="pl"><i>Planned</i> no date</span>'
            actual = f'<span class="ac"><i>{"Done" if s["done"] else "Now due"}</i> {time_tag(s["now"])}</span>' if s["now"] else ""
            style = f'--p:{pos(s["base"] or s["now"])};--a:{pos(s["now"] or s["base"])}'
            items.append(f'<li class="step s-{s["status"]}{cls}"><span class="dot" aria-hidden="true"></span><span class="sname">{e(s["name"])}</span>'
                         f'<span class="dates">{planned}{actual}</span><span class="slip">{note}</span>'
                         f'<span class="track" style="{style}" aria-hidden="true"><i class="tl"></i><i class="tp"></i><i class="ta"></i></span>'
                         f'<span class="st">{s["word"]}</span></li>')
        done = sum(s["done"] for s in ss)
        ahead = [s for s in ss if s["open"]]
        if ahead:
            watch = f'Next {fmt(ahead[0]["now"])}'
        elif done == len(ss):
            watch = f'Finished {fmt(ss[-1]["now"])}'
        else:
            watch = "No dated step ahead"
        is_next = bool(n and n["proc"] == proc)
        state = "ok" if done == len(ss) else "late" if any(s["status"] == "late" for s in ss) else "idle"
        reviews.append(f'<details class="review s-{state}"{" open" if is_next else ""}><summary><span class="rn">{e(ss[0]["action"])}</span>'
                       f'<span class="ra">{e(ss[0]["agency"])}</span><span class="n">{done} of {len(ss)} done</span><span class="rw">{watch}</span></summary>'
                       f'<ol class="steps">{"".join(items)}</ol></details>')
    rod = next((s for s in steps if s["name"] == "Record of decision"), None)
    facts = (("Lead agency", p["lead"]), ("State", state_name(p["state"])), ("Sector", p["sector"]),
             ("Sponsor", p["sponsor"]), ("Estimated cost", p["cost"]), ("Dashboard category", p["category"]))
    rod_line = ""
    if rod and rod["slip"]:
        rod_line = (f'<div class="fig"><b>{span_days(rod["slip"])}</b><span>later than first planned for the record of decision: '
                    f'{fmt(rod["base"])} then, {fmt(rod["now"])} now</span></div>')
    nextcard = ""
    if n:
        nextcard = (f'<section class="nextcard s-{n["status"]}" aria-labelledby="h-next"><h2 id="h-next">{"Overdue step" if n["now"] < TODAY else "Next step"}</h2>'
                    f'<p class="nc-name">{e(n["name"])}</p>'
                    f'<p class="nc-when">{time_tag(n["now"], True)} <span class="rel">{rel(n["now"])}</span></p>'
                    f'<p class="nc-by">{e(n["action"])} · {e(n["agency"])}</p></section>')
    return f"""<nav class="crumb" aria-label="Breadcrumb"><a href="projects.html">Projects</a></nav>
<section class="phead"><h1>{e(p["title"])}</h1>
<p class="pstatus s-{p["status"]}"><span class="st">{p["word"]}</span> <span class="fine">against the agency's current dates</span></p></section>
{nextcard}
<section class="figs" aria-label="Progress">
<div class="fig"><b>{p["n_done"]} of {len(steps)}</b><span>steps done across {len(by_proc)} reviews and permits</span></div>
{rod_line}
</section>
{clock_block(p["clocks"][0]) if p["clocks"] else ""}
<section class="block timeline" aria-labelledby="h-tl"><h2 id="h-tl">Planned and actual dates</h2>
<p class="tl-key"><span class="k-p">Planned date</span><span class="k-a">Actual or current date</span><span class="k-t">Today</span></p>
<div class="reviews" style="--t:{pos(TODAY)}">{"".join(reviews)}</div></section>
<section class="block facts" aria-labelledby="h-facts"><h2 id="h-facts">About the project</h2>
<dl>{"".join(f"<div><dt>{k}</dt><dd>{e(v)}</dd></div>" for k, v in facts if v)}</dl>
<p class="src">Source: <a href="{e(p["url"])}">this project on the Permitting Dashboard</a>, as of {fmt(day(summary["as_of"]["dashboard"]), True)}.</p></section>"""


# ---------------------------------------------------------------- the page that compares the three

PAGE_NAMES = (("index", "Home"), ("agencies", "Agencies"), ("projects", "Projects"), ("project", "One project"))
ABOUT = {
    "ledger": "A printed public record. Paper and ink, serif figures, hairline rules and one blue. Nothing is boxed.",
    "board": "A departures board. Dark by default, amber on black, dates and counts in a fixed-width face, the countdown first.",
    "signal": "An app. One indigo block for the headline count, a dot for each deadline, rounded cards, bars for planned against actual.",
}
RECOMMEND = ""  # set by main() from recommend.html, so the judgement is written after the screens are measured


def compare_page() -> str:
    mpath = HERE / "measurements.json"
    m = json.loads(mpath.read_text()) if mpath.exists() else {}
    rows = []
    for d, label in DIRECTIONS.items():
        for page, pname in PAGE_NAMES:
            cells = []
            for w in (375, 768, 1280):
                r = m.get(f"{d}/{page}/{w}/light")
                cells.append(f'<td>{r["screens"]}</td>' if r else "<td>not measured</td>")
            r = m.get(f"{d}/{page}/375/light")
            fold = "<td>not measured</td>"
            if r and r.get("answer") is not None:
                fold = f'<td>{"yes" if r["answer"] <= r["fold"] else "no"}, at {r["answer"]} of {r["fold"]} px</td>'
            rows.append(f'<tr><th scope="row">{label}</th><td>{pname}</td>{"".join(cells)}{fold}</tr>')
    views = [v for k, v in m.items()]
    bad = sum(1 for v in views if v["docW"] > v["vw"] or v["wide"] or v["clipped"] or v["nSmall"] or v["contrast"]["violations"] or (v.get("answer") or 0) > v.get("fold", 1))
    checks = (f"{len(views)} page views measured (three directions, four pages, three widths, two themes). {bad} failed a check. "
              "The checks: no sideways scroll, no control under 44 px, no text under 4.5:1 contrast (axe-core), and the first answer above the bottom bar at 375 px."
              ) if views else "Not measured yet: run measure.py."
    frames = "".join(
        f'<section class="dir"><h2>{label}</h2><p>{ABOUT[d]}</p>'
        f'<iframe title="{label} mockup" data-dir="{d}" src="{d}/index.html?theme=light" width="375" height="720" loading="lazy"></iframe>'
        f'<p><a data-open="{d}" href="{d}/index.html">Open {label} full size</a></p></section>' for d, label in DIRECTIONS.items())
    tabs = "".join(f'<button type="button" data-page="{k}" aria-pressed="{"true" if k == "index" else "false"}">{v}</button>' for k, v in PAGE_NAMES)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Design directions for the permitting tracker</title>
<style>
:root {{ color-scheme: light dark; --bg: light-dark(#f6f6f4, #14151a); --ink: light-dark(#17191e, #ecebe6); --muted: light-dark(#5a5f6b, #a4a9b4); --rule: light-dark(#d9d9d2, #30333b); --on: light-dark(#17191e, #ecebe6); --on-ink: light-dark(#ffffff, #14151a); }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 24px 16px 64px; background: var(--bg); color: var(--ink); font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
main {{ max-width: 1240px; margin: 0 auto; }}
h1 {{ font-size: 30px; line-height: 1.15; margin: 0 0 12px; }}
h2 {{ font-size: 20px; margin: 0 0 4px; }}
h3 {{ font-size: 17px; margin: 40px 0 8px; }}
p {{ margin: 0 0 10px; max-width: 72ch; }}
a {{ color: inherit; }}
.bar {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 20px 0; position: sticky; top: 0; padding: 8px 0; background: var(--bg); z-index: 2; }}
.bar button {{ min-height: 44px; padding: 0 16px; font: inherit; color: inherit; background: none; border: 1px solid var(--muted); border-radius: 8px; cursor: pointer; }}
.bar button[aria-pressed="true"] {{ background: var(--on); color: var(--on-ink); border-color: var(--on); }}
.bar .gap {{ flex: 1; }}
.dirs {{ display: flex; flex-wrap: wrap; gap: 24px; }}
.dir {{ width: 375px; max-width: 100%; }}
.dir p {{ font-size: 14px; color: var(--muted); min-height: 63px; }}
.dir p:last-child {{ min-height: 0; }}
.dir a {{ display: inline-flex; align-items: center; min-height: 44px; }}
iframe {{ display: block; width: 375px; max-width: 100%; height: 720px; border: 1px solid var(--rule); border-radius: 12px; background: #fff; }}
table {{ border-collapse: collapse; width: 100%; max-width: 860px; font-size: 14px; font-variant-numeric: tabular-nums; }}
th, td {{ text-align: left; padding: 8px 12px 8px 0; border-bottom: 1px solid var(--rule); }}
.scroll {{ overflow-x: auto; }}
</style>
</head>
<body>
<main>
<h1>Design directions for the permitting tracker</h1>
{RECOMMEND}
<div class="bar" role="group" aria-label="Screen and theme">{tabs}<span class="gap"></span><button type="button" data-theme="light" aria-pressed="true">Light</button><button type="button" data-theme="dark" aria-pressed="false">Dark</button></div>
<div class="dirs">{frames}</div>
<h3>Measurements</h3>
<p>{checks}</p>
<div class="scroll"><table>
<thead><tr><th scope="col">Direction</th><th scope="col">Page</th><th scope="col">Screens at 375</th><th scope="col">At 768</th><th scope="col">At 1280</th><th scope="col">First answer on the first phone screen</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<h3>Taps</h3>
<p>A project's next step takes one tap from any page: the Projects tab lists every project with its next step and date on the row. The project's own page, one more tap, opens with that step.</p>
<p>An agency's next deadline takes two taps: Agencies, then By agency. Each agency row carries its next deadline. The next deadline for all agencies is on Home with no tap.</p>
<h3>Data</h3>
<p>Deadlines come from data/agencies.json. Projects, steps and review clocks come from data/projects, as of {fmt(TODAY - dt.timedelta(days=1), True)}. The pages are a snapshot dated {fmt(TODAY, True)}; make.py rebuilds them and measure.py checks them.</p>
</main>
<script>
(function () {{
  var page = "index", theme = "light";
  function draw() {{
    document.querySelectorAll("iframe").forEach(function (f) {{ f.src = f.dataset.dir + "/" + page + ".html?theme=" + theme; }});
    document.querySelectorAll("[data-open]").forEach(function (a) {{ a.href = a.dataset.open + "/" + page + ".html?theme=" + theme; }});
    document.querySelectorAll("[data-page]").forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.page === page ? "true" : "false"); }});
    document.querySelectorAll("[data-theme]").forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.theme === theme ? "true" : "false"); }});
  }}
  document.querySelector(".bar").addEventListener("click", function (ev) {{
    var b = ev.target.closest("button");
    if (!b) return;
    if (b.dataset.page) page = b.dataset.page;
    if (b.dataset.theme) theme = b.dataset.theme;
    draw();
  }});
}})();
</script>
</body>
</html>
"""


def main() -> int:
    global RECOMMEND
    deadlines, meta = load_deadlines()
    projects, summary = load_projects()
    feature = next(p for p in projects if p["id"] == FEATURE)
    base_css = (HERE / "_src/base.css").read_text()
    js = (HERE / "_src/app.js").read_text()
    for direction in DIRECTIONS:
        out = HERE / direction
        out.mkdir(exist_ok=True)
        pages = {
            "index": ("Home", home(direction, deadlines, meta, projects, summary), "Home"),
            "agencies": ("Agencies", agencies_page(deadlines, meta), "Agencies"),
            "projects": ("Projects", projects_page(projects, summary), "Projects"),
            "project": (feature["title"], project_page(feature, summary), "Projects"),
        }
        for name, (title, body, current) in pages.items():
            (out / f"{name}.html").write_text(shell(direction, name, title, body, current))
        (out / "style.css").write_text(base_css + "\n" + (HERE / f"_src/{direction}.css").read_text())
        (out / "app.js").write_text(js)
    rec = HERE / "_src/recommend.html"
    RECOMMEND = rec.read_text() if rec.exists() else ""
    (HERE / "index.html").write_text(compare_page())
    c = collections.Counter(p["status"] for p in projects)
    first = deadlines[0]
    print(f"deadlines {len(deadlines)} (first {first['due']}, {first['left']} days: {first['action']})")
    print(f"projects {len(projects)} open of {summary['projects']} {dict(c)}")
    print(f"feature {feature['title']}: {len(feature['steps'])} steps, {feature['n_done']} done, next {feature['next']['name']} {feature['next']['now']}, "
          f"clocks {[(k['review'], k['days_used'], k['law']['result']) for k in feature['clocks']]}")
    print(f"wrote {len(DIRECTIONS) * 4} pages and index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
