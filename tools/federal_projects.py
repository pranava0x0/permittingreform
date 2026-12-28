"""The federal project list page: site/federal-projects.html and the data files its rows come from.

data/nexus/projects.csv (tools/nexus.py) is the list. The page prints the newest rows; site/federal.js loads the rest
from site/data/federal/ when a reader searches, filters or asks for more. One file holds every project still open at
signing or later, and one file holds each earlier decade, by last record.
"""
from __future__ import annotations

import collections
import datetime as dt
import html
import json
from pathlib import Path
from typing import Optional

import nexus
from project_list import MONTHS, STATES

ROOT = Path(__file__).resolve().parent.parent
PATH = "federal-projects.html"
DATA = "data/federal"
LIST_ROWS = 15
PHASES = {"after": "After signing", "across": "Open across signing", "before": "Before signing", "undated": "No date"}
STATUS = {"open": "Open", "closed": "Closed", "final": "Final review out", "unknown": "No final found"}
KINDS = {"project": "Projects", "plan": "Plans and programs"}
CSV_URL = "https://github.com/pranava0x0/permittingreform/raw/main/data/nexus/projects.csv"

e = lambda s: html.escape(str(s), quote=True)  # noqa: E731


def when(d: str) -> str:
    """'2026-12-03' as 'Dec 3, 2026'; a bare year as it is."""
    if len(d) == 4:
        return d
    day = dt.date.fromisoformat(d)
    return f"{MONTHS[day.month - 1]} {day.day}, {day.year}"


def span(p: dict) -> str:
    if not p["last"]:
        return "No date listed"
    if not p["first"] or p["first"] == p["last"]:
        return when(p["last"])
    return f'{when(p["first"])} to {when(p["last"])}'


def record_url(record: list) -> str:
    source, rid, short = record[0], record[1], record[4]
    if short.startswith("http"):
        return short
    return nexus.URL_START[source] + (rid if source == "federal_register" else short)


def where(p: dict) -> str:
    n = len(p["states"])
    return STATES[p["states"][0]] if n == 1 else f"{n} states" if n else "No state listed"


def records_html(p: dict, names: dict) -> str:
    out = ""
    for r in p["records"]:
        label = r[5] if len(r) > 5 else f"{r[2]} {r[1]}"
        out += (f'<li><a href="{e(record_url(r))}">{e(label)}</a> <span>{e(names[r[0]])}{" · " + when(r[3]) if r[3] else ""}</span></li>')
    return f'<ul class="recs">{out}</ul>'


def row(p: dict, names: dict) -> str:
    return (f'<li class="prow"><details><summary><span class="pt">{e(p["title"])}</span><span class="pm">{e(where(p))} · {e(p["agency"])}</span>'
            f'<span class="next">{span(p)}</span><span class="st">{STATUS[p["status"]]}</span></summary>'
            f'<div class="pbody">{records_html(p, names)}</div></details></li>')


def shard_of(p: dict) -> str:
    """'signing' for a project open at signing or later, or with no date; else the decade of its last record."""
    return "signing" if p["phase"] != "before" else max(p["last"][:3], "198") + "0"


def shards(projects: list, names: dict) -> dict:
    agencies = sorted({p["agency"] for p in projects})
    kinds = sorted({r[2] for p in projects for r in p["records"]})
    at_a, at_k, at_s = ({v: i for i, v in enumerate(x)} for x in (agencies, kinds, names))
    files: dict = collections.defaultdict(list)
    for p in projects:
        files[shard_of(p)].append([p["title"], at_a[p["agency"]], " ".join(p["states"]), p["first"] or 0, p["last"] or 0, list(PHASES).index(p["phase"]),
                                   list(STATUS).index(p["status"]), int(p["plan"]), [[at_s[r[0]], r[1], at_k[r[2]], r[3] or 0, *r[4:]] for r in p["records"]]])
    order = ["signing"] + sorted((k for k in files if k != "signing"), reverse=True)
    index = {"files": order, "agencies": agencies, "kinds": kinds, "sources": list(names.values()), "urls": [nexus.URL_START[k] for k in names],
             "own": list(names).index("federal_register"), "states": STATES, "phases": list(PHASES), "statuses": list(STATUS), "words": list(STATUS.values())}
    return {"index": index, **{k: files[k] for k in order}}


