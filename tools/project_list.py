#!/usr/bin/env python3
"""The Projects page: every open project in federal review on one page, each row opening in place to its reviews,
their dated steps and the time-limit clock.

tools/pages.py calls body() and payload(). The list rows are static HTML (filters and search run in site/projects.js);
the steps behind each row are in site/data/projects-open.json, which the page fetches the first time a row opens,
so the page does not carry about 6,000 steps nobody asked for. Without JavaScript a row opens to its Dashboard link.

A step's status is worked out on the Dashboard's own data date (data/projects/summary.json as_of), not the build day:
a step whose target passed after the data was pulled may be done and not yet reported.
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
from projects import OPEN_STATUSES  # noqa: E402  (one definition of an open project)
from project_clock import _usable  # noqa: E402  (a field the normalizer flagged is not a date)

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data/projects"
JSON_PATH = "data/projects-open.json"  # under site/
SOON_DAYS = 30
LIST_ROWS = 12  # rows shown before "Show all", when no filter is set
LIVE = ("In Progress", "Planned")  # a review in one of these can have a step due or overdue
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")

FEDERAL = {
    "Department of Transportation": "DOT", "Department of the Interior": "Interior", "Department of the Army": "Army",
    "Department of Agriculture": "USDA", "Federal Energy Regulatory Commission": "FERC", "Department of Energy": "DOE",
    "Department of Commerce": "Commerce", "Nuclear Regulatory Commission": "NRC", "Department of War": "War Department",
    "Department of Homeland Security": "DHS", "Environmental Protection Agency": "EPA", "Department of Defense": "Defense",
}
STATES = {
    "AK": "Alaska", "AL": "Alabama", "AR": "Arkansas", "AZ": "Arizona", "CA": "California", "CO": "Colorado", "CT": "Connecticut",
    "DE": "Delaware", "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "IA": "Iowa", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana",
    "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana", "MA": "Massachusetts", "MD": "Maryland", "ME": "Maine", "MI": "Michigan",
    "MN": "Minnesota", "MO": "Missouri", "MS": "Mississippi", "MT": "Montana", "NC": "North Carolina", "ND": "North Dakota",
    "NE": "Nebraska", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NV": "Nevada", "NY": "New York", "OH": "Ohio",
    "OK": "Oklahoma", "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VA": "Virginia", "VT": "Vermont", "WA": "Washington", "WI": "Wisconsin",
    "WV": "West Virginia", "WY": "Wyoming", "DC": "District of Columbia", "PR": "Puerto Rico", "VI": "Virgin Islands",
    "GU": "Guam", "AS": "American Samoa", "MP": "Northern Mariana Islands",
}
STATE_NAMES = set(STATES.values())
TYPE_NAMES = {
    "notice_of_intent": "Notice of intent", "scoping": "Scoping", "draft_eis": "Draft impact statement",
    "final_eis": "Final impact statement", "supplemental_draft_eis": "Supplemental draft impact statement",
    "supplemental_final_eis": "Supplemental final impact statement", "record_of_decision": "Record of decision",
    "amended_record_of_decision": "Amended record of decision", "additional_record_of_decision": "Additional record of decision",
    "draft_ea": "Draft environmental assessment", "final_ea": "Final environmental assessment",
    "supplemental_ea": "Supplemental environmental assessment", "ea_determination": "Decision to prepare an assessment",
    "ea_concluded": "Assessment concluded", "final_ea_fonsi": "Finding of no significant impact",
    "draft_fonsi": "Draft finding of no significant impact", "supplemental_fonsi": "Supplemental finding of no significant impact",
    "notice_amended": "Amended notice",
}
STEP_NAMES = (
    (r"Issuance of Notice of Intent.*", "Notice of intent"),
    (r"Official Notice of Availability of a Supplemental Draft EIS.*", "Supplemental draft impact statement"),
    (r"Official Notice of Availability of a Supplemental Final EIS.*", "Supplemental final impact statement"),
    (r"Official Notice of Availability of a Draft EIS.*", "Draft impact statement"),
    (r"Official Notice of Availability of a Final EIS.*", "Final impact statement"),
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
# Project status: the chip it counts under and the word on the row.
STATUS = {"late": "Step overdue", "ok": "On schedule", "none": "No date ahead", "paused": "Paused", "planned": "Planned"}
STATUS_CLASS = {"late": "s-late", "ok": "s-ok", "none": "s-idle", "paused": "s-idle", "planned": "s-idle"}
# The 2023 time limit (NEPA 107(g) as the Fiscal Responsibility Act wrote it), by clock result.
CLOCK = {"overdue": "Past the limit", "missed": "Limit missed", "running": "Inside the limit", "met": "Limit met", "ended": "Review ended"}
CLOCK_CLASS = {"overdue": "s-late", "missed": "s-late", "running": "s-idle", "met": "s-ok", "ended": "s-idle"}
# A step's state in the payload: done, overdue, due soon, scheduled, paused, no date (in a live review),
# not recorded (the review closed without a date for it).
STEP_STATES = ("d", "l", "s", "u", "p", "n", "r")

e = lambda s: html.escape(str(s), quote=True)  # noqa: E731


def _day(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s) if s else None


def step_name(ev: dict) -> str:
    if ev["type"] in TYPE_NAMES:
        return TYPE_NAMES[ev["type"]]
    raw = re.sub(r"\s*\((Agency|Applicant) Action\)$", "", ev.get("name") or ev["type"].replace("_", " ").capitalize())
    for pat, name in STEP_NAMES:
        if re.fullmatch(pat, raw):
            return name
    return raw


def lead_of(agency: str) -> tuple[str, bool]:
    """The short label for a lead agency, and whether it is a state. The Dashboard lists some reviews under a state
    (California 134 open, Texas 24, Utah 11): the state, not a federal agency, leads them, so they are labelled as states."""
    if agency in STATE_NAMES:
        return agency, True
    return FEDERAL.get(agency, agency), False


def load(src: Path | None = None) -> tuple[list[dict], dict]:
    """The open projects with their steps, clocks and status on the Dashboard's data date."""
    src = src or SRC

    def recs(name: str) -> list[dict]:
        return json.loads((src / name).read_text(encoding="utf-8"))["records"]

    summary = json.loads((src / "summary.json").read_text(encoding="utf-8"))
    today = dt.date.fromisoformat(summary["as_of"]["dashboard"])
    procs = {x["id"]: x for x in recs("processes.json")}
    events: dict[str, list[dict]] = collections.defaultdict(list)
    for ev in recs("events.json"):
        events[ev.get("project_id")].append(ev)
    clocks: dict[str, list[dict]] = collections.defaultdict(list)
    for c in recs("clocks.json"):
        if (c.get("law") or {}).get("basis") and c.get("days_used") is not None:
            clocks[c["project_id"]].append(c)
    excluded = collections.defaultdict(list)
    if (src / "excluded.json").exists():
        for row in recs("excluded.json"):
            excluded[row["project_id"]].append(row)
    out = []
    for p in recs("projects.json"):
        if p["current_status"] not in OPEN_STATUSES:
            continue
        steps = []
        for ev in events.get(p["id"], []):
            proc = procs.get(ev["parent_process_id"])
            base, target, actual = (_day(ev.get(k)) if _usable(ev, k) else None for k in ("baseline", "target", "datetime"))
            if proc is None:
                continue
            if ev.get("not_applicable"):
                excluded[p["id"]].append({"id": ev["id"], "name": step_name(ev), "reason": "source_not_applicable",
                                          "not_applicable": True, "parent_process_id": ev["parent_process_id"],
                                          "dates": {k: ev[k] for k in ("datetime", "target", "baseline") if ev.get(k)}})
                continue
            if not (base or target or actual):
                excluded[p["id"]].append({"id": ev["id"], "name": step_name(ev), "reason": "unusable_dates",
                                          "not_applicable": False, "parent_process_id": ev["parent_process_id"]})
                continue
            done = actual is not None and actual <= today
            now = actual if done else target
            live = proc["status"] in LIVE
            if done:
                st = "d"
            elif not live:  # a paused review, or one closed (complete, cancelled) with this step never dated as done
                st = "p" if proc["status"] == "Paused" else "r"
            elif now is None:
                st = "n"
            elif now < today:
                st = "l"
            elif (now - today).days <= SOON_DAYS:
                st = "s"
            else:
                st = "u"
            steps.append({"proc": proc["id"], "action": ACTION_NAMES.get(proc["type_label"], proc["type_label"]),
                          "agency": proc["lead_agency"], "name": step_name(ev), "base": base, "now": now, "st": st})
        open_steps = [s for s in steps if s["st"] in ("l", "s", "u")]
        overdue = sorted((s for s in open_steps if s["st"] == "l"), key=lambda s: s["now"])
        ahead = sorted((s for s in open_steps if s["st"] != "l"), key=lambda s: s["now"])
        if p["current_status"] == "Paused":
            status = "paused"
        elif p["current_status"] == "Planned":
            status = "planned"
        elif overdue:
            status = "late"
        elif ahead:
            status = "ok"
        else:
            status = "none"
        short, is_state = lead_of(p["lead_agency"])
        cl = sorted(clocks.get(p["id"], []), key=lambda c: (c["status"] == "complete", c["start"]["date"]))
        out.append({"id": p["id"], "n": p["id"].split(":", 1)[1], "title": " ".join(p["title"].split()), "lead": p["lead_agency"],
                    "lead_short": short, "state_led": is_state, "bureau": p.get("lead_bureau") or "",
                    "state": p.get("state") or "", "sector": p.get("sector") or "", "sponsor": (p.get("sponsor") or "").strip(),
                    "url": p["url"], "category": p.get("category") or "Not reported", "steps": steps, "undated": excluded[p["id"]], "status": status, "clocks": cl,
                    # the step to watch: the next one ahead, or the most recent one the project is stuck on
                    "next": ahead[0] if ahead else overdue[-1] if overdue else None})
    if not out:
        raise SystemExit("project_list: data/projects holds no open project")
    return out, summary


