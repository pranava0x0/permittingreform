"""Bake the tracker's data into the static site.

Reads the source-of-truth files under data/ and writes (site/bill.pdf, the
same-origin copy that makes #page=N links work, is committed as is):
  site/data/core.js   window.PR_DATA  (summaries, comparison, positions issues, recent news)
  site/data/bill.js   window.PR_BILL  (full bill text as paragraphs with page and line cites)
  site/data/takes.js  window.PR_TAKES (outside readings; section pages load it on demand)
  site/data/news.js   window.PR_NEWS  (timeline, people, votes; the News pages load it on demand)
  site/data/media.js  window.PR_MEDIA (coverage items; Coverage and Positions load it on demand)
  site/data/amend.js  window.PR_AMEND (the November 7 substitute against the September text, and
                      other amendments; the Amendments pages load it on demand)
  site/amendments.html the same, without JavaScript
  site/llms.txt       compact agent index
  site/llms-full.txt  full text and analysis
  site/sections/*.md  cited analysis and statutory text, one section per file
  site/data/*.json    browser-equivalent JSON
  site/reading.html   section index without JavaScript
  site/sitemap.xml    crawlable HTML entry points

Fails loud (exit 1) on any dangling reference or unverifiable bill quote.
Standard library only. Output is deterministic: running it twice changes nothing.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import re
import unicodedata
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agencies as agencymap  # noqa: E402
import amendments  # noqa: E402
import s5848  # noqa: E402
import recommend  # noqa: E402
import xlsx  # noqa: E402
import billtext  # noqa: E402
import asamended  # noqa: E402
import claims as claimrefs  # noqa: E402
import pages  # noqa: E402
import roll_call  # noqa: E402
import house_roll_call  # noqa: E402

ROOT = billtext.ROOT
DATA = ROOT / "data"
SITE = ROOT / "site"
SITE_URL = "https://pranava0x0.github.io/permittingreform/"
REPO_URL = "https://github.com/pranava0x0/permittingreform"
PDF_NAME = "bill.pdf"
# The date the datasets were last captured and checked. Bump on a data refresh, not on a rebuild.
DATA_AS_OF = "2026-12-26"
# The day a build is for. The latest step is the newest timeline milestone on or before that day, and a
# `next` whose day has passed is left out of every output: core data, llms.txt, llms-full.txt and the
# no-script pages. A committed build is dated to DATA_AS_OF, so it stays deterministic and ci can prove
# it matches data/; the Pages deploy sets SITE_TODAY to the day it runs, and runs daily, so the live
# site drops a passed notice on its own.
BUILD_DAY = os.environ.get("SITE_TODAY") or DATA_AS_OF
if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", BUILD_DAY):
    raise SystemExit(f"build: SITE_TODAY must be YYYY-MM-DD, got {BUILD_DAY!r}")

PRIOR_BILLS = [
    {"label": "SPEED Act (H.R. 4776), engrossed in House", "url": "https://www.govinfo.gov/content/pkg/BILLS-119hr4776eh/html/BILLS-119hr4776eh.htm"},
    {"label": "Energy Permitting Reform Act of 2024 (S. 4753), reported in Senate", "url": "https://www.govinfo.gov/content/pkg/BILLS-118s4753rs/html/BILLS-118s4753rs.htm"},
]

OPTIONAL = {"timeline": "events", "people": "people", "media": "items"}
EFFECTS = {"narrows", "expands", "changes"}


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_js(var: str, value) -> str:
    body = json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"window.{var}={body};\n"


NEWS_KEYS = ("timeline", "people", "media")
# Loaded with the lists above, but not lists themselves: the Senate roll calls, what House members
# have said about their vote, and the published estimates.
NEWS_EXTRA = ("votes", "house", "estimates")


def section_owners(a: dict | None) -> dict:
    """For each section of the passed text: the agencies it names to lead and in support (by department or
    agency short name, bureaus folded in), and how many actions the Implementation map holds for it."""
    if not a:
        return {}
    reg = a["registry"]
    name = lambda k: reg[reg[k].get("parent", k)]["short"]
    roles = {v["short"] for v in reg.values() if v.get("kind") == "role"}
    out = {}
    for sec in a["sections"]:
        lead, support, led = [], [], {}
        for x in sec["actions"]:
            for n in x.get("lead", []):
                led[name(n["agency"])] = led.get(name(n["agency"]), 0) + 1
                if name(n["agency"]) not in lead:
                    lead.append(name(n["agency"]))
            for n in x.get("support", []):
                if reg[n["agency"]]["kind"] not in ("other",) and name(n["agency"]) not in support:
                    support.append(name(n["agency"]))
        lead.sort(key=lambda k: (k in roles, -led[k]))
        out[sec["section"]] = {"lead": lead, "support": [x for x in support if x not in lead], "actions": len(sec["actions"])}
    return out


def browser_core(core: dict) -> dict:
    """What core.js carries on every page. The outside readings (takes.js) and
    the timeline, people and media (news.js) load on demand; the Overview gets
    its short lists from "recent"."""
    out = {k: v for k, v in core.items() if k not in ("takes", "amend", "agencies") and k not in NEWS_KEYS + NEWS_EXTRA}
    out["amend_index"] = amendments.index(core.get("amend"))
    out["owners"] = section_owners(core.get("agencies"))
    out["coming_due"] = coming_due(core.get("agencies"))
    media = sorted(core["media"], key=lambda it: it["date"], reverse=True)[:6]
    marks = sorted((e for e in core["timeline"] if e.get("milestone")), key=lambda e: e["date"], reverse=True)[:6]
    out["recent"] = {
        "media": [{k: it[k] for k in ("url", "title", "outlet", "date")} for it in media],
        "milestones": [{k: e[k] for k in ("id", "date", "title")} for e in marks],
        "counts": {k: len(core[k]) for k in NEWS_KEYS},
        "positions": positions_summary(core),
        "votes": [{k: rc[k] for k in ("number", "date", "question", "yeas", "nays", "not_voting")} for rc in core["votes"]["roll_calls"]],
        "house": {"tally": [[g[1], g[3]] for g in core["house"]["summary"] if g[3]], "voting": core["house"]["voting"]},
        "implementation": ({"actions": sum(len(x["actions"]) for x in core["agencies"]["sections"]),
                            "tracked": sum(1 for x in core["agencies"]["sections"] for a in x["actions"] if a.get("tracked"))}
                           if core.get("agencies") else None),
        "house_votes": [{k: rc[k] for k in ("number", "date", "question", "yeas", "nays", "not_voting")} for rc in core["votes"].get("house_roll_calls", []) if rc.get("measure") == "H.R. 2347"],
        "estimates": {"count": len(core["estimates"]["estimates"]), "publishers": len({e["publisher"] for e in core["estimates"]["estimates"]})},
    }
    return out


def coming_due(a: dict | None) -> list[dict]:
    """Every action with a due date, soonest first, for the Overview's "Coming due" list. The page drops the
    ones already past on the reader's own date."""
    if not a or not (a["implementation"].get("enacted") or {}).get("date"):
        return []
    enacted = dt.date.fromisoformat(a["implementation"]["enacted"]["date"])
    out = []
    for r in agency_rows(a):
        if r["days_after_enactment"] == "":
            continue
        out.append({"date": (enacted + dt.timedelta(days=r["days_after_enactment"])).isoformat(), "id": r["id"],
                    "section": r["id"].split("-")[0], "heading": r["section_heading"], "action": r["action_summary"],
                    "agency": r["agency_statute"]})
    return sorted(out, key=lambda x: (x["date"], x["section"], x["id"]))


def positions_summary(core: dict) -> dict:
    """Counts for the Overview's link to the Positions page. Stances come from
    the people and groups tracked (one per voice; a media item's stance belongs
    to that item, not to a person); letters are media items with a letter."""
    stances = [p["stance"] for p in core["people"]]
    out = {k: stances.count(k) for k in ("supports", "opposes", "mixed")}
    out["letters"] = sum(1 for it in core["media"] if it.get("letter") and it["date"] >= core["meta"]["released"])
    return out


def browser_news(core: dict) -> dict:
    """The whole research set, as data/news.json publishes it."""
    return {k: core[k] for k in NEWS_KEYS + NEWS_EXTRA}


# The media list is 80% of the research set and only Coverage and Positions read it, so the browser gets it
# as its own bundle (media.js). Timeline, Votes and People load news.js alone.
def browser_news_js(core: dict) -> dict:
    return {k: core[k] for k in NEWS_KEYS + NEWS_EXTRA if k != "media"}


VOTE_CAST = ("Yea", "Nay", "Not Voting")
# What the Senate's "required" field means in votes. A threshold the map does not know is a build error.
VOTE_REQUIRED = {"3/5": "three-fifths of all senators (60 votes)", "1/2": "a majority of senators voting"}
PARTIES = (("R", "Republicans"), ("D", "Democrats"), ("I", "Independents"))


def load_votes(people: list[dict], errors: list[str], doc: dict | None = None) -> dict:
    """Senate roll calls on the bill's vehicle. The member list must add up to the
    printed tally, or the page would show a count the names do not support. Every
    field copied from the Senate's XML, each senator's vote included, must equal the
    file committed under data/votes/. Each senator the tracker holds a stated
    position for gets that person's id."""
    doc = doc if doc is not None else load(DATA / "votes.json")
    senators = {}
    def fold(name: str) -> str:
        return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()

    def surname(name: str) -> str:
        return fold(name.split()[-1])

    for p in people:
        if p.get("inside_government") and p["sector"] == "congress" and "Senate" in p["affiliation"]:
            senators.setdefault(surname(p["name"]), []).append(p)
    for rc in doc["roll_calls"]:
        where = f"votes {rc['number']}"
        raw = roll_call.RAW / Path(str(rc.get("xml_url", ""))).name
        if raw.suffix != ".xml" or not raw.is_file():
            errors.append(f"{where}: the Senate XML is not committed under data/votes/; run tools/roll_call.py {rc['number']}")
        else:
            errors += [f"{where}: {d}" for d in roll_call.differences(rc, roll_call.read(raw))]
        cast = [m[3] for m in rc["members"]]
        if set(cast) - set(VOTE_CAST):
            errors.append(f"{where}: unknown vote value {sorted(set(cast) - set(VOTE_CAST))}")
        tally = (cast.count("Yea"), cast.count("Nay"), cast.count("Not Voting"))
        if tally != (rc["yeas"], rc["nays"], rc["not_voting"]):
            errors.append(f"{where}: members add up to {tally}, the record says {(rc['yeas'], rc['nays'], rc['not_voting'])}")
        if len({(m[0], m[2]) for m in rc["members"]}) != len(rc["members"]):
            errors.append(f"{where}: a senator is listed twice")
        shared = {s for s in map(surname, (m[0] for m in rc["members"])) if [surname(m[0]) for m in rc["members"]].count(s) > 1}
        for m in rc["members"]:
            held = [p for p in senators.get(surname(m[0]), []) if p.get("party", m[1]) == m[1]]
            if surname(m[0]) in shared:
                # Two senators share this surname (the Scotts), so only the full name tells them apart.
                held = [p for p in held if fold(p["name"]) == fold(m[0])]
            del m[4:]
            if len(held) == 1:
                m.append(held[0]["id"])
        ids = [m[4] for m in rc["members"] if len(m) > 4]
        if len(ids) != len(set(ids)):
            errors.append(f"{where}: one tracked senator is linked to two names in the roll call")
        # What senators said about this vote (their reason or view), each checked against the vote they cast.
        cast_by = {(fold(m[0]), m[2]): m[3] for m in rc["members"]}
        for st in rc.get("said", []):
            w = f"{where} said {st.get('name')}"
            for key in ("name", "state", "vote", "basis", "kind", "date", "quote", "url", "outlet"):
                if not str(st.get(key, "")).strip():
                    errors.append(f"{w}: missing {key}")
            got = cast_by.get((fold(st.get("name", "")), st.get("state")))
            if got is None:
                errors.append(f"{w}: not in this roll call")
            elif got != st.get("vote"):
                errors.append(f"{w}: says {st.get('vote')!r}; the roll call shows {got!r}")
            if st.get("basis") == "reported" and not st.get("speaker"):
                errors.append(f"{w}: a reported row names the outlet as speaker")
        if rc["required"] not in VOTE_REQUIRED:
            errors.append(f"{where}: unknown threshold {rc['required']!r}")
        rc["required_text"] = VOTE_REQUIRED.get(rc["required"], rc["required"])
        rc["parties"] = [[code, *(sum(1 for m in rc["members"] if m[1] == code and m[3] == v) for v in VOTE_CAST)]
                         for code, _ in PARTIES if any(m[1] == code for m in rc["members"])]
        linked = {m[4] for m in rc["members"] if len(m) > 4}
        for p in people:
            # A sitting senator the tracker holds a position for must appear in every roll call.
            if p.get("inside_government") and p["sector"] == "congress" and p["affiliation"].startswith("U.S. Senate") and p["id"] not in linked:
                errors.append(f"{where}: {p['name']} is held as a senator and matches no name in the roll call")
    return doc


HOUSE_CAST = ("Yea", "Nay", "Present", "Not Voting")
# What a member said after a House roll call about their own vote: their release, post, floor remarks or an interview.
HOUSE_AFTER_KINDS = ("release", "x_post", "floor", "interview", "letter")


def load_passed(errors: list[str]) -> dict | None:
    """The text both chambers passed (the GPO print, site/passed.pdf) and its wording changes from the
    November 7 substitute. Each change quotes both texts; each quote must sit once in its section."""
    path = DATA / "bill/passed_changes.json"
    secs_path = DATA / "bill/passed_sections.json"
    if not path.exists() or not secs_path.exists():
        return None
    doc = load(path)
    doc.pop("_about", None)
    passed = load(secs_path)
    pdf = SITE / "passed.pdf"
    import hashlib as _h
    if not pdf.exists() or _h.sha256(pdf.read_bytes()).hexdigest() != passed["meta"]["pdf_sha256"]:
        errors.append("passed: site/passed.pdf differs from the parsed text; run tools/parse_bill.py --version passed")
    new_by = {x["number"]: x for x in passed["sections"]}
    old_by = {x["number"]: x for x in load(DATA / "bill/substitute_sections.json")["sections"]}
    for c in doc["changes"]:
        where = f"passed change {c.get('section')}"
        for key, by in (("old", old_by), ("new", new_by)):
            sec = by.get(c.get("section"))
            n = agencymap.occurrences(sec["lines"], c.get(key, "")) if sec else 0
            if n != 1:
                errors.append(f"{where}: the {key} span is in the section {n} times, not once")
        if not str(c.get("note", "")).strip():
            errors.append(f"{where}: missing note")
        loc = billtext.locate(new_by[c["section"]]["lines"], c["new"]) if c.get("section") in new_by else None
        if loc:
            c["page"] = loc.get("p1") or loc.get("page")
    doc["pdf"] = "passed.pdf"
    doc["pages"] = {x["number"]: [x["page_start"], x["page_end"]] for x in passed["sections"]}
    return doc


def load_house_votes(doc: dict, house: dict, errors: list[str], roster: dict | None = None) -> None:
    """House roll calls on the bill, each member keyed by Bioguide id. Every field copied from the
    Clerk's XML must equal the committed file under data/votes/house/. A member's full name and
    district come from the Clerk's member list; a member the list does not hold yet keeps the
    name the roll call prints. What members said after a vote (house.json `after_vote`) must name
    a roll call held here and a member who voted in it, and record the vote the roll call shows."""
    roster = roster if roster is not None else load(HOUSE_ROSTER)
    by_id = {r[0]: r for r in roster["members"]}
    rolls = {}
    for rc in doc.get("house_roll_calls", []):
        where = f"house roll {rc['number']}"
        raw = house_roll_call.RAW / f"roll{rc['number']}.xml"
        if not raw.is_file():
            errors.append(f"{where}: the Clerk's XML is not committed under data/votes/house/; run tools/house_roll_call.py {rc['number']}")
        else:
            errors += [f"{where}: {d}" for d in house_roll_call.differences(rc, house_roll_call.read(raw))]
        cast = [m[4] for m in rc["members"]]
        if set(cast) - set(HOUSE_CAST):
            errors.append(f"{where}: unknown vote value {sorted(set(cast) - set(HOUSE_CAST))}")
        tally = tuple(cast.count(c) for c in HOUSE_CAST)
        if tally != (rc["yeas"], rc["nays"], rc["present"], rc["not_voting"]):
            errors.append(f"{where}: members add up to {tally}, the record says {(rc['yeas'], rc['nays'], rc['present'], rc['not_voting'])}")
        if len({m[0] for m in rc["members"]}) != len(rc["members"]):
            errors.append(f"{where}: a member is listed twice")
        for m in rc["members"]:
            row = by_id.get(m[0])
            del m[5:]
            # [id, name, party, state, vote, district]: the Clerk's list supplies the full name and district.
            if row:
                m[1] = row[1]
                m.append(row[4])
            else:
                m.append("")
        rc["parties"] = [[code, *(sum(1 for m in rc["members"] if m[2] == code and m[4] == v) for v in HOUSE_CAST)]
                         for code, _ in PARTIES if any(m[2] == code for m in rc["members"])]
        rolls[rc["number"]] = {m[0]: m for m in rc["members"]}
    seen = set()
    after = []
    for a in house.get("after_vote", []):
        where = f"house after_vote {a.get('id')}"
        for key in ("id", "roll", "vote", "kind", "basis", "date", "quote", "url", "outlet"):
            if not str(a.get(key, "")).strip():
                errors.append(f"{where}: missing {key}")
        member = rolls.get(a.get("roll"), {}).get(a.get("id"))
        if not member:
            errors.append(f"{where}: not a member of a House roll call held in data/votes.json")
            continue
        if member[4] != a.get("vote"):
            errors.append(f"{where}: says the vote was {a.get('vote')!r}; roll {a['roll']} shows {member[4]!r}")
        if a.get("kind") not in HOUSE_AFTER_KINDS:
            errors.append(f"{where}: unknown kind {a.get('kind')!r}")
        if a.get("basis") not in ("stated", "reported"):
            errors.append(f"{where}: unknown basis {a.get('basis')!r}")
        if a.get("basis") == "reported" and not a.get("speaker"):
            errors.append(f"{where}: a reported row names the outlet whose sentence it quotes as speaker")
        if (a.get("roll"), a.get("id")) in seen:
            errors.append(f"{where}: listed twice for roll {a.get('roll')}; keep the statement that gives the reason")
        seen.add((a.get("roll"), a.get("id")))
        after.append({**a, "name": member[1], "party": member[2], "state": member[3], "district": member[5]})
    after.sort(key=lambda a: (a["roll"], HOUSE_CAST.index(a["vote"]) if a["vote"] in HOUSE_CAST else 9, a["state"], a["district"].zfill(2)))
    house["after_vote"] = after


