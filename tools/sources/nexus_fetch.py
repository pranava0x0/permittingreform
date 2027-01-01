"""Raw reads for the federal-nexus project list: one function per source, each returning parsed rows.

Every response is stored gzipped under data/nexus/raw/<source>/ by sources.common.Snapshot, so a
checkout rebuilds data/nexus/ with no network. Two sources need more than a GET:

- EPA's EIS database is a form: an opener loads the form, posts the date window and follows the CSV link.
- BLM's register takes its query in the URL and answers a POST.

Nothing that names a private person is meant to be stored. BLM's project pages list a staff contact, Army Corps
rows name each applicant and some Federal Register titles name a homeowner, so those openers keep only what the
list uses and count what they left out.
"""
from __future__ import annotations

import collections
import csv
import html
import http.cookiejar
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Optional

from sources.common import Fetcher, SourceError, build_url, require_records

UA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json, text/csv, text/html, */*"}
TIMEOUT = 120
RAW = Path(__file__).resolve().parent.parent.parent / "data/nexus/raw"


def send(url: str, data: Optional[bytes] = None, opener=None) -> tuple:
    """(status, content type, body) for a GET, or a POST when data is given."""
    req = urllib.request.Request(url, data=data, headers=UA)
    try:
        with (opener.open if opener else urllib.request.urlopen)(req, timeout=TIMEOUT) as r:
            return r.status, r.headers.get("Content-Type"), r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, None, exc.read() or b""


def text_of(page: str) -> str:
    """Visible text with one | between elements."""
    page = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S)
    flat = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "|", page)))
    return re.sub(r"(\s*\|\s*)+", "|", flat)


def clean(value: object) -> str:
    return re.sub(r"\s+", " ", html.unescape(str(value or ""))).strip()


# --- EPA EIS database ---------------------------------------------------------------

EPA = "https://cdxapps.epa.gov/cdx-enepa-II/public/action/eis/search"
EPA_FIRST = 1987
EPA_CAP = 500  # the search returns at most this many rows and does not say it stopped


def epa_url(start: str, end: str) -> str:
    return build_url(EPA + "/search", [("startFRDate", start), ("endFRDate", end)])


def _epa_open(url: str) -> tuple:
    want = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
    session = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    status, ctype, body = send(EPA, opener=session)
    if status != 200:
        return status, ctype, body
    page = body.decode("latin-1")
    form = page[page.index('id="searchForm"'):]
    fields = [(n, html.unescape(v)) for n, v in re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', form)]
    fields += [("searchCriteria." + k, v) for k, v in want.items()] + [("searchRecords", "Search")]
    status, ctype, body = send(EPA + "/search", urllib.parse.urlencode(fields).encode(), session)
    if status != 200:
        return status, ctype, body
    page = body.decode("latin-1")
    link = re.search(r'<a href="([^"]*)">CSV', page)
    if not link:
        raise SourceError(f"epa_eis: no CSV link for {want}")
    return send(urllib.parse.urljoin(EPA + "/search", html.unescape(link.group(1))), opener=session)


def _epa_rows(body: bytes) -> list:
    return list(csv.DictReader(io.StringIO(body.decode("latin-1"))))


def _epa_check(body: bytes, ctype: Optional[str]) -> None:
    if not body.startswith(b"Title,CEQ Number,"):
        raise SourceError(f"epa_eis: not the CSV export: {body[:120]!r}")
    if len(_epa_rows(body)) >= EPA_CAP:
        raise SourceError(f"epa_eis: a window reached the {EPA_CAP}-row cap; use a shorter one")


def epa_eis(f: Fetcher, last_year: int) -> list:
    rows = []
    for year in range(EPA_FIRST, last_year + 1):
        for a, b in (("01/01", "06/30"), ("07/01", "12/31")):
            rows += _epa_rows(f.get(epa_url(f"{a}/{year}", f"{b}/{year}"), _epa_check))
    return rows


# --- BLM National NEPA Register -----------------------------------------------------

BLM = "https://eplanning.blm.gov/"
BLM_TYPES = {"758590000": "CE", "758590001": "DNA", "758590002": "EA", "758590003": "EIS", "758590005": "RMP - EIS",
             "758590006": "RMP Amendment - EA", "758590007": "RMP Amendment - EIS", "758590008": "RMP Revision - EIS"}
BLM_COUNT_ONLY = ("758590000", "758590001")  # categorical exclusions and adequacy determinations: counted, not listed
BLM_FACTS = ("NEPA Number", "NEPA Status", "Program", "Start Date", "NEPA Completion Date", "Decision Date", "ROD Date", "FONSI Date")


# BLM programs that are upkeep of public land and its permits (grazing, herds, outings, digs), not projects.
# Many of these are permits held by one rancher or outfitter.
BLM_SKIP = ("Livestock Grazing", "Rangeland Management", "Wild Horses and Burros", "Recreation and Visitor Services", "Paleontology")
FIRST_NAMES = frozenset("""
    aaron adam alan albert alex alice allen amanda amy andrea andrew andy angela ann anna anne anthony arthur ashley barbara ben benjamin beth betty bill
    billy bob bobby bonnie brad bradley brandon brenda brent brian bruce bryan calvin carl carla carol caroline carolyn catherine cathy chad charles
    charlie cheryl chris christina christine christopher cindy clarence clifford clint connie corey craig crystal curtis cynthia dale dan daniel danny
    darrell darren dave david dawn dean deborah debra dennis diana diane don donald donna doris dorothy doug douglas duane dustin dwight earl ed eddie
    edgar edward eileen elaine elizabeth ellen emily eric erik erin ernest eugene evelyn frances francis frank fred frederick gail gary gene george
    gerald gilbert gina glen glenn gloria gordon greg gregory harold harry harvey heather helen henry herbert holly howard jack jackie jacob james
    jamie jan jane janet janice jason jay jean jeff jeffery jeffrey jennifer jeremy jerry jesse jessica jill jim jimmy joan joann joe joel john johnny
    jon jonathan jose joseph joshua joyce juan judith judy julia julie justin karen katherine kathleen kathryn kathy keith kelly ken kenneth kevin kim
    kimberly kristin kurt kyle larry laura lauren lawrence lee leo leon leonard leroy leslie lewis linda lisa lloyd lois loren lori louis louise lucas
    luis lynn marcus margaret maria marie marilyn mario mark martha martin marvin mary matt matthew maurice megan melissa melvin michael michelle
    miguel mike mildred milton nancy nathan neil nicholas nicole norma norman pam pamela pat patricia patrick paul paula peggy peter phil philip
    phillip phyllis rachel ralph randall randy ray raymond rebecca ricardo richard rick ricky rita rob robert roberta rodney roger roland ron ronald
    rosa rose ross roy ruben russell ruth ryan sally sam samantha samuel sandra sara sarah scott sean shane shannon sharon shawn sheila shirley stacy
    stanley stephanie stephen steve steven stuart sue susan suzanne sylvia ted teresa terry theodore theresa thomas tim timothy tina todd tom tommy
    tony tracy travis troy tyler valerie vernon veronica vicki victor vincent virginia walter wanda warren wayne wendy wesley william willie zachary
""".split())
# A first name after one of these is a place ("St. George"), and so is one before a landform or a work ("Glen Bench").
PLACE_BEFORE = r"(?<!St\. )(?<!St )(?<!Ste\. )(?<!San )(?<!Santa )(?<!Mt\. )(?<!Mount )(?<!Fort )(?<!Ft\. )(?<!Camp )(?<!Lake )(?<!Port )(?<!Cape )"
PLACE_AFTER = re.compile(r"(canyon|creek|river|lake|mountains?|mtn|park|forest|basin|gulch|gap|butte|springs?|valley|island|isle|ridge|mines?|fire|monument|wash|flats?|mesa|peak|cove|"
                         r"fir|reservoir|dam|airport|refuge|wells?|unit|hills?|meadows?|point|bay|harbor|bayou|pass|divide|falls|draw|hollow|bench|bar|geyser|dry|ranch|road|street|avenue|ave|"
                         r"blvd|boulevard|parkway|pkwy|drive|lane|county|counties|parish|city|station|substation|field|beach|head|wetlands|area|district|project|plan|pipelines?|powerline|power|"
                         r"line|gas|oil|water|pad|pit|booster|compressor|petroleum|mitigation|placer|exploration|lateral|loop|extension|express|state|federal|fed|com|ctb|cpg|cdu|mdp|swd|apd|"
                         r"multi-well|multiwell|mw|nevada|natural|national|tree|pine|highway|fossil|community|nuclear|energy|geothermal|prison|night|caramel|apache|resource|herd|eis|esp|seed|srma|to|and|the|of|for)", re.I)
# Companies, landmarks and public lands whose name starts like a person's.
NOT_A_PERSON = re.compile(r"\b(Bill Barrett|Kaiser Francis|Jim Bridger|Harry Allen|Jack Morrow|John Day|John Jarvie|John Wesley|Jim Sage|Jack Wade|Juan Bautista|Martin Marietta|Stanley Martin|"
                          r"Don Edwards|Don Pedro|Arthur Kill|Anne Arundel|Robert C\. Byrd|Mark West|Jack Hammer|Slim Jim|Allen Ute|George Washington|Bo Howard|Santa Rosa|Virginia International|Mike Thompson|Green Peter|Walter Horning|Travis Tyrrell|"
                          r"Glen Eden|Jesus Maria|Alan J\. Blotcky|Joseph M\. Farley|Dave Donaldson|Robert Storrs|Billy Goat|Ashley Marina|Lee Health|West Troy|North Anna|Dutch John|Mary Ann Mine|Wyo-Ben)\b", re.I)
NAMES = re.compile(PLACE_BEFORE + r"\b([A-Z][A-Za-z]+)(?= (?:[A-Z]\.? |(?:and|&) (?:[A-Z][a-z]+ )?)?([A-Z][A-Za-z']{2,}))")


def person_named(title: str) -> bool:
    """Whether a title holds a common first name followed by another name ("Pat Sample Access Road ROW").

    Strict on purpose: a well or a pit named for its landowner goes too, and the page says how many titles went."""
    return any(a.lower() in FIRST_NAMES and not PLACE_AFTER.fullmatch(b) for a, b in NAMES.findall(NOT_A_PERSON.sub(" ", title)))


def blm_reduce(doc: dict) -> bytes:
    """The register's rows without upkeep programs and likely private names, and how many of each were left out."""
    kept, left = [], {"upkeep": 0, "person": 0}
    for row in doc["data"]:
        title = clean(row["projectname"])
        if clean(row["program"]) in BLM_SKIP or re.search(r"\bgrazing\b", title, re.I):
            left["upkeep"] += 1
        elif person_named(title):
            left["person"] += 1
        else:
            kept.append(row)
    return json.dumps({"total": len(doc["data"]), "left_out": left, "data": kept}, ensure_ascii=False, sort_keys=True).encode()


def blm_url(code: str, download: bool) -> str:
    return build_url(BLM + "searchresults/", [
        ("draw", "1"), ("start", "0"), ("length", "10"), ("page", "1"), ("order_attribute", "0"), ("order_direction", "asc"),
        ("types", code), ("download", "true" if download else "false"), ("filter_total_count", ""),
        ("get_total_count", "false" if download else "true")])


def _blm_open(url: str) -> tuple:
    parts = urllib.parse.urlsplit(url)
    if parts.path != "/searchresults/":
        status, ctype, body = send(url)
        if status == 200 and parts.path == "/Project-Home/":
            body = json.dumps(blm_facts(body.decode("utf-8", "replace")), sort_keys=True).encode()
        elif status == 200:
            body = decisions_reduce(_json(body))
        return status, ctype, body
    status, ctype, body = send(url, parts.query.encode())
    # The register leaves the count blank in a download, which is not JSON.
    body = re.sub(rb'"recordsFiltered":\s*,', b'"recordsFiltered":null,', body).strip()
    return status, ctype, blm_reduce(_json(body)) if status == 200 and "download=true" in url else body


def decisions_reduce(doc: dict) -> bytes:
    return json.dumps({"recordsTotal": doc["recordsTotal"], "data": [{k: d[k] for k in ("projectID", "decisionDate")} for d in doc["data"]]}, sort_keys=True).encode()


def blm_facts(page: str) -> dict:
    """The dated facts on a project page. The page also names staff contacts; they are not read."""
    text = text_of(page)
    at = text.find("|Project Information|")
    if at < 0:
        return {}
    cells = text[at:text.find("|Contacts|", at)].split("|")
    out = {k: cells[i + 1] for k in BLM_FACTS for i in [cells.index(k) if k in cells else -1] if 0 <= i < len(cells) - 1}
    if "County" in cells and "State/Territory" in cells:
        i = cells.index("County")
        out["place"] = cells[i + 1:i + 3]
    return out


def _json(body: bytes, ctype: Optional[str] = None) -> dict:
    try:
        return json.loads(body.decode("utf-8"), strict=False)
    except ValueError as exc:
        raise SourceError(f"not JSON ({exc}): {body[:120]!r}") from None


def _has_rows(key: str):
    def check(body: bytes, ctype: Optional[str]) -> None:
        if not _json(body).get(key):
            raise SourceError(f"no {key} in the response: {body[:120]!r}")
    return check


def _blm_facts_check(body: bytes, ctype: Optional[str]) -> None:
    if not _json(body).get("NEPA Number"):
        raise SourceError("blm: a project page shows no NEPA number")


def blm(f: Fetcher) -> dict:
    counts = {name: _json(f.get(blm_url(code, False), _has_rows("recordsFiltered")))["recordsFiltered"]
              for code, name in BLM_TYPES.items()}
    rows, left = [], collections.Counter()
    for code, name in BLM_TYPES.items():
        if code in BLM_COUNT_ONLY:
            continue
        got = _json(f.get(blm_url(code, True), _has_rows("data")))
        if got["total"] != counts[name]:
            raise SourceError(f"blm: {name} lists {got['total']} rows and counts {counts[name]}")
        rows += got["data"]
        left.update(got["left_out"])
    first = _json(f.get(BLM + "recent-decisions/?draw=1&start=0&length=50", _has_rows("data")))
    decisions = list(first["data"])
    for start in range(50, first["recordsTotal"], 50):
        decisions += _json(f.get(BLM + f"recent-decisions/?draw=1&start={start}&length=50", _has_rows("data")))["data"]
    # Only a project page has dates. Read it for each review still open, numbered in the fiscal year the law
    # was signed in, or decided in the last 30 days; the rest carry the fiscal year in their number.
    ids = {r["projectid"] for r in rows}
    want = {r["projectid"] for r in rows if r["nepastatus"].startswith(("In Progress", "Planned", "Paused")) or "-2027-" in r["nepanumber"]}
    want |= {d["projectID"] for d in decisions} & ids
    urls = {i: f"{BLM}Project-Home/?id={i}" for i in sorted(want)}
    with ThreadPoolExecutor(4) as pool:
        facts = dict(zip(urls, pool.map(lambda u: _json(f.get(u, _blm_facts_check)), urls.values())))
    return {"rows": rows, "counts": counts, "decisions": decisions, "facts": facts, "left_out": dict(left)}


# --- Department of Energy -----------------------------------------------------------

DOE = {"EIS": "https://www.energy.gov/nepa/doe-environmental-impact-statements",
       "EA": "https://www.energy.gov/nepa/doe-environmental-assessments"}


def _doe_open(url: str) -> tuple:
    """The page names a dated CSV file; store the CSV under the page's address."""
    status, ctype, body = send(url)
    link = re.search(rb"data-csv='([^']+)'", body)
    if status != 200 or not link:
        return status if status != 200 else 404, ctype, body[:300]
    return send(link.group(1).decode())


def _doe_check(body: bytes, ctype: Optional[str]) -> None:
    if b",Title,Office," not in body[:80]:
        raise SourceError(f"doe: not the project CSV: {body[:80]!r}")


def doe(f: Fetcher) -> list:
    rows = []
    for kind, url in DOE.items():
        for r in csv.DictReader(io.StringIO(f.get(url, _doe_check).decode("utf-8-sig"))):
            rows.append({"kind": kind, "number": r.get("EIS-#") or r.get("EA"), "title": clean(re.sub(r"<[^>]+>", "", r["Title"])),
                         "office": r["Office"], "year": r["Date"], "status": r["Status"], "url": r["URL"]})
    return rows


# --- Army Corps of Engineers --------------------------------------------------------

CORPS = "https://permits.ops.usace.army.mil/orm-public-api/permits/search"
ORG = re.compile(r"\b(llc|l\.l\.c|inc|incorporated|corp\w*|company|co|lp|llp|ltd|limited|partners\w*|holdings?|group|county|city|town|"
                 r"village|borough|parish|state|department|dept|dot|district|authority|port|commission|agency|bureau|university|"
                 r"college|railroad|railway|energy|power|electric|gas|pipeline|water|corps|navy|army|air force|tribe|nation|"
                 r"association|council|utilit\w+|services?|development|properties|conservancy|board|office|division|homes|marina|"
                 r"resources?|mining|materials|[a-z]*dot|spacex|usace|federal|national)\b", re.I)


PUBLIC_NAME = re.compile(r"\b(llc|inc|corp|corporation|company|co|city|county|parish|town|village|port|authority|department|[a-z]*dot|district|university|mitigation|mitbank|homes|fleet|locks|"
                         r"blvd|parkway|field|club)\b", re.I)


def corps_url(kind: str) -> str:
    return build_url(CORPS, [("da", "true"), ("datype", kind), ("max", "10000"), ("start", "0"), ("q", "vtype:" + kind)])


def corps_public(p: dict) -> Optional[dict]:
    """The row without the applicant, or None when it may name a private person.

    An applicant reads "Person-Organization". A row is kept when an organization applied and no word of the
    person's name is in the project name."""
    applicants = [a.strip() for a in (p.get("applicant") or "").split(",") if a.strip()]
    people, orgs = set(), 0
    for a in applicants:
        person, dash, org = a.partition("-")
        if dash and ORG.search(org):
            orgs += 1
            people |= {w.lower() for w in re.findall(r"[A-Za-z']{3,}", person) if not ORG.fullmatch(w)}
        elif ORG.search(a):
            orgs += 1
        else:
            people |= {w.lower() for w in re.findall(r"[A-Za-z']{3,}", a)}
    title = clean(p.get("projectName"))
    words = {w.lower() for w in re.findall(r"[A-Za-z']{3,}", title)}
    if not title or not orgs or people & words or not ORG.search(title + " " + (p.get("applicant") or "")):
        return None
    if person_named(title) and not PUBLIC_NAME.search(title):
        return None
    keep = ("identifier", "district", "org", "vtype", "pendingOrFinal", "vdate", "pnDate", "dateNoiPublishedInFr", "finalEaPublicationDate")
    return {"projectName": title, **{k: p[k] for k in keep if p.get(k)}}


def _corps_open(url: str) -> tuple:
    status, ctype, body = send(url)
    if status != 200:
        return status, ctype, body
    doc = _json(body)
    feats = [x["properties"] for x in doc["results"]["features"]]
    if len(feats) != doc["total"]:
        raise SourceError(f"corps: {len(feats)} rows of {doc['total']}")
    kept = [r for r in map(corps_public, feats) if r]
    return status, ctype, json.dumps({"total": doc["total"], "left_out": len(feats) - len(kept), "rows": kept},
                                     ensure_ascii=False, sort_keys=True).encode()


def corps(f: Fetcher) -> dict:
    docs = [_json(f.get(corps_url(k), _has_rows("rows"))) for k in ("nepa_eis", "nepa_ea")]
    return {"rows": [r for d in docs for r in d["rows"]], "total": sum(d["total"] for d in docs), "left_out": sum(d["left_out"] for d in docs)}


# --- Federal Register ---------------------------------------------------------------

FR = "https://www.federalregister.gov/api/v1/documents.json"
FR_FIRST = 1994  # the API's first year
FR_TERMS = ('"environmental impact statement"', '"environmental assessment"')


def fr_url(term: str, year: int, page: int) -> str:
    return build_url(FR, [("conditions[term]", term), ("conditions[type][]", "NOTICE"),
                          ("conditions[publication_date][gte]", f"{year}-01-01"), ("conditions[publication_date][lte]", f"{year}-12-31"),
                          ("fields[]", "document_number"), ("fields[]", "title"), ("fields[]", "publication_date"), ("fields[]", "agency_names"),
                          ("fields[]", "docket_ids"),
                          ("order", "oldest"), ("per_page", "1000"), ("page", str(page))])


REVIEW = re.compile(r"environmental (impact|assessment|review)|\bEIS\b|\bEA\b|\bFO?NSI\b|no significant impact|record of decision|\bROD\b", re.I)
PERSON = re.compile(r"\b(Mr|Mrs|Ms|Dr)\b\.? [A-Z]|single[- ]family residen", re.I)
NOT_PERSON = re.compile(r"hydro|project|\blng\b|\bl\.? ?[pc]\b|pacificorp|associat|edison|\bdam\b|club|trust|foundation|society|works|mills?\b|"
                        r"restoration|habitat|storage|\bUE\b|montana|\binn\b|drop|creek|equitrans|notice|river|township|counties|structure|"
                        r"requirements|organizations|meeting|transmission|schedule", re.I)


BARE_NAME = re.compile(r"(?:[A-Z][a-z]+(?: [A-Z]\.?)*(?:,? (?:and|&) | ))+[A-Z][A-Za-z']+(?:,? (?:[JS]r|I{2,3})\.?)?")


def bare_name(part: str) -> bool:
    """Whether one part of a notice title is only people's names ("Lee and Pat Sample", "Lee B. Sample, Jr.")."""
    return bool(BARE_NAME.fullmatch(part.strip(" .")) and person_named(part) and not ORG.search(part) and not NOT_PERSON.search(part))


def fr_public(row: dict) -> bool:
    """False for a title that names, or is likely to name, a private person: a homeowner's wildlife permit,
    or a small hydropower applicant listed by name."""
    title = row["title"] or ""
    if PERSON.search(title) or any(bare_name(part) for part in title.split(";")):
        return False
    if re.search(r"incidental take", title, re.I) and (not ORG.search(title) or re.search(r"\([A-Z][a-z]+\)", title)):
        return False
    applicant = title.split(";")[0]
    if ";" in title and "Federal Energy Regulatory Commission" in row["agency_names"]:
        return bool(ORG.search(applicant) or NOT_PERSON.search(applicant))
    return True


def _fr_open(url: str) -> tuple:
    """Keep the notices whose title names a review, and count what was left out."""
    status, ctype, body = send(url)
    if status != 200:
        return status, ctype, body
    doc = _json(body)
    if "count" not in doc or (doc["count"] and not doc.get("results")):
        raise SourceError(f"federal_register: {str(doc)[:200]}")
    return status, ctype, fr_reduce(doc)


def fr_reduce(doc: dict) -> bytes:
    got = doc.get("results") or []
    reviews = [r for r in got if REVIEW.search(r["title"] or "")]
    kept = [r for r in reviews if fr_public(r)]
    return json.dumps({"count": doc["count"], "seen": len(got), "left_out": [r["document_number"] for r in reviews if not fr_public(r)],
                       "results": kept}, ensure_ascii=False, sort_keys=True).encode()


def _fr_check(body: bytes, ctype: Optional[str]) -> None:
    if "seen" not in _json(body):
        raise SourceError("federal_register: not a reduced response")


def federal_register(f: Fetcher, last_year: int) -> dict:
    rows, left_out, read = {}, set(), 0
    for year in range(FR_FIRST, last_year + 1):
        for term in FR_TERMS:
            page, seen = 1, 0
            while True:
                doc = _json(f.get(fr_url(term, year, page), _fr_check))
                rows.update((r["document_number"], r) for r in doc["results"])
                left_out.update(doc["left_out"])
                seen += doc["seen"]
                if seen >= doc["count"] or not doc["seen"]:
                    break
                page += 1
            read += seen
    return {"rows": list(rows.values()), "left_out": len(left_out), "read": read}


# --- Permitting Council website -----------------------------------------------------

COUNCIL = "https://www.permitting.gov"
COUNCIL_LISTS = ("/projects/current-fast-41-portfolio", "/projects/current-transparency-projects", "/projects/completed-fast-41-projects")


def _council_open(url: str) -> tuple:
    """Keep the page's title, its text and its links to Dashboard projects; drop staff e-mail addresses."""
    status, ctype, body = send(url)
    if status != 200 or url.endswith(".xml"):
        return status, ctype, body
    page = body.decode("utf-8", "replace")
    title = re.search(r"<title>(.*?)</title>", page, re.S)
    main = page[page.find("<main"):page.find("</main")]
    links = [[u.split("?")[0].rstrip("/"), clean(re.sub(r"<[^>]+>", "", t))]
             for u, t in re.findall(r'<a[^>]+href="(https?://[^"]*permitting-projects?/[^"]*)"[^>]*>(.*?)</a>', main, re.S)]
    text = re.sub(r"[\w.+-]+@[\w.-]+", "", text_of(main).replace("|", " "))
    return status, ctype, json.dumps({"title": clean(title.group(1)).split(" | ")[0] if title else "", "text": clean(text), "links": links},
                                     ensure_ascii=False, sort_keys=True).encode()


def council(f: Fetcher) -> dict:
    def is_map(body: bytes, ctype: Optional[str]) -> None:
        if b"<urlset" not in body[:300]:
            raise SourceError("council: no sitemap")
    urls = re.findall(r"<loc>([^<]+)", f.get(COUNCIL + "/sitemap.xml", is_map).decode())
    releases = sorted(u for u in urls if "/newsroom/press-releases/" in u or "/newsroom/success-stories/" in u)
    with ThreadPoolExecutor(4) as pool:
        pages = dict(zip(releases, pool.map(lambda u: _json(f.get(u, _has_rows("title"))), releases)))
    return {"releases": pages, "lists": {p: _json(f.get(COUNCIL + p, _has_rows("links"))) for p in COUNCIL_LISTS}}


OPENERS = {"epa_eis": _epa_open, "blm": _blm_open, "doe": _doe_open, "corps": _corps_open, "federal_register": _fr_open, "council": _council_open}


CONTACT = re.compile(rb"(?:Contact: [A-Z][\w. ]{2,40}? |, [A-Z]\w+ [A-Z]\w+ at )?\(\d{3}\) \d{3}-\d{4}|Contact: [A-Z]\w+ [A-Z]\w+ \d{3}-\d{3}-\d{4}")


def without_contacts(opener):
    """The same reader, with the names and phone numbers of staff contacts taken out of what it returns."""
    def read(url: str) -> tuple:
        status, ctype, body = opener(url)
        return status, ctype, CONTACT.sub(b"", body)
    return read


def fetch(name: str, last_year: int, *, offline: bool = False, refresh: bool = False, root: Optional[Path] = None) -> tuple:
    """(parsed rows, fetcher). The caller saves the fetcher's snapshot once its outputs are written."""
    f = Fetcher(name, snapshot_root=root or RAW, refresh=refresh, offline=offline, opener=without_contacts(OPENERS[name]))
    if name in ("blm", "council"):  # four readers at once on one host; the default is one request every two seconds
        import govfetch
        f.limiter = govfetch.HostRateLimiter(min_interval=0.4, jitter=0.0)
    fn = globals()[name]
    raw = fn(f, last_year) if name in ("epa_eis", "federal_register") else fn(f)
    size = len(raw) if isinstance(raw, list) else len(raw.get("rows") or raw.get("releases"))
    require_records(name, size)
    return raw, f
