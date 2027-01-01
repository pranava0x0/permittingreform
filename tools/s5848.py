"""S. 5848: the bill that amends the new law, one change per subsection of its section 1.

Input:  data/bill/s5848_es.txt  the engrossed text from govinfo (BILLS-119s5848es), tags stripped
Output: build(errors) returns, per section of the law, the subsections of S. 5848 that amend it, each with
        its verbatim text. Checks:
- every change names a section of the law that exists in data/bill/passed_sections.json;
- every phrase a change strikes ("by striking ``x''") occurs in that section's passed text;
- the changes cover the whole of section 1, (a) to the last subsection, with nothing left over.
Standard library only.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
TEXT = DATA / "bill" / "s5848_es.txt"
SOURCE = {"label": "S. 5848, engrossed in the Senate (govinfo)",
          "url": "https://www.govinfo.gov/content/pkg/BILLS-119s5848es/html/BILLS-119s5848es.htm"}
NOTES = DATA / "bill" / "s5848_notes.json"
# What the section pages say about the bill, by its status in data/amendments.json.
STATUS_TEXT = {"passed_senate": "S. 5848 passed the Senate on December 3, 2026; it has not passed the House.",
               "passed_congress": "S. 5848 passed both chambers (Senate December 3, House December 9, 2026) and goes to the President. It is not yet law.",
               "vetoed": "S. 5848 passed both chambers (Senate December 3, House December 9, 2026). The President vetoed it on December 30, 2026. It is not law.",
               "law": "S. 5848 is law."}
ACT = "Bipartisan American Affordability and Jobs Act of 2026"


def norm(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip()


def body(text: str) -> str:
    """Section 1 of the bill, from "(a)" to the attestation."""
    i = text.index("SECTION 1. AMENDMENTS.")
    j = text.index("Passed the Senate")
    return text[i + len("SECTION 1. AMENDMENTS."):j]


def split(sec1: str) -> list[tuple[str, str, str]]:
    """(id, text, the part that is verbatim in the bill) for each top-level subsection, and for each numbered paragraph of a subsection that holds
    no instruction of its own ("(l) Historic Preservation.--" then "(1) ..." and "(2) ...")."""
    parts = re.split(r"\n    \(([a-z])\) ", "\n" + sec1)
    out = []
    for k in range(1, len(parts), 2):
        letter, text = parts[k], parts[k + 1]
        head, _, rest = text.partition(".--")
        if rest.strip() == "" or re.fullmatch(r"\s*", rest.split("(1)")[0]):
            paras = re.split(r"\n            \((\d)\) ", "\n" + rest)
            for m in range(1, len(paras), 2):
                out.append((f"{letter}({paras[m]})", norm(f"({letter}) {head}.-- ({paras[m]}) {paras[m + 1]}"),
                            norm(f"({paras[m]}) {paras[m + 1]}")))
        else:
            out.append((letter, norm(f"({letter}) {text}"), norm(f"({letter}) {text}")))
    return out


def law_sections(text: str) -> list[str]:
    """The sections of the law a change amends: "section 1110 of the Bipartisan ..." or "(as added by section
    2107(b) of the Bipartisan ...)"; a change that only renames its own cross-reference names one."""
    hits = re.findall(r"[Ss]ection\s+(\d{4})(?:\([A-Za-z0-9]+\))*\s+of\s+the\s+" + re.escape(ACT), text)
    return sorted(set(hits))


def heading(text: str) -> str:
    m = re.match(r"\([a-z]\) ([^.]+?)\.--(?: \(\d\) ([^.]+?)\.--)?", text)
    return (m.group(2) or m.group(1)).strip() if m else ""


def build(errors: list[str]) -> dict | None:
    if not TEXT.exists():
        return None
    raw = TEXT.read_text(encoding="utf-8")
    passed = {s["number"]: norm(" ".join(l["text"] if isinstance(l, dict) else str(l) for l in s["lines"]))
              for s in json.loads((DATA / "bill/passed_sections.json").read_text(encoding="utf-8"))["sections"]}
    changes = []
    for cid, text, own in split(body(raw)):
        secs = law_sections(text)
        if not secs:
            errors.append(f"S. 5848 ({cid}): names no section of the law")
        for n in secs:
            if n not in passed:
                errors.append(f"S. 5848 ({cid}): section {n} is not in the passed text")
                continue
            for old in re.findall(r"by striking ``([^']+?)''", text):
                if norm(old) not in passed[n]:
                    errors.append(f"S. 5848 ({cid}): struck phrase {old!r} is not in Sec. {n} of the passed text")
        if own not in norm(raw):
            errors.append(f"S. 5848 ({cid}): text is not verbatim")
        # Shown with curly quotes; the check above runs on govinfo's `` and ''.
        changes.append({"id": cid, "heading": heading(text), "sections": secs,
                        "text": text.replace("``", "\u201c").replace("''", "\u201d")})
    letters = sorted({c["id"][0] for c in changes})
    if letters != [chr(ord("a") + i) for i in range(len(letters))]:
        errors.append(f"S. 5848: subsections out of sequence: {letters}")
    notes = json.loads(NOTES.read_text(encoding="utf-8"))["notes"] if NOTES.exists() else {}
    for c in changes:
        if not notes.get(c["id"]):
            errors.append(f"S. 5848 ({c['id']}): no note in {NOTES.name}")
        c["note"] = notes.get(c["id"], "")
    for k in set(notes) - {c["id"] for c in changes}:
        errors.append(f"S. 5848 notes: {k} is not a subsection of the bill")
    floor = {r["id"]: r for r in json.loads((DATA / "amendments.json").read_text(encoding="utf-8"))["floor"]}.get("s-5848")
    if not floor:
        errors.append("S. 5848: no row in data/amendments.json floor")
    return {"number": "S. 5848", "source": SOURCE, "status": (floor or {}).get("status"),
            "status_text": STATUS_TEXT.get((floor or {}).get("status"), ""),
            "verb": "changes" if (floor or {}).get("status") == "law" else "would change", "changes": changes}


def by_section(doc: dict | None) -> dict:
    """{law section: [change ids]} for the section pages and the implementation table."""
    out: dict[str, list[str]] = {}
    for c in (doc or {}).get("changes", []):
        for n in c["sections"]:
            out.setdefault(n, []).append(c["id"])
    return out


if __name__ == "__main__":
    errs: list[str] = []
    d = build(errs)
    for c in (d or {}).get("changes", []):
        print(c["id"], c["sections"], c["heading"], "|", c["text"][:90])
    print("\n".join(errs) or "ok")
