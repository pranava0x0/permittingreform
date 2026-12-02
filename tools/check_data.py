"""Validate the datasets the site ships: shape, references, vocabulary and house style.

Runs the build in memory (so it checks what the site renders), then checks:
  - every section has a summary, key points, at least one verified quote and
    notes on all three earlier versions
  - every comparison row has four filled cells
  - timeline, people and media records have their required fields, valid
    dates, known vocabulary values, unique ids and at least one http(s) source
  - a media item's optional letter names its addressees and its ask (at_least
    marks signer_count as a floor, "100+", when the source says "more than"); each
    Positions issue names known topics, headlines and sections
  - machine-written prose follows the house style: no em or en dashes, no
    exclamation marks, none of the register words DESIGN.md bans

Verbatim quotes and source titles are exempt from the style checks.

Usage: python3 tools/check_data.py [--dump-prose PATH]
  --dump-prose writes every machine-written string as a paragraph, for
  tools that lint prose (for example slopcheck).
Exit codes: 0 clean, 1 findings, 2 nothing examined.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build  # noqa: E402
import integrate_research as vocab  # noqa: E402

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# A number as printed: 148, 1.5, 1,200. Digits inside a name (C2ES, H.R. 2347's "2347" aside) do not count.
NUMBER_RE = re.compile(r"(?<![A-Za-z\d.,])\d+(?:,\d{3})*(?:\.\d+)?")
BANNED = re.compile(
    r"\b(delve|leverag\w*|robust|seamless\w*|elevate[sd]?|unlock\w*|empower\w*|harness\w*|tapestry|testament|"
    r"underscore[sd]?|pivotal|crucial|comprehensive|cutting-edge|game-chang\w*|ever-evolving|realm|landmark|"
    r"groundbreaking|sweeping|unprecedented|notably|importantly|it is worth noting|in today's)\b", re.I)
DASH = re.compile(r"[—–]")
EMOJI = re.compile(r"[\U0001F300-\U0001FAFF☀-➿]")


def prose_fields(core: dict) -> list[tuple[str, str]]:
    """(where, text) for every string a machine wrote and the site displays."""
    out: list[tuple[str, str]] = []
    for s in core["sections"]:
        out.append((f"section {s['n']} summary", s["plain"]))
        out += [(f"section {s['n']} key point", p["t"]) for p in s["points"]]
        out += [(f"section {s['n']} quote note", q["why"]) for q in s["quotes"] if q["why"]]
        out += [(f"section {s['n']} vs {k}", v) for k, v in s["vs"].items() if v]
    o = core["overview"]
    out.append(("overview summary", o["summary"]["text"]))
    out.append(("overview money note", o["money_note"]))
    out += [("overview status", p["text"]) for p in o["status"]["points"]]
    for key in ("latest", "next"):
        if o.get(key):
            out.append((f"overview {key}", o[key]["text"]))
    out += [(f"overview headline {h['id']}", h["title"] + ". " + h["text"]) for h in o["headlines"]]
    out += [("overview clock", c["what"]) for c in o["clocks"]] + [("overview money", c["what"]) for c in o["money"]]
    for g in core["compare"]["groups"]:
        for r in g["rows"]:
            out += [(f"compare {r['id']} {k}", r[k]["text"]) for k in ("current", "epra", "speed", "senate")]
            if r.get("note"):
                out.append((f"compare {r['id']} note", r["note"]["text"]))
    for group in core["compare"].get("focused", []):
        out.extend((group["id"], group[k]) for k in ("question", "baseline"))
        out.extend((group["id"], entry["text"]) for entry in group["entries"])
    bills = core["compare"].get("bills") or {"rows": [], "versions": []}
    out += [(f"compare bills {r['id']} {v['key']}", r[v["key"]]["text"]) for r in bills["rows"] for v in bills["versions"]]
    out += [("compare bills intro", bills.get("intro", ""))] + [("compare bills other", o["text"]) for o in bills.get("others", [])]
    cm = core.get("communities") or {"rows": []}
    if cm.get("intro"):
        out.append(("communities intro", cm["intro"]))
    for pg in cm.get("pages", []):
        out += [(f"communities part {pg['id']} label", pg["label"]), (f"communities part {pg['id']} note", pg["note"])]
    for r in cm["rows"]:
        out += [(f"communities {r['id']} topic", r["topic"]), (f"communities {r['id']} now", r["now"]), (f"communities {r['id']} baaja", r["baaja"])]
    dc = core.get("datacenters") or {"rows": []}
    if dc.get("intro"):
        out.append(("datacenters intro", dc["intro"]))
    for r in dc["rows"]:
        out += [(f"datacenters {r['id']} topic", r["topic"]), (f"datacenters {r['id']} now", r["now"]), (f"datacenters {r['id']} baaja", r["baaja"])]
    sp = core.get("speed") or {"blockers": []}
    if sp.get("intro"):
        out.append(("speed intro", sp["intro"]))
    for b in sp["blockers"]:
        out += [(f"speed {b['id']} title", b["title"]), (f"speed {b['id']} headline", b["headline"])]
        out += [(f"speed {b['id']} finding", ev["finding"]) for ev in b["evidence"]]
        if b.get("disagreement"):
            out.append((f"speed {b['id']} disagreement", b["disagreement"]))
    out += [("compare added", a["text"]) for a in core["compare"]["added"]]
    out += [("compare dropped", a["text"]) for a in core["compare"]["dropped"]]
    for e in core["timeline"]:
        out += [(f"timeline {e['id']} title", e["title"]), (f"timeline {e['id']} summary", e["summary"])]
        if e.get("significance"):
            out.append((f"timeline {e['id']} significance", e["significance"]))
    for p in core["people"]:
        out += [(f"people {p['id']} role", p["role"])]
    out += [(f"media {it['id']} summary", it["summary"]) for it in core["media"] if it.get("summary")]
    out += [(f"media {it['id']} visual", v["title"] + ". " + v["text"]) for it in core["media"] for v in it.get("visuals", [])]
    out += [(f"take {t['id']} claim", t["claim"]) for t in (core.get("takes") or {}).get("takes", [])]
    for it in core["media"]:
        for c in it.get("claims", []):
            out.append((f"claim {c['id']} about", c["about"]))
            out += [(f"claim {c['id']} look", r["look"]) for r in c["review"] if r.get("look")]
    out += [(f"media {it['id']} letter ask", it["letter"]["ask"]) for it in core["media"]
            if isinstance(it.get("letter"), dict) and isinstance(it["letter"].get("ask"), str)]
    out += [(f"positions {i['id']} title", i["title"]) for i in (core.get("positions") or {}).get("issues", [])]
    for i in (core.get("positions") or {}).get("issues", []):
        for d in i.get("disputes", []):
            out += [(f"positions {i['id']} dispute {d['id']} {k}", d[k]) for k in ("question", "note") if d.get(k)]
    amend = core.get("amend") or {}
    if amend:
        out.append(("amendments substitute summary", amend["substitute"]["summary"]))
        out.append(("amendments floor note", amend["floor_note"]))
        out += [(f"amendments highlight {h['id']}", h["label"]) for h in amend["highlights"]]
        out += [(f"amendments {r['id']} change", p["t"]) for r in amend["rows"] for p in r.get("points", [])]
    votes = core.get("votes") or {"roll_calls": []}
    if votes.get("note"):
        out.append(("votes note", votes["note"]))
    out += [(f"votes {rc['number']} question", rc["question"]) for rc in votes["roll_calls"]]
    house = core.get("house") or {}
    if house.get("note"):
        out.append(("house note", house["note"]))
    if house.get("rules"):
        out.append(("house rules text", house["rules"]["text"]))
    out += [(f"house count {c['id']} {k}", c[k]) for c in house.get("counts", []) for k in ("about", "text")]
    est = core.get("estimates") or {"estimates": [], "metrics": []}
    if est.get("intro"):
        out.append(("estimates intro", est["intro"]))
    out += [("estimates absent", a) for a in est.get("absent", [])]
    out += [(f"estimates metric {m['id']}", m["title"]) for m in est["metrics"]]
    for e in est["estimates"]:
        out += [(f"estimates {e['id']} {k}", e[k]) for k in ("figure", "text", "scenario", "covers")]
    # The agency map: the action sentences, every stake and office reason, and the closer readings.
    ag = core.get("agencies") or {"sections": [], "deep": {}}
    for sec in ag["sections"]:
        if sec.get("none"):
            out.append((f"agencies {sec['section']} none", sec["none"]))
        for x in sec["actions"]:
            out.append((f"agencies {x['id']} action", x["action"]))
            out += [(f"agencies {x['id']} stake {e['agency']}", e["why"]) for e in x.get("equities", [])]
            out += [(f"agencies {x['id']} office {o['agency']}", o["why"]) for o in x.get("offices", [])]
    for k, d in ag.get("deep", {}).items():
        if d.get("overview"):
            out.append((f"agencies deep {k} overview", d["overview"]))
        out += [(f"agencies deep {k} {o['office']}", o["what"]) for o in d.get("offices", [])]
        out += [(f"agencies deep {k} gap", g) for g in d.get("gaps", [])]
    return out


def check_house(core: dict) -> list[str]:
    """House rows: dated on or before the data date, linked over https, quoted in more than a
    word or two, and never two stated rows resting on one sentence: only a letter both signed, or one
    reporter's sentence naming both, may be shared."""
    errs = []
    house = core.get("house") or {}
    as_of = core["meta"]["as_of"]
    if house and house.get("as_of", "") > as_of:
        errs.append(f"house: as_of {house.get('as_of')!r} is after the data date {as_of}")
    rows = ([(f"house {m['id']}", m) for m in house.get("members", [])] + [(f"house group {g['id']}", g) for g in house.get("groups", [])]
            + [(f"house count {c['id']}", {**c, "date": c.get("read")}) for c in house.get("counts", [])])
    for w, r in rows:
        if not DATE_RE.match(r.get("date") or "") or r["date"] > as_of:
            errs.append(f"{w}: date {r.get('date')!r} is malformed or after the data date {as_of}")
        if not str(r.get("url", "")).startswith("https://"):
            errs.append(f"{w}: url must be https")
        if len(str(r.get("quote", "")).split()) < 3:
            errs.append(f"{w}: the quote is too short to show what was said")
    shared: dict = {}
    for m in house.get("members", []):
        shared.setdefault((m["url"], m["quote"]), []).append(m)
    for (url, _), ms in shared.items():
        if len(ms) > 1 and any(m["basis"] == "stated" for m in ms):
            errs.append(f"house: {', '.join(m['id'] for m in ms)} rest on one sentence at {url}; only signers of one letter, or members named in one reported sentence, may share a quote")
    rules = house.get("rules")
    if rules and (not DATE_RE.match(rules.get("read", "")) or not str(rules.get("url", "")).startswith("https://rules.house.gov/")):
        errs.append("house rules: needs a read date and the Rules Committee's own page")
    return errs