# What a House member has said about the bill the Senate passed, keyed off the words quoted in the row.
# "yes" and "no" are a stated vote ("no" also holds a call on colleagues to vote no). "for" and "against" speak
# for or against the bill by name and say nothing about the member's own vote. "not_as_written" is "cannot
# support it as written", "in its current form" or "without changes". A statement about permitting in general,
# with no reference to this bill, is not a row here.
HOUSE_SAYS = (("yes", "Will vote yes", "Say they will vote yes"),
              ("for", "For it", "Speak for the bill or urge Congress to pass it, with no vote stated"),
              ("not_as_written", "Not as written", "Say they cannot support it as written"),
              ("against", "Against it", "Speak against the bill, with no vote stated"),
              ("no", "Will vote no", "Say they will vote no, or urge a no vote"),
              ("undecided", "Undecided", "Say they have not decided"))
# The page shows four groups; each member row keeps its exact answer as a tag.
HOUSE_GROUPS = (("support", "Support", ("yes", "for"), "Support the bill"),
                ("undecided", "Undecided", ("not_as_written", "undecided"), "Want changes first, or have not decided"),
                ("oppose", "Oppose", ("against", "no"), "Oppose the bill"))
# The answers that state a vote; the page counts these apart from the rest.
HOUSE_VOTE_STATED = ("yes", "no")
# A caucus or an organization is for or against the bill; it has no vote of its own.
HOUSE_GROUP_SAYS = ("for", "not_as_written", "against")
# stated: the member's own statement. signed: a letter the member signed. reported: a named outlet's sentence.
HOUSE_BASIS = ("stated", "signed", "reported")
HOUSE_GROUP_KINDS = ("caucus", "leadership", "white_house", "organization")
HOUSE = DATA / "house.json"
HOUSE_ROSTER = DATA / "house/roster.json"


def load_house(errors: list[str], doc: dict | None = None, roster: dict | None = None) -> dict:
    """What House members have said about the vote, one row per member, each with the
    sentence it rests on. A member is named by Bioguide id only; the name, party, state
    and district come from the Clerk's list, and the count of voting members with no row
    is taken against that list, so the page cannot show a total its rows do not support."""
    doc = doc if doc is not None else load(HOUSE)
    roster = roster if roster is not None else load(HOUSE_ROSTER)
    doc.pop("_about", None)
    by_id = {r[0]: r for r in roster["members"]}
    says = [k for k, _, _ in HOUSE_SAYS]
    seen: set[str] = set()
    members = []
    for m in doc["members"]:
        where = f"house {m.get('id')}"
        row = by_id.get(m.get("id"))
        if not row:
            errors.append(f"{where}: not on the Clerk's member list ({roster['published']})")
            continue
        if not row[5]:
            errors.append(f"{where}: {row[1]} does not vote on passage, so has no row here")
        if m["id"] in seen:
            errors.append(f"{where}: listed twice; a member has one row, the latest statement")
        seen.add(m["id"])
        for key in ("says", "basis", "date", "quote", "url", "outlet"):
            if not str(m.get(key, "")).strip():
                errors.append(f"{where}: missing {key}")
        if m.get("says") not in says:
            errors.append(f"{where}: unknown says {m.get('says')!r}")
        if m.get("basis") not in HOUSE_BASIS:
            errors.append(f"{where}: unknown basis {m.get('basis')!r}")
        if m.get("basis") == "reported" and not m.get("speaker"):
            errors.append(f"{where}: a reported row names the outlet whose sentence it quotes as speaker")
        members.append({**m, "name": row[1], "party": row[2], "state": row[3], "district": row[4]})
    members.sort(key=lambda m: (says.index(m["says"]) if m.get("says") in says else 99, m["state"], m["district"].zfill(2)))
    gseen: set[str] = set()
    for g in doc.get("groups", []):
        where = f"house group {g.get('id')}"
        for key in ("id", "name", "kind", "says", "date", "quote", "url"):
            if not str(g.get(key, "")).strip():
                errors.append(f"{where}: missing {key}")
        if g.get("id") in gseen:
            errors.append(f"{where}: duplicate id")
        gseen.add(g.get("id"))
        if g.get("kind") not in HOUSE_GROUP_KINDS:
            errors.append(f"{where}: unknown kind {g.get('kind')!r}")
        if g.get("says") not in HOUSE_GROUP_SAYS:
            errors.append(f"{where}: unknown says {g.get('says')!r}; a group is one of {', '.join(HOUSE_GROUP_SAYS)}")
    for c in doc.get("counts", []):
        where = f"house count {c.get('id')}"
        for key in ("id", "publisher", "about", "title", "url", "read", "text", "quote"):
            if not str(c.get(key, "")).strip():
                errors.append(f"{where}: missing {key}")
    voting = [r for r in roster["members"] if r[5]]
    doc["members"] = members
    doc["says"] = [list(row) for row in HOUSE_SAYS]
    # Members by answer and party, in the order of HOUSE_SAYS: [key, total, {party: n}].
    doc["tally"] = [[k, sum(1 for m in members if m["says"] == k),
                     {code: n for code, _ in PARTIES if (n := sum(1 for m in members if m["says"] == k and m["party"] == code))}] for k in says]
    # Members by group and party: [key, label, heading, total, {party: n}, [answers]].
    doc["summary"] = [[k, label, heading, sum(1 for m in members if m["says"] in keys),
                       {code: n for code, _ in PARTIES if (n := sum(1 for m in members if m["says"] in keys and m["party"] == code))}, list(keys)]
                      for k, label, keys, heading in HOUSE_GROUPS]
    held = {m["id"] for m in members}
    doc["silent_members"] = sorted(([r[1], r[2], r[3], r[4]] for r in voting if r[0] not in held), key=lambda r: (r[2], r[3].zfill(2)))
    doc["voting"] = len(voting)
    doc["vote_stated"] = sum(1 for m in members if m.get("says") in HOUSE_VOTE_STATED)
    doc["silent"] = len(voting) - len({m["id"] for m in members})
    doc["seats"] = {code: sum(1 for r in voting if r[2] == code) for code, _ in PARTIES}
    # The groups, the "nothing on record" row and each party column must add up to the voting members.
    if sum(g[3] for g in doc["summary"]) != len(members):
        errors.append(f"house: the groups hold {sum(g[3] for g in doc['summary'])} members, the rows {len(members)}")
    if sum(doc["seats"].values()) != len(voting):
        errors.append(f"house: party seats add up to {sum(doc['seats'].values())}, not the {len(voting)} voting members")
    doc["vacant"] = len(roster["vacant"])
    doc["roster"] = {"url": roster["source"], "published": roster["published"]}
    return doc


def load_estimates(errors: list[str]) -> dict:
    """Published figures on what the bill would do. Every row names its publisher,
    its scenario and the sentence the figure was copied from."""
    doc = load(DATA / "estimates.json")
    doc.pop("_about", None)
    metrics = {m["id"] for m in doc["metrics"]}
    seen: set[str] = set()
    for e in doc["estimates"]:
        where = f"estimates {e.get('id')}"
        for key in ("id", "metric", "publisher", "date", "figure", "text", "scenario", "covers", "quote", "url"):
            if not e.get(key):
                errors.append(f"{where}: missing {key}")
        if e.get("id") in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(e.get("id"))
        if e.get("metric") not in metrics:
            errors.append(f"{where}: unknown metric {e.get('metric')!r}")
        if e.get("publisher") not in doc["publishers"]:
            errors.append(f"{where}: unknown publisher {e.get('publisher')!r}")
    for key, pub in doc["publishers"].items():
        for field in ("name", "sector", "kind"):
            if not pub.get(field):
                errors.append(f"estimates publisher {key}: missing {field}")
        if "stance" not in pub:
            errors.append(f"estimates publisher {key}: stance must be stated, or null when the publisher has taken none")
    for m in doc["metrics"]:
        if not any(e.get("metric") == m["id"] for e in doc["estimates"]):
            errors.append(f"estimates: metric {m['id']} has no rows")
    return doc


def votes_markdown(core: dict) -> list[str]:
    """The Senate roll calls as text: question, threshold, tally, party split and every name."""
    v = core["votes"]
    party = dict(PARTIES)
    out = []
    after = {(a["roll"], a["id"]): a for a in core["house"].get("after_vote", [])}
    for rc in reversed(v.get("house_roll_calls", [])):
        seat = lambda m: f"{m[2]}-{m[3]}" + (f"-{m[5]}" if m[5] and m[5] != "AL" else "")
        out += ["", f"## House roll call {rc['number']}, {rc['date']}: {rc['question']}", "",
                f"- The Clerk's wording: {rc['official_question']}. Result: {rc['result']}.",
                f"- Tally: {rc['yeas']} yea, {rc['nays']} nay, {rc['present']} present, {rc['not_voting']} not voting. Source: [House roll call {rc['number']}]({rc['url']})",
                ]
        for cast in HOUSE_CAST:
            names = [f"{m[1]} ({seat(m)})" for m in rc["members"] if m[4] == cast]
            if names:
                out.append(f"- {cast} ({len(names)}): " + ", ".join(names))
        said = [after[(rc["number"], m[0])] for m in rc["members"] if (rc["number"], m[0]) in after]
        if said:
            out += ["", "What members said after the vote:", "",
                    *(f"- {a['name']} ({a['party']}-{a['state']}), voted {a['vote'].lower()}, {a['date']}" + (f", as reported by {a['speaker']}" if a["basis"] == "reported" else "") + f": \"{a['quote']}\" Source: [{a['outlet']}]({a['url']})" for a in said)]
    out += ["", "## Senate votes", "", v["note"], ""]
    for rc in v["roll_calls"]:
        out += [f"### Vote {rc['number']}, {rc['date']}: {rc['question']}", "",
                f"- Senate's wording: {rc['official_question']}. Needed: {rc['required_text']}. Result: {rc['result']}.",
                f"- Tally: {rc['yeas']} yea, {rc['nays']} nay, {rc['not_voting']} not voting. Source: [Senate roll call {rc['number']}]({rc['url']})",
                ]
        for cast in VOTE_CAST:
            names = [f"{m[0]} ({m[1]}-{m[2]})" for m in rc["members"] if m[3] == cast]
            out.append(f"- {cast} ({len(names)}): " + ", ".join(names))
        if rc.get("said"):
            out += ["", "What senators said about this vote:", "",
                    *(f"- {st['name']} ({st['party']}-{st['state']}), voted {st['vote'].lower()}, {st['date']}" + (f", as reported by {st['speaker']}" if st["basis"] == "reported" else "") + f": \"{st['quote']}\" Source: [{st['outlet']}]({st['url']})" for st in rc["said"])]
        out.append("")
    return out


def agencies_markdown(core: dict) -> list[str]:
    """The agency map as text: each department or agency, then each action it leads, supports or has a stake in."""
    a = core.get("agencies")
    if not a:
        return []
    reg = a["registry"]
    acts = {x["id"]: (sec, x) for sec in a["sections"] for x in sec["actions"]}
    out = ["", "## Implementation: what the passed text asks of each agency", "", AGENCIES_NOTE, ""]
    for ag in agency_order(a):
        ix = a["index"][ag]
        out += [f"### {reg[ag]['name']}", "", f"Leads {len(ix['lead'])}; supports {len(ix['support'])}; stake in {len(ix['equity'])}.", ""]
        for role, label in (("lead", "Named to lead"), ("support", "Named in support"), ("equity", "Has a stake")):
            if ix[role]:
                out += [f"{label}:", "", *(f"- Sec. {acts[i][0]['section']} ({i}): {acts[i][1]['action']}" + agency_detail_html(acts[i][1], ag, role, reg, lambda t: t) for i in ix[role]), ""]
    return out


def house_seat(m: dict) -> str:
    return f"{m['party']}-{m['state']}" + ("" if m["district"] == "AL" else f"-{m['district']}")


def house_line(m: dict) -> str:
    """One member's row as a sentence: who, when, the quoted words, and whose words they are."""
    how = {"stated": "", "signed": "with other members, ", "reported": f"as reported by {m.get('speaker', m['outlet'])}, "}[m["basis"]]
    ask = f" What they ask for: \"{m['condition']}\"" if m.get("condition") else ""
    return f"{m['name']} ({house_seat(m)}), {m['date']}, {how}\"{m['quote']}\"{ask}"


def house_markdown(core: dict) -> list[str]:
    """What House members have said about the vote, as text: the count, then every row with its source."""
    h = core["house"]
    said = h["voting"] - h["silent"]
    out = ["", "## House: what members said before the vote", "", h["note"], "",
           f"{said} of {h['voting']} voting members have a statement on record here, as of {h['as_of']}. "
           + "; ".join(f"{g[1]}: {g[3]}" for g in h["summary"] if g[3]) + ".", ""]
    for key, _, heading in HOUSE_SAYS:
        rows = [m for m in h["members"] if m["says"] == key]
        if rows:
            out += [f"### {heading} ({len(rows)})", "", *(f"- {house_line(m)} Source: [{m['outlet']}]({m['url']})" for m in rows), ""]
    r = h.get("rules")
    if r:
        out += ["### Amendments sent to the Rules Committee", "", f"{r['text']} Source: [{r['label']}]({r['url']})", "",
                *(f"- No. {a['n']}, {a['sponsors']} ({a['party']}): \"{a['summary']}\"" for a in r["amendments"]), ""]
    labels = {k: label for k, label, _ in HOUSE_SAYS}
    if h.get("groups"):
        out += ["### Caucuses and groups on the House vote", "",
                *(f"- {g['name']}, {g['date']}: {labels[g['says']]}" + (", scores the vote" if g.get("key_vote") else "") + (f", as reported by {g['speaker']}" if g.get("speaker") else "") + f". \"{g['quote']}\" Source: {g['url']}" for g in h["groups"]), ""]
    if h.get("counts"):
        out += ["### Counts published elsewhere", "",
                *(f"- [{c['title']}]({c['url']}), {c['publisher']}, {c['about']}, read {c['read']}: {c['text']} \"{c['quote']}\"" for c in h["counts"]), ""]
    return out


def publisher_label(core: dict, key: str) -> str:
    """A publisher's name with what kind of body it is and its own stated position on the bill."""
    p = core["estimates"]["publishers"][key]
    stance = {"supports": "supports the bill", "opposes": "opposes the bill", "mixed": "mixed on the bill"}.get(p["stance"], "no stated position on the bill")
    return f"{p['name']} ({p['kind']}; {stance})"


def estimates_markdown(core: dict) -> list[str]:
    """Published figures on what the bill would do, grouped by what they measure."""
    e = core["estimates"]
    out = ["", "## Published estimates", "", e["intro"], "", *e.get("absent", []), ""]
    for m in e["metrics"]:
        out += [f"### {m['title']}", ""]
        for row in (r for r in e["estimates"] if r["metric"] == m["id"]):
            method = f" Method: {row['method_url']}" if row.get("method_url") else ""
            out.append(f"- {publisher_label(core, row['publisher'])}, {row['date']}: {row['text']} Measured against: {row['scenario']} "
                       f"Covers: {row['covers']} \"{row['quote']}\" Source: {row['url']}{method}")
        out.append("")
    return out


def cite(loc: dict) -> list:
    return [loc["p1"], loc["l1"], loc["p2"], loc["l2"]]


ROW_CITES = DATA / "bill/row_cites.json"


def row_claims(overview: dict, compare: dict, communities: dict | None, datacenters: dict | None) -> list[dict]:
    """Every sentence outside the section pages that says what the bill does,
    with the sections it rests on. Each must carry a passage from one of
    those sections (data/bill/row_cites.json, written by infer_check.py).

    Returns [{id, t (the sentence), sections, context, holder, key}]: holder[key]
    is the dict the page reads, and the build sets holder["ts"] to the
    sentences with their cites."""
    out: list[dict] = []

    def add(prefix: str, holder: dict, key: str, sections: list[str], context: str) -> None:
        if not sections or not holder.get(key):
            return
        sents = [s for para in billtext.sentence_paragraphs(holder[key]) for s in para]
        for i, s in enumerate(sents, 1):
            out.append({"id": f"{prefix}.s{i}", "t": s, "sections": sections, "context": context, "holder": holder, "key": key})

    # The saved model review keys each verdict by "[label] sentence". A row whose display label
    # changed after its sentences were reviewed names the label the review saw in `reviewed_as`,
    # so an unchanged sentence keeps its verdict. Drop the field at the next `make infer`.
    for h in overview["headlines"]:
        add(f"hl.{h['id']}", h, "text", h["sections"], h.get("reviewed_as", h["title"]))
    for g in compare["groups"]:
        for r in g["rows"]:
            add(f"cmp.{r['id']}.senate", r["senate"], "text", r["senate"].get("sections", []), r.get("reviewed_as", r["topic"]))
    if compare.get("bills"):
        for r in compare["bills"]["rows"]:
            cell = r.get("senate") or {}
            add(f"dcb.{r['id']}", cell, "text", cell.get("sections", []), r["topic"])
    for group in compare.get("focused", []):
        add("focus." + group["id"], group, "baseline", [group["section"]], group["label"])
    for i, a in enumerate(compare.get("added", []), 1):
        add(f"add.{i}", a, "text", a["sections"], "New in this bill")
    for prefix, doc in (("com", communities), ("dc", datacenters)):
        for r in (doc or {}).get("rows", []):
            add(f"{prefix}.{r['id']}", r, "baaja", r["sections"], r.get("reviewed_as", r["topic"]))
    return out


PRIOR_FILES = {"speed": ("speed_act_hr4776_eh.json", 0), "epra": ("epra_2024_s4753_rs.json", 1)}


def cite_url(key: str, cite_text: str, prior: dict) -> str | None:
    """A link for a comparison cite: the section heading in the earlier bill's
    text, or the U.S. Code section at Cornell's Legal Information Institute."""
    if key in prior:
        m = re.search(r"Secs?\. (\d+)", cite_text or "")
        if m and m.group(1) in prior[key]["headings"]:
            heading = prior[key]["headings"][m.group(1)]
            return prior[key]["url"] + "#:~:text=" + quote(f"SEC. {m.group(1)}. {heading}", safe="")
        return prior[key]["url"]
    m = re.search(r"(\d+) U\.S\.C\. (\d+[a-z]*(?:-\d+)?)", cite_text or "")
    if m:
        return f"https://www.law.cornell.edu/uscode/text/{m.group(1)}/{m.group(2)}"
    return None


