#!/usr/bin/env python3
"""What the Senate-passed text asks of each federal agency.

  python3 tools/agencies.py merge     # parts A-D and the DOE/FERC/Interior pass -> data/agencies.json
  python3 tools/agencies.py check     # the checks the build runs, on their own

data/agencies.json lists, section by section, each action the passed text gives a federal actor:
the agency the text names to lead it and the agencies it names in support, each with the words of the
text that name them (a span the build finds exactly once in the section), then two readings that are
this site's and not the text's: agencies with a stake in the action (`equities`, each with a reason)
and the office inside a department that would likely take point (`offices`). `deep` holds a closer
reading for the Department of Energy, FERC and the Department of the Interior.

Research input: data/research/agencies-2026-12-01/ (CONTRACT.md, part-*.json, deep.json).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import billtext  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/agencies.json"
REGISTRY = ROOT / "data/agency_registry.json"
RESEARCH = ROOT / "data/research/agencies-2026-12-01"
SECTIONS = ROOT / "data/bill/substitute_sections.json"
KINDS = ("rule", "report", "decision", "program", "funding", "deadline", "consultation", "study", "data", "staffing", "other")
ROLES = ("consulted", "concurs", "coordinates", "jointly", "receives", "provides", "reviews", "other")
# A closer reading of which office inside an agency would take what: DOE, FERC and Interior first
# (deep.json), then every other agency the text names to lead or support (deep-*.json).
DEEP_FILES = ("deep.json", "deep-regulators.json", "deep-coordinators.json", "deep-shared.json")


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def occurrences(lines: list, quote: str) -> int:
    """How many times a quote sits in a section, on the same word boundaries billtext.locate uses."""
    flat, _ = billtext.flat_index(lines)
    q = billtext.norm(quote)
    if not q:
        return 0
    return sum(1 for m in re.finditer(re.escape(q), flat)
               if not (m.start() and flat[m.start() - 1].isalnum()) and not (m.end() < len(flat) and flat[m.end()].isalnum()))


def merge() -> int:
    parts = sorted(RESEARCH.glob("part-*.json"))
    sections = []
    for p in parts:
        sections += load(p)["sections"]
    sections.sort(key=lambda s: int(s["section"]))
    registry = load(REGISTRY)["agencies"]
    top = lambda a: registry.get(a, {}).get("parent", a)
    deep_all: dict = {}
    for name in DEEP_FILES:
        path = RESEARCH / name
        if not path.exists():
            continue
        deep = load(path)
        covered = set(deep.get("agencies", {}))
        deep_all.update(deep.get("agencies", {}))
        # The closer reading replaces the first pass's office calls for the agencies it covers (and their bureaus).
        overrides = deep.get("action_offices", {})
        for s in sections:
            for a in s["actions"]:
                if a["id"] in overrides:
                    keep = [o for o in a.get("offices", []) if top(o["agency"]) not in covered]
                    a["offices"] = keep + [o for o in overrides[a["id"]] if top(o["agency"]) in covered]
    doc = {
        "_about": __doc__.split("\n\n", 2)[2].split("\n\nResearch input")[0].replace("\n", " "),
        "text": "Senate-passed text of H.R. 2347 (SA 6883 as adopted November 18, 2026)",
        "sections": sections,
        "deep": deep_all,
    }
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    n = sum(len(s["actions"]) for s in sections)
    print(f"agencies: {len(sections)} sections, {n} actions from {len(parts)} parts -> {OUT.relative_to(ROOT)}")
    return 0


def build(errors: list[str], doc: dict | None = None, registry: dict | None = None, passed: dict | None = None) -> dict | None:
    """Check data/agencies.json against the passed text and the registry; add an index by agency."""
    if doc is None:
        if not OUT.exists():
            return None
        doc = load(OUT)
    registry = registry if registry is not None else load(REGISTRY)["agencies"]
    passed = passed if passed is not None else {s["number"]: s for s in load(SECTIONS)["sections"]}
    doc.pop("_about", None)
    seen_ids: set[str] = set()
    seen_secs: set[str] = set()
    index: dict[str, dict[str, list[str]]] = {}

    def add(agency: str, role: str, action: str) -> None:
        for key in {agency, registry.get(agency, {}).get("parent", agency)}:
            index.setdefault(key, {"lead": [], "support": [], "equity": [], "office": []})
            if action not in index[key][role]:
                index[key][role].append(action)

    def span_ok(where: str, sec: dict, text: str, what: str) -> None:
        n = occurrences(sec["lines"], text)
        if n != 1:
            errors.append(f"{where}: {what} is in Sec. {sec['number']} {n} times, not once: {text[:70]!r}")

    for s in doc["sections"]:
        num = s.get("section")
        sec = passed.get(num)
        if not sec:
            errors.append(f"agencies: Sec. {num} is not in the passed text")
            continue
        if num in seen_secs:
            errors.append(f"agencies: Sec. {num} is listed twice")
        seen_secs.add(num)
        s["heading"] = sec["heading"]
        if not s["actions"] and not s.get("none"):
            errors.append(f"agencies Sec. {num}: no actions and no sentence saying why")
        for a in s["actions"]:
            where = f"agencies {a.get('id')}"
            if a.get("id") in seen_ids or not str(a.get("id", "")).startswith(num + "-"):
                errors.append(f"{where}: ids are unique and start with the section number")
            seen_ids.add(a.get("id"))
            if not str(a.get("action", "")).strip():
                errors.append(f"{where}: missing action")
            if a.get("kind") not in KINDS:
                errors.append(f"{where}: unknown kind {a.get('kind')!r}")
            if a.get("deadline"):
                span_ok(where, sec, a["deadline"], "the deadline")
            named = set()
            for role in ("lead", "support"):
                for x in a.get(role, []):
                    ag = x.get("agency")
                    if ag not in registry:
                        errors.append(f"{where}: unknown agency {ag!r} in {role}")
                        continue
                    if role == "lead" and registry[ag]["kind"] == "other" and ag != "all_agencies":
                        errors.append(f"{where}: {ag} cannot lead; the text gives actions to federal agencies")
                    if role == "support" and x.get("role") not in ROLES:
                        errors.append(f"{where}: unknown support role {x.get('role')!r}")
                    if not x.get("span"):
                        errors.append(f"{where}: {role} {ag} has no span from the text")
                    else:
                        span_ok(where, sec, x["span"], f"the {role} span for {ag}")
                    if x.get("via"):
                        span_ok(where, sec, x["via"], f"the via span for {ag}")
                    named.add(ag)
                    add(ag, "lead" if role == "lead" else "support", a["id"])
            for x in a.get("equities", []):
                ag = x.get("agency")
                if ag not in registry:
                    errors.append(f"{where}: unknown agency {ag!r} in equities")
                elif ag in named:
                    errors.append(f"{where}: {ag} is named in the text, so it is not an unnamed equity")
                elif not str(x.get("why", "")).strip():
                    errors.append(f"{where}: equity {ag} has no reason")
                else:
                    add(ag, "equity", a["id"])
            for x in a.get("offices", []):
                ag = x.get("agency")
                if ag not in registry:
                    errors.append(f"{where}: unknown agency {ag!r} in offices")
                elif not (x.get("office") and x.get("why")):
                    errors.append(f"{where}: an office call names the office and says why")
                else:
                    add(ag, "office", a["id"])
    for ag, d in doc.get("deep", {}).items():
        if ag not in registry or registry[ag].get("parent"):
            errors.append(f"agencies deep: {ag} is not a department or agency in the registry")
        for o in d.get("offices", []):
            for aid in o.get("actions", []):
                if aid not in seen_ids:
                    errors.append(f"agencies deep {ag} {o.get('office')}: action {aid} does not exist")
    doc["index"] = {k: v for k, v in sorted(index.items())}
    doc["registry"] = registry
    return doc


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "merge":
        return merge()
    errors: list[str] = []
    doc = build(errors)
    for e in errors:
        print(e)
    if doc is None:
        print("agencies: data/agencies.json does not exist; run merge")
        return 1
    n = sum(len(s["actions"]) for s in doc["sections"])
    print(f"agencies: {len(doc['sections'])} sections, {n} actions, {len(doc['index'])} agencies; {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
