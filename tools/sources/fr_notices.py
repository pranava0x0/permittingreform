"""Federal Register notices of environmental review: NOIs, NOAs, RODs and EPA's weekly EIS list.

The Federal Register API has no NEPA filter (the CFR filter returns nothing), so the
fetch runs phrase searches and classifies each hit by its title; a phrase hit whose
title is not a review notice is counted and dropped. EPA's weekly "Environmental
Impact Statements; Notice of Availability" lists every EIS filed that week with its
EIS number; its full text is fetched and parsed line by line. An "Amended Notice"
entry updates an EIS number filed earlier.
"""
from __future__ import annotations

import datetime
import html
import re
from collections import Counter
from typing import Optional

from sources.common import Fetcher, SourceError, build_url, require_records

NAME = "fr_notices"
API = "https://www.federalregister.gov/api/v1/documents.json"
SINCE = "2023-06-03"  # Fiscal Responsibility Act: the earliest start any statutory clock can count from
PER_PAGE = 1000
EPA_SLUG = "environmental-protection-agency"
EPA_WEEKLY_TITLE = "environmental impact statements; notice of availability"
FIELDS = ["document_number", "title", "type", "publication_date", "agencies", "html_url",
          "raw_text_url", "comments_close_on", "docket_ids"]

SEARCHES = {
    "notice_of_intent": ('"notice of intent" "environmental impact statement"', None),
    "notice_of_availability": ('"notice of availability" "environmental impact statement"', None),
    "record_of_decision": ('"record of decision"', None),
    "epa_weekly": ('"Environmental Impact Statements; Notice of Availability"', EPA_SLUG),
}

EIS_RE = re.compile(r"environmental impact statement|\bEIS\b", re.I)
WITHDRAW_RE = re.compile(r"\b(withdraw\w*|rescin\w*|cancel\w*|terminat\w*)\b", re.I)
ROD_RE = re.compile(r"record of decision|\bROD\b", re.I)
NOI_RE = re.compile(r"notice of intent|intent to prepare", re.I)
NOA_RE = re.compile(r"notice of availability|availability of", re.I)


def search_url(term: str, agency: Optional[str], page: int) -> str:
    params = [("conditions[term]", term), ("conditions[type][]", "NOTICE"),
              ("conditions[publication_date][gte]", SINCE)]
    if agency:
        params.append(("conditions[agencies][]", agency))
    params += [("fields[]", f) for f in FIELDS]
    params += [("order", "oldest"), ("per_page", str(PER_PAGE)), ("page", str(page))]
    return build_url(API, params)


def check_search(payload) -> None:
    """The API reports errors in an `errors` or `message` key, sometimes with HTTP 200."""
    if not isinstance(payload, dict):
        raise SourceError(f"fr_notices: expected a JSON object, got {type(payload).__name__}")
    if payload.get("errors") or ("count" not in payload and payload.get("message")):
        raise SourceError(f"fr_notices: API error: {str(payload.get('errors') or payload.get('message'))[:300]}")
    if "count" not in payload:
        raise SourceError(f"fr_notices: response has no count: {str(payload)[:200]}")
    if payload["count"] and not payload.get("results"):
        raise SourceError(f"fr_notices: count {payload['count']} but no results on this page")


def check_text(body: bytes, ctype: Optional[str]) -> None:
    text = body.decode("utf-8", "replace")
    if "[FR Doc" not in text or "EIS No." not in text and "Weekly receipt" not in text:
        raise SourceError(f"fr_notices: weekly notice text is not a Federal Register document: {text[:200]!r}")