def build() -> tuple[dict, dict, list[str]]:
    """Returns (core, paras, errors). Claims that still lack a bill passage are
    listed in core["checks"]["cites"]["gaps"]; main() fails on them, but
    infer_check.py, which fills them, can still run."""
    errors: list[str] = []
    gaps: list[str] = []
    bill = billtext.load_sections()
    pdf = SITE / PDF_NAME
    if not pdf.exists() or hashlib.sha256(pdf.read_bytes()).hexdigest() != bill["meta"].get("pdf_sha256"):
        errors.append("PDF differs from indexed text; run tools/parse_bill.py")
    analysis = load(DATA / "bill/analysis.json")["sections"]
    topics = load(DATA / "topics.json")
    overview = load(DATA / "overview.json")
    compare = load(DATA / "compare.json")
    by_num = {s["number"]: s for s in bill["sections"]}
    cites_path = DATA / "bill/point_cites.json"
    point_cites = load(cites_path) if cites_path.exists() else {}
    # A claim the semantic check did not support shows no cite and blocks the
    # build, whatever passage is stored for it. "unanswered" means the model
    # gave no verdict, so the claim counts as unchecked, not flagged. A supported claim whose evidence
    # span was not word for word needs a passage like any other claim.
    inf_path = DATA / "checks/inference.json"
    flagged = {(r["id"], r["claim"]) for r in (load(inf_path)["results"] if inf_path.exists() else [])
               if r["verdict"] not in ("supported", "unanswered")}
    flagged_sec = {(cid.split(".")[0], claim) for cid, claim in flagged if re.match(r"^\d{4}\.[ks]\d+$", cid)}
    # A claim that the text is silent has no passage; it is covered once the
    # review supports it with no evidence span.
    absent = {(r["id"], r["claim"]) for r in (load(inf_path)["results"] if inf_path.exists() else [])
              if r["verdict"] == "supported" and not r["evidence"] and r["evidence_in_text"] and billtext.is_absence(r["claim"])}
    absent_sec = {(cid.split(".")[0], claim) for cid, claim in absent if re.match(r"^\d{4}\.[ks]\d+$", cid)}
    prior = {}
    for key, (fname, idx) in PRIOR_FILES.items():
        doc = load(DATA / "prior_bills" / fname)
        prior[key] = {"url": PRIOR_BILLS[idx]["url"], "headings": {x["number"]: x["heading"] for x in doc["sections"]}}

    for n in by_num:
        if n not in analysis:
            errors.append(f"section {n} has no analysis entry")
    for n in analysis:
        if n not in by_num:
            errors.append(f"analysis entry {n} matches no section in the bill")

    sections = []
    paras: dict[str, list] = {}
    for s in bill["sections"]:
        n = s["number"]
        a = analysis.get(n, {})
        quotes = []
        for q in a.get("quotes", []):
            loc = billtext.locate(s["lines"], q["text"])
            if not loc:
                errors.append(f"section {n}: quote not found verbatim: {q['text'][:70]!r}")
                continue
            if loc["count"] != 1:
                errors.append(f"section {n}: ambiguous quote; include more context")
            quotes.append({"t": billtext.norm(q["text"]), "why": q.get("why", ""), "c": cite(loc)})
        def cited(text: str, what: str) -> dict:
            item = {"t": text}
            if (n, text) in flagged_sec:
                gaps.append(f"section {n}: the semantic check flagged {what}: {text[:70]!r}")
                return item
            span = point_cites.get(n, {}).get(text)
            loc = billtext.locate(s["lines"], span) if span else None
            if loc:
                item["c"] = cite(loc)
            elif span:
                errors.append(f"section {n}: the passage cited for {what} is not in the section text: {span[:60]!r}")
            elif (n, text) in absent_sec:
                item["absent"] = True
            else:
                gaps.append(f"section {n}: no bill passage for {what}: {text[:70]!r}")
            return item

        points = [cited(text, f"key point {i}") for i, text in enumerate(a.get("key_points", []), 1)]
        summary = [[cited(t, "summary sentence") for t in para] for para in billtext.sentence_paragraphs(a.get("plain", ""))]
        for t in a.get("topics", []):
            if t not in topics:
                errors.append(f"section {n}: unknown topic {t!r}")
        sections.append({
            "n": n,
            "h": s["heading"],
            "div": s["division"], "divh": s["division_heading"],
            "ti": s["title"], "tih": s["title_heading"],
            "su": s["subtitle"], "suh": s["subtitle_heading"],
            "p1": s["page_start"], "l1": s["line_start"], "p2": s["page_end"],
            "words": s["words"],
            "imp": a.get("importance", 1),
            "topics": a.get("topics", []),
            "plain": a.get("plain", ""),
            "ps": summary,
            "points": points,
            "quotes": quotes,
            "vs": {"current": a.get("vs_current_law", ""), "speed": a.get("vs_speed_act", ""), "epra": a.get("vs_epra_2024", "")},
        })
        paras[n] = billtext.paragraphs(s["lines"])

    def check_refs(where: str, refs: list[str]) -> None:
        for r in refs:
            if r not in by_num:
                errors.append(f"{where}: section {r} does not exist")

    for h in overview["headlines"]:
        check_refs(f"overview headline {h['id']}", h["sections"])
    for kind in ("clocks", "money"):
        for row in overview[kind]:
            check_refs(f"overview {kind}", [row["section"]])
            sec = by_num.get(row["section"])
            loc = billtext.locate(sec["lines"], row["quote"]) if sec else None
            if not loc:
                errors.append(f"overview {kind} {row.get('what')!r}: quote not found in section {row['section']}")
            else:
                row["c"] = cite(loc)
    for g in compare["groups"]:
        for r in g["rows"]:
            check_refs(f"compare row {r['id']}", r["senate"].get("sections", []))
            for key in ("current", "epra", "speed"):
                if r[key].get("cite"):
                    url = cite_url(key, r[key]["cite"], prior)
                    if url:
                        r[key]["url"] = url
    bills = compare.get("bills")
    if bills:
        keys = [v["key"] for v in bills["versions"]]
        for r in bills["rows"]:
            for k in keys:
                cell = r.get(k) or {}
                if not cell.get("text"):
                    errors.append(f"compare bills {r['id']}: empty cell {k}")
                check_refs(f"compare bills {r['id']}", cell.get("sections", []))
    # House bills BAAJA takes in whole or in part (tools/included_bills.py): BPC Action's list, with the share
    # of each bill's 8-word phrases found word for word in the passed text.
    passed_nums = {x["number"] for x in load(DATA / "bill/passed_sections.json")["sections"]}
    inc_path = DATA / "included_bills.json"
    if inc_path.exists():
        inc = load(inc_path)
        inc.pop("_about", None)
        for b in inc["bills"]:
            for key in ("bill", "name", "group", "what", "status", "version", "url"):
                if not b.get(key):
                    errors.append(f"included bill {b.get('bill')}: missing {key}")
            if not 0 <= b.get("share", -1) <= 1:
                errors.append(f"included bill {b.get('bill')}: share must be a fraction")
            missing = [x["n"] for x in b["sections"] if x["n"] not in passed_nums]
            if missing:
                errors.append(f"included bill {b.get('bill')}: sections {missing} are not in the passed text")
        compare["included"] = inc
    for g in compare.get("focused", []):
        check_refs("focused comparison " + g["id"], [g["section"]])
    for a in compare["added"]:
        check_refs("compare added", a["sections"])
    for item in compare["dropped"]:
        item["url"] = cite_url(item["from"], item["cite"], prior)

    # Communities: how the bill changes who can comment, consult, take part or sue.
    comm_path = DATA / "communities.json"
    communities = load(comm_path) if comm_path.exists() else None
    if communities:
        gids = {g["id"] for g in communities["groups"]}
        pids = [pg["id"] for pg in communities["pages"]]
        if len(set(pids)) != len(pids):
            errors.append("communities: duplicate page id")
        for r in communities["rows"]:
            where = f"communities {r['id']}"
            if r["group"] not in gids:
                errors.append(f"{where}: unknown group {r['group']!r}")
            if r.get("page") not in pids:
                errors.append(f"{where}: unknown page {r.get('page')!r}")
            for w in r["who"]:
                if w not in communities["who"]:
                    errors.append(f"{where}: unknown party {w!r}")
            if r["effect"] not in EFFECTS:
                errors.append(f"{where}: effect {r['effect']!r} is not one of {sorted(EFFECTS)}")
            check_refs(where, r["sections"])
            if r.get("quote"):
                sec = by_num.get(r.get("quote_section", r["sections"][0]))
                loc = billtext.locate(sec["lines"], r["quote"]) if sec else None
                if not loc:
                    errors.append(f"{where}: quote not found in section {r.get('quote_section', r['sections'][0])}")
                else:
                    r["c"] = cite(loc)

    # Data centers: computing loads, transmission rates and interconnection speed.
    dc_path = DATA / "datacenters.json"
    datacenters = load(dc_path) if dc_path.exists() else None
    if datacenters:
        gids = {g["id"] for g in datacenters["groups"]}
        for r in datacenters["rows"]:
            where = f"datacenters {r['id']}"
            if r["group"] not in gids:
                errors.append(f"{where}: unknown group {r['group']!r}")
            for w in r["who"]:
                if w not in datacenters["who"]:
                    errors.append(f"{where}: unknown party {w!r}")
            if r["effect"] not in EFFECTS:
                errors.append(f"{where}: effect {r['effect']!r} is not one of {sorted(EFFECTS)}")
            check_refs(where, r["sections"])
            if r.get("quote"):
                sec = by_num.get(r.get("quote_section", r["sections"][0]))
                loc = billtext.locate(sec["lines"], r["quote"]) if sec else None
                if not loc:
                    errors.append(f"{where}: quote not found in section {r.get('quote_section', r['sections'][0])}")
                else:
                    r["c"] = cite(loc)

    # Speed: what research found slows projects, the bill passages that reach
    # each cause, and outside readings of whether they help. The rows describe
    # research, not the bill, so the bill appears only as located passages.
    speed_path = DATA / "speed.json"
    speed = load(speed_path) if speed_path.exists() else None
    if speed:
        speed.pop("_about", None)
        for b in speed["blockers"]:
            where = f"speed {b['id']}"
            check_refs(where, b["sections"])
            if not b.get("evidence"):
                errors.append(f"{where}: no research evidence")
            for p in b.get("passages", []):
                sec = by_num.get(p["section"])
                loc = billtext.locate(sec["lines"], p["text"]) if sec else None
                if p["section"] not in b["sections"]:
                    errors.append(f"{where}: passage is from section {p['section']}, which the row does not name")
                elif not loc:
                    errors.append(f"{where}: passage not found in section {p['section']}: {p['text'][:60]!r}")
                elif loc["count"] != 1:
                    errors.append(f"{where}: passage matches more than once in section {p['section']}; include more context")
                else:
                    p["c"] = cite(loc)

    # Every sentence outside the section pages that says what the bill does
    # carries a passage from a section it cites.
    row_cites = load(ROW_CITES) if ROW_CITES.exists() else {}
    rows_cited = rows_absent = 0
    claims = row_claims(overview, compare, communities, datacenters)
    passed_rows = {s["number"]: s for s in load(DATA / "bill/passed_sections.json")["sections"]}
    for rc in claims:
        item = {"t": rc["t"]}
        got = row_cites.get(rc["id"])
        if (rc["id"], f"[{rc['context']}] {rc['t']}") in flagged:
            gaps.append(f"{rc['id']}: the semantic check flagged {rc['t'][:70]!r}")
        elif got and got.get("claim") == rc["t"]:
            sec = (passed_rows if got.get("version") == "passed" else by_num).get(got["section"])
            loc = billtext.locate(sec["lines"], got["text"]) if sec and got["section"] in rc["sections"] else None
            if loc:
                if got.get("version") == "passed":
                    item["source_url"] = "https://www.govinfo.gov/content/pkg/BILLS-119hr2347enr/xhtml/BILLS-119hr2347enr.html"
                    item["passed_c"] = cite(loc)
                else:
                    item["c"] = cite(loc)
                item["n"] = got["section"]
                rows_cited += 1
            else:
                errors.append(f"{rc['id']}: the passage cited is not in section {got['section']} or that section is not cited by the row: {got['text'][:60]!r}")
        elif (rc["id"], f"[{rc['context']}] {rc['t']}") in absent:
            item["absent"] = True
            rows_absent += 1
        else:
            gaps.append(f"{rc['id']}: no bill passage for {rc['t'][:70]!r}")
        rc["holder"].setdefault("ts", []).append(item)

    # Takes: outside readings of what a provision would do, each tied to the
    # bill passage it argues over.
    takes_path = DATA / "takes.json"
    takes = load(takes_path) if takes_path.exists() else {"sides": {}, "stances": {}, "takes": []}
    seen_ids: set[str] = set()
    for t in takes["takes"]:
        where = f"take {t.get('id')}"
        if t["id"] in seen_ids:
            errors.append(f"{where}: duplicate id")
        seen_ids.add(t["id"])
        if t["side"] not in takes["sides"]:
            errors.append(f"{where}: unknown side {t['side']!r}")
        if t["stance"] not in takes["stances"]:
            errors.append(f"{where}: unknown stance {t['stance']!r}")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", t.get("date", "")):
            errors.append(f"{where}: date must be YYYY-MM-DD")
        for field in ("who", "url", "claim", "quote"):
            if not t.get(field, "").strip():
                errors.append(f"{where}: empty {field}")
        if not t["sections"]:
            errors.append(f"{where}: names no section")
        check_refs(where, t["sections"])
        p = t.get("passage")
        if p:
            sec = by_num.get(p["section"])
            loc = billtext.locate(sec["lines"], p["text"]) if sec else None
            if p["section"] not in t["sections"]:
                errors.append(f"{where}: passage is from section {p['section']}, which the take does not name")
            elif not loc:
                errors.append(f"{where}: passage not found in section {p['section']}: {p['text'][:60]!r}")
            elif loc["count"] != 1:
                errors.append(f"{where}: passage matches more than once in section {p['section']}; include more context")
            else:
                p["c"] = cite(loc)
    for sec in sections:
        n_takes = sum(1 for t in takes["takes"] if sec["n"] in t["sections"])
        if n_takes:
            sec["takes"] = n_takes

    extra = {}
    for name, key in OPTIONAL.items():
        path = DATA / f"{name}.json"
        extra[name] = load(path)[key] if path.exists() else []
    # Positions: the contested issues the Positions page groups voices under.
    # check_data.py validates its references.
    pos_path = DATA / "positions.json"
    positions = load(pos_path) if pos_path.exists() else {"issues": []}
    positions.pop("_about", None)
    # Disputed readings: the bill passages a question turns on, and the takes
    # that read them each way. A dispute about the bill as a whole (what
    # happens if it fails) has no passage and says why in its note.
    take_by_id = {t["id"]: t for t in takes["takes"]}
    for issue in positions["issues"]:
        for d in issue.get("disputes", []):
            where = f"positions {issue['id']} dispute {d.get('id')}"
            if not d.get("passages") and not d.get("note"):
                errors.append(f"{where}: names no bill passage and no note saying why")
            for p in d.get("passages", []):
                sec = by_num.get(p["section"])
                loc = billtext.locate(sec["lines"], p["text"]) if sec else None
                if not loc:
                    errors.append(f"{where}: passage not found in section {p['section']}: {p['text'][:60]!r}")
                elif loc["count"] != 1:
                    errors.append(f"{where}: passage matches more than once in section {p['section']}; include more context")
                else:
                    p["c"] = cite(loc)
            secs = {p["section"] for p in d.get("passages", [])}
            sides = d.get("readings", {})
            if not (sides.get("against") or sides.get("for")):
                errors.append(f"{where}: names no readings")
            for side, ids in sides.items():
                if side not in ("against", "for"):
                    errors.append(f"{where}: unknown side {side!r}")
                for tid in ids:
                    t = take_by_id.get(tid)
                    if not t:
                        errors.append(f"{where}: no take {tid!r}")
                    elif secs and not secs & set(t["sections"]):
                        errors.append(f"{where}: take {tid} names none of the sections {sorted(secs)}")
                    elif secs and not t.get("passage"):
                        # A reading of a specific clause shows the bill text it argues over (Codex, PR 8).
                        errors.append(f"{where}: take {tid} reads a specific clause but has no bill passage")
                    elif t["stance"] not in ({"supports"} if side == "for" else {"opposes", "concerns"}):
                        errors.append(f"{where}: take {tid} has stance {t['stance']!r}, which does not belong under {side!r}")
    for b in (speed or {}).get("blockers", []):
        for tid in b.get("readings", []):
            if tid not in take_by_id:
                errors.append(f"speed {b['id']}: no take {tid!r}")
    checks_path = DATA / "checks.json"
    checks = load(checks_path) if checks_path.exists() else {}
    if checks.get("inference"):
        checks["inference"]["stale"] = checks["inference"].get("input_sha256") != billtext.review_fingerprint()

    # Stamp each outbound link with what the link checker last saw, so the
    # site can say which ones no script was able to open.
    links_path = DATA / "checks/links.json"
    link_cls = ({u: r["cls"] for u, r in load(links_path)["results"].items() if "browser" not in r}
                if links_path.exists() else {})

    def stamp(row: dict, key: str = "url") -> None:
        cls = link_cls.get(row.get(key))
        if cls and cls != "ok":
            row["lk"] = cls
        row.pop("verified", None)

    votes = load_votes(extra["people"], errors)
    errors += roll_calls_without_events(votes, extra["timeline"])
    house = load_house(errors)
    load_house_votes(votes, house, errors)
    estimates = load_estimates(errors)
    # Claims in coverage and the passed-text passages to check them against
    # (data/claims.json; tools/claims.py). The site points at the text and
    # never rates the claim.
    claim_doc = load(claimrefs.CLAIMS) if claimrefs.CLAIMS.exists() else {"claims": []}
    claims_by_url = claimrefs.resolve(claim_doc["claims"], {it["url"] for it in extra["media"]}, errors)
    for it in extra["media"]:
        if it["url"] in claims_by_url:
            it["claims"] = claims_by_url[it["url"]]
    # The sections each commentary or report discusses (data/section_refs.json), with the
    # sections its claims and readings already point at. Each links to where the site shows
    # that section; a ref from section_refs.json carries the item's own words about it.
    ref_doc = load(claimrefs.REFS) if claimrefs.REFS.exists() else {"refs": [], "none": []}
    refs_by_url = claimrefs.resolve_refs(ref_doc, {it["url"] for it in extra["media"]}, errors)
    pass_rows = claimrefs.diff_rows()
    pass_secs = claimrefs.passed_sections()
    take_secs: dict[str, set[str]] = {}
    for t in takes["takes"]:
        take_secs.setdefault(t["url"], set()).update(t["sections"])
    for it in extra["media"]:
        secs = {s["n"]: s for s in refs_by_url.get(it["url"], [])}
        linked = {r["n"] for c in it.get("claims", []) for r in c["review"]} | take_secs.get(it["url"], set())
        for n in linked:
            if n not in secs and n in pass_secs:
                secs[n] = {"n": n, "h": pass_secs[n]["heading"], "href": claimrefs.section_href(n, pass_rows)}
        if secs:
            it["secs"] = sorted(secs.values(), key=lambda s: claimrefs.sec_key(s["n"]))
    for it in claimrefs.unmapped(extra["media"], ref_doc, bill["meta"]["released"]):
        errors.append(f"media {it['id']}: a commentary or report with no row in data/section_refs.json "
                      "(map its sections, or add it to none or unread with a reason)")
    for it in extra["media"] + takes["takes"] + estimates["estimates"]:
        stamp(it)
    for b in (speed or {}).get("blockers", []):
        for ev in b.get("evidence", []):
            stamp(ev)
    for rec in extra["timeline"] + extra["people"]:
        for src in rec.get("sources", []):
            stamp(src)

    all_points = [p for sec in sections for p in sec["points"]]
    checks["points"] = {"total": len(all_points), "cited": sum(1 for p in all_points if "c" in p)}
    checks["claims"] = {"claims": len(claim_doc["claims"]), "items": len(claims_by_url),
                        "passages": sum(len(c["review"]) for v in claims_by_url.values() for c in v),
                        "sections": len({r["n"] for v in claims_by_url.values() for c in v for r in c["review"]})}
    checks["section_refs"] = {"items": sum(1 for it in extra["media"] if it.get("secs")),
                              "quoted": sum(1 for it in extra["media"] for x in it.get("secs", []) if x.get("q")),
                              "none": len(ref_doc.get("none", []))}
    checks["takes"] = {"total": len(takes["takes"]), "sections": len({n for t in takes["takes"] for n in t["sections"]})}
    all_sents = [t for sec in sections for para in sec["ps"] for t in para]
    checks["cites"] = {
        "summary": {"total": len(all_sents), "cited": sum(1 for t in all_sents if "c" in t), "absent": sum(1 for t in all_sents if t.get("absent"))},
        "rows": {"total": len(claims), "cited": rows_cited, "absent": rows_absent},
        "gaps": gaps,
    }

    meta = dict(bill["meta"])
    meta.update({
        "sections": len(sections),
        "quotes": sum(len(s["quotes"]) for s in sections),
        "paragraphs": sum(len(p) for p in paras.values()),
        "pdf": PDF_NAME,
        "prior_bills": PRIOR_BILLS,
        "site_url": SITE_URL,
        "repo_url": REPO_URL,
        "as_of": DATA_AS_OF,
    })
    core = {
        "meta": meta,
        "topics": topics,
        "sections": sections,
        "overview": current_overview(overview, extra["timeline"], BUILD_DAY, errors),
        "compare": compare,
        "communities": communities,
        "datacenters": datacenters,
        "speed": speed,
        "positions": positions,
        "takes": takes,
        "timeline": extra["timeline"],
        "people": extra["people"],
        "media": extra["media"],
        "votes": votes,
        "house": house,
        "estimates": estimates,
        "checks": checks,
        "amend": amendments.build(errors),
        "s5848": s5848.build(errors),
        "agencies": agencymap.build(errors),
        "passed": load_passed(errors),
    }
    return core, paras, errors