def check_votes_estimates(core: dict) -> list[str]:
    """Roll calls and published estimates: dated on or before the data date, linked
    over https, and every publisher in the site's own sector and stance vocabularies."""
    errs = []
    as_of = core["meta"]["as_of"]
    for rc in (core.get("votes") or {"roll_calls": []})["roll_calls"]:
        w = f"votes {rc.get('number')}"
        if not DATE_RE.match(rc.get("date", "")) or rc["date"] > as_of:
            errs.append(f"{w}: date {rc.get('date')!r} is malformed or after the data date {as_of}")
        for k in ("url", "xml_url"):
            if not str(rc.get(k, "")).startswith("https://www.senate.gov/"):
                errs.append(f"{w}: {k} must be the Senate's own record")
        for k in ("question", "official_question", "result", "quote"):
            if not str(rc.get(k, "")).strip():
                errs.append(f"{w}: missing {k}")
        if f"({rc.get('yeas')}-{rc.get('nays')}" not in rc.get("quote", ""):
            errs.append(f"{w}: the quoted result does not carry the tally {rc.get('yeas')}-{rc.get('nays')}")
    est = core.get("estimates") or {"estimates": [], "publishers": {}}
    for key, p in est["publishers"].items():
        if not p.get("name") or p.get("sector") not in vocab.SECTORS:
            errs.append(f"estimates publisher {key}: needs a name and a known sector, not {p.get('sector')!r}")
        if p.get("stance") is not None and p["stance"] not in vocab.STANCES - {"reporting"}:
            errs.append(f"estimates publisher {key}: stance {p['stance']!r} is not a position on the bill")
    for e in est["estimates"]:
        w = f"estimates {e.get('id')}"
        if not DATE_RE.match(e.get("date", "")) or e["date"] > as_of:
            errs.append(f"{w}: date {e.get('date')!r} is malformed or after the data date {as_of}")
        for k in ("url", "method_url"):
            if k in e and not str(e[k]).startswith("https://"):
                errs.append(f"{w}: {k} must be https")
        if len(e.get("quote", "").split()) < 8:
            errs.append(f"{w}: the quote is too short to carry the figure's sentence")
        # Every number the row states has to be in the sentence it quotes; a figure the quote does
        # not carry is a figure the reader cannot check against the source.
        stated = set(NUMBER_RE.findall(e.get("figure", "") + " " + e.get("text", "")))
        loose = sorted(stated - set(NUMBER_RE.findall(e.get("quote", ""))))
        if loose:
            errs.append(f"{w}: the quote does not carry {', '.join(loose)}")
    return errs