def sort_key(p: dict) -> tuple:
    """Soonest step ahead first, then projects stuck on an overdue step (the most recent first), then the rest."""
    n = p["next"]
    if n and n["st"] != "l":
        return (0, n["now"].toordinal(), p["title"].lower())
    if n:
        return (1, -n["now"].toordinal(), p["title"].lower())
    return (2, 0, p["title"].lower())


def fmt(d: dt.date) -> str:
    return f"{MONTHS[d.month - 1]} {d.day}, {d.year}"


def state_name(code: str) -> str:
    return STATES.get(code, code) if code else "No state listed"


def clock_key(p: dict) -> str:
    return p["clocks"][0]["law"]["result"] if p["clocks"] else ""


def row(p: dict, more: bool) -> str:
    n = p["next"]
    undated = p.get("undated", [])
    na = sum(x["not_applicable"] and x["reason"] != "no_action" for x in undated)
    missing = sum(x["reason"] == "no_action" for x in undated)
    unknown = len(undated) - na - missing
    evidence = (f'<p>Outside the dated timeline: {unknown} dates unknown or unusable; {na} not applicable; '
                f'{missing} without an action ID. These do not establish delay or completion. '
                '<a href="https://github.com/pranava0x0/permittingreform/blob/main/data/projects/excluded.json">Undated source records</a></p>') if undated else ""
    n = p["next"]
    if n:
        late = n["st"] == "l"
        nxt = (f'<span class="next{" is-late" if late else ""}"><span class="nn">{e(n["name"])}</span> '
               f'<time datetime="{n["now"].isoformat()}">{fmt(n["now"])}</time></span>')
    else:
        nxt = '<span class="next none">No dated step ahead</span>'
    where = state_name(p["state"])
    if p["state_led"]:
        who = "state-led" if p["lead_short"] == where else f'led by {p["lead_short"]}'
        meta = f"{where} · {who}"
    else:
        meta = f'{where} · {p["lead_short"]}'
    # Search reads the row's own text plus these words, which the row does not show.
    text = " ".join(dict.fromkeys(w for w in (p["lead"], p["bureau"], p["sponsor"], p["sector"]) if w)).lower()
    attrs = (f'data-status="{p["status"]}" data-agency="{e(p["lead_short"])}" data-state="{e(p["state"])}" '
             f'data-clock="{clock_key(p)}" data-text="{e(text)}"' + (" data-more" if more else ""))
    # The status class sits on the summary, so it does not tint the steps the row opens to.
    return (f'<li class="prow" {attrs}><details id="p-{e(p["n"])}"><summary class="{STATUS_CLASS[p["status"]]}">'
            f'<span class="pt">{e(p["title"])}</span><span class="pm">{e(meta)}</span>{nxt}'
            f'<span class="st">{STATUS[p["status"]]}</span></summary>'
            f'<div class="pbody" data-pid="{e(p["n"])}"><p>Dashboard category: {e(p.get("category", "Not reported"))}</p>{evidence}<a class="dash" href="{e(p["url"])}">On the Dashboard</a></div>'
            f'</details></li>')