def fetch(fetcher: Fetcher) -> dict:
    docs: dict = {}
    hits: dict = {}
    examined = 0
    for key, (term, agency) in SEARCHES.items():
        page, got = 1, set()
        while True:
            payload = fetcher.get_json(search_url(term, agency, page), check_search)
            results = payload.get("results") or []
            for doc in results:
                got.add(doc["document_number"])
                docs.setdefault(doc["document_number"], doc)
                hits.setdefault(doc["document_number"], []).append(key)
            if page >= (payload.get("total_pages") or 1) or not results:
                break
            page += 1
        # Distinct documents, not rows: pages ordered by publication date can repeat one document and skip another.
        if len(got) != payload["count"]:
            raise SourceError(f"fr_notices: search {key} returned {len(got)} distinct documents but counts {payload['count']}")
        print(f"fr_notices: search {key}: {len(got)} documents")
        examined += len(got)
    require_records(NAME, examined)

    texts = {}
    for num, doc in sorted(docs.items()):
        if classify(doc) == "epa_weekly_eis_list":
            url = doc.get("raw_text_url")
            if not url:
                raise SourceError(f"fr_notices: EPA weekly notice {num} has no raw_text_url")
            texts[num] = fetcher.get(url, check_text).decode("utf-8", "replace")
    require_records(f"{NAME} EPA weekly notices", len(texts))
    first = search_url(*SEARCHES["notice_of_intent"], 1)
    return {"docs": docs, "hits": hits, "texts": texts, "examined": examined,
            "fetched_at": fetcher.fetched_at(first)}


def _agency_slugs(doc: dict) -> list:
    return [a.get("slug") for a in doc.get("agencies") or [] if a.get("slug")]


def classify(doc: dict) -> str:
    """Classify by title. A phrase hit in the body alone does not make a review notice."""
    title = re.sub(r"\s+", " ", doc.get("title") or "").strip()
    low = title.lower().rstrip(".")
    if EPA_SLUG in _agency_slugs(doc) and low == EPA_WEEKLY_TITLE:
        return "epa_weekly_eis_list"
    if not (EIS_RE.search(title) or ROD_RE.search(title)):
        return "unclassified"
    if NOI_RE.search(title) and WITHDRAW_RE.search(title):
        return "notice_withdrawn"
    if ROD_RE.search(title):
        return "final_eis_and_rod" if re.search(r"final", title, re.I) and EIS_RE.search(title) and not NOA_RE.search(title) else "record_of_decision"
    if NOI_RE.search(title) and EIS_RE.search(title):
        return "notice_of_intent"
    if EIS_RE.search(title) and (NOA_RE.search(title) or re.search(r"draft|final", title, re.I)):
        if re.search(r"\bdraft\b", title, re.I):
            return "noa_draft_eis"
        if re.search(r"\bfinal\b", title, re.I):
            return "noa_final_eis"
    return "unclassified"


# --- EPA weekly list --------------------------------------------------------------

ENTRY_RE = re.compile(r"EIS No\.\s*(\d{8}),\s*")
# The weekly text wraps lines and does not pad, so dates read "12/7/2023", "01/04/ 2027" or "11/ 06/2023".
PERIOD_RE = re.compile(r",?\s*(Comment|Review|Wait) Period Ends:\s*(\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4})", re.I)
PERIOD_WORDS_RE = re.compile(r"Period Ends", re.I)
CONTACT_RE = re.compile(r",?\s*Contact:\s*", re.I)
REVISION_RE = re.compile(r"(Revision (?:to|of) (?:the )?FR Notice.*)$", re.I)
SECTION_END_RE = re.compile(r"\s(?:Amended Notices?\b|Dated:|\[FR Doc\.)", re.I)
# The heading is printed "Amended Notices", "Amended Notice" or "Amended Notice:".
AMENDED_RE = re.compile(r"\sAmended Notices?\b:?")
# What the state field of a weekly entry holds: a state or territory, or EPA's NAT (nationwide), PRO
# (programmatic), REG (regional) or TT (trust territory). Agencies listed before it are joint leads.
STATE_CODES = frozenset("""AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH
    NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR GU VI AS MP NAT PRO REG TT""".split())
MAX_AGENCIES = 5


def notice_text(raw: str) -> str:
    """The <pre> body as one line of plain text, page markers removed."""
    m = re.search(r"<pre>(.*)</pre>", raw, re.S)
    body = html.unescape(re.sub(r"<[^>]+>", "", m.group(1) if m else raw))
    body = re.sub(r"\[\[Page \d+\]\]", " ", body)
    return re.sub(r"\s+", " ", body).strip()