def roll_calls_without_events(votes: dict, timeline: list[dict]) -> list[str]:
    """Every roll call is a step the timeline, the Milestones list and the Overview's latest line must show:
    the Senate's passage vote of November 19 was on the Votes page for eleven days with no timeline event."""
    cited = {s["url"] for e in timeline for s in e.get("sources", [])}
    return [f"roll call {rc['number']} ({rc['date']}): no timeline event cites it; add one to "
            "data/research/timeline_extra.json, marked milestone if it moved the bill"
            for rc in votes["roll_calls"] + votes.get("house_roll_calls", []) if rc["url"] not in cited]


# The Overview's first phone screen holds the latest step in two lines; a longer milestone title pushes
# the fourth provision off it (tests/uat.cjs).
LATEST_TITLE_MAX = 60


def latest_step(timeline: list[dict], day: str) -> dict | None:
    """Where the bill stands: the newest timeline milestone dated on or before `day` (the last of that
    day in timeline order), with its first source. It is read from the timeline on every build, so a
    refresh that records a milestone moves the Overview, the Votes page, llms.txt and the no-script
    pages with it, and nothing hand-written can lag behind."""
    marks = [e for e in timeline if e.get("milestone") and e["date"] <= day]
    if not marks:
        return None
    event = sorted(marks, key=lambda e: e["date"])[-1]
    source = event["sources"][0]
    label = re.sub(r"\s*\([^)]*\)$", "", source.get("publisher") or source.get("title") or "Source")
    return {"date": event["date"], "text": event["title"].rstrip(".") + ".", "event": event["id"],
            "source": {"label": label, "url": source["url"]}}


def current_overview(overview: dict, timeline: list[dict], day: str, errors: list[str] | None = None) -> dict:
    """The overview as of `day`. `latest` is the newest milestone (latest_step). `next` is dropped once
    its date, or with no date its `until`, is before that day, or once a milestone is newer than the
    day `next` was written (its `as_of`), so no output states a step that has passed or been overtaken.
    site/app.js nextStep() applies the date rule again in the reader's browser. The status list carries
    the day it was last revised; one older than the latest milestone is an error, so a refresh that
    records a milestone cannot ship without revising it."""
    out = {k: v for k, v in overview.items() if k not in ("latest", "next")}
    errors = errors if errors is not None else []
    if "latest" in overview:
        errors.append("overview latest: comes from the newest timeline milestone; mark the event milestone "
                      "in data/research/timeline_extra.json instead of writing overview.latest")
    latest = latest_step(timeline, day)
    if latest:
        out["latest"] = latest
        if len(latest["text"]) > LATEST_TITLE_MAX + 1:
            errors.append(f"timeline {latest['event']}: the newest milestone's title is the Overview's latest line; "
                          f"keep it to {LATEST_TITLE_MAX} characters (it has {len(latest['text']) - 1})")
        status_as_of = overview.get("status", {}).get("as_of", "")
        if status_as_of < latest["date"]:
            errors.append(f"overview status: revised {status_as_of or 'on no date'}, before the latest milestone "
                          f"({latest['event']}); revise the status points and set status.as_of")
    step = overview.get("next")
    if step and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", step.get("as_of", "")):
        errors.append("overview next: needs as_of, the day it was written, so a newer milestone retires it")
    if step:
        # A step with no day set (the President's action) is retired only by a newer milestone.
        when = step.get("date") or step.get("until")
        passed = bool(when) and when < day
        overtaken = latest is not None and step.get("as_of", "") < latest["date"]
        if not (passed or overtaken):
            out["next"] = step
    return out


def llms_txt(core: dict) -> str:
    m = core["meta"]
    out = [
        f"# {m['short_title']}: permitting reform tracker",
        "",
        f"> Section index, plain-language summaries, verbatim quotes with page and line cites, and a comparison with the SPEED Act and the Energy Permitting Reform Act of 2024. Bill text released {m['released']}; {m['pages']} pages, {m['sections']} sections. Data as of {m['as_of']}.",
        "",
        f"- Site: {m['site_url']}",
        f"- Bill PDF (official): {m['source_pdf']}",
        f"- Source data: {m['repo_url']}",
        "",
        "## Status",
        "",
        *(f"- {p['text']} (source: {p['source']['label']}, {p['source']['url']})" for p in core["overview"]["status"]["points"]),
        *([f"- Latest, {core['overview']['latest']['date']}: {core['overview']['latest']['text']} (source: {core['overview']['latest']['source']['url']})"] if core["overview"].get("latest") else []),
        *([f"- Next step{', ' + core['overview']['next']['date'] if core['overview']['next'].get('date') else ''}: {core['overview']['next']['text']} (source: {core['overview']['next']['source']['url']})"] if core["overview"].get("next") else []),
        "",
        "## Reading and retrieval",
        "",
        "Independent tracker. BAAJA was signed into law on December 3, 2026 (Public Law 119-155). The section pages and these exports read the September 30, 2026 draft; the text that became law is in the Amendments JSON. Summaries are AI-assisted. Verify legal claims against the official PDF and compare the specified versions, not later amendments.",
        "PDF citations use printed bill pages and lines. A matching quote proves occurrence; it does not validate nearby interpretations. Source positions describe the cited item, not every position held by its author.",
        f"- [{AMEND_TITLE}]({m['site_url']}amendments.html): {AMEND_DESCRIPTION}",
        f"- [Amendments JSON]({m['site_url']}data/amend.json): every section's status in the November 7 substitute, change notes with page-and-line cites in either PDF, word-level redlines, floor amendments, every amendment filed in the Congressional Record, and reactions with sources.",
        *[f"- [{title}]({m['site_url']}{page}.html): {description}" for page, (title, description) in READER_PAGES.items()],
        f"- [{READING_TITLE}]({m['site_url']}reading.html): {READING_DESCRIPTION} No JavaScript needed.",
        f"- [Full text and analysis]({m['site_url']}llms-full.txt): all sections, comparisons, timeline, people and media with citations.",
        f"- [Tracker JSON]({m['site_url']}data/core.json): the same data the browser renders, including check coverage.",
        f"- [Bill paragraph JSON]({m['site_url']}data/bill.json): section number to [printed page, line, indent level, text] arrays.",
        f"- [Timeline, people and media JSON]({m['site_url']}data/news.json): dated events, positions and coverage, each with its sources; `votes` holds each Senate roll call with every senator's vote, `house` holds what House members have said about their vote, each with a quoted sentence, and `estimates` holds published figures on what the bill would do, each with its scenario and source sentence.",
        "- Sections discussed: a commentary or report in `media` may carry `secs`, the sections of the Senate-passed text it discusses: number `n`, heading `h`, the site route `href`, and `q`, the item's own words about that section, checked against its page.",
        "- Claims to check: a coverage item in `media` may carry `claims`, each a claim quoted from the item with `review` passages of the Senate-passed text (H.R. 2347 as amended by SA 6883) a reader would compare it with: section, subsection label, verbatim text and page-and-line cite in passed.pdf, the Government Publishing Office print of the text both chambers passed (BILLS-119hr2347eas). They point at the text; they are not findings about whether the claim holds.",
        f"- [Outside readings JSON]({m['site_url']}data/takes.json): what named industry groups, advocates, lawyers and analysts say sections would do, each with its verbatim quote, source link and the bill passage it concerns.",
        "- Fetch sections/{number}.md for one section. Each file includes its summary with a page-and-line cite after every sentence, cited key points, quotes, outside readings of what the section would do (quoted from their sources), comparison notes and full statutory text.",
        "- Browser search: #/bill/search/{URL-encoded query}; section: #/bill/sec/{number}; passage: #/bill/sec/{number}/{page}-{line}; cited range: #/bill/sec/{number}/{page}-{line}-{page}-{line}. Fragment routes require JavaScript; use the Markdown or JSON endpoints for HTTP retrieval.",
        "",
        "## Check coverage",
        "",
        review_coverage(core),
        "",
        "## Sections",
        "",
    ]
    for s in core["sections"]:
        topics = ", ".join(core["topics"].get(t, t) for t in s["topics"])
        out.append(f"- [Sec. {s['n']}. {s['h']}]({m['site_url']}sections/{s['n']}.md) (pp. {s['p1']} to {s['p2']}; {topics})")
    out += ["", "## Research", "",
            f"- [Data center bills and Communities]({m['site_url']}llms-full.txt): BAAJA beside the Ratepayer Protection Act, GRID Savings Act, Power for the People Act, GRID Act and current policy; and who can comment, consult, plan or sue.",
            f"- [Timeline, people and media]({m['site_url']}llms-full.txt): dated records with source links and attributed positions.",
            f"- [Contested provisions]({m['site_url']}issues.html#debate): contested questions, each with the bill passage it turns on and critics' and supporters' readings quoted from their sources.",
            f"- [House members on the vote]({m['site_url']}votes.html#house): {core['house']['voting'] - core['house']['silent']} of {core['house']['voting']} voting members have a statement on record; "
            + "; ".join(f"{g[1].lower()}: {g[3]}" for g in core["house"]["summary"] if g[3]) + ". Each row quotes the sentence it rests on.",
            *([f"- [House passage]({m['site_url']}votes.html#hvote-{rc['number']}): {rc['date']}, {rc['yeas']} to {rc['nays']} (roll call {rc['number']}); every member's vote, with members' own words where held."
               for rc in core["votes"].get("house_roll_calls", []) if rc.get("measure") == "H.R. 2347"]),
            *([f"- [Implementation table as CSV]({m['site_url']}data/implementation.csv) (also [as Excel]({m['site_url']}data/implementation.xlsx)): one row per provision in the columns of DOE's statutory-requirements workbook: bill section and the act section it writes, action summary, the full statutory text (Statute Description), the agency the text names, the required output, the deadline and days after enactment, DOE's role (DOE lead, Technical support or Compliance/Implementation), the likely DOE lead office and supporting offices, and blank Office of Policy columns; the Excel workbook adds a Research sheet with every agency named or with a stake, recommended supporting agencies and open questions (recommendations, not the text)."]
              if core.get("agencies") else []),
            *([f"- [Implementation]({m['site_url']}implementation.html): {sum(len(s['actions']) for s in core['agencies']['sections'])} actions the passed text gives federal agencies, with the agency named to lead, those named in support and agencies with a stake."]
              if core.get("agencies") else []),
            f"- [Senate votes]({m['site_url']}votes.html): " + "; ".join(f"{rc['date']}, {rc['question'][0].lower() + rc['question'][1:]}, {rc['yeas']} to {rc['nays']}" for rc in core["votes"]["roll_calls"]) + ". Every senator's vote is listed.",
            f"- [Published estimates]({m['site_url']}issues.html#estimates): {len(core['estimates']['estimates'])} figures from {len({e['publisher'] for e in core['estimates']['estimates']})} publishers on " + ", ".join(x["title"].lower() if x["id"] != "lng" else x["title"] for x in core["estimates"]["metrics"]) + ", each with its scenario, the provisions it covers and the sentence it was copied from.",
            f"- [Method and check status]({m['site_url']}#/method): browser view; equivalent checks are in data/core.json.",
            f"- [Subject comparisons]({m['site_url']}#/compare): browser view; retrieve the compare object in data/core.json without JavaScript."]
    return "\n".join(out) + "\n"


def review_coverage(core: dict) -> str:
    checks = core["checks"]
    inf = checks.get("inference", {})
    return (f"Saved AI review: {inf.get('supported', 0)} supported, {inf.get('flagged', 0)} flagged, "
            f"{inf.get('unchecked', 0)} unchecked of {inf.get('total', 0)} statements; "
            f"checked {inf.get('checked', 'unknown')}; stale: {str(inf.get('stale', True)).lower()}. "
            "Coverage excludes current-law comparison cells and some research paraphrases. "
            "Read data/core.json checks for link and quote results and their dates. A stale review does not verify the current wording.")


def pdf_citation(base: str, c: list) -> str:
    """A printed page-and-line range as a Markdown link to that PDF page."""
    p1, l1, p2, l2 = c
    return f"[p. {p1}, line {l1} to p. {p2}, line {l2}]({base}bill.pdf#page={p1})"


def section_markdown(core: dict, paras: dict, sec: dict) -> str:
    base = core["meta"]["site_url"]

    def citation(c: list) -> str:
        return pdf_citation(base, c)

    out = [f"# Sec. {sec['n']}. {sec['h']}", "", "BAAJA draft released September 30, 2026; signed into law, as amended, December 3, 2026. This page reads the September 30 draft. AI-assisted analysis.",
           "", review_coverage(core), "", f"[Official PDF]({core['meta']['source_pdf']}) · [Browser section]({base}#/bill/sec/{sec['n']})",
           ""]
    ix = (amendments.index(core.get("amend")) or {}).get("sections", {}).get(sec["n"]) or {}
    pending = [c for c in (core.get("s5848") or {}).get("changes", []) if (ix.get("n") or sec["n"]) in c["sections"]]
    if pending:
        out += [("## Changes S. 5848 makes" if core["s5848"]["status"] == "law" else "## Changes S. 5848 would make"), "", core["s5848"]["status_text"], ""]
        for c in pending:
            out += [f"- Section 1({c['id'][0]}){c['id'][1:]} {c['heading']}. {c['note']} (AI-written)", "", f"  > {c['text']}", ""]
        out += [f"[{core['s5848']['source']['label']}]({core['s5848']['source']['url']})", ""]
    out += ["## Summary", ""]
    for para in sec["ps"]:
        out += [" ".join(t["t"] + (f" ({citation(t['c'])})" if t.get("c") else " (the text is silent on this; confirmed by the summary review)" if t.get("absent") else "") for t in para), ""]
    out += ["## Key points", ""]
    for point in sec["points"]:
        cite_md = citation(point["c"]) if point.get("c") else "the text is silent on this; confirmed by the summary review"
        out.append(f"- {point['t']} ({cite_md})")
    takes = [t for t in core["takes"]["takes"] if sec["n"] in t["sections"]]
    if takes:
        out += ["", "## What others say it would do", "",
                "Outside readings, quoted from their sources. These are claims about effects, not findings of this tracker.", ""]
        for t in takes:
            on = f" On the bill text at {citation(t['passage']['c'])}." if t.get("passage", {}).get("c") else ""
            out += [f"- **{t['who']}** ({core['takes']['sides'][t['side']]}; {core['takes']['stances'][t['stance']].lower()}): {t['claim']}",
                    f"  > {t['quote']}", f"  [{t['outlet']}, {t['date']}]({t['url']}).{on}"]
    out += ["", "## Selected statutory quotes", ""]
    for q in sec["quotes"]:
        out += [f"> {q['t']}", "", citation(q["c"]), "", q.get("why", ""), ""]
    out += ["## Comparison notes", ""]
    out += [f"- [{p['label']}]({p['url']})" for p in core["meta"]["prior_bills"]]
    out += [""]
    for key, label in (("current", "Current law"), ("epra", "EPRA 2024 (reported S. 4753)"), ("speed", "SPEED Act (House-passed H.R. 4776)")):
        out += [f"### {label}", "", sec["vs"].get(key) or "No note recorded.", ""]
    out += ["## Full statutory text", "", "Extracted from the official PDF; line cites mark paragraph starts. Consult the PDF for exact layout.", ""]
    for page, line, level, text in paras[sec["n"]]:
        out += [f"[p. {page}, line {line}]({base}bill.pdf#page={page}) (indent level {level})", "", text, ""]
    return "\n".join(out) + "\n"


def md_cited(core: dict, holder: dict, field: str = "text") -> str:
    """A row's text with each sentence followed by its bill cite, for the agent exports."""
    if not holder.get("ts"):
        return holder[field]
    base = core["meta"]["site_url"]
    return " ".join(t["t"] + (f" ([Enrolled §{t['n']}]({t['source_url']}))" if t.get("source_url") else f" (Sec. {t['n']}, {pdf_citation(base, t['c'])})" if t.get("c")
                              else " (the text is silent on this; confirmed by the summary review)" if t.get("absent") else "") for t in holder["ts"])


