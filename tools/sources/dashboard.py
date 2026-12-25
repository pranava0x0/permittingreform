"""Permitting Dashboard open data (Socrata dataset mcm3-xbid): every milestone row.

One row per milestone of each permitting action of each project, with baseline,
target and actual dates. Fetched in pages of PAGE_SIZE ordered by the row id, so
pages do not overlap or skip. Normalized to the CEQ data standard's shapes
(github.com/GSA-TTS/pic-standards): project, process_instance (a Dashboard action)
and case_event (a milestone).
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Optional

from sources.common import Fetcher, SourceError, build_url, day, require_records

NAME = "dashboard"
BASE = "https://data.permits.performance.gov/resource/mcm3-xbid.json"
PAGE_SIZE = 5000
SYSTEM = "Permitting Dashboard (data.permits.performance.gov, dataset mcm3-xbid)"

FIELDS = [
    "project_id", "project_title", "project_category", "project_field_project_status",
    "project_field_project_lead_agency", "project_field_project_lead_agency_bureau",
    "project_field_project_sponsor_agency", "project_sector", "project_sector_type",
    "project_field_location_state", "project_field_location_city", "project_field_location_county",
    "project_field_location_other", "project_lat", "project_lon", "total_estimated_project_cost",
    "project_url", "project_pause_start", "project_pause_end", "project_reference_id",
    "action_id", "action_type", "action_status", "action_agency", "action_outcome",
    "action_pause_start", "action_pause_end", "action_identifier", "action_reference_id",
    "milestone_id", "milestone_type", "action_milestone_name", "action_milestone_na",
    "action_milestone_completion_target", "action_milestone_completion_actual",
    "action_milestone_baseline_target", "action_milestone_complete", "action_optional_milestone",
    "action_milestone_final_milestone", "last_data_fetched", "unique_id",
]

# Dashboard milestone type -> event type. NEPA steps get names the clock reads;
# any other action's final milestone is its decision; the rest are steps.
EVENT_TYPES = {
    "milestone_env_imp_iss_not": "notice_of_intent",
    "milestone_env_imp_scoping": "scoping",
    "milestone_env_imp_on_deis": "draft_eis",
    "milestone_env_imp_on_sdeis": "supplemental_draft_eis",
    "milestone_env_imp_on_feis": "final_eis",
    "milestone_env_imp_on_fdeis": "supplemental_final_eis",
    "milestone_env_imp_iss_rec": "record_of_decision",
    "milestone_env_imp_iss_ar": "amended_record_of_decision",
    "milestone_env_ass_deter": "ea_determination",
    "milestone_env_ass_prep": "decision_to_prepare_eis",
    "milestone_env_ass_draft_pub": "draft_ea",
    "milestone_env_ass_draftea": "draft_ea",
    "milestone_env_ass_release": "draft_ea",
    "milestone_env_ass_fonsi": "draft_fonsi",
    "milestone_env_ass_finalea": "final_ea",
    "milestone_env_ass_iss_fons": "final_ea_fonsi",
    "milestone_env_ass_isssup": "supplemental_ea",
    "milestone_env_ass_issfon": "supplemental_fonsi",
    "milestone_env_ass_concl": "ea_concluded",
}
ADDITIONAL_ROD = "Issuance of Additional Record of Decision"

PROCESS_TYPES = {
    "Environmental Impact Statement (EIS)": "eis",
    "Supplemental Environmental Impact Statement (EIS)": "seis",
    "Environmental Assessment (EA)": "ea",
    "Supplemental Environmental Assessment (EA)": "sea",
    "Categorical Exclusion": "ce",
}

EARLIEST_PLAUSIBLE = "1970-01-01"  # NEPA's enactment; an earlier date is a typo (year 0204 occurs)

# Ids other sources use, found in the Dashboard's free-text reference fields.
ID_PATTERNS = {
    "fr_document": re.compile(r"FR Doc\.?\s*(?:No\.?\s*)?((?:19|20)\d{2}-\d{4,5})", re.I),
    "blm_nepa": re.compile(r"\b(DOI-BLM-[A-Z0-9]+(?:-[A-Z0-9]+){2,})\b"),
    "corps_file": re.compile(r"\b((?:NA[BEOPN]|NW[KOPSW]|NWD|LR[BCEHLNP]|MV[KMNPRS]|SA[CJMSW]|SP[AKLN]|SW[FGLT]|POA|POH)-\d{4}-\s?\d{3,5})\b"),
}


def check_page(payload) -> None:
    """A Socrata data response is a JSON array. An error comes back as an object, sometimes with HTTP 200."""
    if isinstance(payload, dict):
        msg = payload.get("message") or payload.get("errorCode") or payload.get("error") or payload
        raise SourceError(f"dashboard: Socrata returned an error object: {str(msg)[:300]}")
    if not isinstance(payload, list):
        raise SourceError(f"dashboard: expected a JSON array, got {type(payload).__name__}")


def check_count(payload) -> None:
    check_page(payload)
    if not payload or "n" not in payload[0]:
        raise SourceError(f"dashboard: count query returned {str(payload)[:200]}")


def count_url() -> str:
    return build_url(BASE, [("$select", "count(*) as n")])


def page_url(offset: int) -> str:
    return build_url(BASE, [("$select", ",".join(FIELDS)), ("$order", ":id"),
                            ("$limit", str(PAGE_SIZE)), ("$offset", str(offset))])


def fetch(fetcher: Fetcher) -> dict:
    """All milestone rows, page by page. Fails unless the rows fetched equal the source's own count."""
    expected = int(fetcher.get_json(count_url(), check_count)[0]["n"])
    rows: list = []
    offset = 0
    while True:
        page = fetcher.get_json(page_url(offset), check_page)
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    require_records(NAME, len(rows))
    if len(rows) != expected:
        raise SourceError(f"dashboard: fetched {len(rows)} rows but the source counts {expected}; "
                          "the dataset changed between pages, rerun with REFRESH=1")
    return {"rows": rows, "expected": expected, "fetched_at": fetcher.fetched_at(count_url())}


