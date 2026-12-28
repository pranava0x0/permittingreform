#!/usr/bin/env python3
"""Every project found with a federal nexus, in one list: data/nexus/projects.csv.

    python3 tools/nexus.py                 # make nexus: rebuild from the committed snapshot
    python3 tools/nexus.py --source blm    # make nexus SOURCE=blm REFRESH=1: read one source again
    python3 tools/nexus.py --refresh       # make nexus REFRESH=1: read every source again

A federal nexus here means a federal agency led, funded, permitted or hosted the project, shown by a record a
federal agency published. sources/nexus_fetch.py reads the records; this file dates them, joins the records of one
project and sorts each project against the day the law was signed. What the list leaves out, and why, is in
data/nexus/coverage.json.

Joining is strict, because a wrong join hides a project: the same review number, or the same title in the same
state with the same numbers in it. A project whose title changed between notices is listed twice.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import io
import json
import re
import sys
from pathlib import Path
from typing import Iterable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from project_clock import ENACTED, _usable  # noqa: E402  (one signing date for the site)
from project_list import OPEN_STATUSES, STATES  # noqa: E402
from sources import nexus_fetch  # noqa: E402
from sources.common import SourceError  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/nexus"
SOURCES = ("epa_eis", "blm", "doe", "corps", "federal_register", "council")
COLUMNS = ("id", "title", "agency", "states", "first", "last", "phase", "status", "plan", "sources", "records")
GAP_YEARS = 15  # same-title records further apart than this are listed as two projects
PHASES = {"after": "First record after signing", "across": "Open across signing", "before": "Last record before signing", "undated": "Start date not listed"}

BLM_OPEN = ("In Progress", "Planned", "Paused")

AGENCY = {  # the Federal Register's and EPA's names for one agency, by the name used here
    "Federal Energy Regulatory Commission": "FERC", "Nuclear Regulatory Commission": "NRC", "Land Management Bureau": "BLM",
    "Bureau of Land Management": "BLM", "Fish and Wildlife Service": "Fish and Wildlife Service", "National Park Service": "National Park Service",
    "Federal Highway Administration": "FHWA", "Engineers Corps": "Army Corps", "U.S. Army Corps of Engineers": "Army Corps",
    "US Army Corps of Engineers - Regulatory": "Army Corps", "US Army Corps of Engineers - Civil Works": "Army Corps",
    "Energy Department": "DOE", "Department of Energy": "DOE", "Navy Department": "Navy", "United States Navy": "Navy",
    "Forest Service": "Forest Service", "US Forest Service": "Forest Service", "Federal Aviation Administration": "FAA", "Army Department": "Army",
    "United States Army": "Army", "Department of the Army": "Army", "Environmental Protection Agency": "EPA", "National Oceanic and Atmospheric Administration": "NOAA",
    "Indian Affairs Bureau": "Bureau of Indian Affairs", "Air Force Department": "Air Force", "United States Air Force": "Air Force",
    "Federal Transit Administration": "FTA", "General Services Administration": "GSA", "Rural Utilities Service": "Rural Utilities Service",
    "Reclamation Bureau": "Bureau of Reclamation", "Natural Resources Conservation Service": "NRCS", "Natural Resource Conservation Service": "NRCS",
    "Ocean Energy Management Bureau": "BOEM", "Bureau of Ocean Energy Management": "BOEM", "Federal Railroad Administration": "FRA",
    "Minerals Management Service": "Minerals Management Service", "Coast Guard": "Coast Guard", "United States Coast Guard": "Coast Guard", "US Coast Guard": "Coast Guard",
    "National Nuclear Security Administration": "NNSA", "Western Area Power Administration": "WAPA", "Bonneville Power Administration": "BPA",
    "Housing and Urban Development Department": "HUD", "Department of Housing and Urban Development": "HUD", "Maritime Administration": "MARAD",
    "Transportation Department": "DOT", "Department of Transportation": "DOT", "Interior Department": "Interior", "Department of the Interior": "Interior",
    "Defense Department": "Defense", "Department of Defense": "Defense", "Agriculture Department": "USDA", "Department of Agriculture": "USDA",
    "Commerce Department": "Commerce", "Homeland Security Department": "DHS", "Department of Homeland Security": "DHS", "State Department": "State Department",
    "Veterans Affairs Department": "VA", "Department of Veteran Affairs": "VA", "Justice Department": "Justice", "Tennessee Valley Authority": "TVA",
    "National Aeronautics and Space Administration": "NASA", "National Marine Fisheries Service": "NOAA", "Animal and Plant Health Inspection Service": "APHIS",
    "United States Marine Corps": "Marine Corps", "Surface Transportation Board": "STB", "California Department of Transportation": "California (Caltrans)",
    "Office of Surface Mining Reclamation and Enforcement": "Office of Surface Mining", "Surface Mining Reclamation and Enforcement Office": "Office of Surface Mining",
    "U.S. Coast Guard": "Coast Guard", "Prisons Bureau": "Bureau of Prisons", "Department of State": "State Department", "Department of Commerce": "Commerce",
    "Department of Justice": "Justice", "National Institute of Health": "National Institutes of Health", "The Presidio Trust": "Presidio Trust",
    "International Boundary and Water Commission, United States and Mexico": "International Boundary and Water Commission", "FWS": "Fish and Wildlife Service",
    "FHW": "FHWA", "United States Postal Service": "Postal Service", "Marine Minerals Administration": "Marine Minerals Administration", "Department of War": "Defense",
    "Utah Department of Transportation": "Utah", "Housing and Urban Development": "HUD", "Community Development Block Grant": "HUD", "Department of Health and Human Services": "HHS",
    "Health and Human Services Department": "HHS", "Safety and Environmental Enforcement Bureau": "BSEE", "Geological Survey": "USGS", "Labor Department": "Labor",
    "Community Planning and Development/Community Development Fund": "HUD", "Office of New Reactors": "NRC",
    "Office of Electricity Delivery and Energy Reliability": "DOE", "Office of Energy Dominance Financing": "DOE", "Energy Efficiency and Renewable Energy Office": "DOE",
    "CalTrans": "California (Caltrans)", "High Speed Rail": "California High-Speed Rail Authority", "Texas Department of Transportation": "Texas",
    "WAP": "WAPA", "BOR": "Bureau of Reclamation", "USAF": "Air Force", "UCG": "Coast Guard", "NNS": "NNSA", "ARD": "Forest Service", "NGB": "National Guard Bureau",
    "NIG": "National Indian Gaming Commission", "BOEMRE": "BOEM", "Ocean Energy Management, Regulation, and Enforcement Bureau": "BOEM",
    "Agriculture Research Service": "Agricultural Research Service", "Office of Community Viability": "HUD", "Treasury Department": "Treasury",
    "Department of Treasury": "Treasury", "National Park Service, Northeast Region": "National Park Service", "Nuclear Regualtory Commission": "NRC",
    "International Boundary and Water Commission": "International Boundary and Water Commission", "International Boundary and Water Commission, United States and Mexico, and United States Section": "International Boundary and Water Commission",
    "Research and Special Programs Administration (RSPA), DOT": "Research and Special Programs Administration", "National Park Service, Interior": "National Park Service",
    "Florida Department of Transportation": "Florida", "Connecticut Department of Housing": "Connecticut",
}
AGENCY_FOLD = {k.lower(): v for k, v in AGENCY.items()}
NOT_AGENCY = re.compile(r"\b(availability|notice|environmental assessment|impacts?|grazing)\b|^DEPART$", re.I)  # a title the Federal Register's old records hold as an agency

e_words = re.compile(r"[a-z0-9]+")
STOP = set("a an and the of for to in on at by with from or its re proposed planned project projects program study environmental impact statement "
           "statements report eis eir ea deis feis seis dseis fseis draft final supplemental supplement revised amended assessment notice availability intent "
           "prepare record decision rod finding no significant fonsi county counties city state states united".split())
STATE_NAME = {v.lower(): k for k, v in STATES.items()}
# "Colorado River", "Washington Street" and "Indiana County" are not the state.
STATE_RE = re.compile(r"\b(?<!george )(?<!fort )(?<!lake )(?<!mount )(" + "|".join(sorted(map(re.escape, STATE_NAME), key=len, reverse=True))
                      + r")\b(?! (?:river|county|street|st|avenue|ave|blvd|boulevard|hwy|highway|parish|township|bridge|basin|plateau|creek|canyon)\b)", re.I)
CODE_RE = re.compile(r"(?:,|\band\b|\s-)\s+(" + "|".join(STATES) + r")\b(?=[\s,;.)&]|$)")
PLAN = re.compile(r"\b(certificate program|management plan|resource plan|forest plan|land use plan|conservation plan|general plan|programmatic|program|rulemaking|rule|regulations?|"
                  r"standards?|fishery|fisheries|quota|policy|amendment \d+|leasing program|plan amendment|plan revision|master plan|wilderness)\b", re.I)


def tokens(title: str) -> tuple:
    """The words that identify a project, in order, without review boilerplate, places or repeats."""
    text = STATE_RE.sub(" ", title.replace("&", " and "))
    text = CODE_RE.sub(" ", text)
    return tuple(dict.fromkeys(w for w in e_words.findall(text.lower()) if w not in STOP))


def states_in(title: str) -> tuple:
    found = {STATE_NAME[m.lower()] for m in STATE_RE.findall(title)} | set(CODE_RE.findall(title))
    if re.search(r"washington,? d\.?c\b", title, re.I):
        found = (found - {"WA"}) | {"DC"}
    return tuple(sorted(found))


def agency_name(name: str) -> str:
    name = re.sub(r"(?:\ufffd|\\)\d+", "", name).strip(" .,")
    return AGENCY_FOLD.get(name.lower(), name)


def agency_of(names: Iterable) -> str:
    """The most specific agency named first: the Federal Register lists a department, then its bureau."""
    names = [n for n in names if n and not NOT_AGENCY.search(n)]
    if not names:
        return "Not listed"
    if len(names) > 1 and names[0].endswith("Department") and names[1] != "Office of the Secretary":
        return agency_name(names[1])
    return agency_name(names[0])


def iso(us: Optional[str]) -> Optional[str]:
    m = re.match(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})", us or "")
    return f"{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}" if m else None


def rec(source: str, rid: str, title: str, agency: str, states: Iterable, kind: str, first: Optional[str], last: Optional[str],
        status: Optional[str], url: str, keys: Iterable = ()) -> dict:
    """One federal record. first and last are ISO dates, or a bare year where the source gives only that.
    status is open, closed or None when the record does not say."""
    return {"source": source, "id": rid, "title": nexus_fetch.clean(title), "agency": agency, "states": tuple(s for s in states if s in STATES),
            "kind": kind, "first": first, "last": last, "status": status, "url": url, "keys": {f"{source}:{rid}", *keys}}


# --- one function per source: raw rows to records -------------------------------------

def from_dashboard(src: Path) -> tuple:
    def rows(name: str) -> list:
        return json.loads((src / name).read_text(encoding="utf-8"))["records"]
    as_of = json.loads((src / "summary.json").read_text(encoding="utf-8"))["as_of"]["dashboard"]
    dates = collections.defaultdict(list)
    for ev in rows("events.json"):
        d = ev.get("datetime")
        if d and _usable(ev, "datetime") and d <= as_of:
            dates[ev["project_id"]].append(d)
    kinds = collections.defaultdict(set)
    for pr in rows("processes.json"):
        kinds[pr["parent_project_id"]].add(pr["type"])
    out = []
    for p in rows("projects.json"):
        ds = sorted(dates[p["id"]])
        kind = p["category"].replace(" Projects", "") if p["category"].startswith("FAST-41") else "EIS" if kinds[p["id"]] & {"eis", "seis"} else "EA" if "ea" in kinds[p["id"]] else "Review"
        agency = AGENCY.get(p["lead_bureau"]) or AGENCY.get(p["lead_agency"]) or p["lead_bureau"] or p["lead_agency"]
        keys = {"corps:" + c for c in p["source_ids"].get("corps_file", [])} | {"slug:" + p["url"].rstrip("/").rsplit("/", 1)[1]}
        out.append(rec("dashboard", p["id"].split(":")[1], p["title"], agency, [p.get("state")], kind, ds[0] if ds else None, ds[-1] if ds else None,
                       "open" if p["current_status"] in OPEN_STATUSES else "closed", p["url"], keys))
    return out, as_of


UNIQUE_ID = re.compile(r"\b((?:EISX|SEIS|PEIS|EAXX)-\d{3}-[A-Z0-9-]*\d{8,})\b")  # the government-wide review number, in use since 2024


def from_epa(rows: list) -> list:
    out = []
    for r in rows:
        day = iso(r["Federal Register Date"])
        doc = r["Document"]
        number = (r["Unique Identification Number"] or "").strip()
        keys = {"blm:" + number} if number.startswith("DOI-BLM-") else {"uin:" + m for m in UNIQUE_ID.findall(number)}
        states = [r["State"]] if r["State"] in STATES else states_in(r["Title"])
        out.append(rec("epa_eis", r["CEQ Number"], r["Title"], agency_of([r["Lead Agency"]]), states, doc + " EIS", day, day, None, nexus_fetch.EPA, keys))
    return out


def fiscal_year(number: str) -> Optional[str]:
    m = re.search(r"-((?:19|20)\d\d)-\d{4}-", number)
    return m.group(1) if m else None


def from_blm(raw: dict, read_on: str) -> tuple:
    decided = {d["projectID"]: d["decisionDate"][:10] for d in raw["decisions"]}
    left = raw["left_out"]
    out, skipped = [], collections.Counter({"grazing, rangeland, wild horse, recreation or fossil permits": left["upkeep"], "titles that may name a private person": left["person"]})
    for r in raw["rows"]:
        number, title = r["nepanumber"], nexus_fetch.clean(r["projectname"])
        if not title or re.fullmatch(r"(?i)test\b.*|.*\btesting", title):
            skipped["test or blank entries"] += 1
            continue
        facts = raw["facts"].get(r["projectid"], {})
        year = fiscal_year(number)
        # Fiscal year 2027 began October 1, 2026, so its number alone does not say which side of signing a review began.
        # An earlier number was given out before signing, whatever start date the page prints.
        numbered = year if year and year <= ENACTED[:4] else None
        start = iso(facts.get("Start Date"))
        first = start if start and not (numbered and start >= ENACTED) else numbered
        ends = [d for d in (iso(facts.get(k)) for k in ("NEPA Completion Date", "Decision Date", "ROD Date", "FONSI Date")) if d and d <= read_on]  # a later date is planned
        last = max(ends + [d for d in [decided.get(r["projectid"])] if d], default=None) or first
        m = re.match(r"DOI-BLM-([A-Z]{2,4})-", number)
        states = {"ORWA": ["OR", "WA"]}.get(m.group(1), [m.group(1)]) if m else []
        status = "open" if r["nepastatus"].startswith(BLM_OPEN) else "closed" if r["nepastatus"] else None
        out.append(rec("blm", number, title, "BLM", states, "EIS" if "EIS" in r["type"] else "EA", first, last, status,
                       f"https://eplanning.blm.gov/Project-Home/?id={r['projectid']}"))
    return out, skipped


def from_doe(rows: list) -> list:
    out = []
    for r in rows:
        number = r["number"].replace("DOE/", "")
        year = r["year"] if re.fullmatch(r"(19|20)\d\d", r["year"] or "") else None
        base = re.match(r"E(?:IS|A)-\d+", number)
        out.append(rec("doe", number, r["title"], AGENCY.get(r["office"], "DOE" if r["office"] not in ("BPA", "WAPA", "NNSA", "FERC") else r["office"]),
                       states_in(r["title"]), r["kind"], year, year, "closed" if r["status"] in ("Completed", "Cancelled", "Canceled", "Terminated") else "open" if r["status"] else None,
                       r["url"].replace("//energy.gov/", "//www.energy.gov/"), {"doe:" + base.group(0)} if base else ()))
    return out


def from_corps(raw: dict) -> list:
    out = []
    for r in raw["rows"]:
        first = iso(r.get("pnDate")) or iso(r.get("dateNoiPublishedInFr"))
        done = r.get("pendingOrFinal") == "Final"
        # The posting date bounds the decision; many carry January 14, 2025, the day the page opened.
        last = iso(r.get("finalEaPublicationDate")) if done else None
        out.append(rec("corps", r["identifier"], r["projectName"], "Army Corps", states_in(r["projectName"]), "EIS" if r["vtype"] == "nepa_eis" else "EA",
                       first, last or first, "closed" if done else "open", "https://permits.ops.usace.army.mil/orm-public"))
    return out


COMPANY = re.compile(r"\b(LLC|L\.L\.C|Inc|Corp\w*|Company|Co|L\.?P|Authority|District|Cooperative|Association|Associates|University|City|Department|PacifiCorp)\b\.?")
NOT_PROJECT = re.compile(r"^environmental (impact )?statements?(;| and regulations)|guidance|information collection|comment request|proposed collection|"
                         r"weekly receipt|implementing procedures|categorical exclusion|advisory (committee|council|board)|NEPA (implementing )?(procedures|regulations)|"
                         r"environmental review (procedures|toolkit)|petition for rulemaking|sunshine act|biweekly notice", re.I)
SUBJECT = re.compile(r"\b(?:for|on|of|regarding|concerning) (?:the |a |an )?(?:proposed |planned )?(.{6,}?)(?:,? (?:and|;) (?:request|notice|announcement|opportunity|public|receipt|scoping)\b.*|; .*)?$", re.I)


# "Environmental Impact Statement: Los Angeles County, California" heads a notice for any road in the county.
PLACE_ONLY = re.compile(r"^(?:(?:draft|final|supplemental|supplement to the|tier \w+|notice of intent to prepare an?|rescind\w*|withdrawal of|corrected?)\W+)*"
                        r"(?:environmental impact (?:statements?|study)|environmental (?:assessment|review))\W+(?:(?:for|in|on|the)\W+)*[\w .,'&/()-]*?"
                        r"\b(?:count(?:y|ies)|parish(?:es)?|boroughs?|cit(?:y|ies)|metropolitan area|municipalit(?:y|ies))\b[\w ,.]*$", re.I)
NAMED_WORK = re.compile(r"\d|\b(?:project|bridge|highway|road|route|corridor|freeway|expressway|bypass|parkway|interchange|tunnel|rail|transit|airport|tollway|"
                        r"turnpike|connector|extension|crossing|beltway|loop|port|mine|dam|pipeline|line|plan|center|facility|station)\b", re.I)
STAGE = set("""notice notices scoping meeting meetings comment comments solicit soliciting solicitation written paper applicant prepared public period extension extended
           extend hearing hearings terms conditions preliminary site visit document documents workshop schedule procedural request requests additional time correction
           reopening application applications announcement open house sessions session information adequacy cancellation cancelled rescind withdrawal terminate termination
           conduct process hold regarding concerning about new updated upcoming opportunity prior technical conference staff filing filings license licensing""".split())  # the stage of a review, not its subject


def names_work(title: str) -> bool:
    """Whether a title says which project it is about, and not only where or at what stage."""
    return bool(set(tokens(title)) - STAGE) and (not PLACE_ONLY.search(title) or bool(NAMED_WORK.search(title)))


def fr_subject(title: str) -> tuple:
    """(the project's name inside a notice title, whether the title names a project).

    'X Pipeline, LLC; Notice of Intent To Prepare an Environmental Assessment for the Proposed Y Project and Request
    for Comments' gives 'Y Project'. 'X, LLC; Notice of Availability of Environmental Assessment' names only the
    applicant, so the title stays whole and the notice is not joined to X's other notices."""
    parts = [p.strip() for p in title.split(";") if p.strip()]
    review = [p for p in parts if nexus_fetch.REVIEW.search(p) or re.match(r"(?i)(amended )?notice\b", p)]
    for p in review:
        tail = re.split(r"(?i)environmental impact (?:statement|report)s?(?: \([^)]*\))?|environmental assessments?(?: \([^)]*\))?|"
                        r"no significant impact(?: \([^)]*\))?|records? of decision(?: \([^)]*\))?|environmental review", p)[-1]
        m = SUBJECT.search(" " + tail.strip())
        if m and len(tokens(m.group(1))) >= 2:
            return m.group(1).strip(" ,."), True
    rest = [p for p in parts if p not in review and tokens(p)]
    if len(rest) > 1:  # "Company; Plant, Unit 2; Environmental Assessment"
        return ", ".join(rest), False
    return title, not rest or not COMPANY.search(rest[0])


FERC_CASE = re.compile(r"\b(?:((?:CP|PF)\d\d-\d+)-\d{3}|(\d{3,5}-\d{3}))\b")  # a pipeline case, or a hydropower project and its proceeding
ACTION_DOCKET = re.compile(r"\b(?:NRC|APHIS|BOEM|USCG|NRCS|FHWA|FAA|FRA|FTA|MARAD|FWS-R\d-[A-Z]{1,3})-(?:19|20)\d\d-\d{4,5}\b")
BLM_CASE = re.compile(r"\b(NVN|WYW|AZA|CACA|IDI|UTU|COC|NMNM|OROR|MTM)[- ]?0*(\d{4,6})\b")


def docket_keys(row: dict) -> set:
    """The docket numbers printed on a notice that belong to one proceeding. An NRC reactor docket (50-331) is left
    out: it stays with the plant for life, across every review."""
    text = " ".join(row.get("docket_ids") or [])
    keys = {"docket:" + m for m in ACTION_DOCKET.findall(text)} | {"uin:" + m for m in UNIQUE_ID.findall(text + " " + row["title"])} | {"case:" + a + b for a, b in BLM_CASE.findall(text)}
    if "Federal Energy Regulatory Commission" in row["agency_names"]:
        keys |= {"ferc:" + (a or b) for a, b in FERC_CASE.findall(text)}
    return keys


def from_fr(raw: dict) -> tuple:
    out, skipped = [], 0
    for r in raw["rows"]:
        title = nexus_fetch.clean(r["title"])
        if NOT_PROJECT.search(title):
            skipped += 1
            continue
        kind = ("Decision notice" if re.search(r"record of decision|\bROD\b|no significant impact|\bFO?NSI\b", title, re.I)
                else "EIS notice" if re.search(r"impact statement|\bEIS\b", title, re.I) else "EA notice")
        if kind != "Decision notice" and re.search(r"\bfinal (?:supplement\w* )?(?:environmental|EIS|EA)\b", title, re.I) and not re.search(r"\bintent\b", title, re.I):
            kind = "Final " + kind
        doe = {"doe:" + m.replace(" ", "-").upper() for m in re.findall(r"\bE(?:IS|A)-\d{4}\b", title)}
        day = r["publication_date"]
        name, joins = fr_subject(title)
        joins = joins and names_work(name)
        out.append(rec("federal_register", r["document_number"], name, agency_of(r["agency_names"]), states_in(title), kind, day, day, None,
                       "https://www.federalregister.gov/d/" + r["document_number"], doe | docket_keys(r)) | {"by_title": joins})
    return out, skipped


MONTH = "January February March April May June July August September October November December".split()
DATE_RE = re.compile(r"\b(" + "|".join(MONTH) + r")\.? (\d{1,2}), (20\d\d)")


def from_council(raw: dict, slugs: dict) -> tuple:
    """Permitting Council releases, tied to a project by the Dashboard link in the release. A link to a project the
    Dashboard no longer lists becomes a record of its own, so the project is not lost."""
    out, matched = [], 0
    for url, page in raw["releases"].items():
        m = DATE_RE.findall(page["text"])
        if not m or not page["links"]:
            continue
        mon, d, y = m[-1]  # the page prints its posting date last
        day = f"{y}-{MONTH.index(mon) + 1:02d}-{int(d):02d}"
        for link, name in page["links"]:
            slug = link.rstrip("/").rsplit("/", 1)[1]
            hit = slugs.get(slug) or slugs.get(re.sub(r"-project$", "", slug)) or slugs.get(slug + "-project")
            matched += bool(hit)
            out.append({**rec("council", url.rsplit("/", 1)[1] + "#" + slug, slug.replace("-", " ").title(),
                              "Permitting Council", (), "Permitting Council release", day, day, None, url, {"slug:" + (hit or slug)}), "headline": page["title"]})
    return out, matched


# --- joining ---------------------------------------------------------------------------

class Joiner:
    def __init__(self, n: int):
        self.up = list(range(n))

    def find(self, i: int) -> int:
        while self.up[i] != i:
            self.up[i] = self.up[self.up[i]]
            i = self.up[i]
        return i

    def join(self, a: int, b: int) -> None:
        a, b = self.find(a), self.find(b)
        self.up[max(a, b)] = min(a, b)


def year(d: Optional[str]) -> Optional[int]:
    return int(d[:4]) if d else None


def join_records(recs: list, by_hand: Iterable = ()) -> list:
    """Groups of record indexes, one group a project. by_hand holds the groups of data/nexus/same_project.json."""
    j = Joiner(len(recs))
    seen: dict = {}
    for i, r in enumerate(recs):
        for k in r["keys"]:
            j.join(seen.setdefault(k, i), i)
    for group in by_hand:
        missing = [k for k in group["records"] if k not in seen]
        if missing:
            raise ValueError(f"same_project.json names records that no source holds: {missing}")
        for k in group["records"][1:]:
            j.join(seen[group["records"][0]], seen[k])
    by_title = collections.defaultdict(list)
    for i, r in enumerate(recs):
        t = tokens(r["title"])
        if len(t) >= 2 and r["source"] != "council" and r.get("by_title", True):
            by_title[tuple(sorted(t))].append(i)
    for key, idx in by_title.items():
        if len(idx) < 2:
            continue
        # A BLM or Corps office reuses a plain name ("Well Pad Expansion"): two of its own reviews are never joined by name.
        repeat = {s for s, n in collections.Counter(recs[i]["source"] for i in idx).items() if n > 1 and s in ("blm", "corps", "dashboard")}
        idx = [i for i in idx if recs[i]["source"] not in repeat]
        places = {recs[i]["states"] for i in idx if recs[i]["states"]}
        for place in places or {()}:
            # A record with no state joins only when the title is used in one place, and a two-word name needs a state.
            group = [i for i in idx if recs[i]["states"] == place or (not recs[i]["states"] and len(places) <= 1 and len(key) > 2)]
            if not place and len(key) < 3:
                continue
            group.sort(key=lambda i: recs[i]["first"] or "")
            for a, b in zip(group, group[1:]):
                ya, yb = year(recs[a]["last"]), year(recs[b]["first"])
                if ya is None or yb is None or yb - ya <= GAP_YEARS:
                    j.join(a, b)
    groups = collections.defaultdict(list)
    for i in range(len(recs)):
        groups[j.find(i)].append(i)
    return list(groups.values())


URL_START = {"dashboard": "https://www.permits.performance.gov/permitting-project/", "blm": "https://eplanning.blm.gov/Project-Home/?id=",
             "doe": "https://www.energy.gov/", "council": "https://www.permitting.gov/newsroom/", "federal_register": "https://www.federalregister.gov/d/",
             "epa_eis": nexus_fetch.EPA, "corps": "https://permits.ops.usace.army.mil/orm-public"}  # EPA and the Corps have no page for one record
TITLE_ORDER = ("dashboard", "blm", "epa_eis", "doe", "corps", "federal_register", "council")


def phase(first: Optional[str], last: Optional[str], status: Optional[str], signed: str = ENACTED) -> str:
    """Where the project's federal records fall against the day the law was signed."""
    if not first:
        return "undated"
    if first >= signed:
        return "after"
    if status == "open" or (last and len(last) == 10 and last >= signed):
        return "across"
    return "before"


def short_url(r: dict) -> str:
    """The part of a record's address that its source and number do not already give. site/federal.js puts it back."""
    if r["source"] in ("epa_eis", "corps", "federal_register"):
        return ""
    return r["url"].removeprefix(URL_START[r["source"]])


def project(recs: list) -> dict:
    # The best source's name for it; among notices, one that names the project ahead of one that names only the applicant.
    lead = min(recs, key=lambda r: (TITLE_ORDER.index(r["source"]), not r.get("by_title", True), bool(re.search(r"\bnotice\b|^(?:availab|record of)", r["title"], re.I)),
                                    -(year(r["last"]) or 0), r["id"]))
    named = [r for r in recs if r["agency"] not in ("Permitting Council", "Not listed")]
    firsts = [r["first"] for r in recs if r["first"] and r["source"] != "council"] or [r["first"] for r in recs if r["first"]]
    lasts = [r["last"] for r in recs if r["last"]]
    says = [r["status"] for r in sorted(recs, key=lambda r: TITLE_ORDER.index(r["source"])) if r["status"]]
    status = says[0] if says else None
    first, last = min(firsts, default=None), max(lasts + firsts, default=None)
    final = any("Final" in r["kind"] or r["kind"] == "Decision notice" for r in recs)
    return {"id": lead["source"] + ":" + lead["id"], "title": lead["title"], "agency": (min(named, key=lambda r: TITLE_ORDER.index(r["source"])) if named else lead)["agency"],
            "states": sorted({s for r in recs for s in r["states"]}), "first": first, "last": last, "status": status or ("final" if final else "unknown"),
            "phase": phase(first, last, status), "plan": bool(PLAN.search(lead["title"])),
            "sources": sorted({r["source"] for r in recs}, key=TITLE_ORDER.index),
            "records": [[r["source"], r["id"], r["kind"], r["first"] or r["last"] or "", short_url(r)] + ([r["headline"]] if r.get("headline") else [])
                        for r in sorted(recs, key=lambda r: (r["first"] or "", r["source"], r["id"]))]}


def merge(recs: list, by_hand: Iterable = ()) -> list:
    out = [project([recs[i] for i in g]) for g in join_records(recs, by_hand)]
    out.sort(key=lambda p: p["title"].lower())
    out.sort(key=lambda p: p["last"] or "", reverse=True)
    return out


# --- run -------------------------------------------------------------------------------

def collect(*, source: Optional[str] = None, refresh: bool = False, last_year: Optional[int] = None, raw_root: Optional[Path] = None,
            dashboard: Optional[Path] = None) -> tuple:
    """(records, facts about the reading, fetchers)."""
    dash, as_of = from_dashboard(dashboard or ROOT / "data/projects")
    last_year = last_year or int(as_of[:4])
    raw, fetchers = {}, []
    for name in SOURCES:
        live = refresh and source in (None, name)
        raw[name], f = nexus_fetch.fetch(name, last_year, offline=not live, refresh=live, root=raw_root)
        fetchers.append(f)
    read = {f.source: max(f.fetched_at(u) for u in f.used)[:10] for f in fetchers}
    blm, blm_skipped = from_blm(raw["blm"], read["blm"])
    fr, fr_skipped = from_fr(raw["federal_register"])
    slugs = {k[5:]: k[5:] for r in dash for k in r["keys"] if k.startswith("slug:")}
    council, matched = from_council(raw["council"], slugs)
    parts = {"dashboard": dash, "epa_eis": from_epa(raw["epa_eis"]), "blm": blm, "doe": from_doe(raw["doe"]), "corps": from_corps(raw["corps"]),
             "federal_register": fr, "council": council}
    facts = {"as_of": {"dashboard": as_of, **read},
             "records": {k: len(v) for k, v in parts.items()}, "first year": {k: min(r["first"] for r in v if r["first"])[:4] for k, v in parts.items()},
             "left_out": {"blm": {**blm_skipped, "categorical exclusions": raw["blm"]["counts"]["CE"], "determinations that an earlier review is adequate": raw["blm"]["counts"]["DNA"]},
                          "corps": {"rows that may name a private applicant": raw["corps"]["left_out"]},
                          "federal_register": {"titles that may name a private person": raw["federal_register"]["left_out"], "rules, guidance and other notices": fr_skipped,
                                               "documents read whose title names no review": raw["federal_register"]["read"] - len(raw["federal_register"]["rows"]) - raw["federal_register"]["left_out"]}},
             "council releases": len(raw["council"]["releases"]), "council links on the Dashboard": matched}
    return [r for v in parts.values() for r in v], facts, fetchers


def summarize(projects: list, facts: dict) -> dict:
    count = lambda key: dict(sorted(collections.Counter(p[key] for p in projects).items()))  # noqa: E731
    return {**facts, "signed": ENACTED, "projects": len(projects), "by phase": count("phase"), "by status": count("status"),
            "plans and programs": sum(p["plan"] for p in projects), "joined from two or more sources": sum(len(p["sources"]) > 1 for p in projects)}


def pack(projects: list) -> str:
    """projects.csv: one row a project, its records in the last column as JSON lists of source, number, kind, date, address and headline."""
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(COLUMNS)
    for p in projects:
        w.writerow([p["id"], p["title"], p["agency"], " ".join(p["states"]), p["first"] or "", p["last"] or "", p["phase"], p["status"], "yes" if p["plan"] else "",
                    " ".join(p["sources"]), json.dumps(p["records"], ensure_ascii=False, separators=(",", ":"))])
    return out.getvalue()


def read(path: Optional[Path] = None) -> list:
    """The projects in projects.csv, as merge() made them."""
    path = path or OUT / "projects.csv"
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise SourceError(f"{path.name} holds no project")
    return [{**r, "states": r["states"].split(), "sources": r["sources"].split(), "first": r["first"] or None, "last": r["last"] or None,
             "plan": r["plan"] == "yes", "records": json.loads(r["records"])} for r in rows]


def write(projects: list, summary: dict, out: Optional[Path] = None) -> None:
    out = out or OUT
    out.mkdir(parents=True, exist_ok=True)
    (out / "projects.csv").write_text(pack(projects), encoding="utf-8")
    (out / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def main(argv: Optional[list] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--source", choices=SOURCES, help="with --refresh, read only this source again")
    ap.add_argument("--refresh", action="store_true", help="read the sources again instead of the snapshot")
    args = ap.parse_args(argv)
    if args.source and not args.refresh:
        ap.error("--source needs --refresh; without it every source is read from the snapshot")
    try:
        recs, facts, fetchers = collect(source=args.source, refresh=args.refresh, last_year=dt.date.today().year if args.refresh else None)
    except SourceError as exc:
        print(f"nexus: FAILED: {exc}", file=sys.stderr)
        return 1
    projects = merge(recs, json.loads((OUT / "same_project.json").read_text(encoding="utf-8"))["groups"])
    summary = summarize(projects, facts)
    write(projects, summary)
    for f in fetchers:
        if f.fetched:
            f.save()
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
