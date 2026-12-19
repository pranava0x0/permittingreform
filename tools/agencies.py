#!/usr/bin/env python3
"""What the Senate-passed text asks of each federal agency.

  python3 tools/agencies.py merge     # parts A-D and the DOE/FERC/Interior pass -> data/agencies.json
  python3 tools/agencies.py check     # the checks the build runs, on their own

data/agencies.json lists, section by section, each action the passed text gives a federal actor:
the agency the text names to lead it and the agencies it names in support, each with the words of the
text that name them (a span the build finds exactly once in the section), and agencies the text does
not name that have a stake in the action (`equities`, each with a reason). A section may also list
`state_dates`: dates the text sets for States rather than for a federal actor, each with what happens,
the date, and a span of the text with its printed page and lines (checked against the print).

Research input: data/research/agencies-2026-12-01/ (CONTRACT.md, part-*.json).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import billtext  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/agencies.json"
REGISTRY = ROOT / "data/agency_registry.json"
RESEARCH = ROOT / "data/research/agencies-2026-12-01"
SECTIONS = ROOT / "data/bill/passed_sections.json"
KINDS = ("rule", "report", "decision", "program", "funding", "deadline", "consultation", "study", "data", "staffing", "other")
ROLES = ("consulted", "concurs", "coordinates", "jointly", "receives", "provides", "reviews", "other")
IMPLEMENTATION = ROOT / "data/implementation.json"
STATUSES = ("in_progress", "done")
# One-time duties the tracker follows: an agency issues, builds, funds, studies or reports something once
# (or on a schedule). The rest are standing rules that apply in each review or permit.
TRACKED_KINDS = ("rule", "report", "program", "funding", "study", "data", "staffing")
TITLE_WORDS = 7
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def clock(deadline: str | None) -> dict | None:
    """What a deadline counts from. enactment: {n, unit}; date: a calendar date; recurring: a yearly or periodic
    duty; review: a clock that starts with each review, permit or filing, so it has no single due date."""
    if not deadline:
        return None
    m = re.search(r"(\d+|one|two|three|four|five|six)\s+(day|month|year)s?\s+after (?:the|that) date of (?:the )?enactment", deadline, re.I)
    if m:
        n = int(m[1]) if m[1].isdigit() else WORDS[m[1].lower()]
        return {"type": "enactment", "n": n, "unit": m[2].lower()}
    m = re.search(r"(" + "|".join(MONTHS) + r") (\d{1,2}), (\d{4})", deadline)
    if m:
        day = f"{m[3]}-{MONTHS.index(m[1]) + 1:02d}-{int(m[2]):02d}"
        # "During the period ... ending September 30, 2033" limits how long an authority lasts; it is not a due date.
        if re.match(r"\s*during the period|through|until", deadline, re.I) or re.search(r"\bending\b", deadline, re.I):
            return {"type": "sunset", "date": day}
        return {"type": "date", "date": day}
    if re.search(r"each year|annually|every \d+ years|once every|of each year|applicable year|biennial|each of fiscal years", deadline, re.I):
        return {"type": "recurring"}
    # A one-time duty whose clock starts at another implementation step (a proposed rule, guidelines the
    # agency must first identify, an appropriation, an investigation it opens): tracked, but with no date
    # until that step happens. Clocks that start with each application, permit, filing or document are
    # standing rules for every review.
    if re.search(r"proposed rul|proposed revisions|notice of proposed rulemaking|after identifying|appropriation is made|"
                 r"initiation of an investigation|first April 1 after the date of enactment", deadline, re.I):
        return {"type": "after_event"}
    return {"type": "review"}


def due_date(enacted: str, c: dict) -> str:
    """The day a clock counted from enactment runs out."""
    import datetime as dt
    d = dt.date.fromisoformat(enacted)
    if c["unit"] == "day":
        return (d + dt.timedelta(days=c["n"])).isoformat()
    months = c["n"] * (12 if c["unit"] == "year" else 1)
    y, mo = divmod(d.month - 1 + months, 12)
    import calendar
    day = min(d.day, calendar.monthrange(d.year + y, mo + 1)[1])
    return dt.date(d.year + y, mo + 1, day).isoformat()




def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def occurrences(lines: list, quote: str) -> int:
    """How many times a quote sits in a section, on the same word boundaries billtext.locate uses."""
    flat, _ = billtext.flat_index(lines)
    q = billtext.norm(quote)
    if not q:
        return 0
    return sum(1 for m in re.finditer(re.escape(q), flat)
               if not (m.start() and flat[m.start() - 1].isalnum()) and not (m.end() < len(flat) and flat[m.end()].isalnum()))


def merge() -> int:
    parts = sorted(RESEARCH.glob("part-*.json"))
    sections = []
    for p in parts:
        sections += load(p)["sections"]
    sections.sort(key=lambda s: int(s["section"]))
    registry = load(REGISTRY)["agencies"]
    for s in sections:
        for a in s["actions"]:
            a.pop("offices", None)
    doc = {
        "_about": __doc__.split("\n\n", 2)[2].split("\n\nResearch input")[0].replace("\n", " "),
        "text": "Senate-passed text of H.R. 2347 (SA 6883 as adopted November 18, 2026)",
        "sections": sections,
    }
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    n = sum(len(s["actions"]) for s in sections)
    print(f"agencies: {len(sections)} sections, {n} actions from {len(parts)} parts -> {OUT.relative_to(ROOT)}")
    return 0


def build(errors: list[str], doc: dict | None = None, registry: dict | None = None, passed: dict | None = None) -> dict | None:
    """Check data/agencies.json against the passed text and the registry; add an index by agency."""
    if doc is None:
        if not OUT.exists():
            return None
        doc = load(OUT)
    registry = registry if registry is not None else load(REGISTRY)["agencies"]
    passed = passed if passed is not None else {s["number"]: s for s in load(SECTIONS)["sections"]}
    doc.pop("_about", None)
    sub_path = ROOT / "data/bill/substitute_sections.json"
    clean_heads = {x["number"]: x["heading"] for x in load(sub_path)["sections"]} if sub_path.exists() else {}
    seen_ids: set[str] = set()
    seen_secs: set[str] = set()
    index: dict[str, dict[str, list[str]]] = {}

    def add(agency: str, role: str, action: str) -> None:
        for key in {agency, registry.get(agency, {}).get("parent", agency)}:
            index.setdefault(key, {"lead": [], "support": [], "equity": []})
            if action not in index[key][role]:
                index[key][role].append(action)

    def span_ok(where: str, sec: dict, text: str, what: str) -> None:
        n = occurrences(sec["lines"], text)
        if n != 1:
            errors.append(f"{where}: {what} is in Sec. {sec['number']} {n} times, not once: {text[:70]!r}")

    for s in doc["sections"]:
        num = s.get("section")
        sec = passed.get(num)
        if not sec:
            errors.append(f"agencies: Sec. {num} is not in the passed text")
            continue
        if num in seen_secs:
            errors.append(f"agencies: Sec. {num} is listed twice")
        seen_secs.add(num)
        # The engrossed print's contents page breaks long headings with hyphens; the substitute's headings are clean.
        s["heading"] = clean_heads.get(num, sec["heading"])
        s["title"] = " ".join(x for x in (sec.get("title"), sec.get("title_heading")) if x)
        s["division"] = " ".join(x for x in (sec.get("division"), sec.get("division_heading")) if x)
        for d in s.get("state_dates", []):
            where = f"agencies Sec. {num} state date {d.get('date')!r}"
            if not (str(d.get("what", "")).strip() and str(d.get("date", "")).strip()):
                errors.append(f"{where}: needs what and date")
            # `on` is the calendar day the pages sort and print: the date itself, or the day it names in parentheses.
            m = re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("date", ""))) or re.search(r"\((" + "|".join(MONTHS) + r") (\d{1,2}), (\d{4})\)$", str(d.get("date", "")))
            if not m:
                errors.append(f"{where}: the date is YYYY-MM-DD or ends with a day in parentheses, like (June 3, 2028)")
            else:
                d["on"] = m[0] if m.re.pattern.startswith(r"\d") else f"{m[3]}-{MONTHS.index(m[1]) + 1:02d}-{int(m[2]):02d}"
            span_ok(where, sec, d.get("span", ""), "the span")
            at = billtext.locate(sec["lines"], d.get("span", ""))
            if at and (d.get("page"), d.get("lines")) != (at["p1"], f"{at['l1']}-{at['l2']}"):
                errors.append(f"{where}: the span is at page {at['p1']}, lines {at['l1']}-{at['l2']}, "
                              f"not page {d.get('page')}, lines {d.get('lines')}")
        if not s["actions"] and not s.get("none"):
            errors.append(f"agencies Sec. {num}: no actions and no sentence saying why")
        for a in s["actions"]:
            where = f"agencies {a.get('id')}"
            if a.get("id") in seen_ids or not str(a.get("id", "")).startswith(num + "-"):
                errors.append(f"{where}: ids are unique and start with the section number")
            seen_ids.add(a.get("id"))
            if not str(a.get("action", "")).strip():
                errors.append(f"{where}: missing action")
            if a.get("kind") not in KINDS:
                errors.append(f"{where}: unknown kind {a.get('kind')!r}")
            if a.get("deadline"):
                span_ok(where, sec, a["deadline"], "the deadline")
            named = set()
            for role in ("lead", "support"):
                for x in a.get(role, []):
                    ag = x.get("agency")
                    if ag not in registry:
                        errors.append(f"{where}: unknown agency {ag!r} in {role}")
                        continue
                    if role == "lead" and registry[ag]["kind"] == "other":
                        errors.append(f"{where}: {ag} cannot lead; the text gives actions to federal agencies")
                    if role == "support" and x.get("role") not in ROLES:
                        errors.append(f"{where}: unknown support role {x.get('role')!r}")
                    if not x.get("span"):
                        errors.append(f"{where}: {role} {ag} has no span from the text")
                    else:
                        span_ok(where, sec, x["span"], f"the {role} span for {ag}")
                    if x.get("via"):
                        span_ok(where, sec, x["via"], f"the via span for {ag}")
                    named.add(ag)
                    add(ag, "lead" if role == "lead" else "support", a["id"])
            for x in a.get("equities", []):
                ag = x.get("agency")
                if ag not in registry:
                    errors.append(f"{where}: unknown agency {ag!r} in equities")
                elif ag in named:
                    errors.append(f"{where}: {ag} is named in the text, so it is not an unnamed equity")
                elif not str(x.get("why", "")).strip():
                    errors.append(f"{where}: equity {ag} has no reason")
                else:
                    add(ag, "equity", a["id"])
    track = load(IMPLEMENTATION) if IMPLEMENTATION.exists() else {"enacted": None, "status": {}}
    track.pop("_about", None)
    if track.get("enacted") and not (track["enacted"].get("date") and track["enacted"].get("source", {}).get("url")):
        errors.append("implementation: enacted needs a date and a source")
    for aid, st in track.get("status", {}).items():
        where = f"implementation {aid}"
        if aid not in seen_ids:
            errors.append(f"{where}: no such action")
        if st.get("status") not in STATUSES:
            errors.append(f"{where}: status is one of {STATUSES}")
        for key in ("date", "quote"):
            if not st.get(key):
                errors.append(f"{where}: missing {key}")
        if not st.get("source", {}).get("url"):
            errors.append(f"{where}: a status needs a source")
    for s in doc["sections"]:
        for a in s["actions"]:
            c = clock(a.get("deadline"))
            if c:
                a["clock"] = c
            a["tracked"] = a["kind"] in TRACKED_KINDS or bool(c and c["type"] in ("enactment", "date", "recurring", "after_event", "sunset"))
            if c and c["type"] == "enactment" and track.get("enacted"):
                a["due"] = due_date(track["enacted"]["date"], c)
            # A deadline row on the site shows the title; the action sentence runs up to 75 words.
            title = a.get("title")
            if c and c["type"] in ("enactment", "date") and not title:
                errors.append(f"agencies {a['id']}: a dated deadline needs a short title")
            if title is not None and not (str(title).strip() and len(str(title).split()) <= TITLE_WORDS and not str(title).endswith(".")):
                errors.append(f"agencies {a['id']}: a title is 1 to {TITLE_WORDS} words with no closing period: {title!r}")
    doc["implementation"] = track
    doc["index"] = {k: v for k, v in sorted(index.items())}
    doc["registry"] = registry
    return doc


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "merge":
        return merge()
    errors: list[str] = []
    doc = build(errors)
    for e in errors:
        print(e)
    if doc is None:
        print("agencies: data/agencies.json does not exist; run merge")
        return 1
    n = sum(len(s["actions"]) for s in doc["sections"])
    print(f"agencies: {len(doc['sections'])} sections, {n} actions, {len(doc['index'])} agencies; {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
