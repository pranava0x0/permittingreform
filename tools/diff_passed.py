#!/usr/bin/env python3
"""Wording changes between the November 7 substitute and the text both chambers passed.

  python3 tools/diff_passed.py          # print each change with candidate spans

The official print of the passed text (BILLS-119hr2347eas, site/passed.pdf) differs from the November 7
substitute (site/substitute.pdf) in a handful of places. Differences in spacing around a dash are
typesetting and are ignored. Each remaining change is recorded by hand in data/bill/passed_changes.json
with a plain note and a verbatim span from each text; the build checks each span sits once in its section.
"""
from __future__ import annotations

import difflib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import billtext  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SUB = ROOT / "data/bill/substitute_sections.json"
PASSED = ROOT / "data/bill/passed_sections.json"


def words(lines: list) -> list[str]:
    flat, _ = billtext.flat_index(lines)
    # Spacing after an em dash differs between the two typesetters; it is not a change in the text.
    return re.sub(r"—\s+", "—", flat).split()


def changes() -> list[dict]:
    a = {s["number"]: s for s in json.loads(SUB.read_text(encoding="utf-8"))["sections"]}
    b = {s["number"]: s for s in json.loads(PASSED.read_text(encoding="utf-8"))["sections"]}
    out = []
    for n in b:
        wa, wb = words(a[n]["lines"]), words(b[n]["lines"])
        if wa == wb:
            continue
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
            if op == "equal":
                continue
            out.append({"section": n, "old": " ".join(wa[max(0, i1 - 6):i2 + 6]), "new": " ".join(wb[max(0, j1 - 6):j2 + 6]),
                        "removed": " ".join(wa[i1:i2]), "added": " ".join(wb[j1:j2])})
    return out


if __name__ == "__main__":
    for c in changes():
        print(json.dumps(c, ensure_ascii=False))
