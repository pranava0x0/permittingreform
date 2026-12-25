#!/usr/bin/env python3
"""Fetch the project sources, normalize them, compute review clocks, write data/projects/.

    python3 tools/projects.py                    # make projects
    python3 tools/projects.py --source dashboard # make projects SOURCE=dashboard
    python3 tools/projects.py --refresh          # make projects REFRESH=1: fetch again
    python3 tools/projects.py --offline          # make projects OFFLINE=1: download nothing
    python3 tools/projects.py --status           # make projects-status

Raw responses come from the committed snapshot in data/projects/raw/ when it has them.
A named source is fetched (from the snapshot when it has the response); the others are
rebuilt from the snapshot alone and fail if it is missing. With --offline every source
is. A run that downloaded anything writes the snapshot again after the outputs, so the
raw responses and the records parsed from them are committed together. Progress goes to
data/cache/projects/status.json, which another terminal can read while a run goes.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import project_clock  # noqa: E402
from sources import dashboard, fr_notices  # noqa: E402
from sources.common import Fetcher, SourceError  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/projects"
STATUS = ROOT / "data/cache/projects/status.json"
SOURCES = {"dashboard": dashboard, "fr_notices": fr_notices}
CROSSWALK = OUT / "crosswalk.json"
CROSSWALK_MIN = 0.6  # token overlap (Jaccard) for a proposed title match
# A project is open while the Dashboard lists it in one of these. The site counts open projects from
# summary.json's "projects open" and nowhere else. ("reviews open" counts EA and EIS reviews, a different unit.)
OPEN_STATUSES = ("In Progress", "Paused", "Planned")


# --- status file -------------------------------------------------------------------

class Status:
    def __init__(self, path: Path | None = None):
        self.path = path or STATUS
        self.doc = {"pid": os.getpid(), "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "state": "running",
                    "stage": "start", "sources": {}}

    def write(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.doc["updated"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.doc, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)

    def stage(self, name: str) -> None:
        self.doc["stage"] = name
        self.write()

    def progress(self, info: dict) -> None:
        self.doc["sources"].setdefault(info["source"], {}).update(
            {k: info[k] for k in ("downloaded", "from_cache", "last_url")})
        self.write()

    def finish(self, state: str, **extra) -> None:
        self.doc.update(state=state, finished=time.strftime("%Y-%m-%dT%H:%M:%S"), **extra)
        self.write()


def show_status(path: Path | None = None) -> int:
    path = path or STATUS
    if not path.exists():
        print(f"projects: no run recorded ({path.relative_to(ROOT)} is missing)")
        return 1
    doc = json.loads(path.read_text(encoding="utf-8"))
    alive = True
    try:
        os.kill(doc["pid"], 0)
    except (OSError, KeyError):
        alive = False
    print(f"projects: {doc['state']} (stage {doc.get('stage')}), started {doc['started']}, updated {doc.get('updated')}")
    for name, s in doc.get("sources", {}).items():
        print(f"  {name}: downloaded {s.get('downloaded', 0)}, from snapshot {s.get('from_cache', 0)}"
              + (f", examined {s['examined']}" if "examined" in s else ""))
    if doc.get("error"):
        print(f"  error: {doc['error']}")
    if doc["state"] == "running" and not alive:
        print(f"  pid {doc['pid']} is gone: the run died")
        return 2
    return 0


# --- output ------------------------------------------------------------------------

def write_records(path: Path, about: dict, records: list) -> int:
    """One record per line: small diffs, and a reader can stream it."""
    lines = ['{"_about": ' + json.dumps(about, sort_keys=True, ensure_ascii=False) + ",", ' "records": [']
    body = [json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(",", ":")) for r in records]
    lines += [b + ("," if i < len(body) - 1 else "") for i, b in enumerate(body)]
    lines.append("]}")
    text = "\n".join(lines) + "\n"
    path.write_text(text, encoding="utf-8")
    return len(text.encode("utf-8"))


def read_records(path: Path) -> list:
    return json.loads(path.read_text(encoding="utf-8"))["records"] if path.exists() else []


# --- crosswalk ---------------------------------------------------------------------

STOP = set("""a an and the of for to in on at by with from project projects proposed environmental impact
statement statements eis draft final supplemental supplement notice availability intent prepare record
decision rod assessment ea plan county counties state states phase area""".split())


def tokens(title: str) -> set:
    return {t for t in re.findall(r"[a-z0-9]+", (title or "").lower()) if t not in STOP and len(t) > 1}


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a and b else 0.0


def propose_matches(projects: list, processes: list, notices: list, existing: list) -> list:
    """Title matches between Dashboard EIS projects and Federal Register records, for a person to confirm.

    A pair a person marked confirmed or rejected keeps that status; new pairs come in as proposed."""
    kept = {(c["project_id"], c["record_id"]): c for c in existing if c.get("status") in ("confirmed", "rejected")}
    by_id = {p["id"]: p for p in projects}
    eis_projects = {pr["parent_project_id"] for pr in processes
                    if pr["source"] == "dashboard" and pr["type"] in ("eis", "seis")}
    candidates = [(pid, tokens(by_id[pid]["title"]), by_id[pid].get("state")) for pid in sorted(eis_projects)]
    records = [(p["id"], p["title"], p.get("state"), "eis_filing") for p in processes if p["source"] == "fr_notices"]
    records += [(n["id"], n["title"], None, n["document_type"]) for n in notices
                if n["document_type"] in ("notice_of_intent", "noa_draft_eis", "noa_final_eis", "record_of_decision", "final_eis_and_rod")]
    out = dict(kept)
    for rid, title, state, kind in records:
        rt = tokens(title)
        if len(rt) < 2:
            continue
        best = None
        for pid, pt, pstate in candidates:
            if state and pstate and state != pstate:
                continue
            score = jaccard(rt, pt)
            if score >= CROSSWALK_MIN and (best is None or score > best[1]):
                best = (pid, score)
        if best and (best[0], rid) not in out:
            out[(best[0], rid)] = {"project_id": best[0], "record_id": rid, "record_kind": kind,
                                   "score": round(best[1], 2), "project_title": by_id[best[0]]["title"],
                                   "record_title": title, "status": "proposed"}
    return sorted(out.values(), key=lambda c: (c["project_id"], c["record_id"]))


# --- run ---------------------------------------------------------------------------

def run_source(name: str, *, fetch: bool, refresh: bool, status: Status, snapshot_root: Path | None = None) -> tuple:
    mod = SOURCES[name]
    status.stage(f"{name}: {'fetch' if fetch else 'read snapshot'}")
    fetcher = Fetcher(name, snapshot_root=snapshot_root, refresh=refresh and fetch, offline=not fetch, progress=status.progress)
    raw = mod.fetch(fetcher)
    status.stage(f"{name}: normalize")
    norm = mod.normalize(raw)
    status.doc["sources"].setdefault(name, {}).update(examined=norm["examined"], downloaded=fetcher.downloaded,
                                                       from_cache=fetcher.from_cache)
    status.write()
    print(f"{name}: downloaded {fetcher.downloaded}, read {fetcher.from_cache} from snapshot")
    return norm, fetcher


def assemble(dash: dict, fr: dict, existing_crosswalk: list) -> dict:
    """Join the sources on exact ids, compute clocks, and return every output file's records."""
    projects = dash["projects"]
    processes = dash["processes"] + fr["processes"]
    events = dash["events"] + fr["events"]
    notices = fr["notices"]

    # Exact joins: a Federal Register document number written in a Dashboard reference field,
    # and pairs a person confirmed in the crosswalk.
    notice_ids = {n["document_number"]: n for n in notices}
    for p in projects:
        for num in p["source_ids"].get("fr_document", []):
            if num in notice_ids:
                notice_ids[num].setdefault("project_ids", []).append(p["id"])
    confirmed = [c for c in existing_crosswalk if c.get("status") == "confirmed"]
    proc_by_id = {pr["id"]: pr for pr in processes}
    for c in confirmed:
        rid = c["record_id"]
        if rid in proc_by_id:
            proc_by_id[rid]["parent_project_id"] = c["project_id"]
            for e in events:
                if e["parent_process_id"] == rid:
                    e["project_id"] = c["project_id"]
        elif rid.startswith("fr:") and rid[3:] in notice_ids:
            notice_ids[rid[3:]].setdefault("project_ids", []).append(c["project_id"])
    for n in notices:
        if n.get("project_ids"):
            n["project_ids"] = sorted(set(n["project_ids"]))

    by_process: dict = {}
    for e in events:
        by_process.setdefault(e["parent_process_id"], []).append(e)
    clocks = []
    for pr in processes:
        if pr["source"] == "dashboard":
            c = project_clock.review_clock(pr, by_process.get(pr["id"], []), dash["as_of"])
        else:
            c = project_clock.filing_clock(pr, fr["as_of"])
        if c:
            clocks.append(c)

    crosswalk = propose_matches(projects, processes, notices, existing_crosswalk)
    return {"projects": projects, "processes": processes, "events": events, "notices": notices,
            "clocks": clocks, "crosswalk": crosswalk, "excluded": dash.get("excluded", [])}