def disputes_markdown(core: dict) -> list[str]:
    """The Positions page's disputes as text: the question, the bill passages it
    turns on, then each side's readings in the sources' words."""
    take_by_id = {t["id"]: t for t in core["takes"]["takes"]}
    issues = [i for i in core["positions"]["issues"] if i.get("disputes")]
    if not issues:
        return []
    out = ["", "## Contested provisions", "",
           "Each question quotes the bill, then what critics and supporters say it means, quoted from their sources. The tracker does not say which reading is right.", ""]
    for issue in issues:
        for d in issue["disputes"]:
            out += [f"### {issue['title']}: {d['question']}", ""]
            for ps in d.get("passages", []):
                cite_md = f", {pdf_citation(core['meta']['site_url'], ps['c'])}" if ps.get("c") else ""
                out.append(f"- Bill, [Sec. {ps['section']}]({core['meta']['site_url']}sections/{ps['section']}.md): \"{ps['text']}\"{cite_md}")
            if not d.get("passages") and d.get("note"):
                out.append(f"- {d['note']}")
            for key, label in (("against", "Critics"), ("for", "Supporters")):
                takes = [take_by_id[i] for i in d.get("readings", {}).get(key, []) if i in take_by_id]
                if not takes:
                    out.append(f"- {label}: none found yet.")
                for t in takes:
                    out.append(f"- {label}: **{t['who']}** ({core['takes']['stances'][t['stance']].lower()}), [{t['outlet']}, {t['date']}]({t['url']}): \"{t['quote']}\"")
            out.append("")
    return out


def llms_full(core: dict, paras: dict) -> str:
    out = [llms_txt(core)]
    out += [section_markdown(core, paras, sec) for sec in core["sections"]]
    out += ["## Subject comparisons", ""]
    for group in core["compare"]["groups"]:
        for row in group["rows"]:
            out += [f"### {row['topic']}", ""]
            for key in ("current", "epra", "speed", "senate", "note"):
                if key not in row:
                    continue
                cell = row[key]
                out.append(f"- {key}: {md_cited(core, cell)}")
                if cell.get("url"):
                    out.append(f"  Source: [{cell.get('cite', 'Source')}]({cell['url']})")
                for source in cell.get("sources", []):
                    out.append(f"  Source: [{source.get('cite', 'Source')}]({source['url']})")
                for n in cell.get("sections", []):
                    out.append(f"  Bill: [{n}]({core['meta']['site_url']}sections/{n}.md)")
    bills = core["compare"].get("bills")
    if bills:
        out += ["", f"## {bills['label']}", "", bills.get("intro", ""), ""]
        out += [f"- {v['label']}: {v['sub']} [{v['label']}]({v['url']})" for v in bills["versions"]]
        for row in bills["rows"]:
            out += ["", f"### {row['topic']}", ""]
            for v in bills["versions"]:
                cell = row.get(v["key"])
                if not cell:
                    continue
                out.append(f"- {v['label']}: {md_cited(core, cell)}")
                if cell.get("url"):
                    out.append(f"  Source: [{cell.get('cite', 'Source')}]({cell['url']})")
                if cell.get("quote"):
                    out.append(f"  Quote: \"{cell['quote']}\"")
                for n in cell.get("sections", []):
                    out.append(f"  Bill: [{n}]({core['meta']['site_url']}sections/{n}.md)")
        if bills.get("others"):
            out += ["", f"### {bills.get('others_label', 'Other bills')}", "", "```json", json.dumps(bills["others"], ensure_ascii=False), "```"]
    comm = core.get("communities")
    if comm:
        out += ["", "## Communities: who can comment, consult, plan or sue", "", comm["intro"], ""]
        for row in sorted(comm["rows"], key=lambda r: [pg["id"] for pg in comm["pages"]].index(r["page"])):
            who = ", ".join(comm["who"].get(w, w) for w in row["who"])
            part = next(pg["label"] for pg in comm["pages"] if pg["id"] == row["page"])
            out += [f"### {row['topic']}", "", f"- Part: {part}", f"- Effect: {row['effect']}; affects: {who}",
                    f"- Now: {row['now']}" + (f" Source: [{row['now_cite']}]({row['now_url']})" if row.get("now_url") else ""),
                    f"- BAAJA: {md_cited(core, row, 'baaja')}",
                    "- Bill: " + ", ".join(f"[{n}]({core['meta']['site_url']}sections/{n}.md)" for n in row.get("sections", []))]
            if row.get("quote"):
                where = f" (Sec. {row['quote_section']})" if row.get("quote_section") else ""
                cite = f", {pdf_citation(core['meta']['site_url'], row['c'])}" if row.get("c") else ""
                out.append(f"- Quote{where}: \"{row['quote']}\"{cite}")
            out.append("")
    dc = core.get("datacenters")
    if dc:
        out += ["", "## Data centers: computing loads, transmission rates and speed", "", dc["intro"], ""]
        for row in dc["rows"]:
            who = ", ".join(dc["who"].get(w, w) for w in row["who"])
            out += [f"### {row['topic']}", "", f"- Effect: {row['effect']}; affects: {who}",
                    f"- Now: {row['now']}" + (f" Source: [{row['now_cite']}]({row['now_url']})" if row.get("now_url") else ""),
                    f"- BAAJA: {md_cited(core, row, 'baaja')}",
                    "- Bill: " + ", ".join(f"[{n}]({core['meta']['site_url']}sections/{n}.md)" for n in row.get("sections", []))]
            if row.get("quote"):
                where = f" (Sec. {row['quote_section']})" if row.get("quote_section") else ""
                cite = f", {pdf_citation(core['meta']['site_url'], row['c'])}" if row.get("c") else ""
                out.append(f"- Quote{where}: \"{row['quote']}\"{cite}")
            out.append("")
    sp = core.get("speed")
    if sp:
        out += ["", "## Research on project delays, by cause", "", sp["intro"], ""]
        takes = {t["id"]: t for t in core["takes"]["takes"]}
        for b in sp["blockers"]:
            out += [f"### {b['title']}", "", f"- Headline: {b['headline']}"]
            for ev in b["evidence"]:
                out.append(f"- {ev['finding']} \"{ev['quote']}\" Source: [{ev['org']}, {ev['title']}]({ev['url']}) ({ev['date']}; data: {ev.get('period', 'n/a')})")
            if b.get("disagreement"):
                out.append(f"- Where studies differ: {b['disagreement']}")
            for ps in b.get("passages", []):
                cite = f", {pdf_citation(core['meta']['site_url'], ps['c'])}" if ps.get("c") else ""
                out.append(f"- Bill text (Sec. {ps['section']}{cite}): \"{ps['text']}\"")
            out.append("- Bill: " + (", ".join(f"[{n}]({core['meta']['site_url']}sections/{n}.md)" for n in b["sections"]) or "no section mapped"))
            for tid in b.get("readings", []):
                t = takes[tid]
                out.append(f"- Reading, {t['who']} ({core['takes']['stances'][t['stance']].lower()}): {t['claim']} [{t['outlet']}]({t['url']})")
            out.append("")
    for g in core["compare"].get("focused", []):
        out += ["", "## " + g["label"], "", g["question"], "",
                f"BAAJA §{g['section']}: {md_cited(core, g, 'baseline')}"]
        out += [f"- {e['label']}: {e['text']} [{e['cite']}]({e['url']})" for e in g["entries"]]
    out += disputes_markdown(core)
    out += house_markdown(core)
    out += votes_markdown(core)
    out += agencies_markdown(core)
    p = core.get("passed")
    if p:
        out += ["", "## Changes in the text that passed", "",
                f"The Senate passed, and the House agreed to, a text that differs from the November 7 substitute in {len(p['changes'])} places. Official print: [{p['source']['label']}]({p['source']['url']})", "",
                *(f"- Sec. {c['section']} (passed text p. {c.get('page', '?')}): {c['note']} November 7: \"{c['old']}\" Passed: \"{c['new']}\"" for c in p["changes"])]
    out += estimates_markdown(core)
    out += ["", "## Added and dropped provisions", "", "```json", json.dumps({k: core["compare"][k] for k in ("added", "dropped")}, ensure_ascii=False), "```", ""]
    for label, rows in (("Timeline", core["timeline"]), ("People", core["people"]), ("Media", core["media"])):
        out += ["", f"## {label}", ""]
        for row in rows:
            # JSON preserves all provenance, position tags and conditional fields.
            out += ["```json", json.dumps(row, ensure_ascii=False), "```", ""]
    return "\n".join(out) + "\n"


# Bundles app.js fetches on demand; index.html carries a content hash for each (window.PR_V).
LAZY_BUNDLES = ("bill", "news", "media", "takes", "amend", "agencies")
READER_PAGES = {
    "comparisons": ("Data center and digital permitting bills compared", "Compare BAAJA with data center siting and disclosure proposals, current E-NEPA law and the House and Senate ePermit bills."),
    "issues": ("Key issues in permitting reform", "What the law changes, the sections behind each provision, and how supporters and critics read them."),
    "votes": ("Votes on the permitting bill", "How every House member voted on final passage of H.R. 2347, with members' statements, and every Senate roll call on the bill with how each senator voted."),
    "implementation": ("Implementing the permitting law", "Each action the law gives a federal agency, the agency it names to lead, the agencies it names in support, and which others have a stake."),
    "timeline": ("Permitting reform timeline", "Dated legislative, legal and agency events, with source records for each event."),
    "coverage": ("Permitting reform news and coverage", "Reporting, analysis and statements about the permitting law and the bill before it, with publication dates and links to the originals."),
}


def static_head(core: dict, page: str, title: str, description: str) -> str:
    """The <head> of a no-JavaScript page: title, description, canonical, Open Graph and a WebPage record."""
    esc = html.escape
    url = f"{SITE_URL}{page}.html"
    record = {"@context": "https://schema.org", "@type": "WebPage", "name": title, "description": description, "url": url,
              "dateModified": core["meta"]["as_of"], "inLanguage": "en",
              "isPartOf": {"@type": "WebSite", "name": "Permitting Reform", "url": SITE_URL},
              "about": {"@type": "Legislation", "name": "Bipartisan American Affordability and Jobs Act of 2026",
                        "legislationIdentifier": "Public Law 119-155", "legislationJurisdiction": "US"}}
    return "".join([
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n',
        f'<title>{esc(title)} · BAAJA (Public Law 119-155)</title><meta name="description" content="{esc(description)}">\n',
        f'<link rel="canonical" href="{url}"><link rel="stylesheet" href="styles.css">\n',
        '<meta property="og:type" content="article"><meta property="og:site_name" content="Permitting Reform">',
        f'<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description)}">',
        f'<meta property="og:url" content="{url}"><meta name="twitter:card" content="summary">\n',
        '<script type="application/ld+json">' + json.dumps(record, ensure_ascii=False).replace("</", "<\\/") + '</script>\n',
        '</head>'])


AGENCIES_NOTE = "Each action in the passed text, the agencies it names, and agencies with a stake."


# The implementation table, column for column as the DOE statutory-requirements workbook lays it out. The first
# seven come from the passed text; DOE role, lead office and supporting offices are recommendations; the four OP
# columns are left blank for the team to fill in.
AGENCY_CSV_FIELDS = ("bill_section", "action_summary", "statute_description", "agency_statute", "required_statute_output",
                     "deadline", "days_after_enactment", "doe_role", "likely_doe_lead", "potential_supporting",
                     "op_team_workstream", "op_contribution", "op_priority", "potential_lab_partner")
# Header, width and group for each field in the spreadsheet; group 1 shades the recommendation columns.
AGENCY_XLSX_COLUMNS = {
    "bill_section": ("Bill section", 24, 0), "action_summary": ("Action Summary", 40, 0),
    "statute_description": ("Statute Description", 80, 0), "agency_statute": ("Agency (Statute)", 18, 0),
    "required_statute_output": ("Required Statute Output", 20, 0), "deadline": ("Deadline", 14, 0),
    "days_after_enactment": ("Days after enactment", 12, 0),
    "doe_role": ("DOE Role", 18, 1), "likely_doe_lead": ("Likely DOE lead", 14, 1),
    "potential_supporting": ("Potential supporting", 20, 1),
    "op_team_workstream": ("OP Team Workstream", 20, 0), "op_contribution": ("OP Contribution", 40, 0),
    "op_priority": ("OP Priority", 10, 0), "potential_lab_partner": ("Potential lab partner", 16, 0),
}
# The workbook columns the website's table needs beyond what each action already carries (the OP columns are blank).
# The website shows four of the workbook's columns (and the deadline on the Deadlines page); the rest are in the
# CSV and Excel downloads.
WEB_WORKBOOK_FIELDS = ("bill_section", "statute_description", "agency_statute", "deadline")
# The research behind each row that the workbook's columns leave out, on its own sheet in the same row order.
RESEARCH_XLSX_COLUMNS = {
    "bill_section": ("Bill section", 24, 0), "action_summary": ("Action Summary", 40, 0),
    "section_heading": ("Section heading", 24, 0), "key_action": ("Key action", 26, 0),
    "passed_text_page": ("Page", 7, 0),
    "passed_text_instruction": ("Amending instruction in the passed text", 50, 0), "lead_agency": ("Lead agency", 24, 0),
    "other_named_agencies": ("Other agencies the text names", 28, 0), "agencies_with_a_stake": ("Agencies with a stake", 28, 0),
    "deadline_text": ("Deadline in the text", 30, 0),
    "recommended_supporting_agencies": ("Recommended supporting agencies", 60, 1),
    "doe_lead_office": ("DOE lead office (full name)", 26, 1),
    "doe_supporting_offices": ("DOE supporting offices (full names)", 30, 1),
    "doe_office_reason": ("DOE: why this office", 50, 1), "open_questions": ("Open questions", 60, 1),
}
DOE_FAMILY = ("doe", "pmas", "eia")
# Lead agencies that are a role rather than a named agency: DOE carries the duty out as one of the agencies it binds.
ROLE_LEADS = ("acting_agency", "lead_agency", "all_agencies", "no_agency")
# What the action produces, in the workbook's terms. The first rule whose kinds and words fit wins (key action and
# the action's sentence, lowercased); OUTPUT_BY_KIND is the fallback by kind. Labels follow DOE's workbook:
# Proposed Rule, Final Rule, Rule / Order, Progress Report, Study / Report, Tariff / Rate, Digital Tool,
# Data System, NEPA Document, Permit Decision, Guidance, Implementation, Decision / Order.
OUTPUT_RULES = (
    # (kinds or None for any, "key" to read the key action only or "all" for it and the action's sentence, pattern, label)
    ({"rule"}, "key", r"^propose", "Proposed Rule"),
    ({"rule"}, "key", r"\bfinal", "Final Rule"),
    ({"rule"}, "key", r"", "Rule / Order"),
    (None, "all", r"progress report|report[s]? on (?:the )?progress|implementation progress|progress twice", "Progress Report"),
    ({"report", "study"}, "key", r"", "Study / Report"),
    (None, "key", r"\bguidance\b|gold book$", "Guidance"),
    # Posting or publishing something, or keeping a record of it, is carrying the law out, not building a system.
    ({"data"}, "all", r"\bpost\b|\bpublish|\bpublic record|\breceive a copy", "Implementation"),
    ({"program", "funding"}, "key", r"\bgrants?\b|\bfund\b|prizes?", "Funding"),
    (None, "key", r"\bbegin (?:using|implementing)|\bimplement", "Implementation"),
    (None, "key", r"data system|database|\btracker\b|dashboard|data standards", "Data System"),
    (None, "key", r"prototype|\btools?\b|platform|portal|\bepermit\b", "Digital Tool"),
    ({"decision", "deadline", "other"}, "key", r"tariff|\brates?\b|cost allocation|compensation|costs? prudent|market rules|section 20[56]", "Tariff / Rate"),
    ({"decision", "deadline"}, "key", r"^(?!rank)(?:decide|issue|grant|approve|deny|license|act on|stop|refrain|exempt|limit|allow|modify|suspend|check|enforce|lead|apply|weigh|make|treat|skip|set schedule)\b.*\b(?:permits?|authori[sz]ations?|licen[cs]es?|leases?|rights?-of-way|applications?|drilling|leasable)\b", "Permit Decision"),
    ({"decision", "deadline", "other"}, "key", r"environmental assessment|impact statement|finding of no significant impact|record of decision|notice of intent|scoping|programmatic|review level|nepa defects|nepa document", "NEPA Document"),
    ({"decision", "deadline", "other"}, "key", r"^(?:evaluate|audit|review .*every|study)\b", "Study / Report"),
)
ROLE_LEAD_IMPLEMENTS = ({"decision", "deadline", "other"}, "Implementation")
OUTPUT_BY_KIND = {
    "rule": "Rule / Order", "decision": "Decision / Order", "deadline": "Decision / Order",
    "report": "Study / Report", "study": "Study / Report", "data": "Data System", "program": "Program",
    "funding": "Funding", "consultation": "Consultation", "staffing": "Staffing", "other": "Implementation",
}
assert set(OUTPUT_BY_KIND) == set(agencymap.KINDS), "every action kind needs a Required Statute Output"


def required_output(x: dict, rec: dict) -> str:
    """What an action produces, in the workbook's terms: the first of OUTPUT_RULES that fits; then Implementation
    where the text binds whichever agency acts (DOE's own reading of "Update agency NEPA regulations"); then the
    kind's default."""
    key = rec["key_action"].lower()
    words = key + " " + x["action"].lower()
    leads = [n["agency"] for n in x.get("lead", [])]
    role_led = bool(leads) and all(l in ROLE_LEADS for l in leads)
    if x["kind"] == "rule" and role_led:
        return "Implementation"  # every agency updating its own rules, as DOE's workbook reads "Update agency NEPA regulations"
    for kinds, field, pattern, label in OUTPUT_RULES:
        if (kinds is None or x["kind"] in kinds) and re.search(pattern, key if field == "key" else words):
            return label
    if x["kind"] in ROLE_LEAD_IMPLEMENTS[0] and role_led:
        return ROLE_LEAD_IMPLEMENTS[1]
    return OUTPUT_BY_KIND[x["kind"]]


HEADING_RE = re.compile(r"^“*\([0-9A-Za-z]+\)\s+[A-Z0-9][A-Z0-9 ,;:’'()\-–/&]*\.—\s*")
# What the workbook calls the agencies a role stands for.
ROLE_NAMES = {"all_agencies": "Federal agencies", "no_agency": "Federal agencies"}  # a rule every agency applies


def agency_name(reg: dict, n: dict, opening: str = "") -> str:
    """The agency a lead names, as the workbook writes it: the short name, or for a role, who the words mean
    (its own words or the opening line of the text that holds them)."""
    if reg[n["agency"]]["kind"] == "role" and re.search(r"key permitting agenc", n.get("span", "") + " " + opening, re.I):
        return "Key permitting agencies"
    if n["agency"] == "no_agency" and "authorized to be appropriated" in n.get("span", ""):
        return "Appropriations"  # money Congress authorizes; no agency is told to act
    if n["agency"] in ROLE_NAMES:
        return ROLE_NAMES[n["agency"]]
    return reg[n["agency"]]["short"]