def _mdy(value: str) -> Optional[str]:
    """'12/7/2023' or '01/04/ 2027' -> ISO; None when it is not a calendar date."""
    mm, dd, yyyy = (int(x) for x in re.sub(r"\s+", "", value).split("/"))
    try:
        return datetime.date(yyyy, mm, dd).isoformat()
    except ValueError:
        return None


def parse_entry(chunk: str) -> Optional[dict]:
    """'Draft, USFWS, AK, Title, Comment Period Ends: 01/04/2027, Contact: ...' -> fields, or None."""
    parts = [p.strip() for p in chunk.split(",", MAX_AGENCIES + 2)]
    if len(parts) < 4:
        return None
    # One or more lead agencies come before the state: "Draft Supplement, FHWA, FTA, WA, Title, ...".
    at = next((i for i in range(2, min(len(parts) - 1, MAX_AGENCIES + 2)) if parts[i].upper() in STATE_CODES), 2)
    label, agencies, state = parts[0], parts[1:at], parts[at]
    agency = agencies[0]
    rest = ",".join(chunk.split(",", at + 1)[at + 1:]).strip()
    if not all(re.fullmatch(r"[A-Za-z][A-Za-z.&/ -]{0,40}", a) for a in agencies):
        return None
    period = PERIOD_RE.search(rest)
    contact = CONTACT_RE.search(rest)
    cut = min(x.start() for x in (period, contact) if x) if (period or contact) else None
    if cut is None:
        return None
    title = rest[:cut].strip().rstrip(",").strip()
    tail = rest[contact.end():] if contact else ""
    revision = REVISION_RE.search(tail)
    low = label.lower()
    kind = "draft" if "draft" in low else "final" if "final" in low else "other"
    comment_end = _mdy(period.group(2)) if period else None
    # A period-end date that did not read leaves its words in the title; the entry counts as unparsed instead.
    if (period and not comment_end) or PERIOD_WORDS_RE.search(title):
        return None
    if not title or not re.fullmatch(r"[A-Za-z][A-Za-z.&/ -]{0,40}", agency) or not re.fullmatch(r"[A-Za-z]{2,5}", state):
        return None
    return {
        "label": label,
        "kind": kind,
        "supplemental": "supplement" in low,
        "lead_agency": agency,
        **({"joint_agencies": agencies[1:]} if len(agencies) > 1 else {}),
        "state": state.upper(),
        "title": title,
        "comment_end": comment_end,
        "period_kind": period.group(1).lower() if period else None,
        "revision": revision.group(1).strip() if revision else None,
    }


def parse_weekly(raw: str) -> dict:
    """Split a weekly notice into filed entries and amended entries; count what did not parse."""
    text = notice_text(raw)
    amended_at = AMENDED_RE.search(text)
    out = {"filed": [], "amended": [], "unparsed": []}
    starts = list(ENTRY_RE.finditer(text))
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        chunk = text[m.end():end]
        stop = SECTION_END_RE.search(" " + chunk)
        if stop:
            chunk = chunk[: max(stop.start() - 1, 0)]
        entry = parse_entry(chunk.strip())
        if entry is None:
            out["unparsed"].append(f"EIS No. {m.group(1)}, {chunk.strip()[:160]}")
            continue
        entry["eis_number"] = m.group(1)
        section = "amended" if amended_at and m.start() > amended_at.start() else "filed"
        out[section].append(entry)
    return out