def body(projects: list[dict], summary: dict) -> str:
    today = dt.date.fromisoformat(summary["as_of"]["dashboard"])
    ranked = sorted(projects, key=sort_key)
    c = collections.Counter(p["status"] for p in projects)
    chips = [("", "All", len(projects), "")] + [(k, w, c[k], " " + STATUS_CLASS[k]) for k, w in STATUS.items() if c[k]]
    chip_html = "".join(f'<a class="chip{cls}" href="?status={k}" data-status="{k}"{" aria-current=\"true\"" if not k else ""}>'
                        f'<b>{n}</b><span>{w}</span></a>' for k, w, n, cls in chips)

    def opts(pairs: collections.Counter, label) -> str:
        return "".join(f'<option value="{e(v)}">{e(label(v))} ({n})</option>' for v, n in sorted(pairs.items(), key=lambda kv: label(kv[0])))

    fed = collections.Counter(p["lead_short"] for p in projects if not p["state_led"])
    st_led = collections.Counter(p["lead_short"] for p in projects if p["state_led"])
    agency = (f'<option value="">Any agency</option><optgroup label="Federal">{opts(fed, str)}</optgroup>'
              + (f'<optgroup label="A state leads">{opts(st_led, str)}</optgroup>' if st_led else ""))
    states = '<option value="">Any state</option>' + opts(collections.Counter(p["state"] for p in projects if p["state"]), state_name)
    ck = collections.Counter(clock_key(p) for p in projects if p["clocks"])
    clock = ('<option value="">Any</option>' + "".join(f'<option value="{k}">{w} ({ck[k]})</option>' for k, w in CLOCK.items() if ck[k]))
    rows = "".join(row(p, i >= LIST_ROWS) for i, p in enumerate(ranked))
    with_clock = sum(1 for p in projects if p["clocks"])
    return f"""<section class="phead"><h1>Projects in federal review</h1></section>
<p class="tally">{with_clock} held to the 2023 time limits</p>
<nav class="chips" aria-label="More projects"><a href="federal-projects.html">All federal projects, before and after signing</a></nav>
<nav class="chips fchips" aria-label="Filter by status">{chip_html}</nav>
<form class="filters" role="search" aria-label="Filter projects" action="projects.html">
<label class="f-q"><span class="vh">Search projects</span><input type="search" name="q" placeholder="Search projects" autocomplete="off"></label>
<button type="button" class="f-toggle" aria-expanded="false" aria-controls="f-sel" hidden>Filters</button><div class="f-sel" id="f-sel">
<label><span>Lead agency</span><select name="agency">{agency}</select></label>
<label><span>State</span><select name="state">{states}</select></label>
<label><span>2023 time limit</span><select name="clock">{clock}</select></label>
</div>
</form>
<p class="readout" aria-live="polite" hidden><span data-count></span> <button type="button" data-clear>Clear</button></p>
<ol class="plist">{rows}</ol>
<button type="button" class="all" data-show-all hidden>Show all {len(projects)}</button>
<p class="src">Permitting Dashboard, {fmt(today)}. Steps are as the lead agency reports them.</p>"""