def check_letter(where: str, letter) -> list[str]:
    """A sign-on letter or joint statement: who it went to and what it asks are
    required; the signer count and sample are optional."""
    if not isinstance(letter, dict):
        return [f"{where}: letter must be an object"]
    errs = []
    for field in ("to", "ask"):
        if not isinstance(letter.get(field), str) or not letter[field].strip():
            errs.append(f"{where}: a letter needs {field!r} as text")
    count = letter.get("signer_count")
    if "signer_count" in letter and (isinstance(count, bool) or not isinstance(count, int) or count < 1):
        errs.append(f"{where}: signer_count must be a positive whole number, not {count!r}")
    sample = letter.get("signers_sample")
    if "signers_sample" in letter and (not isinstance(sample, list) or not all(isinstance(x, str) and x.strip() for x in sample)):
        errs.append(f"{where}: signers_sample must be a list of names")
    if "at_least" in letter and not isinstance(letter["at_least"], bool):
        errs.append(f"{where}: letter at_least must be true or false (it marks signer_count as a floor)")
    if letter.get("at_least") and "signer_count" not in letter:
        errs.append(f"{where}: letter at_least needs a signer_count to qualify")
    unknown = set(letter) - {"to", "ask", "signer_count", "signers_sample", "at_least"}
    if unknown:
        errs.append(f"{where}: letter has unknown fields {sorted(unknown)}")
    return errs


