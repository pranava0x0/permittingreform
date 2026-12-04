"""The statute as it reads after an amending instruction, for the workbook's Statute Description.

An action whose passed text is an instruction ("by striking 'five years' and inserting '10 years'") reads more
clearly as the law it produces. data/statute_as_amended.json holds, per action, the current passage of the
United States Code (from govinfo, stored in data/current_law) and the bill's edits, or, where the bill writes
new text in whole, that text. This module applies the edits and checks every one of them:

- each current passage is in its govinfo file;
- each edit's old phrase occurs exactly once in the passage as edited so far;
- the words each edit inserts, and each whole new text, are in the passed text of the bill section;
- each 'context' line (the law's lead-in to a list item, shown unchanged) is in its govinfo file.
A passage that ends by introducing a list says where the list is, rather than stopping at a dash.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def norm(t: str) -> str:
    """Text for comparison: straight quotes, no quotation marks the bill wraps inserted text in, the footnote
    digit govinfo puts after a heading or a citation, one space, lowercase."""
    t = t.replace("’", "'").replace("‘", "'").replace("“", "").replace("”", "").replace('"', "")
    t = re.sub(r"(?<=[A-Za-z),:.])\s?1(?=[\s.—])", "", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def law_text(file: str) -> str:
    t = (DATA / "current_law" / file).read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"(?is)<(script|style).*?</\1>", "", t)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</h\d>|</div>", "\n", t)
    return html.unescape(re.sub(r"<[^>]+>", "", t))


def inserted(old: str, new: str) -> str:
    """The words an edit adds: the new phrase without what it shares with the old one at either end."""
    i = 0
    while i < min(len(old), len(new)) and old[i] == new[i]:
        i += 1
    j = 0
    while j < min(len(old), len(new)) - i and old[-1 - j] == new[-1 - j]:
        j += 1
    # Whole words, so a changed digit inside "$1,000,000" is checked as "$2,000,000", not as "2".
    while i > 0 and not new[i - 1].isspace():
        i -= 1
    k = len(new) - j
    while 0 < k < len(new) and not new[k - 1].isspace() and not new[k].isspace():
        k += 1
    return new[i:k].strip(" ,;.")


def in_bill(phrase: str, bill: str) -> bool:
    """Whether the phrase is in the bill text, allowing one word of the statute's own context at either end
    ("or the" where the bill inserts "... or" before "the Administrator")."""
    words = norm(phrase).split()
    for a in (0, 1):
        for b in (0, 1):
            part = " ".join(words[a:len(words) - b])
            if part and part in bill:
                return True
    return False


def build(errors: list[str]) -> dict[str, str]:
    """The amended text for each action in the file, by action id; problems go to errors."""
    doc = json.loads((DATA / "statute_as_amended.json").read_text(encoding="utf-8"))
    passed = {s["number"]: " ".join(l[2] for l in s["lines"])
              for s in json.loads((DATA / "bill/passed_sections.json").read_text(encoding="utf-8"))["sections"]}
    out = {}
    for aid, e in doc["actions"].items():
        bill = norm(passed.get(aid.split("-")[0], ""))
        law = norm(law_text(e["file"])) if e.get("file") else ""
        # The law's own lead-in to a list item, shown unchanged before it.
        for c in e.get("context", []):
            if norm(c) not in law:
                errors.append(f"statute_as_amended {aid}: context line not in {e.get('file')}: {c[:60]}")
        lead = "\n".join(e.get("context", []))
        if "amended" not in e and "current" not in e:
            continue  # a lead-in only; see lead_ins()
        if "amended" in e:
            for line in e["amended"]:
                if norm(line) not in bill:
                    errors.append(f"statute_as_amended {aid}: text not in the passed text: {line[:60]}")
            out[aid] = "\n".join(filter(None, [lead, "\n".join(e["amended"])]))
            continue
        for p in e["current"]:
            if norm(p) not in law:
                errors.append(f"statute_as_amended {aid}: current passage not in {e['file']}: {p[:60]}")
        t = "\n".join(e["current"])
        for old, new in e["edits"]:
            if t.count(old) != 1:
                errors.append(f"statute_as_amended {aid}: '{old[:50]}' occurs {t.count(old)} times, not once")
                continue
            add = inserted(old, new)
            if add and not in_bill(add, bill):
                errors.append(f"statute_as_amended {aid}: inserted words not in the passed text: {add[:60]}")
            t = t.replace(old, new)
        if t == "\n".join(e["current"]) and not e.get("unchanged_words"):
            errors.append(f"statute_as_amended {aid}: the edits change nothing")
        if t.rstrip().endswith("—"):
            t += f"\n[The list that follows is in {e['law']}.]"
        out[aid] = "\n".join(filter(None, [lead, t]))
    return out


def lead_ins(errors: list[str]) -> dict[str, str]:
    """For actions whose text the bill writes itself but whose lead-in is in the law it amends ("(2) all agencies
    of the Federal Government shall—" before a new item (B)): the lead-in, checked like any context line."""
    doc = json.loads((DATA / "statute_as_amended.json").read_text(encoding="utf-8"))
    out = {}
    for aid, e in doc["actions"].items():
        if "amended" in e or "current" in e:
            continue
        law = norm(law_text(e["file"]))
        for c in e["context"]:
            if norm(c) not in law:
                errors.append(f"statute_as_amended {aid}: context line not in {e['file']}: {c[:60]}")
        out[aid] = "\n".join(e["context"])
    return out


if __name__ == "__main__":
    errs: list[str] = []
    rows = build(errs)
    lead_ins(errs)
    print("\n".join(errs) or f"statute_as_amended: {len(rows)} actions, 0 errors")
    raise SystemExit(1 if errs else 0)