def normalize(raw: dict) -> dict:
    docs, hits, texts = raw["docs"], raw["hits"], raw["texts"]
    stats = Counter()
    notices = []
    for num in sorted(docs):
        doc = docs[num]
        kind = classify(doc)
        stats[f"classified {kind}"] += 1
        if kind == "unclassified":
            continue
        notices.append({
            "id": f"fr:{num}",
            "document_number": num,
            "document_type": kind,
            "title": re.sub(r"\s+", " ", doc.get("title") or "").strip(),
            "publish_date": doc.get("publication_date"),
            "agencies": [a.get("name") or a.get("raw_name") for a in doc.get("agencies") or []],
            "url": doc.get("html_url"),
            "comment_end": doc.get("comments_close_on"),
            "docket_ids": doc.get("docket_ids") or [],
            "searches": sorted(set(hits.get(num, []))),
        })

    filings: dict = {}
    events = []
    unparsed = []
    for num in sorted(texts, key=lambda n: (docs[n]["publication_date"], n)):
        date = docs[num]["publication_date"]
        parsed = parse_weekly(texts[num])
        total = len(parsed["filed"]) + len(parsed["amended"]) + len(parsed["unparsed"])
        stats["weekly entries"] += total
        unparsed += [f"{num}: {u}" for u in parsed["unparsed"]]
        for e in parsed["filed"]:
            eis = e["eis_number"]
            if eis in filings:
                stats["EIS numbers listed twice (kept first)"] += 1
                continue
            filings[eis] = {**e, "notice": num, "notice_date": date, "amendments": []}
            events.append({
                "id": f"fr:{num}:{eis}",
                "parent_process_id": f"eis:{eis}",
                "project_id": None,
                "type": f"{e['kind']}_eis" if e["kind"] != "other" else "eis_filing",
                "name": f"EPA notice of availability: {e['label']} EIS",
                "datetime": date,
                "comment_end": e["comment_end"],
                "source": NAME,
                "url": docs[num].get("html_url"),
            })
        for e in parsed["amended"]:
            eis = e["eis_number"]
            if eis not in filings:
                stats["amended EIS numbers filed before the window"] += 1
                filings[eis] = {**e, "notice": None, "notice_date": None, "amendments": [], "first_seen_in_amendment": True}
            filings[eis]["amendments"].append({"notice": num, "date": date, "comment_end": e["comment_end"], "revision": e["revision"]})
            if e["comment_end"]:
                filings[eis]["comment_end"] = e["comment_end"]
            stats["amended entries"] += 1
            events.append({
                "id": f"fr:{num}:{eis}:amended",
                "parent_process_id": f"eis:{eis}",
                "project_id": None,
                "type": "notice_amended",
                "name": e["revision"] or "EPA amended notice",
                "datetime": date,
                "comment_end": e["comment_end"],
                "source": NAME,
                "url": docs[num].get("html_url"),
            })
    stats["weekly entries unparsed"] = len(unparsed)
    if stats["weekly entries"] and len(unparsed) > 0.05 * stats["weekly entries"]:
        raise SourceError(f"fr_notices: {len(unparsed)} of {stats['weekly entries']} weekly entries did not parse; first: {unparsed[:3]}")

    processes = []
    for eis, f in sorted(filings.items()):
        processes.append({
            "id": f"eis:{eis}",
            "parent_project_id": None,
            "type": "seis" if f["supplemental"] else "eis",
            "type_label": f"{f['label']} EIS",
            "status": f["kind"],
            "lead_agency": f["lead_agency"],
            **({"joint_agencies": f["joint_agencies"]} if f.get("joint_agencies") else {}),
            "state": f["state"],
            "title": f["title"],
            "eis_number": eis,
            "comment_end": f["comment_end"],
            "notice": f["notice"],
            "notice_date": f["notice_date"],
            "amendments": f["amendments"],
            "source": NAME,
            **({"first_seen_in_amendment": True} if f.get("first_seen_in_amendment") else {}),
        })
    require_records(f"{NAME} notices", len(notices))
    require_records(f"{NAME} EIS filings", len(processes))
    as_of = max(d.get("publication_date") or "" for d in docs.values())
    return {
        "source": NAME,
        "as_of": as_of,
        "fetched_at": raw.get("fetched_at"),
        "examined": raw["examined"],
        "notices": notices,
        "processes": processes,
        "events": sorted(events, key=lambda e: (e["datetime"] or "", e["id"])),
        "unparsed": unparsed,
        "stats": dict(sorted(stats.items())),
    }