def coverage_html(cover: dict, summary: dict) -> str:
    left = summary["left_out"]
    n = lambda k, w: f"{left[k][w]:,}"  # noqa: E731
    counted = {"blm": f'Left out: {n("blm", "categorical exclusions")} categorical exclusions, and {n("blm", "determinations that an earlier review is adequate")} findings that an earlier '
                      f'review covers the action. {n("blm", "grazing, rangeland, wild horse, recreation or fossil permits")} grazing, wild horse, recreation and fossil reviews are left out too, '
                      f'and {n("blm", "titles that may name a private person")} titles that may name a private person.',
               "corps": f'Left out: {n("corps", "rows that may name a private applicant")} rows whose title may name a private person.',
               "federal_register": f'Left out: {n("federal_register", "titles that may name a private person")} titles that may name a private person, and '
                                   f'{n("federal_register", "rules, guidance and other notices")} rules and guidance notices.'}
    missing = {s["key"] for s in cover["sources"]} ^ set(summary["records"])
    if missing:
        raise SystemExit(f"federal_projects: coverage.json and summary.json disagree on {sorted(missing)}")
    rows = "".join(f'<li><h3><a href="{e(s["url"])}">{e(s["name"])}</a></h3><p>{summary["records"][s["key"]]:,} records. {e(s["covers"])} {e(s.get("misses", ""))} {counted.get(s["key"], "")}</p></li>'
                   for s in cover["sources"])
    unread = "".join(f'<li><h3>{e(u["name"])}</h3><p>{e(u["why"])}</p></li>' for u in cover["unread"])
    never = "".join(f"<li><p>{e(x)}</p></li>" for x in cover["never"])
    return (f'<details class="cover"><summary>Sources read</summary><ul>{rows}</ul></details>'
            f'<details class="cover"><summary>Left out, and {len(cover["unread"])} sources not read</summary><ul>{never}{unread}</ul><p>{e(cover["unread_note"])}</p></details>')


def options(pairs: collections.Counter, words: Optional[dict] = None) -> str:
    word = lambda v: (words or {}).get(v, v)  # noqa: E731
    return "".join(f'<option value="{e(v)}">{e(word(v))} ({n:,})</option>' for v, n in sorted(pairs.items(), key=lambda kv: word(kv[0]).lower()))


def body(projects: list, summary: dict, cover: dict) -> str:
    names = {s["key"]: s["name"] for s in cover["sources"]}
    c = collections.Counter(p["phase"] for p in projects)
    chips = "".join(f'<a class="chip" href="?phase={k}" data-phase="{k}" data-n="{n}"{"" if k else " aria-current=\"true\""}><b>{n:,}</b><span>{w}</span></a>'
                    for k, w, n in [("", "All", len(projects))] + [(k, w, c[k]) for k, w in PHASES.items()])
    status = collections.Counter(p["status"] for p in projects)
    selects = (("agency", "Agency", "Any agency", options(collections.Counter(p["agency"] for p in projects))),
               ("state", "State", "Any state", options(collections.Counter(s for p in projects for s in p["states"]), STATES)),
               ("status", "Status", "Any status", "".join(f'<option value="{k}">{w} ({status[k]:,})</option>' for k, w in STATUS.items())),
               ("source", "Source", "Any source", options(collections.Counter(s for p in projects for s in p["sources"]), names)),
               ("kind", "Kind", "Any kind", options(collections.Counter("plan" if p["plan"] else "project" for p in projects), KINDS)))
    fields = "".join(f'<label><span>{w}</span><select name="{k}"><option value="">{first}</option>{opts}</select></label>' for k, w, first, opts in selects)
    signed = when(summary["signed"])
    return f"""<section class="phead"><h1>Federal projects since 1974</h1></section>
<p class="tally">Law signed {signed}</p>
<nav class="chips fchips" aria-label="Filter by date of signing">{chips}</nav>
<form class="filters" role="search" aria-label="Filter projects" action="{PATH}">
<label class="f-q"><span class="vh">Search projects</span><input type="search" name="q" placeholder="Search projects" autocomplete="off"></label>
<button type="button" class="f-toggle" aria-expanded="false" aria-controls="f-sel" hidden>Filters</button><div class="f-sel" id="f-sel">
{fields}
</div>
</form>
<p class="readout" aria-live="polite" hidden><span data-count></span> <button type="button" data-clear>Clear</button></p>
<ol class="plist">{"".join(row(p, names) for p in projects[:LIST_ROWS])}</ol>
<button type="button" class="all" data-more hidden>Show more</button>
{coverage_html(cover, summary)}
<p class="src">Read {when(max(summary["as_of"].values()))}. Dates are of the first and last federal record found. After signing means no earlier record was found. <a href="{CSV_URL}">Download the list (CSV)</a></p>"""


def load(root: Optional[Path] = None) -> tuple:
    root = root or ROOT / "data/nexus"
    projects = nexus.read(root / "projects.csv")
    summary = json.loads((root / "summary.json").read_text(encoding="utf-8"))
    if summary["projects"] != len(projects):
        raise SystemExit(f'federal_projects: projects.csv holds {len(projects)} projects and summary.json says {summary["projects"]}; run make nexus')
    return projects, summary, json.loads((root / "coverage.json").read_text(encoding="utf-8"))


def write_data(projects: list, cover: dict, site: Path) -> list:
    folder = site / DATA
    folder.mkdir(parents=True, exist_ok=True)
    files = shards(projects, {s["key"]: s["name"] for s in cover["sources"]})
    for name, content in files.items():
        if name == "index":
            text = json.dumps(content, ensure_ascii=False, separators=(",", ":"))
        else:  # a line a project, so a refresh changes only the lines that changed
            text = "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in content) + "\n]"
        path = folder / f"{name}.json"
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
    for old in folder.glob("*.json"):
        if old.stem not in files:
            old.unlink()
    return list(files)