def summarize(out: dict) -> dict:
    clocks = out["clocks"]
    reviews = [c for c in clocks if c["process_id"].startswith("dashboard:")]
    law = Counter(c["law"]["basis"] or "none" for c in reviews)
    results = Counter(f"{c['law']['basis']}:{c['law']['result']}" for c in reviews if c["law"]["basis"])
    rod = Counter(f"{c['rod']['basis']}:{c['rod'].get('result')}" for c in clocks if c.get("rod") and c["rod"]["basis"])
    return {
        "excluded timeline rows": dict(sorted(Counter(x["reason"] for x in out.get("excluded", [])).items())),
        "undated not applicable": sum(x["reason"] == "no_dates" and x["not_applicable"] for x in out.get("excluded", [])),
        "undated unknown": sum(x["reason"] == "no_dates" and not x["not_applicable"] for x in out.get("excluded", [])),
        "projects": len(out["projects"]),
        "projects open": sum(1 for p in out["projects"] if p["current_status"] in OPEN_STATUSES),
        "projects open by status": dict(sorted(Counter(p["current_status"] for p in out["projects"] if p["current_status"] in OPEN_STATUSES).items())),
        "projects_with_events": len({e["project_id"] for e in out["events"] if e["project_id"]}),
        "processes": len(out["processes"]),
        "events": len(out["events"]),
        "notices": len(out["notices"]),
        "reviews (Dashboard EA and EIS)": len(reviews),
        "reviews open": sum(1 for c in reviews if c["status"] == "open"),
        "reviews by law basis": dict(sorted(law.items())),
        "law clock results": dict(sorted(results.items())),
        "record of decision clocks": dict(sorted(rod.items())),
        "crosswalk proposed": sum(1 for c in out["crosswalk"] if c["status"] == "proposed"),
        "notices joined to a project by exact id": sum(1 for n in out["notices"] if n.get("project_ids")),
    }