def check_positions(core: dict) -> list[str]:
    """Each issue on the Positions page names known topics, an Overview headline
    or its own sections, and only sections that exist."""
    errs = []
    issues = (core.get("positions") or {}).get("issues", [])
    headlines = {h["id"] for h in core["overview"]["headlines"]}
    nums = {s["n"] for s in core["sections"]}
    seen: set[str] = set()
    for i in issues:
        w = f"positions {i.get('id')}"
        if not i.get("id") or not i.get("title"):
            errs.append(f"{w}: needs an id and a title")
        if i.get("id") in seen:
            errs.append(f"{w}: duplicate id")
        seen.add(i.get("id"))
        if not i.get("topics"):
            errs.append(f"{w}: names no topic")
        for t in i.get("topics", []):
            if t not in core["topics"]:
                errs.append(f"{w}: unknown topic {t!r}")
        if i.get("headline"):
            if i["headline"] not in headlines:
                errs.append(f"{w}: no Overview headline {i['headline']!r}")
            if i.get("sections"):
                errs.append(f"{w}: an issue with a headline takes the headline's sections; drop its own list")
        elif not i.get("sections"):
            errs.append(f"{w}: needs a headline or a list of sections")
        for n in i.get("sections", []):
            if n not in nums:
                errs.append(f"{w}: section {n} does not exist")
        if i.get("link") and not str(i["link"]).startswith("#/"):
            errs.append(f"{w}: link must be a page on this site (#/...)")
    return errs


