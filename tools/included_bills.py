"""Bills BAAJA takes in whole or in part, and how much of each one's text the passed bill carries.

The list, each bill's one-line description, the BAAJA provision it maps to and its House status come
from BPC Action's one-pager of November 23, 2026 (SOURCE below); a description is BPC Action's, not
this site's. For each bill the script reads the House text on govinfo (engrossed if the House passed
it and the engrossed print is posted, else reported, else introduced) and measures how many of the
bill's 8-word phrases appear word for word in each section of the Senate-passed text
(data/bill/substitute_sections.json). The share says how much text was carried over; it does not say
the provisions have the same effect.

    python3 tools/included_bills.py          # writes data/included_bills.json
"""
from __future__ import annotations

import json
import logging
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import webfetch  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "included_bills.json"
SECTIONS = ROOT / "data" / "bill" / "substitute_sections.json"
SOURCE = {"label": "BPC Action, House Bills in BAAJA (November 23, 2026)",
          "url": "https://bpcaction.org/resource/house-bills-in-baaja/"}
N = 8          # phrase length in words
FLOOR = 0.02   # a section is listed when it carries at least this share of the bill's phrases

# group: "incorporated" or "overlapping", BPC Action's two lists. provision: BPC Action's wording.
BILLS = [
    ("incorporated", "H.R. 1687", "CLEAN Act", "Requires more frequent geothermal lease sales and replacement sales.", "Geothermal", "Passed House by voice vote, June 2, 2026"),
    ("incorporated", "H.R. 5549", "Efficient Nuclear Licensing Hearings Act", "Streamlines Nuclear Regulatory Commission hearings on construction applications for nuclear facilities.", "Section 1501", "Passed House by voice vote, November 11, 2026"),
    ("incorporated", "H.R. 5587", "HEATS Act", "Waives the federal drilling permit requirement for certain geothermal activities and exempts certain activities from the National Environmental Policy Act (NEPA).", "Geothermal", "Passed House 231-186, April 23, 2026"),
    ("incorporated", "H.R. 5631", "Geothermal Energy Advancement Act (package)", "Includes six House-led bipartisan geothermal bills.", "Sections 2221 – 2229", "Passed House by voice vote, June 2, 2026"),
    ("incorporated", "H.R. 9084", "Department of Energy Nuclear Transparency Act", "Increases transparency around the Department of Energy’s authorizations of certain nuclear facilities.", "Section 2261", "Passed House by voice vote, November 11, 2026"),
    ("incorporated", "H.R. 9614", "NRC Staff Pay Alignment Act", "Gives the Nuclear Regulatory Commission chairman authority to raise pay for certain senior career employees.", "Section 1504", "Passed House by voice vote, November 9, 2026"),
    ("overlapping", "H.R. 1366", "Mining Regulatory Clarity Act", "Allows multiple hardrock mining mill sites and establishes an Abandoned Hardrock Mine Fund.", "Section 2215", "Passed House 219-198, December 18, 2025"),
    ("overlapping", "H.R. 1676", "Make SWAPs Efficient Act", "Requires the Interior Department to approve state wildlife action plans within a set period.", "Section 1309", "Passed House 400-0, December 9, 2025"),
    ("overlapping", "H.R. 3898", "PERMIT Act", "Makes Clean Water Act reforms, including to the definition of waters of the United States.", "Clean Water Act title", "Passed House 221-205, December 11, 2025"),
    ("overlapping", "H.R. 4503", "ePermit Act", "Modernizes environmental reviews and authorizations through interactive, digital, and cloud-based platforms.", "Section 1121", "Passed House by voice vote, December 9, 2025"),
    ("overlapping", "H.R. 4776", "SPEED Act", "Amends the National Environmental Policy Act to add clarity and speed up environmental reviews.", "NEPA", "Passed House 221-196, December 18, 2025"),
    ("overlapping", "H.R. 5600", "SPEED and Reliability Act of 2025", "Amends the Federal Power Act to streamline the siting of certain transmission facilities in the national interest.", "Section 2101", "Bipartisan introduction in the House, September 2025"),
    ("overlapping", "H.R. 6633", "High-Capacity Grid Act", "Sets a best-available transmission conductor standard for certain transmission projects and presumes cost recovery for those conductors.", "Section 2109", "Passed House by voice vote, September 15, 2026"),
    ("overlapping", "H.R. 7329", "FREEDOM Act", "Streamlines federal leasing and permitting for certain energy and mineral projects and limits federal actions halting fully permitted projects.", "Permitting certainty", "Referred to committees February 3, 2026"),
    ("overlapping", "H.R. 8308", "CERTAIN Act", "Sets requirements for terminating federal authorizations, coordinating reviews, and judicial review of authorization decisions.", "Permitting certainty", "Referred to committees April 15, 2026"),
    ("overlapping", "H.R. 8739", "Brownfields Revitalization for a Better Tomorrow Act", "Updates the Environmental Protection Agency’s brownfields revitalization grants, including grant amounts and eligible recipients.", "Section 1602", "Approved by the Energy and Commerce Environment Subcommittee by voice vote, May 14, 2026"),
    ("overlapping", "H.R. 9340", "Ratepayer Protection Act", "Sets a federal standard requiring large-load customers to cover the full incremental costs of grid upgrades that serve them.", "Section 2107", "Passed House 417-3, September 16, 2026"),
    ("overlapping", "H.R. 9612", "American Enrichment Deployment Act", "Updates Nuclear Regulatory Commission licensing procedures for uranium enrichment facilities.", "Section 1502", "Passed House 394-3, November 9, 2026"),
]
# Senate bills the November 7 substitute took in, named in the sponsors' summary of changes
# (data/amendments.json, sponsor_summary). That summary gives no description or status, so none is shown.
SENATE = [("S. 5045", "Wildfire Emissions Prevention Act", "1601"),
          ("S. 5645", "Data Center Community Assistance Program", "2117"),
          ("S. 3383", "Unlocking Native Land and Opportunities for Commerce and Key Economic Developments Act", "2212")]