ABOUT = {
    "projects": "One row per Permitting Dashboard project. Field names follow the CEQ data standard's project entity "
                "(github.com/GSA-TTS/pic-standards) where one fits. source_ids holds ids other sources use, read "
                "from the Dashboard's reference fields.",
    "processes": "CEQ process_instance: a Dashboard action (EA, EIS, permit, consultation) or an EIS filing from EPA's weekly "
                 "list (id eis:<EIS number>). A filing has no project until a person confirms a crosswalk row.",
    "events": "CEQ case_event: a Dashboard milestone with at least one date (datetime = actual, target, baseline), or a Federal "
              "Register notice of an EIS filing. Dashboard events take their URL from their project.",
    "notices": "Federal Register notices of intent, notices of availability and records of decision since 2023-06-03, "
               "classified by title. project_ids is set only by an exact id join or a confirmed crosswalk row.",
    "clocks": "Review clocks. See tools/project_clock.py and docs/redesign-plan.md for which limit binds which review.",
    "excluded": "Dashboard source rows excluded from chronological events: no_action means no parent action; no_dates means no usable actual, target or baseline date. not_applicable is the source flag, not an inference. IDs and raw date fields are retained. Actual is reported completion, target is the current agency plan and baseline is the original plan; neither plan is a statutory deadline.",
    "crosswalk": "Proposed title matches between Dashboard EIS projects and Federal Register records. A person sets status "
                 "to confirmed or rejected; a re-run keeps that and joins confirmed pairs.",
}


