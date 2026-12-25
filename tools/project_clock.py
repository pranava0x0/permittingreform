"""Review clocks: days used against the law's limit where it binds, else against the agency's target.

Which limit binds is settled in docs/redesign-plan.md ("Do the section 1106 limits bind
reviews already under way?"):

  law_2026  start on or after 2026-12-03: NEPA 107(g) as amended by section 1106
            (EA 1 year, EIS 2 years; record of decision 45 days after the EIS).
  law_2023  EA or EIS started 2023-06-03 to 2026-12-02: the same 1- and 2-year limits as
            the Fiscal Responsibility Act wrote them. No record-of-decision limit.
  none      started earlier or no start date: no statutory clock, agency target only.

The Dashboard has no "determination to prepare an EIS" step, so an EIS starts at its
notice of intent. Both texts count from an earlier date when there is one, so a review
shown late is late; one shown on time may have started earlier than the data says.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

ENACTED = "2026-12-03"
FRA_2023 = "2023-06-03"
LIMIT_YEARS = {"ea": 1, "sea": 1, "eis": 2, "seis": 2}
ROD_DAYS = 45
ENDED = {"Cancelled", "Class of Action Changed"}
COMPLETE = {"Complete"}

START = {"ea": ("ea_determination",), "sea": ("ea_determination",),
         "eis": ("notice_of_intent",), "seis": ("notice_of_intent",)}
END = {"ea": ("final_ea", "final_ea_fonsi", "ea_concluded"),
       "sea": ("final_ea", "final_ea_fonsi", "supplemental_ea", "ea_concluded"),
       "eis": ("final_eis", "record_of_decision"),
       "seis": ("supplemental_final_eis", "final_eis", "record_of_decision")}
ROD = ("record_of_decision",)


def _d(s: str) -> date:
    return date.fromisoformat(s)


def add_years(start: str, years: int) -> str:
    d = _d(start)
    try:
        return d.replace(year=d.year + years).isoformat()
    except ValueError:  # February 29
        return d.replace(year=d.year + years, day=28).isoformat()


def days_between(a: str, b: str) -> int:
    return (_d(b) - _d(a)).days


def _usable(event: dict, field: str) -> bool:
    """A date is usable unless the normalizer flagged that field; a flag on another field does not count."""
    return not event.get("not_applicable", False) and field not in (event.get("flags") or {})


def _first(events: list, types: tuple, field: str = "datetime", not_before: Optional[str] = None) -> Optional[dict]:
    """Earliest usable event of the first type in `types` that has a value in `field` on or after `not_before`."""
    for t in types:
        dated = sorted((e for e in events if e["type"] == t and e.get(field) and _usable(e, field)
                        and not (not_before and e[field] < not_before)), key=lambda e: e[field])
        if dated:
            return dated[0]
    return None


def basis_for(start: Optional[str], *, rod: bool = False) -> Optional[str]:
    if not start:
        return None
    if start >= ENACTED:
        return "law_2026"
    if not rod and start >= FRA_2023:
        return "law_2023"
    return None


def score(due: str, end: Optional[str], as_of: str, state: str) -> str:
    """met / missed for a finished step; running / overdue for an open one."""
    if end:
        return "met" if end <= due else "missed"
    if state == "ended":
        return "ended"
    if state == "complete":
        return "no_end_date"  # marked complete with no dated final step
    return "running" if as_of <= due else "overdue"


AGENCY_WORDS = {"met": "on_target", "missed": "late", "overdue": "past_target"}


def review_clock(process: dict, events: list, as_of: str) -> Optional[dict]:
    """A clock for one EA or EIS process from its Dashboard events; None for other actions."""
    kind = process["type"]
    if kind not in LIMIT_YEARS:
        return None
    status = process.get("status")
    ended = status in ENDED
    start_ev = _first(events, START[kind])
    start = start_ev["datetime"] if start_ev else None
    # An end dated before the start is a data error, not a finished review: skip it and let the next
    # completion step that is dated on or after the start supply the end.
    end_ev = _first(events, END[kind], not_before=start)
    end = end_ev["datetime"] if end_ev else None
    state = "complete" if end or status in COMPLETE else "ended" if ended else "open"
    # Days are counted only to a known day: the dated end, or as_of while the review is open. A review marked
    # complete with no dated final step ended on a day the data does not give, so it gets no day count.
    measured_to = end or (as_of if state == "open" else None)
    clock = {
        "process_id": process["id"],
        "project_id": process["parent_project_id"],
        "review": kind,
        "status": state,
        "action_status": status,
        "start": {"date": start, "event": start_ev["type"]} if start_ev else None,
        "end": {"date": end, "event": end_ev["type"]} if end_ev else None,
        "as_of": as_of,
        "days_used": days_between(start, measured_to) if start and measured_to else None,
    }

    basis = basis_for(start)
    if basis:
        due = add_years(start, LIMIT_YEARS[kind])
        result = score(due, end, as_of, state)
        clock["law"] = {"basis": basis, "limit": f"{LIMIT_YEARS[kind]} year{'s' if LIMIT_YEARS[kind] > 1 else ''}",
                        "limit_days": days_between(start, due), "due": due, "result": result}
    else:
        clock["law"] = {"basis": None, "reason": "no start date" if not start else
                        "started before 2023-06-03" if start < FRA_2023 else "not covered"}

    # The agency's own target for the step that ended the review, the same step the law clock and days_used
    # measure to. A review that ended at its record of decision (no dated final EIS) is compared with the ROD's
    # target, never the final EIS's. An open review is compared with the first step that would end it.
    target_types = (end_ev["type"],) if end_ev else END[kind]
    target_ev = _first(events, target_types, "target")
    base_ev = _first(events, target_types, "baseline")
    target = target_ev["target"] if target_ev else None
    baseline = base_ev["baseline"] if base_ev else None
    agency = {"target": target, "baseline": baseline}
    if target:
        agency["days_past_target"] = days_between(target, measured_to) if measured_to else None
        result = score(target, end, as_of, state)
        agency["result"] = AGENCY_WORDS.get(result, result)
        if clock["law"].get("due") and target > clock["law"]["due"]:
            agency["target_after_law_due"] = True  # an extension under 107(g)(2), or a late plan
    clock["agency_target"] = agency

    if kind in ("eis", "seis") and end_ev and end_ev["type"] != "record_of_decision":
        clock["rod"] = rod_clock(end, _first(events, ROD, not_before=end), as_of, "ended" if ended else state, evidence="dashboard")
    return clock


def rod_clock(final_date: str, rod_ev: Optional[dict], as_of: str, state: str, *, evidence: str) -> dict:
    """Section 1106: a record of decision within 45 days of the EIS. Binds only EISs published from enactment.

    With `evidence="fr_notices"` there is no list of every ROD, so a missing one is
    reported as not found, never as overdue."""
    basis = basis_for(final_date, rod=True)
    rod = rod_ev["datetime"] if rod_ev else None
    out = {"from": final_date, "rod": rod, "basis": basis}
    if not basis:
        out["reason"] = "EIS published before 2026-12-03"
        return out
    due = (_d(final_date) + timedelta(days=ROD_DAYS)).isoformat()
    result = score(due, rod, as_of, "ended" if state == "ended" else "open")
    if evidence != "dashboard" and result == "overdue":
        result = "no_rod_found"
    out.update({"limit_days": ROD_DAYS, "due": due, "result": result,
                "days_used": days_between(final_date, rod or as_of) if rod or state != "ended" else None})
    return out


def filing_clock(process: dict, as_of: str) -> Optional[dict]:
    """ROD clock for a final EIS from EPA's weekly list; the filing carries no start date."""
    if process.get("status") != "final" or not process.get("notice_date"):
        return None
    return {
        "process_id": process["id"],
        "project_id": process["parent_project_id"],
        "review": process["type"],
        "status": "final_filed",
        "as_of": as_of,
        "law": {"basis": None, "reason": "no start date"},
        "rod": rod_clock(process["notice_date"], None, as_of, "open", evidence="fr_notices"),
    }