def check(core: dict) -> tuple[list[str], dict]:
    errs: list[str] = []
    counts = {"sections": len(core["sections"]), "compare rows": 0, "timeline": len(core["timeline"]),
              "people": len(core["people"]), "media": len(core["media"]), "letters": 0,
              "position issues": len((core.get("positions") or {}).get("issues", [])),
              "roll calls": len((core.get("votes") or {"roll_calls": []})["roll_calls"]),
              "estimates": len((core.get("estimates") or {"estimates": []})["estimates"]), "prose strings": 0}
    errs += check_votes_estimates(core)
    errs += check_house(core)

    for s in core["sections"]:
        if not s["plain"]:
            errs.append(f"section {s['n']}: no summary")
        if not s["points"]:
            errs.append(f"section {s['n']}: no key points")
        if not s["quotes"]:
            errs.append(f"section {s['n']}: no key quote")
        for i, p in enumerate(s["points"], 1):
            if "c" not in p and not p.get("absent"):
                errs.append(f"section {s['n']}: key point {i} cites no passage: {p['t'][:60]!r}")
        if not s["topics"]:
            errs.append(f"section {s['n']}: no topic")
        if s["imp"] not in (1, 2, 3):
            errs.append(f"section {s['n']}: importance {s['imp']!r} is not 1, 2 or 3")
        for k, v in s["vs"].items():
            if not v:
                errs.append(f"section {s['n']}: no note on {k}")

    for g in core["compare"]["groups"]:
        for r in g["rows"]:
            counts["compare rows"] += 1
            for k in ("current", "epra", "speed", "senate"):
                if not (r.get(k) or {}).get("text"):
                    errs.append(f"compare {r['id']}: empty cell {k}")
            note = r.get("note")
            if note and not (note.get("label") and note.get("text") and note.get("sources")
                             and all(src.get("cite") and str(src.get("url", "")).startswith("https://") for src in note["sources"])):
                errs.append(f"compare {r['id']}: a note needs a label, text and sources, each with a cite and a link")

    for group in core["compare"].get("focused", []):
        for entry in group["entries"]:
            if not all(entry.get(k) for k in ("label", "text", "cite")) or not entry.get("url", "").startswith("https://"):
                errs.append(f"compare {group['id']}: each version needs a name, comparison and source")
    bills = core["compare"].get("bills")
    if bills:
        for r in bills["rows"]:
            counts["compare rows"] += 1
            for v in bills["versions"]:
                cell = r.get(v["key"]) or {}
                if not cell.get("text"):
                    errs.append(f"compare bills {r['id']}: empty cell {v['key']}")
                elif cell["text"] != "Not addressed." and not (cell.get("sections") or str(cell.get("url", "")).startswith("https://")):
                    errs.append(f"compare bills {r['id']} {v['key']}: a cell that states a provision needs bill sections or a source link")
                if cell.get("quote") and not str(cell.get("url", "")).startswith("https://"):
                    errs.append(f"compare bills {r['id']} {v['key']}: a quote needs the link it was copied from")

    for dataset, name in (("communities", "communities"), ("datacenters", "datacenters")):
        for r in (core.get(dataset) or {"rows": []})["rows"]:
            for f in ("id", "group", "topic", "who", "effect", "now", "baaja", "sections") + (("page",) if dataset == "communities" else ()):
                if not r.get(f):
                    errs.append(f"{name} {r.get('id')}: missing {f}")
            if r.get("now_cite") and not str(r.get("now_url", "")).startswith("https://"):
                errs.append(f"{name} {r['id']}: a current-law cite needs a link")

    seen_speed: set[str] = set()
    for b in (core.get("speed") or {"blockers": []})["blockers"]:
        w = f"speed {b.get('id')}"
        if b.get("id") in seen_speed:
            errs.append(f"{w}: duplicate id")
        seen_speed.add(b.get("id"))
        for f in ("id", "title", "headline", "evidence"):
            if not b.get(f):
                errs.append(f"{w}: missing {f}")
        for i, ev in enumerate(b.get("evidence", [])):
            for f in ("org", "title", "url", "date", "finding", "quote"):
                if not str(ev.get(f, "")).strip():
                    errs.append(f"{w} evidence {i}: missing {f}")
            if not str(ev.get("url", "")).startswith("https://"):
                errs.append(f"{w} evidence {i}: url must be https")
            if not re.fullmatch(r"\d{4}(-\d{2}){0,2}", str(ev.get("date", ""))):
                errs.append(f"{w} evidence {i}: date must be YYYY, YYYY-MM or YYYY-MM-DD")

    def http(url) -> bool:
        return isinstance(url, str) and url.lower().startswith(("http://", "https://"))

    def dated(where: str, d: str) -> None:
        if not DATE_RE.match(d or "") or d > core["meta"]["as_of"]:
            errs.append(f"{where}: date {d!r} is malformed or after the data date {core['meta']['as_of']}")

    summ = core["overview"].get("summary") or {}
    if not summ.get("text") or not http(summ.get("source", {}).get("url")):
        errs.append("overview summary: needs text and a source link")
    for key in ("latest", "next"):
        rec = core["overview"].get(key)
        # `next` may carry `until` in place of `date` when only the floor week is known: it hides the line
        # after that day but is never printed, so no page states an action date the sources do not give.
        when = rec.get("date") or (rec.get("until") if key == "next" else None) if rec else None
        # A `next` with no day set (a step that waits on the President) carries as_of instead; a newer milestone retires it.
        if key == "next" and rec and not when:
            when = rec.get("as_of")
        if rec and (not DATE_RE.match(when or "") or not http(rec.get("source", {}).get("url"))):
            errs.append(f"overview {key}: needs a YYYY-MM-DD date (or, for next, until) and a source link")
    if core["overview"].get("latest"):
        dated("overview latest", core["overview"]["latest"]["date"])
    for t in (core.get("takes") or {}).get("takes", []):
        dated(f"take {t['id']}", t["date"])
        if not http(t["url"]):
            errs.append(f"take {t['id']}: source needs a link")

    seen: set[str] = set()
    for e in core["timeline"]:
        w = f"timeline {e.get('id')}"
        if e["id"] in seen:
            errs.append(f"{w}: duplicate id")
        seen.add(e["id"])
        dated(w, e["date"])
        if not e["id"].startswith(e["date"]):
            errs.append(f"{w}: id does not start with its date")
        if e["branch"] not in vocab.BRANCHES:
            errs.append(f"{w}: unknown branch {e['branch']!r}")
        if not e.get("sources") or not all(http(s["url"]) for s in e["sources"]):
            errs.append(f"{w}: needs at least one http(s) source")
        if len(e["title"]) > 120:
            errs.append(f"{w}: title is {len(e['title'])} characters (limit 120)")
        q = e.get("quote")
        if q and (not q.get("speaker") or len(q["text"].split()) > 70):
            errs.append(f"{w}: quote needs a speaker and at most 70 words")

    seen = set()
    for p in core["people"]:
        w = f"people {p.get('id')}"
        if p["id"] in seen:
            errs.append(f"{w}: duplicate id")
        seen.add(p["id"])
        if p["sector"] not in vocab.SECTORS:
            errs.append(f"{w}: unknown sector {p['sector']!r}")
        if p["stance"] not in vocab.STANCES:
            errs.append(f"{w}: unknown stance {p['stance']!r}")
        # A former official keeps a government sector but sits outside government.
        if p["inside_government"] and p["sector"] not in {"congress", "white_house", "agency", "court"}:
            errs.append(f"{w}: marked inside government but sector is {p['sector']}")
        if not p.get("sources") or not all(http(s["url"]) for s in p["sources"]):
            errs.append(f"{w}: needs at least one http(s) source")

    seen = set()
    urls: set[str] = set()
    for it in core["media"]:
        w = f"media {it.get('id')}"
        if it["id"] in seen:
            errs.append(f"{w}: duplicate id")
        seen.add(it["id"])
        dated(w, it["date"])
        if it["type"] not in vocab.MEDIA_TYPES:
            errs.append(f"{w}: unknown type {it['type']!r}")
        if it["stance"] not in vocab.STANCES:
            errs.append(f"{w}: unknown stance {it['stance']!r}")
        if not http(it["url"]):
            errs.append(f"{w}: url is not http(s)")
        key = vocab.url_key(it["url"])
        if key in urls:
            errs.append(f"{w}: duplicate url")
        urls.add(key)
        if not it.get("outlet") or not it.get("title"):
            errs.append(f"{w}: needs an outlet and a title")
        for v in it.get("visuals", []):
            if not (v.get("title") and v.get("text") and http(v.get("url"))):
                errs.append(f"{w}: a cheat sheet needs a title, a description and an image link")
        if "letter" in it:
            counts["letters"] += 1
            errs += check_letter(w, it["letter"])

    errs += check_positions(core)

    for where, text in prose_fields(core):
        counts["prose strings"] += 1
        if DASH.search(text):
            errs.append(f"{where}: em or en dash in displayed prose: {text[:70]!r}")
        m = BANNED.search(text)
        if m:
            errs.append(f"{where}: register word {m.group(0)!r}: {text[:70]!r}")
        if "!" in text:
            errs.append(f"{where}: exclamation mark: {text[:70]!r}")
        if EMOJI.search(text):
            errs.append(f"{where}: emoji: {text[:70]!r}")
    return errs, counts


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dump-prose", metavar="PATH", help="write machine-written prose to PATH, one paragraph per string")
    args = ap.parse_args()

    core, _, build_errors = build.build()
    errs, counts = check(core)
    errs = [f"build: {e}" for e in build_errors] + errs
    if args.dump_prose:
        Path(args.dump_prose).write_text("\n\n".join(t for _, t in prose_fields(core)) + "\n", encoding="utf-8")
    examined = ", ".join(f"{v} {k}" for k, v in counts.items())
    if not sum(counts.values()):
        print("check_data: nothing to examine", file=sys.stderr)
        return 2
    for e in errs:
        print(f"check_data: {e}")
    print(f"check_data: examined {examined}; {len(errs)} finding(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