def statute_description(paras: list[list], i: int, j: int) -> str:
    """The passed text that asks for the action, as the workbook writes it: the first paragraph without its own
    number and heading ("(2) PROGRESS REPORTS.—"); a list item led by the sentence that introduces it ("The term
    'key permitting agency' includes—"); and the subparagraphs under it with their numbers."""
    first = paras[i][3]
    out = [statute_line(p[3]) for p in paras[i:j + 1]]
    if HEADING_RE.match(first) and len(re.sub(r"[”.;,]+(?: and| or)?$", "", HEADING_RE.sub("", first)).split()) >= 2:
        out[0] = statute_line(HEADING_RE.sub("", first))
    elif billtext.ENUM_RE.match(first.lstrip("“")):
        # The nearest ancestor that introduces a list, passing over the bill's own instructions ("(ii) in
        # subparagraph (B)—") and ancestors that are only a heading or a list item themselves.
        # Only within the same text: text the bill writes into an act (each paragraph opens with “) is introduced
        # by that act's words, never by the bill's own.
        inserted = first.startswith("“")
        k, level = i - 1, paras[i][2]
        while k >= 0:
            if paras[k][2] < level and paras[k][3].startswith("“") != inserted:
                break
            if paras[k][2] < level:
                level = paras[k][2]
                intro = statute_line(HEADING_RE.sub("", paras[k][3]))
                if INSTRUCTION_RE.search(intro):
                    k -= 1
                    continue
                if intro.endswith(("—", ":")) and len(intro.split()) >= 2:
                    out.insert(0, intro)
                    break
            k -= 1
    return "\n".join(close_quotes(out))


# A line of the bill that tells how to change a law rather than being the law's text.
INSTRUCTION_RE = re.compile(r"\bis (?:further )?amended\b|\bby (?:striking|inserting|adding|redesignating)\b|^\([0-9A-Za-z]+\) in (?:the matter|subparagraph|paragraph|clause|subclause|subsection|section)\b")


def close_quotes(lines: list[str]) -> list[str]:
    """Drop the closing quotation mark the bill puts after text it writes into an act ("…subsection (b).”."),
    where that text opened on an earlier line, so the mark has no opening partner on its own line."""
    out = []
    for t in lines:
        if t.count("”") > t.count("“"):
            t = re.sub(r"”[.;,]?(?: and| or)?$", "", t)
        out.append(t)
    return out


def bill_section_cite(lines: list[list], section: str, hit: tuple) -> str:
    """The cite for the first paragraph, as a range when the text runs on into its siblings ("§224(a)-(b)"), or
    the range of the items a bare lead-in introduces ("The Commission shall—" (1) and (2): "§225(f)(1)-(2)"). A
    lead-in that is a sentence of its own ("Not later than 180 days ..., by rule—") keeps the paragraph's cite."""
    paras, i, j = hit
    cite = billtext.cite(lines, section, i)
    intro = statute_line(HEADING_RE.sub("", paras[i][3]))
    if j > i and intro.endswith(("—", ":")) and len(intro.split()) <= 6 and cite.endswith(")"):
        items = [billtext.ENUM_RE.match(p[3].lstrip("“")) for p in paras[i + 1:j + 1] if p[2] == paras[i + 1][2]]
        if len(items) > 1 and all(items):
            return cite + f"({items[0].group('tok')})-({items[-1].group('tok')})"
    sibs = [p for p in paras[i + 1:j + 1] if p[2] == paras[i][2]]
    m = billtext.ENUM_RE.match(sibs[-1][3].lstrip("“")) if sibs else None
    return cite + f"-({m.group('tok')})" if m and cite.endswith(")") else cite


def statute_line(t: str) -> str:
    """A paragraph of the passed text as the statute will read: without the quotation marks the bill puts around
    text it writes into an act (an opening “ on each paragraph, a closing ” and the instruction's period after it)."""
    if not t.startswith("“"):
        return t  # the bill's own words, where a closing ” ends a phrase it quotes
    return re.sub(r"”[.;,]?(?: and| or)?$", "", t.lstrip("“"))


def doe_role(x: dict, rec: dict) -> str:
    """DOE's part in an action: DOE lead when the text names DOE (or a DOE bureau) to lead it, alone or with
    another agency; Compliance/Implementation when the duty falls on whichever agency is acting and DOE is one;
    Technical support when another named agency leads. Blank where DOE has no part."""
    if not rec.get("doe"):
        return ""
    leads = [n["agency"] for n in x.get("lead", [])]
    if any(l in DOE_FAMILY for l in leads):
        return "DOE lead"
    if not leads or all(l in ROLE_LEADS for l in leads):
        return "Compliance/Implementation"
    return "Technical support"


SUPPORT_ROLE = {"consulted": "consulted", "concurs": "concurs", "coordinates": "coordinates", "jointly": "jointly",
                "receives": "receives", "provides": "provides", "reviews": "reviews", "other": "named"}


def agencies_csv(a: dict) -> str:
    import csv
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=AGENCY_CSV_FIELDS, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows(workbook_rows(a))
    return buf.getvalue()


def agencies_xlsx(a: dict, path: Path) -> None:
    """The CSV as a formatted workbook, plus the research behind each row and a sheet that defines the columns."""
    assert tuple(AGENCY_XLSX_COLUMNS) == AGENCY_CSV_FIELDS
    rows = workbook_rows(a)

    def cells(r: dict, cols: dict) -> list:
        vals = []
        for f in cols:
            v = r[f]
            if f in ("lead_agency", "other_named_agencies", "agencies_with_a_stake", "doe_supporting_offices"):
                v = v.replace("; ", "\n")
            elif f in ("recommended_supporting_agencies", "open_questions"):
                v = v.replace(" | ", "\n")
            elif f in ("passed_text_page", "days_after_enactment") and str(v).isdigit():
                v = int(v)
            vals.append(v)
        return vals
    abbr = "; ".join(f"{v} = {k}" for k, v in recommend.DOE_OFFICES.items())
    outputs = "; ".join(f"{k} -> {v}" for k, v in OUTPUT_BY_KIND.items())
    about = [
        ["What this is", "Each action the passed text of H.R. 2347 gives a federal agency. An action whose text names DOE, or that DOE has a part in (DOE lead, Compliance/Implementation or Technical support), has its own row; the actions DOE has no part in are combined, within a bill section, into one row per lead agency (at most 6 actions a row), listed with bullets, with the earliest of their deadlines."],
        ["Bill section", "The section of H.R. 2347, then where the text lands: the act it amends and the section and paragraph it writes (FPA = Federal Power Act), or the bill's own subsection where it amends nothing. A range such as (f)(1)-(2) covers consecutive paragraphs, and a combined row lists each cite."],
        ["Action Summary", "What the text asks, in a sentence."],
        ["Statute Description", "The law as it reads under the passed text. Where the bill writes text, the paragraph that asks for the action without its own number and heading, led by the sentence that introduces it when it is one item of a list, with any subparagraphs it introduces, and without the quotation marks the bill puts around it. Where the bill changes words in an existing law (striking some and inserting others), the passage of the United States Code as it reads after the change; the instruction itself is on the Research sheet. The current passages come from govinfo (data/current_law) and the edits are checked against the passed text (tools/asamended.py)."],
        ["Agency (Statute)", "The agency the text names to act, joined with + where it names more than one. Federal agencies, Key permitting agencies, Acting agency or Lead agency where the duty falls on whichever agency acts; Appropriations where the text authorizes money and names no agency."],
        ["Required Statute Output", "What the action produces, in DOE's workbook terms: Proposed Rule, Final Rule, Rule / Order, Progress Report, Study / Report, Guidance, Funding, Implementation, Data System, Digital Tool, Tariff / Rate, Permit Decision, NEPA Document, Decision / Order, and by kind Program, Consultation or Staffing. Assigned by rules over each action's key action and kind (OUTPUT_RULES in tools/build.py); an action that binds whichever agency acts is Implementation."],
        ["Deadline", "The date a clock counted from enactment runs out, or a date the text sets. Blank where the clock starts with a later step or repeats; the Statute Description has the wording."],
        ["Days after enactment", "Days from signing to the deadline."],
        ["DOE Role (shaded)", "Recommendation, not the text. DOE lead where the text names DOE or a DOE bureau to lead, alone or with another agency; Compliance/Implementation where the duty falls on whichever agency acts, DOE among them; Technical support where another named agency leads. Blank where DOE has no part."],
        ["Likely DOE lead, Potential supporting (shaded)", "Recommendations: the DOE office to lead the work and the offices to support it. " + abbr + "."],
        ["OP columns", "Left blank for the Office of Policy team: workstream, contribution, priority and lab partners."],
        ["Research sheet", "The same rows in the same order with the rest of the research: section heading, key action, page in the passed print, every agency named or with a stake, the deadline wording, recommended supporting agencies, the reason for each DOE office and open questions."],
        ["Enacted", (a["implementation"].get("enacted") or {}).get("date") or "not yet"],
        ["Data as of", DATA_AS_OF],
        ["Source", "https://pranava0x0.github.io/permittingreform/#/implementation"],
    ]
    xlsx.write(path, [
        {"name": "Statutory Requirements", "columns": list(AGENCY_XLSX_COLUMNS.values()),
         "rows": [cells(r, AGENCY_XLSX_COLUMNS) for r in rows], "freeze": True},
        {"name": "Research", "columns": list(RESEARCH_XLSX_COLUMNS.values()),
         "rows": [cells(r, RESEARCH_XLSX_COLUMNS) for r in rows], "freeze": True},
        {"name": "Definitions & Sources", "columns": [("Item", 30, 0), ("", 110, 0)], "rows": about},
    ])


def agency_rows(a: dict) -> list[dict]:
    """One row per provision: where it sits, what the text asks and the passed text that asks it, the agency it
    names, what it produces and when, DOE's part, and the research behind it."""
    import datetime as dt
    reg = a["registry"]
    errors: list[str] = []
    recs = recommend.check(errors)
    amended = asamended.build(errors)
    leads = asamended.lead_ins(errors)
    if errors:
        raise SystemExit("\n".join(errors))
    passed = {x["number"]: x for x in load(DATA / "bill/passed_sections.json")["sections"]}
    enacted = (a["implementation"].get("enacted") or {}).get("date")
    uniq = lambda xs: list(dict.fromkeys(xs))
    out = []
    for sec in a["sections"]:
        for x in sec["actions"]:
            rec = recs[x["id"]]
            lead = x.get("lead", [])
            clause = lead[0]["span"] if lead else ""
            lines = passed[sec["section"]]["lines"] if sec["section"] in passed else None
            hit = billtext.enclosing(lines, clause) if clause and lines else None
            if clause and hit is None:
                raise SystemExit(f"{x['id']}: lead clause not found in the passed text of Sec. {sec['section']}")
            loc = billtext.locate(lines, clause) if hit else None
            c = x.get("clock") or {}
            due = x.get("due") or (c["date"] if c.get("type") == "date" else "")
            deadline_text = ""
            if c or x.get("deadline"):
                deadline_text = clock_text(x) if c.get("type") in ("enactment", "date", "sunset") else (x.get("deadline") or "")
            doe = rec.get("doe", {})
            # Where the passed text is an instruction that changes a law's words, the law as it reads after.
            statute = amended.get(x["id"]) or (statute_description(*hit) if hit else "")
            if x["id"] in leads:  # the law's own lead-in to an item the bill writes
                statute = leads[x["id"]] + "\n" + statute
            out.append({
                "id": x["id"],
                "bill_section": bill_section_cite(lines, sec["section"], hit) if hit else f"§{sec['section']}",
                "action_summary": x["action"],
                "statute_description": statute,
                "agency_statute": " + ".join(uniq(agency_name(reg, n, statute.split("\n")[0]) for n in lead)),
                "required_statute_output": required_output(x, rec),
                "deadline": dt.date.fromisoformat(due).strftime("%b %-d, %Y") if due else "",
                "days_after_enactment": (dt.date.fromisoformat(due) - dt.date.fromisoformat(enacted)).days if due and enacted else "",
                "doe_role": doe_role(x, rec),
                "likely_doe_lead": recommend.DOE_OFFICES[doe["lead"]] if doe else "",
                "potential_supporting": "; ".join(recommend.DOE_OFFICES[o] for o in doe.get("support", [])),
                "op_team_workstream": "", "op_contribution": "", "op_priority": "", "potential_lab_partner": "",
                "section_heading": sec["heading"], "key_action": rec["key_action"],
                "passed_text_page": (loc or {}).get("p1", ""),
                "lead_agency": "; ".join(uniq(reg[n["agency"]]["name"] for n in lead)),
                "passed_text_instruction": statute_description(*hit) if hit and x["id"] in amended else "",
                "other_named_agencies": "; ".join(uniq(f"{reg[n['agency']]['name']} ({SUPPORT_ROLE.get(n.get('role'), 'named')})" for n in x.get("support", []))),
                "agencies_with_a_stake": "; ".join(uniq(reg[e["agency"]]["name"] for e in x.get("equities", []))),
                "deadline_text": deadline_text + (f" (due {x['due']})" if x.get("due") else ""),
                "recommended_supporting_agencies": " | ".join(f"{reg[e['agency']]['name']}: {e['why']}" for e in rec["supporting"])
                    or (f"None: {rec['none_why']}" if rec.get("none_why") else ""),
                "doe_lead_office": doe.get("lead", ""),
                "doe_supporting_offices": "; ".join(doe.get("support", [])),
                "doe_office_reason": doe.get("why", ""),
                "open_questions": " | ".join(rec["open_questions"]),
            })
    return out


def names_doe(a: dict, x: dict) -> bool:
    """Whether the text names DOE (or a DOE bureau) as an agency in the action, to lead it or to take part."""
    reg = a["registry"]
    return any(p["agency"] in DOE_FAMILY or reg[p["agency"]].get("parent") in DOE_FAMILY
               for p in x.get("lead", []) + x.get("support", []))


ROMAN = ("i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii",
         "xviii", "xix", "xx")
TAIL_RE = re.compile(r"^(.*?)\((\w+)\)(?:-\((\w+)\))?$")


def follows(a: str, b: str) -> bool:
    """Whether enumerator b comes right after a: 1 then 2, a then b, A then B, ii then iii (i is a letter or a
    numeral, so it is followed by j or ii)."""
    if a.isdigit() and b.isdigit():
        return int(b) == int(a) + 1
    if a.lower() in ROMAN and b.lower() in ROMAN and ROMAN.index(b.lower()) == ROMAN.index(a.lower()) + 1 \
            and (a.islower() == b.islower()):
        return True
    return len(a) == len(b) == 1 and a.isalpha() and b.isalpha() and ord(b) == ord(a) + 1


def enum_keys(c: str) -> list[tuple]:
    """A sort key for a cite: numbers as numbers, and a token at a numeral level as a roman numeral, so (i), (ii)
    ... (ix) and (I), (II), (III) sort in order. A lowercase token is a numeral below a capital letter ("(C)(ix)")
    or when longer than one letter; a capital one is a numeral below a lowercase numeral ("(ii)(III)")."""
    out, prev = [], None
    for t in re.findall(r"\d+|[A-Za-z]+", c):
        roman = t.lower() in ROMAN and (len(t) > 1 or (t.islower() and prev == "upper") or (t.isupper() and prev == "roman"))
        if t.isdigit():
            out.append((0, int(t), "")); prev = "num"
        elif roman:
            out.append((1, ROMAN.index(t.lower()), t)); prev = "roman" if t.islower() else "upper-roman"
        else:
            out.append((2, 0, t)); prev = "upper" if t.isupper() else "lower"
    return out


def cite_list(cites: list[str]) -> str:
    """Bill-section cites for one combined row. Cites that share an act and bill section are listed after the
    first ("§1105 NEPA §106(a)(2), §106(a)(5)"), and a run of consecutive siblings becomes a range
    ("§226(b)(1)-(3)"). Cites to different acts are separated by semicolons."""
    groups: list[list] = []  # [head, [(parent, first, last) ...]]
    for c in sorted(dict.fromkeys(cites), key=enum_keys):
        head, _, tail = c.rpartition("§")
        m = TAIL_RE.match(tail)
        part = (m.group(1), m.group(2), m.group(3) or m.group(2)) if m else (tail, None, None)
        if groups and groups[-1][0] == head:
            prev = groups[-1][1][-1]
            if m and prev[1] is not None and prev[0] == part[0] and follows(prev[2], part[1]):
                groups[-1][1][-1] = (prev[0], prev[1], part[2])
            else:
                groups[-1][1].append(part)
        else:
            groups.append([head, [part]])
    show = lambda p: p[0] if p[1] is None else f"{p[0]}({p[1]})" + (f"-({p[2]})" if p[2] != p[1] else "")
    return "; ".join(head + "§" + ", §".join(show(p) for p in parts) for head, parts in groups)


COMBINE_MAX = 6


def workbook_rows(a: dict) -> list[dict]:
    """The workbook's rows: an action the text names DOE in, or that DOE has a part in (lead, carry out, or
    technical support it would consult on), keeps its own row; the rest are combined within a bill section by
    the agency that leads them. A combined row lists each action and its text, carries the earliest deadline and keeps
    the ids of the actions it holds."""
    acts = {x["id"]: x for s in a["sections"] for x in s["actions"]}
    sec_of = {x["id"]: s["section"] for s in a["sections"] for x in s["actions"]}
    groups: dict = {}
    for r in agency_rows(a):
        # DOE's part in an action (leading it, carrying it out, or the technical support it would consult on)
        # is its own, so only the actions DOE has no part in are combined.
        own = names_doe(a, acts[r["id"]]) or bool(r["doe_role"])
        key = ("own", r["id"]) if own else ("group", sec_of[r["id"]], r["agency_statute"])
        groups.setdefault(key, []).append(r)
    out = []
    # A row holds at most COMBINE_MAX actions, so its text stays readable.
    chunks = [rs[k:k + COMBINE_MAX] for rs in groups.values() for k in range(0, len(rs), COMBINE_MAX)]
    for rs in chunks:
        if len(rs) == 1:
            out.append({**rs[0], "ids": [rs[0]["id"]]})
            continue
        uniq = lambda xs, sep: sep.join(dict.fromkeys(v for v in xs if v != ""))
        dated = [r for r in rs if r["days_after_enactment"] != ""]
        first = min(dated, key=lambda r: r["days_after_enactment"]) if dated else rs[0]
        row = {f: uniq((str(r[f]) for r in rs), "\n") for f in rs[0] if f not in ("id",)}
        row.update({
            "id": rs[0]["id"], "ids": [r["id"] for r in rs],
            "bill_section": cite_list([r["bill_section"] for r in rs]),
            "action_summary": "\n".join("• " + r["action_summary"] for r in rs),
            "statute_description": "\n\n".join(f"§{r['bill_section'].rpartition('§')[2]}: {r['statute_description']}"
                                                 for r in rs if r["statute_description"]),
            "agency_statute": rs[0]["agency_statute"],
            "required_statute_output": uniq((r["required_statute_output"] for r in rs), "; "),
            "deadline": first["deadline"], "days_after_enactment": first["days_after_enactment"],
            "doe_role": "",
            "likely_doe_lead": uniq((r["likely_doe_lead"] for r in rs), "; "),
            "potential_supporting": "; ".join(dict.fromkeys(o for r in rs for o in r["potential_supporting"].split("; ") if o)),
            "section_heading": rs[0]["section_heading"], "passed_text_page": rs[0]["passed_text_page"],
        })
        for f in ("lead_agency", "other_named_agencies", "agencies_with_a_stake", "doe_supporting_offices", "doe_lead_office"):
            row[f] = "; ".join(dict.fromkeys(o for r in rs for o in r[f].split("; ") if o))
        out.append(row)
    return out