def _money(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    cleaned = re.sub(r"[^0-9.]", "", value)
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _num(value) -> Optional[float]:
    try:
        return round(float(value), 6) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _url(value) -> Optional[str]:
    if isinstance(value, dict):
        return value.get("url")
    return value or None


def extract_ids(*texts: Optional[str]) -> dict:
    found: dict = {}
    for text in texts:
        if not text:
            continue
        for kind, pat in ID_PATTERNS.items():
            for m in pat.finditer(text):
                value = re.sub(r"\s+", "", m.group(1))
                found.setdefault(kind, [])
                if value not in found[kind]:
                    found[kind].append(value)
    return {k: sorted(v) for k, v in found.items()}


def _merge_ids(into: dict, more: dict) -> None:
    for k, v in more.items():
        into[k] = sorted(set(into.get(k, [])) | set(v))


def _common(values: list):
    """The most frequent non-empty value; ties go to the first seen. Conflicts are counted by the caller."""
    vals = [v for v in values if v not in (None, "")]
    if not vals:
        return None
    counts = Counter(vals)
    best = max(counts.values())
    return next(v for v in vals if counts[v] == best)


def _flags(date: Optional[str], as_of: str, actual: bool) -> list:
    out = []
    if date and date < EARLIEST_PLAUSIBLE:
        out.append("implausible_date")
    if actual and date and date > as_of:
        out.append("actual_after_data_date")
    return out


def normalize(raw: dict) -> dict:
    rows = raw["rows"]
    as_of = max(day(r.get("last_data_fetched")) or "" for r in rows)
    by_project: dict = defaultdict(list)
    by_action: dict = defaultdict(list)
    for r in rows:
        by_project[r["project_id"]].append(r)
        if r.get("action_id"):
            by_action[r["action_id"]].append(r)

    stats = Counter()
    projects = []
    for pid, prow in by_project.items():
        def pick(field: str):
            values = [r.get(field) for r in prow]
            if len({v for v in values if v not in (None, "")}) > 1:
                stats[f"conflicting {field}"] += 1
            return _common(values)
        ids: dict = {"dashboard": [pid]}
        for r in prow:
            _merge_ids(ids, extract_ids(r.get("project_reference_id"), r.get("action_reference_id"), r.get("action_identifier")))
        refs = sorted({r.get("project_reference_id") for r in prow if r.get("project_reference_id")})
        pause_start = pick("project_pause_start")  # picked once, so a conflict is counted once
        location = ", ".join(x for x in (pick("project_field_location_city"), pick("project_field_location_county")) if x) or pick("project_field_location_other")
        projects.append({
            "id": f"dashboard:{pid}",
            "title": pick("project_title"),
            "lead_agency": pick("project_field_project_lead_agency"),
            "lead_bureau": pick("project_field_project_lead_agency_bureau"),
            "sponsor": pick("project_field_project_sponsor_agency"),
            "sector": pick("project_sector"),
            "type": pick("project_sector_type"),
            "category": pick("project_category"),
            "current_status": pick("project_field_project_status"),
            "state": pick("project_field_location_state"),
            "location_text": location,
            "location_lat": _num(pick("project_lat")),
            "location_lon": _num(pick("project_lon")),
            "estimated_cost": _money(pick("total_estimated_project_cost")),
            "pause": [day(pause_start), day(pick("project_pause_end"))] if pause_start else None,
            "url": _url(next((r.get("project_url") for r in prow if r.get("project_url")), None)),
            "reference_ids": refs,
            "source_ids": ids,
            "last_updated": max(day(r.get("last_data_fetched")) or "" for r in prow) or None,
        })
    projects.sort(key=lambda p: int(p["source_ids"]["dashboard"][0]))
    stats["rows without an action"] = sum(1 for r in rows if not r.get("action_id"))

    processes = []
    for aid, arow in by_action.items():
        first = arow[0]
        label = first.get("action_type")
        refs = sorted({x for r in arow for x in (r.get("action_reference_id"), r.get("action_identifier")) if x})
        processes.append({
            "id": f"dashboard:{aid}",
            "parent_project_id": f"dashboard:{first['project_id']}",
            "type": PROCESS_TYPES.get(label, "authorization"),
            "type_label": label,
            "status": first.get("action_status"),
            "lead_agency": first.get("action_agency"),
            "outcome": first.get("action_outcome"),
            "pause": [day(first.get("action_pause_start")), day(first.get("action_pause_end"))] if first.get("action_pause_start") else None,
            "reference_ids": refs,
            "source": NAME,
        })
    processes.sort(key=lambda p: int(p["id"].split(":")[1]))

    events = []
    excluded = []
    for r in rows:
        reason = "no_action" if not r.get("action_id") else "no_dates" if not any(day(r.get(k)) for k in (
            "action_milestone_completion_actual", "action_milestone_completion_target", "action_milestone_baseline_target")) else None
        if reason:
            excluded.append({"id": f"dashboard:{r['unique_id']}", "project_id": f"dashboard:{r['project_id']}",
                             "parent_process_id": f"dashboard:{r['action_id']}" if r.get("action_id") else None,
                             "name": r.get("action_milestone_name") or "Unnamed milestone", "reason": reason,
                             "not_applicable": r.get("action_milestone_na") is True,
                             "raw_dates": {k: r.get(k) for k in ("action_milestone_completion_actual",
                                           "action_milestone_completion_target", "action_milestone_baseline_target")}})
        if not r.get("action_id"):
            continue
        actual = day(r.get("action_milestone_completion_actual"))
        target = day(r.get("action_milestone_completion_target"))
        baseline = day(r.get("action_milestone_baseline_target"))
        if not (actual or target or baseline):
            stats["milestones with no date (dropped)"] += 1
            continue
        if r.get("action_milestone_na") is True:
            stats["milestones marked not applicable but dated (kept)"] += 1
        mtype = r.get("milestone_type") or ""
        name = r.get("action_milestone_name") or ""
        if mtype in EVENT_TYPES:
            etype = EVENT_TYPES[mtype]
        elif name.startswith(ADDITIONAL_ROD):
            etype = "additional_record_of_decision"
        elif r.get("action_milestone_final_milestone") is True:
            etype = "decision"
        else:
            etype = "step"
        # Flags are kept per date field: a typo in the baseline (0022-09-27) must not discard a good actual date.
        flags = {k: v for k, v in (("datetime", _flags(actual, as_of, True)), ("target", _flags(target, as_of, False)),
                                   ("baseline", _flags(baseline, as_of, False))) if v}
        for f in sorted({x for v in flags.values() for x in v}):
            stats[f"events flagged {f}"] += 1
        event = {
            "id": f"dashboard:{r['unique_id']}",
            "parent_process_id": f"dashboard:{r['action_id']}",
            "project_id": f"dashboard:{r['project_id']}",
            "type": etype,
        }
        # Size: a NEPA step's name is the template text for its type (see EVENT_TYPES), so only
        # other steps keep theirs; empty dates are left out rather than written as null.
        if mtype not in EVENT_TYPES:
            event["name"] = name
        for key, value in (("datetime", actual), ("target", target), ("baseline", baseline)):
            if value:
                event[key] = value
        if r.get("action_milestone_na") is True:
            event["not_applicable"] = True
        if flags:
            event["flags"] = flags
        events.append(event)
    events.sort(key=lambda e: (int(e["parent_process_id"].split(":")[1]), e["id"]))

    require_records(f"{NAME} projects", len(projects))
    return {
        "source": NAME,
        "system": SYSTEM,
        "as_of": as_of,
        "fetched_at": raw.get("fetched_at"),
        "examined": len(rows),
        "projects": projects,
        "processes": processes,
        "events": events,
        "excluded": excluded,
        "stats": dict(sorted(stats.items())),
    }