VERSIONS = {"H.R.": [("eh", "Engrossed in the House"), ("rh", "Reported in the House"), ("ih", "Introduced in the House")],
            "S.": [("es", "Engrossed in the Senate"), ("rs", "Reported in the Senate"), ("is", "Introduced in the Senate")]}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("’", "'"))


def shingles(ws: list[str]) -> set[tuple[str, ...]]:
    return {tuple(ws[i:i + N]) for i in range(len(ws) - N + 1)}


def bill_text(number: str) -> tuple[str, str, str]:
    """Return (version code, url, text) for the furthest-along House print govinfo has."""
    chamber, n = number.split(" ")
    kind = "hr" if chamber == "H.R." else "s"
    for code, _ in VERSIONS[chamber]:
        url = f"https://www.govinfo.gov/content/pkg/BILLS-119{kind}{n}{code}/html/BILLS-119{kind}{n}{code}.htm"
        page = webfetch.read(url)
        text = page.text or ""
        if page.status == 200 and ("A BILL" in text.upper() or "AN ACT" in text.upper()) and len(words(text)) > 100:
            return code, url, text
    raise SystemExit(f"included_bills: no govinfo text found for {number}")


def body(text: str) -> str:
    """Drop the print's header: keep from the enacting clause on."""
    m = re.search(r"Be it enacted by the Senate and House", text)
    return text[m.start():] if m else text


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="included_bills: %(message)s")
    secs = json.loads(SECTIONS.read_text())["sections"]
    sec_sh = {s["number"]: shingles(words(s["text"])) for s in secs}
    heads = {s["number"]: s["heading"] for s in secs}
    amend = json.loads((ROOT / "data" / "amendments.json").read_text())["sponsor_summary"]
    sponsors = {"label": f"{amend['publisher']}, summary of changes ({amend['date']})", "url": amend["url"]}
    todo = [(g, b, nm, w, p, st, SOURCE) for g, b, nm, w, p, st in BILLS]
    todo += [("substitute", b, nm, None, "Section " + sec, None, sponsors) for b, nm, sec in SENATE]
    rows = []
    for group, number, name, what, provision, status, src in todo:
        code, url, text = bill_text(number)
        sh = shingles(words(body(text)))
        if not sh:
            raise SystemExit(f"included_bills: {number} has no text after the enacting clause")
        found = set()
        per = []
        for n, s in sec_sh.items():
            hit = sh & s
            if hit and len(hit) / len(sh) >= FLOOR:
                per.append({"n": n, "h": heads[n], "share": round(len(hit) / len(sh), 3)})
            found |= hit
        per.sort(key=lambda x: -x["share"])
        rows.append({"bill": number, "name": name, "group": group, "what": what, "provision": provision,
                     "status": status, "source": src, "version": dict(VERSIONS[number.split(" ")[0]])[code], "url": url,
                     "phrases": len(sh), "share": round(len(found) / len(sh), 3), "sections": per})
        logging.info("%s %s: %s, %d phrases, %.0f%% in BAAJA, top %s", number, name, code, len(sh),
                     100 * len(found) / len(sh), ", ".join(f"{p['n']} {p['share']:.0%}" for p in per[:3]) or "none")
    OUT.write_text(json.dumps({
        "_about": "Bills BAAJA takes in whole or in part (BPC Action's list, descriptions and statuses), with the share of each "
                  "bill's 8-word phrases found word for word in the Senate-passed text. Written by tools/included_bills.py.",
        "source": SOURCE, "phrase_words": N, "floor": FLOOR, "bills": rows}, ensure_ascii=False, indent=1) + "\n")
    logging.info("wrote %d bills -> %s", len(rows), OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