def payload(projects: list[dict], summary: dict) -> dict:
    """What a row shows when it opens: each review's steps (name, planned date, date, state) and the clock."""
    out = {}
    for p in projects:
        by_proc: dict[str, list[dict]] = collections.defaultdict(list)
        for s in p["steps"]:
            by_proc[s["proc"]].append(s)
        n = p["next"]

        def rank(kv, n=n):  # the review holding the next step, then the environmental reviews, then by when each began
            ss = kv[1]
            return (0 if n and n["proc"] == kv[0] else 1, 0 if "Environmental" in ss[0]["action"] else 1,
                    min((s["base"] or s["now"]) for s in ss), kv[0])

        reviews = []
        for proc, ss in sorted(by_proc.items(), key=rank):
            ss.sort(key=lambda s: ((s["now"] or s["base"]), s["name"]))
            reviews.append([ss[0]["action"], ss[0]["agency"],
                            [[s["name"], s["base"].isoformat() if s["base"] and s["base"] != s["now"] else None,
                              s["now"].isoformat() if s["now"] else None, s["st"]] for s in ss]])
        rec: dict = {"r": reviews}
        rec["g"] = p.get("category", "Not reported")
        if p.get("undated"):
            rec["u"] = [[x["name"], "No parent action reported" if x["reason"] == "no_action" else
                         "Not applicable (dates also reported)" if x["reason"] == "source_not_applicable" else "Date unusable" if x["reason"] == "unusable_dates" else "Not applicable" if x["not_applicable"] else "Date unknown", x["id"], x["parent_process_id"], x.get("dates")]
                        for x in p["undated"]]
        if p["clocks"]:
            c = p["clocks"][0]
            rec["c"] = [c["review"], c["law"]["limit"], c["law"]["limit_days"], c["days_used"], c["law"]["result"], c["start"]["date"], c["law"]["due"]]
        if p["state_led"]:
            rec["s"] = p["bureau"] or p["lead_short"]
        out[p["n"]] = rec
    return {"as_of": summary["as_of"]["dashboard"], "steps": list(STEP_STATES), "projects": out}


def write_payload(projects: list[dict], summary: dict, site: Path) -> Path:
    path = site / JSON_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload(projects, summary), ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")
    return path


if __name__ == "__main__":
    ps, sm = load()
    print(collections.Counter(p["status"] for p in ps), len(json.dumps(payload(ps, sm), separators=(",", ":"))))