def clock_text(x: dict) -> str:
    """When an action is due, in words: counted from enactment, a set date, a cycle, or per review."""
    c = x.get("clock")
    if not c:
        return "no deadline in the text"
    if c["type"] == "enactment":
        return f"{c['n']} {c['unit']}{'' if c['n'] == 1 else 's'} after enactment"
    if c["type"] == "date":
        return f"by {c['date']}"
    if c["type"] == "sunset":
        return f"authority runs through {c['date']}"
    return {"recurring": "recurring: ", "after_event": "counted from an earlier step: "}.get(c["type"], "each time: ") + x["deadline"]


def action_status(a: dict, x: dict) -> str:  # noqa: used by the static page
    """Where a tracked action stands: a sourced status, else awaiting enactment, not started or overdue."""
    st = a["implementation"]["status"].get(x["id"])
    if st:
        return {"done": "done", "in_progress": "in progress"}[st["status"]]
    if not a["implementation"].get("enacted"):
        return "awaiting enactment"
    due = x.get("due") or (x["clock"]["date"] if x.get("clock", {}).get("type") == "date" else None)
    return "overdue" if due and due < BUILD_DAY else "not started"


def agency_order(a: dict) -> list[str]:
    """Departments and agencies by how many actions they lead, then support; bureaus fold into their department's page."""
    reg = a["registry"]
    top = [k for k in a["index"] if "parent" not in reg[k] and reg[k]["kind"] != "other"]
    # Duties the text gives every agency (or whichever leads a review) come last, so the static page and
    # llms-full.txt carry every action the browser view does.
    shared = [k for k in ("all_agencies", "lead_agency", "acting_agency", "no_agency") if k in a["index"]]
    return sorted(top, key=lambda k: (-len(a["index"][k]["lead"]), -len(a["index"][k]["support"]), -len(a["index"][k]["equity"]), k)) + shared


def agency_detail_html(x: dict, ag: str, role: str, reg: dict, esc) -> str:
    """One action's line on an agency's page: the words that name the agency, and the deadline."""
    fam = lambda k: k == ag or reg.get(k, {}).get("parent") == ag
    bits = []
    if role in ("lead", "support"):
        bits += [f' “{esc(n["span"])}”' for n in x.get(role, []) if fam(n["agency"])]
    else:
        bits += [f' {esc(reg[e["agency"]]["short"])}: {esc(e["why"])}' for e in x.get("equities", []) if fam(e["agency"])]
    if x.get("deadline"):
        bits.append(f' Deadline: “{esc(x["deadline"])}”.')
    return "".join(bits)


def reader_html(core: dict, page: str) -> str:
    esc = html.escape

    def link(url, label):
        return f'<a href="{esc(url)}">{esc(label)}</a>'

    title, description = READER_PAGES[page]
    route = {"coverage": "media", "comparisons": "compare"}.get(page, page)
    nav = [link("index.html", "Overview"), link("implementation.html", "Implementation"), link("reading.html", "Provisions")]
    nav.extend(link(key + ".html", name) for key, name in (("issues", "Key issues"), ("timeline", "Timeline"), ("coverage", "Coverage")))
    out = [static_head(core, page, title, description),
           '<body><main><nav aria-label="Tracker pages">' + ' · '.join(nav) + '</nav>',
           f'<h1>{esc(title)}</h1><p>{esc(description)}</p>',
           f'<p>{esc(core["meta"]["short_title"])} · Updated {esc(core["meta"]["as_of"])} · ' +
           link("tracker.html#/" + route, "Open interactive view") + '</p>']
    if page == "comparisons":
        for group in core["compare"]["focused"]:
            out.append(f'<section id="{esc(group["id"])}"><h2>{esc(group["label"])}</h2><p>{esc(group["question"])}</p>')
            out.append(f'<h3>BAAJA · Sec. {esc(group["section"])}</h3>')
            for sentence in group["ts"]:
                c = sentence["c"]
                out.append('<p>' + esc(sentence["t"]) + ' ' + link(f'bill.pdf#page={c[0]}', f'p. {c[0]}, line {c[1]} to p. {c[2]}, line {c[3]}') + '</p>')
            for entry in group["entries"]:
                out.append(f'<h3>{esc(entry["label"])}</h3><p>{esc(entry["text"])} ' + link(entry["url"], entry["cite"]) + '</p>')
            out.append('</section>')
    elif page == "issues":
        out.append('<p>Jump to: ' + ' · '.join(link("#" + key, name) for key, name in
                   (("datacenters", "Data centers"), ("speed", "Project delays"), ("communities", "Communities"), ("debate", "Debate"),
                    ("estimates", "Published estimates"))) + '</p>' + '<p id="votes">Senate roll calls, with every senator\'s vote, are on the ' + link("votes.html", "Senate votes") + ' page.</p>')
        out.append('<h2>What would the bill change?</h2>')
        for h in core["overview"]["headlines"]:
            out.append(f'<h3>{esc(h["title"])}</h3>')
            for sentence in h["ts"]:
                if sentence.get("source_url"):
                    out.append(f'<p>{esc(sentence["t"])} ' + link(sentence["source_url"], "Enrolled §" + sentence["n"]) + "</p>")
                    continue
                start, line, end, last = sentence["c"]
                cite = link(f'bill.pdf#page={start}', f'Bill p. {start}, line {line} to p. {end}, line {last}')
                out.append(f'<p>{esc(sentence["t"])} {cite}</p>')
        for key, label in (("datacenters", "Data centers"), ("speed", "Project delays"), ("communities", "Communities")):
            guide = core[key]
            out.append(f'<h2 id="{key}">{label}</h2><p>{esc(guide["intro"])}</p>')
            if key == "speed":
                for blocker in guide["blockers"]:
                    out.append(f'<h3>{esc(blocker["title"])}</h3>')
                    for evidence in blocker["evidence"]:
                        out.append('<p>' + esc(evidence["finding"]) + ' ' + link(evidence["url"], evidence["org"]) + '</p>')
            elif key == "communities":
                for part in guide["pages"]:
                    out.append(f'<h3 id="communities-{esc(part["id"])}">{esc(part["label"])}</h3><p>{esc(part["note"])}</p>')
                    for row in (r for r in guide["rows"] if r["page"] == part["id"]):
                        refs = " · ".join(link(f'sections/{n}.md', f'Sec. {n}') for n in row["sections"])
                        out.append(f'<h4>{esc(row["topic"])}</h4><p>{esc(row["baaja"])} {refs}</p>')
            else:
                for row in guide["rows"]:
                    refs = " · ".join(link(f'sections/{n}.md', f'Sec. {n}') for n in row["sections"])
                    out.append(f'<h3>{esc(row["topic"])}</h3><p>{esc(row["baaja"])} {refs}</p>')
        out.append('<h2 id="debate">Where do supporters and critics disagree?</h2>')
        takes = {t["id"]: t for t in core["takes"]["takes"]}
        for issue in core["positions"]["issues"]:
            for dispute in issue.get("disputes", []):
                out.append(f'<section><h3>{esc(dispute["question"])}</h3>')
                for passage in dispute.get("passages", []):
                    sec = passage["section"]
                    out.append('<p>' + link(f'sections/{sec}.md', f'Bill section {sec}') + ': “' + esc(passage["text"]) + '”</p>')
                if dispute.get("note"):
                    out.append('<p>' + esc(dispute["note"]) + '</p>')
                for side, label in (("against", "Critics"), ("for", "Supporters")):
                    readings = dispute.get("readings", {}).get(side, [])
                    if not readings:
                        out.append(f"<p>{label}: no reading recorded for this question.</p>")
                    for take_id in readings:
                        take = takes[take_id]
                        out.append('<p>' + label + ' · ' + link(take["url"], take["who"]) + ' (' + esc(take["date"]) + '): “' + esc(take["quote"]) + '”</p>')
                out.append('</section>')
        est = core["estimates"]
        out.append(f'<h2 id="estimates">Published estimates</h2><p>{esc(est["intro"])}</p>' + ''.join(f'<p>{esc(a)}</p>' for a in est.get("absent", [])))
        for metric in est["metrics"]:
            out.append(f'<h3 id="est-{esc(metric["id"])}">{esc(metric["title"])}</h3>')
            for row in (r for r in est["estimates"] if r["metric"] == metric["id"]):
                method = (' · ' + link(row["method_url"], "Method")) if row.get("method_url") else ''
                out.append(f'<p id="est-{esc(row["id"])}"><strong>{esc(publisher_label(core, row["publisher"]))}</strong>, {esc(row["date"])}: {esc(row["text"])} '
                           f'Measured against: {esc(row["scenario"])} Covers: {esc(row["covers"])} “{esc(row["quote"])}” ' + link(row["url"], "Source") + method + '</p>')
    elif page == "implementation":
        a = core["agencies"]
        reg = a["registry"]
        acts = {x["id"]: (sec, x) for sec in a["sections"] for x in sec["actions"]}
        out.append(f'<p>{esc(AGENCIES_NOTE)} ' + link("data/implementation.csv", "CSV") + ' · ' + link("data/implementation.xlsx", "Excel") + '</p>')
        tracked = [(sec, x) for sec in a["sections"] for x in sec["actions"] if x.get("tracked")]
        out.append(f'<section id="tracker"><h2>Tracker</h2><p>{len(tracked)} one-time duties. ' + (f'Signed {esc(a["implementation"]["enacted"]["date"])}.' if a["implementation"].get("enacted") else "The President has not signed the bill, so no clock has started.") + '</p><ul>'
                   + ''.join(f'<li>Sec. {esc(sec["section"])}: {esc(x["action"])} ({esc(clock_text(x))}; {esc(action_status(a, x))})</li>' for sec, x in tracked) + '</ul></section>')
        for ag in agency_order(a):
            ix = a["index"][ag]
            out.append(f'<section id="agency-{esc(ag)}"><h2>{esc(reg[ag]["name"])}</h2><p>Leads {len(ix["lead"])} · named in support of {len(ix["support"])} · '
                       f'stake in {len(ix["equity"])}</p>')
            for role, label in (("lead", "Named to lead"), ("support", "Named in support"), ("equity", "Has a stake")):
                if ix[role]:
                    out.append(f'<h3>{label} ({len(ix[role])})</h3><ul>' + ''.join(
                        f'<li>Sec. {esc(acts[i][0]["section"])}: {esc(acts[i][1]["action"])}' + agency_detail_html(acts[i][1], ag, role, reg, esc) + '</li>' for i in ix[role]) + '</ul>')
            out.append('</section>')
    elif page == "votes":
        votes, party = core["votes"], dict(PARTIES)
        out.append(f'<p>{esc(votes["note"])}</p>')
        latest, upcoming = core["overview"].get("latest"), core["overview"].get("next")
        if latest:
            out.append(f'<p><strong>Latest:</strong> {esc(latest["date"])}: {esc(latest["text"])} ' + link(latest["source"]["url"], latest["source"]["label"]) + '</p>')
        if upcoming:
            out.append(f'<p><strong>Next:</strong> {esc(upcoming["date"]) + ": " if upcoming.get("date") else ""}{esc(upcoming["text"])} ' + link(upcoming["source"]["url"], upcoming["source"]["label"]) + '</p>')
        h = core["house"]
        labels = {k: label for k, label, _ in HOUSE_SAYS}
        after = {(a["roll"], a["id"]): a for a in h.get("after_vote", [])}
        for rc in reversed(votes.get("house_roll_calls", [])):
            seat = lambda m: f'{m[2]}-{m[3]}' + (f'-{m[5]}' if m[5] and m[5] != "AL" else "")
            out.append(f'<section id="hvote-{rc["number"]}"><h2>House: {esc(rc["question"])}</h2><p><time datetime="{esc(rc["date"])}">{esc(rc["date"])}</time> · '
                       f'{rc["yeas"]} yea, {rc["nays"]} nay, {rc["not_voting"]} not voting · {esc(rc["result"])} · ' + link(rc["url"], f'House roll call {rc["number"]}') + '</p>')
            for cast in HOUSE_CAST:
                names = [m for m in rc["members"] if m[4] == cast]
                if names:
                    out.append(f'<p><strong>{cast} ({len(names)}):</strong> ' + esc(', '.join(f'{m[1]} ({seat(m)})' for m in names)) + '</p>')
            said = [after[(rc["number"], m[0])] for m in rc["members"] if (rc["number"], m[0]) in after]
            if said:
                out.append('<h3>What members said after the vote</h3><ul>' + ''.join(
                    f'<li>{esc(a["name"])} ({esc(a["party"])}-{esc(a["state"])}), voted {esc(a["vote"].lower())}, {esc(a["date"])}' + (f', as reported by {esc(a["speaker"])}' if a["basis"] == "reported" else '') + f': “{esc(a["quote"])}” ' + link(a["url"], a["outlet"]) + '</li>' for a in said) + '</ul>')
            out.append('</section>')
        out.append(f'<section id="house"><h2>House: what members said before the vote</h2><p>{esc(h["note"])}</p>'
                   f'<p>{h["voting"] - h["silent"]} of {h["voting"]} voting members have a statement on record here, as of {esc(h["as_of"])}. '
                   + esc("; ".join(f"{g[1]}: {g[3]}" for g in h["summary"] if g[3])) + '.</p>')
        for key, _, heading in HOUSE_SAYS:
            rows = [m for m in h["members"] if m["says"] == key]
            if rows:
                out.append(f'<h3 id="house-{key}">{esc(heading)} ({len(rows)})</h3><ul>'
                           + ''.join(f'<li id="house-{esc(m["id"])}">{esc(house_line(m))} ' + link(m["url"], m["outlet"]) + '</li>' for m in rows) + '</ul>')
        if h.get("rules"):
            r = h["rules"]
            out.append(f'<h3 id="house-rules">Amendments sent to the Rules Committee</h3><p>{esc(r["text"])} ' + link(r["url"], r["label"]) + '</p><ul>'
                       + ''.join(f'<li>No. {a["n"]}, {esc(a["sponsors"])} ({esc(a["party"])}): “{esc(a["summary"])}”</li>' for a in r["amendments"]) + '</ul>')
        if h.get("groups"):
            out.append('<h3 id="house-groups">Caucuses and groups on the House vote</h3><ul>'
                       + ''.join(f'<li id="house-{esc(g["id"])}">{esc(g["name"])}, {esc(g["date"])}: {esc(labels[g["says"]])}' + (', scores the vote' if g.get("key_vote") else '') + (f', as reported by {esc(g["speaker"])}' if g.get("speaker") else '')
                                 + f'. “{esc(g["quote"])}” ' + link(g["url"], g.get("outlet") or "Source") + '</li>' for g in h["groups"]) + '</ul>')
        if h.get("counts"):
            out.append('<h3 id="house-counts">Counts published elsewhere</h3><ul>'
                       + ''.join(f'<li id="house-{esc(c["id"])}">' + link(c["url"], c["title"]) + f', {esc(c["publisher"])}, {esc(c["about"])}, read {esc(c["read"])}: {esc(c["text"])} “{esc(c["quote"])}”</li>' for c in h["counts"]) + '</ul>')
        out.append('</section><h2 id="senate">Senate roll calls</h2>')
        for rc in reversed(votes["roll_calls"]):
            out.append(f'<section id="vote-{rc["number"]}"><h3>{esc(rc["question"])}</h3><p><time datetime="{esc(rc["date"])}">{esc(rc["date"])}</time> · '
                       f'{rc["yeas"]} yea, {rc["nays"]} nay, {rc["not_voting"]} not voting · needed {esc(rc["required_text"])} · {esc(rc["result"])} · '
                       + link(rc["url"], f'Senate roll call {rc["number"]}') + '</p>')
            for cast in VOTE_CAST:
                names = [f'{m[0]} ({m[1]}-{m[2]})' for m in rc["members"] if m[3] == cast]
                out.append(f'<p><strong>{cast} ({len(names)}):</strong> ' + esc(', '.join(names)) + '</p>')
            if rc.get("said"):
                out.append('<h4>What senators said about this vote</h4><ul>' + ''.join(
                    f'<li>{esc(st["name"])} ({esc(st["party"])}-{esc(st["state"])}), voted {esc(st["vote"].lower())}, {esc(st["date"])}' + (f', as reported by {esc(st["speaker"])}' if st["basis"] == "reported" else '') + f': “{esc(st["quote"])}” ' + link(st["url"], st["outlet"]) + '</li>' for st in rc["said"]) + '</ul>')
            out.append('</section>')
    else:
        items = core["media" if page == "coverage" else "timeline"]
        for row in sorted(items, key=lambda r: r["date"], reverse=True):
            refs = [link(row["url"], row["outlet"])] if page == "coverage" else [link(s["url"], s.get("title") or s.get("publisher") or s["url"]) for s in row["sources"]]
            checks_html = ""
            for c in row.get("claims", []):
                lis = []
                for r in c["review"]:
                    pdf = link(r["pdf"], f'p. {r["c"][0]}, line {r["c"][1]}')
                    look = f' Check {esc(r["look"])}.' if r.get("look") else ""
                    lis.append(f'<li>Sec. {esc(r["n"])}{esc(r["at"])}, {esc(r["h"])} ({pdf}): &ldquo;{esc(r["t"])}&rdquo;{look}</li>')
                checks_html += (f'<p>{esc(c["about"])}: &ldquo;{esc(c["quote"])}&rdquo; ({esc(c["speaker"])}). '
                                'Where to check it in the passed text:</p>'
                                '<ul>' + "".join(lis) + '</ul>')
            secs_html = ""
            if row.get("secs"):
                secs_html = ('<p>Sections it discusses: ' + ", ".join(
                    f'Sec. {esc(x["n"])} ({esc(x["h"])})' + (f': &ldquo;{esc(x["q"])}&rdquo;' if x.get("q") else "")
                    for x in row["secs"]) + '</p>')
            out.append(f'<article id="{esc(row["id"])}"><h2>{esc(row["title"])}</h2><time datetime="{esc(row["date"])}">{esc(row["date"])}</time>'
                       f'<p>{esc(row["summary"])}</p>{secs_html}{checks_html}<p>{" · ".join(refs)}</p></article>')
    return '\n'.join(out + ['</main></body></html>']) + '\n'