def write_all(out: dict, meta: dict, dest: Path | None = None) -> dict:
    dest = dest or OUT
    dest.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for key in ("projects", "processes", "events", "notices", "clocks", "crosswalk", "excluded"):
        sizes[f"{key}.json"] = write_records(dest / f"{key}.json", {"what": ABOUT[key], **meta}, out[key])
    return sizes


def build(dest: Path | None = None, *, source: str | None = None, refresh: bool = False, offline: bool = False,
          status: Status | None = None, snapshot_root: Path | None = None, crosswalk: Path | None = None) -> tuple:
    """Read or fetch every source, write the output files to `dest`, return (summary, fetchers).

    Saving the fetchers' snapshots is left to the caller, after this returns."""
    dest = dest or OUT
    status = status or Status()
    runs = {name: run_source(name, fetch=not offline and source in (None, name), refresh=refresh, status=status,
                             snapshot_root=snapshot_root) for name in SOURCES}
    norm = {name: run[0] for name, run in runs.items()}
    status.stage("assemble")
    out = assemble(norm["dashboard"], norm["fr_notices"], read_records(crosswalk or CROSSWALK))
    meta = {"as_of": {n: norm[n]["as_of"] for n in SOURCES}, "fetched_at": {n: norm[n]["fetched_at"] for n in SOURCES}}
    sizes = write_all(out, meta, dest)
    summary = summarize(out)
    summary["source stats"] = {n: norm[n]["stats"] for n in SOURCES}
    summary["file bytes"] = sizes
    (dest / "summary.json").write_text(json.dumps({**meta, **summary}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary, [run[1] for run in runs.values()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", choices=sorted(SOURCES), help="fetch only this source; rebuild the rest from the snapshot")
    ap.add_argument("--refresh", action="store_true", help="fetch again instead of reading the snapshot")
    ap.add_argument("--offline", action="store_true", help="rebuild from data/projects/raw/ alone; fail rather than download")
    ap.add_argument("--status", action="store_true", help="print the state of the current or last run")
    args = ap.parse_args(argv)
    if args.status:
        return show_status()
    if args.offline and (args.source or args.refresh):
        ap.error("--offline downloads nothing, so it takes neither --source nor --refresh")

    status = Status()
    status.write()
    try:
        summary, fetchers = build(source=args.source, refresh=args.refresh, offline=args.offline, status=status)
        status.stage("save snapshot")
        for f in fetchers:
            f.save()
            print(f"{f.source}: snapshot holds {len(f.snapshot.manifest())} responses ({len(f.fetched)} new)")
        for k, v in summary.items():
            print(f"{k}: {v}")
        status.finish("done", summary={k: v for k, v in summary.items() if not isinstance(v, dict)})
        return 0
    except SourceError as exc:
        status.finish("failed", error=str(exc))
        print(f"projects: FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
