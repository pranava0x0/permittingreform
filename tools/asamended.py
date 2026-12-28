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

import difflib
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


def segments(e: dict) -> list[tuple[str, str]]:
    """One entry of the file as a redline: runs of ("eq" | "del" | "ins", text), the current passage with each
    edit's struck words and inserted words in place. Words an edit's old and new phrases share at either end stay
    "eq", whole words only. Where the bill writes the text in whole, one "ins" run. An edit whose old phrase is not in the current
    passage as it stands (it rewrites an earlier edit's words) falls back to a word comparison of the passage
    before and after all edits."""
    if "amended" in e:
        return [("ins", "\n".join(e["amended"]))]
    cur = "\n".join(e["current"])
    spans = []
    for old, new in e["edits"]:
        at = cur.find(old)
        if at < 0 or cur.count(old) != 1:
            spans = None
            break
        spans.append((at, old, new))
    if spans is not None:
        spans.sort()
        if any(a[0] + len(a[1]) > b[0] for a, b in zip(spans, spans[1:])):
            spans = None
    out: list[tuple[str, str]] = []
    if spans is None:
        after = cur
        for old, new in e["edits"]:
            after = after.replace(old, new)
        a, b = cur.split(" "), after.split(" ")
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op == "equal":
                out.append(("eq", " ".join(a[i1:i2])))
                continue
            if i2 > i1:
                out.append(("del", " ".join(a[i1:i2])))
            if j2 > j1:
                out.append(("ins", " ".join(b[j1:j2])))
        return [(k, t if n == len(out) - 1 else t + " ") for n, (k, t) in enumerate(out)]
    pos = 0
    for at, old, new in spans:
        i = 0
        while i < min(len(old), len(new)) and old[i] == new[i]:
            i += 1
        while 0 < i < max(len(old), len(new)) and not old[i - 1].isspace():
            i -= 1
        j = 0
        while j < min(len(old), len(new)) - i and old[-1 - j] == new[-1 - j]:
            j += 1
        while 0 < j and not old[len(old) - j].isspace():
            j -= 1
        out.append(("eq", cur[pos:at + i]))
        out.append(("del", old[i:len(old) - j]))
        out.append(("ins", new[i:len(new) - j]))
        pos = at + len(old) - j
    out.append(("eq", cur[pos:]))
    merged: list[tuple[str, str]] = []
    for k, t in out:
        if not t:
            continue
        if merged and merged[-1][0] == k:
            merged[-1] = (k, merged[-1][1] + t)
        else:
            merged.append((k, t))
    return merged


def redlines(errors: list[str]) -> dict[str, list[dict]]:
    """By bill section, each passage of existing law the section changes, in the file's order: the citation, the
    govinfo address, the law's unchanged lead-in and the runs from segments(). An entry with a lead-in only is left
    out. Reading the runs back must give the current passage (eq + del) and the amended one (eq + ins); a run that
    does not goes to errors."""
    doc = json.loads((DATA / "statute_as_amended.json").read_text(encoding="utf-8"))
    out: dict[str, list[dict]] = {}
    for aid, e in doc["actions"].items():
        if "amended" not in e and "current" not in e:
            continue
        segs = segments(e)
        if "current" in e:
            before = "".join(t for k, t in segs if k != "ins")
            after = "".join(t for k, t in segs if k != "del")
            want = "\n".join(e["current"])
            for old, new in e["edits"]:
                want = want.replace(old, new)
            squash = lambda t: re.sub(r"\s+", " ", t).strip()  # noqa: E731
            if squash(before) != squash("\n".join(e["current"])) or squash(after) != squash(want):
                errors.append(f"statute_as_amended {aid}: the redline does not read back to the passage before and after")
        out.setdefault(aid.split("-")[0], []).append(
            {"id": aid, "law": e.get("law", ""), "source": e.get("source", ""), "context": e.get("context", []),
             "new": "current" not in e, "segments": segs})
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