AMEND_TITLE = "Amendments to the permitting bill"
AMEND_DESCRIPTION = ("What the November 7 substitute changes in each section of the September 30 text, with page and line cites "
                     "in both PDFs, other amendments filed or announced, and who has said they support or oppose them.")
AMEND_STATUS = {"edited": "Edited", "new": "New", "dropped": "Dropped", "moved": "Renumbered", "unchanged": "Unchanged"}


def record_quotes(text: str) -> str:
    """The Congressional Record prints quotation marks as `` and ''; show them as the bill does (app.js recordQuotes)."""
    return text.replace("``", "\u2018").replace("''", "\u2019")


def amendments_html(core: dict) -> str:
    """The Amendments view as plain HTML for readers without JavaScript and for crawlers."""
    esc = html.escape
    a = core["amend"]
    old_pdf, new_pdf = PDF_NAME, a["new"]["pdf"]

    def link(url, label):
        return f'<a href="{esc(url)}">{esc(label)}</a>'

    def pcite(p):
        pdf, label = (new_pdf, "Nov. 7") if p["side"] == "new" else (old_pdf, "Sept. 30")
        c = p["c"]
        return link(f"{pdf}#page={c[0]}", f"{label} p. {c[0]}, line {c[1]}")

    sub = a["substitute"]
    nav = [link("index.html", "Overview"), link("implementation.html", "Implementation"), link("reading.html", "Provisions"), link("issues.html", "Key issues"),
           link("timeline.html", "Timeline"), link("coverage.html", "Coverage")]
    c = a["counts"]
    out = [static_head(core, "amendments", AMEND_TITLE, AMEND_DESCRIPTION),
           '<body><main><nav aria-label="Tracker pages">' + ' · '.join(nav) + '</nav>',
           f'<h1>{esc(AMEND_TITLE)}</h1><p>{esc(AMEND_DESCRIPTION)}</p>',
           f'<p>Updated {esc(a["as_of"])} · ' + link("tracker.html#/amendments", "Open interactive view") + '</p>',
           '<p>Jump to: ' + ' · '.join(link("#" + k, v) for k, v in (("key", "Key changes"), ("substitute", "All changes"), ("reactions", "Reactions"), ("floor", "Other amendments"), ("filed", "Filed amendments"))) + '</p>',
           '<h2 id="key">Key changes</h2><ul>' + ''.join(f'<li><a href="#sec-{esc(h["id"])}">{esc(h["label"])}, Sec. {esc(h["n"])}</a>: {esc(h["t"])} {pcite(h)}</li>' for h in a["highlights"]) + '</ul>',
           f'<h2 id="substitute">{esc(sub["title"])}</h2>',
           f'<p>{esc(sub["summary"])} ' + ' · '.join(link(s["url"], s["label"]) for s in sub["links"]) + '</p>',
           f'<p>{a["old"]["pages"]} pages and {a["old"]["sections"]} sections on September 30; {a["new"]["pages"]} pages and {a["new"]["sections"]} sections on November 7. '
           f'{c["edited"]} sections edited, {c["new"]} added, {c["dropped"]} dropped, {c["moved"]} renumbered, {c["unchanged"]} unchanged.</p>']
    group = None
    for r in a["rows"]:
        if r["status"] == "unchanged":
            continue
        g = (r["div"], r["ti"])
        if g != group:
            group = g
            label = f'{r["div"]}, {r["ti"]}: {r["tih"]}' if r["ti"] else f'{r["div"]}: {r["divh"]}'
            out.append(f'<h3>{esc(label.title())}</h3>')
        was = ""
        if "old" in r and "new" in r and (r["old"]["n"] != r["new"]["n"] or r["old"]["h"] != r["new"]["h"]):
            was = f' (September 30: Sec. {esc(r["old"]["n"])}. {esc(r["old"]["h"])})'
        out.append(f'<section id="sec-{esc(r["id"])}"><h4>Sec. {esc(r["n"])}. {esc(r["h"])} · {AMEND_STATUS[r["status"]]}{was}</h4><ul>')
        for p in r["points"]:
            out.append(f'<li>{esc(p["t"])} {pcite(p)}</li>')
        out.append('</ul></section>')
    unchanged = [r for r in a["rows"] if r["status"] == "unchanged"]
    out.append(f'<p>Unchanged ({len(unchanged)}): ' + ', '.join(link(f'sections/{r["n"]}.md', "Sec. " + r["n"]) for r in unchanged) + '</p>')
    out.append('<h2 id="floor">Other amendments</h2>')
    if not a["floor"]:
        out.append('<p>None filed or announced in the sources checked.</p>')
    for f in a["floor"]:
        out.append(f'<section><h3>{esc(f.get("number") or "Unnumbered")} · {esc(f["sponsor"])}</h3>'
                   f'<p>{esc(f["summary"])} Status: {esc(f["status"])}, {esc(f["date"])}.</p>')
        for s in f["sources"]:
            out.append(f'<p>“{esc(s["quote"])}” {link(s["url"], s["publisher"])}</p>')
        for st in f.get("positions", []):
            out.append(f'<p>{esc(st["who"])} ({esc(st["stance"])}): “{esc(st["quote"])}” {link(st["url"], st["publisher"])}</p>')
        out.append('</section>')
    filed = a.get("filed")
    if filed:
        out.append(f'<h2 id="filed">Filed amendments ({len(filed["items"])})</h2><p>{esc(filed["note"])} Source: {esc(filed["source"])}, {esc(filed["from"])} to {esc(filed["to"])}.</p><ul>')
        for f in filed["items"]:
            to = "the substitute" if f["to"] == "SA 6883" else f["to"]
            what = f' {esc(f["subject"])}' if f.get("subject") else ""
            out.append(f'<li id="filed-{esc(f["number"][3:])}"><strong>{esc(f["number"])}</strong>, {esc(f["sponsor"])}, {esc(f["date"])}, to {esc(to)}.{what} '
                       f'“{esc(record_quotes(f["quote"]))}” {link(f["url"], "Congressional Record")}</li>')
        out.append('</ul>')
    out.append('<h2 id="reactions">Reactions to the substitute</h2><p>Statements on the November 7 substitute. Positions on the bill as introduced are on the <a href="issues.html#debate">Key issues</a> page.</p>')
    for st in amendments.STANCES:
        rows = [x for x in a["reactions"] if x["stance"] == st]
        if not rows:
            continue
        out.append(f'<h3>{esc(amendments.STANCE_LABELS[st])}</h3>')
        for x in rows:
            src = x["sources"][0]
            out.append(f'<p><strong>{esc(x["who"])}</strong>, {esc(x["role"])}, {esc(x["date"])}: “{esc(src["quote"])}” {link(src["url"], src["publisher"])}</p>')
    return "\n".join(out + ['</main></body></html>']) + "\n"


READING_TITLE = "Bill sections, summarized and cited"
READING_DESCRIPTION = ("Every section of the September 30, 2026 BAAJA text (S. 5653) with a plain-language summary, "
                       "a link to its PDF page and its full text with cited analysis.")


def reading_html(core: dict) -> str:
    esc = html.escape
    out = [static_head(core, "reading", READING_TITLE, READING_DESCRIPTION) + '<body>',
           '<main id="main"><h1>Permitting Reform: section index</h1>',
           '<p>September 30, 2026 BAAJA draft; signed into law, as amended, December 3, 2026. These pages read the September 30 draft; AI-assisted summaries.</p>',
           f'<p>{esc(review_coverage(core))}</p>',
           '<p><a href="tracker.html">Interactive tracker</a> · <a href="amendments.html">November 7 substitute and amendments</a> · <a href="llms.txt">Agent index</a> · <a href="llms-full.txt">Full text and analysis</a> · <a href="data/core.json">Tracker JSON</a></p>']
    for sec in core["sections"]:
        out += [f'<section id="sec-{sec["n"]}"><h2>Sec. {sec["n"]}. {esc(sec["h"])}</h2>',
                f'<p>{esc(sec["plain"])}</p>',
                f'<p><a href="sections/{sec["n"]}.md">Text and cited analysis</a> · <a href="bill.pdf#page={sec["p1"]}">PDF page {sec["p1"]}</a></p></section>']
    return "\n".join(out + ['</main></body></html>']) + "\n"


def main() -> int:
    core, paras, errors = build()
    if errors:
        for e in errors:
            print(f"build: {e}", file=sys.stderr)
        print(f"build: {len(errors)} error(s); nothing written", file=sys.stderr)
        return 1
    gaps = core["checks"]["cites"]["gaps"]
    if gaps:
        for g in gaps[:40]:
            print(f"build: {g}", file=sys.stderr)
        print(f"build: {len(gaps)} claim(s) about the bill carry no bill passage; run tools/infer_check.py, "
              "then fix or reword any claim it flags. Nothing written.", file=sys.stderr)
        return 1
    (SITE / "data").mkdir(parents=True, exist_ok=True)
    (SITE / "data/core.js").write_text(dump_js("PR_DATA", browser_core(core)), encoding="utf-8")
    (SITE / "data/bill.js").write_text(dump_js("PR_BILL", paras), encoding="utf-8")
    (SITE / "data/takes.js").write_text(dump_js("PR_TAKES", core["takes"]), encoding="utf-8")
    (SITE / "data/news.js").write_text(dump_js("PR_NEWS", browser_news_js(core)), encoding="utf-8")
    (SITE / "data/media.js").write_text(dump_js("PR_MEDIA", core["media"]), encoding="utf-8")
    (SITE / "data/amend.js").write_text(dump_js("PR_AMEND", core["amend"]), encoding="utf-8")
    # The website's implementation table shows the workbook's columns, so it reads the same rows as the CSV.
    core["agencies"]["workbook"] = [{"ids": r["ids"], **{f: r[f] for f in WEB_WORKBOOK_FIELDS}} for r in workbook_rows(core["agencies"])]
    csv_text = agencies_csv(core["agencies"])
    # The download links carry a hash of the rows, so a browser that cached an earlier file fetches the new one.
    core["agencies"]["downloads_version"] = hashlib.sha256(csv_text.encode("utf-8")).hexdigest()[:10]
    (SITE / "data/agencies.js").write_text(dump_js("PR_AGENCIES", core["agencies"]), encoding="utf-8")
    (SITE / "data/implementation.csv").write_text(csv_text, encoding="utf-8")
    agencies_xlsx(core["agencies"], SITE / "data/implementation.xlsx")
    (SITE / "amendments.html").write_text(amendments_html(core), encoding="utf-8")
    (SITE / "llms.txt").write_text(llms_txt(core), encoding="utf-8")
    (SITE / "llms-full.txt").write_text(llms_full(core, paras), encoding="utf-8")
    (SITE / "reading.html").write_text(reading_html(core), encoding="utf-8")
    for page in READER_PAGES:
        (SITE / f"{page}.html").write_text(reader_html(core, page), encoding="utf-8")
    # The interactive tracker's JSON-LD dateModified follows the data, not a hand edit (it sat at Oct 2 after
    # an Oct 20 refresh). A pattern that stops matching is an error, never a silent no-op.
    # (The tracker was the site's home, then The law, until tools/pages.py wrote those pages in the Signal design.)
    index = SITE / "tracker.html"
    page = index.read_text(encoding="utf-8")
    stamped, n = re.subn(r'("dateModified":")\d{4}-\d{2}-\d{2}(")', r"\g<1>" + DATA_AS_OF + r"\g<2>", page)
    if n != 1:
        raise SystemExit(f"build: expected one JSON-LD dateModified in site/tracker.html, found {n}")
    # What a crawler, an answer engine or a reader without JavaScript gets from the tracker:
    # the summary, where the bill stands, the next step and each headline provision, all sourced.
    overview = core["overview"]
    summary, latest, upcoming = overview["summary"], overview.get("latest"), overview.get("next")

    def sourced(record: dict) -> str:
        source = record["source"]
        date = (html.escape(record["date"]) + ": ") if record.get("date") else ""
        return f'{date}{html.escape(record["text"])} <a href="{html.escape(source["url"])}">{html.escape(source["label"])}</a>'

    content = [f'<h1>{html.escape(core["meta"]["short_title"])}</h1>', f"<p>{sourced(summary)}</p>"]
    if latest:
        content.append(f'<p><strong>Latest, {html.escape(latest["date"])}:</strong> <a href="timeline.html#{html.escape(latest["event"])}">'
                       f'{html.escape(latest["text"])}</a> <a href="{html.escape(latest["source"]["url"])}">{html.escape(latest["source"]["label"])}</a></p>')
    if upcoming:
        content.append(f"<p><strong>Next:</strong> {sourced(upcoming)}</p>")
    if overview.get("law"):
        content.insert(2, f"<p>{sourced(overview['law'])}</p>")
    content += ["<h2>Provisions</h2>", "<ul>",
                *(f'<li><strong>{html.escape(h["title"])}.</strong> {html.escape(h["text"])}' + (f' <a href="{html.escape(h["ts"][0]["source_url"])}">Enrolled §{html.escape(h["ts"][0]["n"])}</a>' if h.get("ts") and h["ts"][0].get("source_url") else "") + "</li>" for h in overview["headlines"]), "</ul>"]
    ahead = [x for x in coming_due(core.get("agencies")) if x["date"] >= DATA_AS_OF][:4]
    if ahead:
        content += ["<h2>Coming due</h2>", "<ul>", *(f'<li>{html.escape(x["date"])}: {html.escape(x["agency"] or "Agency")}, '
                                                     f'Sec. {html.escape(x["section"])} ({html.escape(x["heading"])})</li>' for x in ahead),
                    "</ul>", '<p><a href="implementation.html#tracker">Every action and its deadline</a></p>']
    content += ["<h2>The road to the law</h2>", "<ul>", *(f"<li>{sourced(p)}</li>" for p in overview["status"]["points"]), "</ul>"]
    hs = core["house"]
    content += ["<h2>House vote</h2>",
                f'<p>{hs["voting"] - hs["silent"]} of {hs["voting"]} voting members have a statement on record: '
                + html.escape(", ".join(f"{g[3]} {g[1].lower()}" for g in hs["summary"] if g[3]))
                + f'. {hs["vote_stated"]} of them say how they will vote. <a href="votes.html#house">Each member\'s words</a></p>']
    content += ["<h2>Senate votes</h2>", "<ul>",
                *(f'<li>{html.escape(rc["date"])}: {html.escape(rc["question"])}. {rc["yeas"]} yea, {rc["nays"]} nay, {rc["not_voting"]} not voting. '
                  f'<a href="{html.escape(rc["url"])}">Senate roll call {rc["number"]}</a> · <a href="votes.html#vote-{rc["number"]}">every senator\'s vote</a></li>'
                  for rc in core["votes"]["roll_calls"]), "</ul>",
                f'<p><a href="issues.html#estimates">Published estimates</a>: {len(core["estimates"]["estimates"])} figures from '
                f'{len({e["publisher"] for e in core["estimates"]["estimates"]})} publishers on what the bill would do, each with its scenario and source sentence.</p>']
    content.append('<p>Text editions: <a href="reading.html">every section</a> · <a href="amendments.html">amendments</a> · '
                   + " · ".join(f'<a href="{page}.html">{html.escape(title)}</a>' for page, (title, _) in READER_PAGES.items()) + "</p>")
    # Asset URLs carry a hash of the file's bytes, so a returning reader never runs new HTML against old CSS or JS.
    def asset_hash(rel: str) -> str:
        return hashlib.sha256((SITE / rel).read_bytes()).hexdigest()[:8]
    for rel in ("styles.css", "shell.css", "data/core.js", "search.js", "app.js"):
        stamped, n = re.subn(r'((?:href|src)="' + re.escape(rel) + r'\?v=)[0-9a-f]+(")', lambda m: m[1] + asset_hash(rel) + m[2], stamped)
        if n != 1:
            raise SystemExit(f"build: expected one versioned reference to {rel} in site/tracker.html, found {n}")
    stamped, n = re.subn(r"(window\.PR_V=)\{[^}]*\}", lambda m: m[1] + json.dumps({k: asset_hash(f"data/{k}.js") for k in LAZY_BUNDLES}, separators=(",", ":")), stamped)
    if n != 1:
        raise SystemExit(f"build: expected one window.PR_V in site/tracker.html, found {n}")
    stamped, count = re.subn(r'(<!-- static overview -->).*?(<!-- /static overview -->)',
                             lambda m: m[1] + "\n".join(content) + m[2], stamped, flags=re.S)
    if count != 1:
        raise SystemExit("build: missing static overview markers")
    stamped, count = re.subn(r"(<!-- shell -->).*?(<!-- /shell -->)", lambda m: m[1] + pages.header("The law") + m[2], stamped, flags=re.S)
    if count != 1:
        raise SystemExit("build: expected one <!-- shell --> marker in site/tracker.html")
    if stamped != page:
        index.write_text(stamped, encoding="utf-8")
    # Home, Agencies and one page per agency; statuses are worked out on BUILD_DAY (the Pages workflow rebuilds daily).
    generated = pages.write(dt.date.fromisoformat(BUILD_DAY), DATA_AS_OF, SITE_URL, site=SITE)
    for name, data in (("core", browser_core(core)), ("bill", paras), ("takes", core["takes"]), ("news", browser_news(core)), ("amend", core["amend"]), ("agencies", core["agencies"])):
        (SITE / f"data/{name}.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    (SITE / "sections").mkdir(exist_ok=True)
    for sec in core["sections"]:
        (SITE / f"sections/{sec['n']}.md").write_text(section_markdown(core, paras, sec), encoding="utf-8")
    (SITE / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
                                    "\n".join(f"<url><loc>{SITE_URL}{path}</loc><lastmod>{DATA_AS_OF}</lastmod></url>" for path in
                                              ("", *(p for p in generated if p != "index.html"), "tracker.html", "reading.html", "amendments.html", *(page + ".html" for page in READER_PAGES), "llms.txt", "llms-full.txt", *(f"sections/{s['n']}.md" for s in core["sections"]))) + "\n</urlset>\n", encoding="utf-8")
    if not (SITE / PDF_NAME).exists():
        print(f"build: site/{PDF_NAME} is missing; download it from {core['meta']['source_pdf']}", file=sys.stderr)
        return 1
    m = core["meta"]
    print(
        f"build: {m['sections']} sections, {m['paragraphs']} paragraphs, {m['quotes']} quotes, "
        f"{sum(len(g['rows']) for g in core['compare']['groups'])} comparison rows, "
        f"{len(core['timeline'])} events, {len(core['people'])} people, {len(core['media'])} media items -> site/data/"
    )
    for name in ("core.js", "bill.js", "takes.js", "news.js", "media.js", "amend.js", "agencies.js"):
        print(f"build:   site/data/{name} {(SITE / 'data' / name).stat().st_size / 1024:.0f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
