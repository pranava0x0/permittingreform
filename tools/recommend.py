#!/usr/bin/env python3
"""Key action, open questions, recommended supporting agencies and DOE offices for each action (CSV and Excel only).

  python3 tools/recommend.py merge    # research -> data/recommendations.json
  python3 tools/recommend.py check

These are judgment calls, not what the text says. For each action: the action in a few words, questions the
text leaves open, agencies the text does not name that an
implementer should bring in (each with a reason), and, where DOE has a part, the DOE office that would most
likely take point and the offices that would support it.

Research input: the agencies with a stake in data/agencies.json, the 2026-12-01 closer reading
(data/research/topics/agencies-2026-12-01/deep*.json) and data/research/topics/recommend-2026-12-03/ (recommend.json, manual.json, questions-*.json).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data/recommendations.json"
AGENCIES = ROOT / "data/agencies.json"
REGISTRY = ROOT / "data/agency_registry.json"
DEEP = ROOT / "data/research/topics/agencies-2026-12-01"
REC = ROOT / "data/research/topics/recommend-2026-12-03"
PLACEHOLDERS = {"acting_agency", "lead_agency", "all_agencies"}
# DOE offices on the November 20, 2025 organization chart or energy.gov, plus DOE's bureaus.
# The DOE offices a row may name, with the short form the implementation workbook writes ("OE").
DOE_OFFICES = {
    "Office of Electricity": "OE", "Office of NEPA Policy and Compliance": "ONPC",
    "Office of Energy Dominance Financing": "EDF", "Office of Nuclear Energy": "NE",
    "Office of Environment, Health, Safety and Security": "EHSS",
    "Office of Critical Minerals and Energy Innovation": "CMEI", "Office of Environmental Management": "EM",
    "Office of the Under Secretary of Energy": "S3", "Energy Information Administration": "EIA",
    "Bonneville Power Administration": "BPA", "Western Area Power Administration": "WAPA",
    "Southwestern Power Administration": "SWPA", "Southeastern Power Administration": "SEPA",
}
# Names in the closer reading that are not offices on the chart.
RENAME = {"Administrators of the four power marketing administrations": ["Bonneville Power Administration",
          "Western Area Power Administration", "Southwestern Power Administration", "Southeastern Power Administration"],
          "Office of Energy Statistics": ["Energy Information Administration"]}


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def merge() -> int:
    reg = load(REGISTRY)["agencies"]
    doe = {k for k, v in reg.items() if k == "doe" or v.get("parent") == "doe"}
    parent = lambda k: reg.get(k, {}).get("parent")

    def related(x: str, y: str) -> bool:
        """The same agency, or a bureau and its own department. Sibling bureaus stay distinct."""
        return x == y or parent(x) == y or parent(y) == x
    deep: dict[str, list] = {}
    for f in sorted(DEEP.glob("deep*.json")):
        for aid, xs in load(f)["action_offices"].items():
            deep.setdefault(aid, []).extend(xs)
    rec = load(REC / "recommend.json")["actions"] if (REC / "recommend.json").exists() else {}
    manual = load(REC / "manual.json")["doe"]
    qs: dict[str, dict] = {}
    for f in sorted(REC.glob("questions-*.json")):
        qs.update(load(f)["actions"])
    out = {}
    for s in load(AGENCIES)["sections"]:
        for a in s["actions"]:
            aid = a["id"]
            named = {x["agency"] for r in ("lead", "support") for x in a.get(r, [])}
            sup: dict[str, str] = {}

            def offer(ag: str, why: str) -> None:
                if ag in PLACEHOLDERS or any(related(ag, k) for k in named | set(sup)):
                    return
                sup[ag] = why
            for e in a.get("equities", []):
                offer(e["agency"], e["why"])
            for o in deep.get(aid, []):
                offer(o["agency"], o["why"])
            for x in rec.get(aid, {}).get("supporting", []):
                offer(x["agency"], x["why"])
            row = {"key_action": qs.get(aid, {}).get("key_action", ""), "open_questions": qs.get(aid, {}).get("open_questions", []),
                   "supporting": [{"agency": k, "why": v} for k, v in sup.items()]}
            if not sup and rec.get(aid, {}).get("none_why"):
                row["none_why"] = rec[aid]["none_why"]
            offices = [n for o in deep.get(aid, []) if o["agency"] in doe for n in RENAME.get(o["office"], [o["office"]])]
            why = next((o["why"] for o in deep.get(aid, []) if o["agency"] in doe), "")
            if aid in manual:
                offices, why = [manual[aid]["lead"], *manual[aid]["support"]], manual[aid]["why"]
            elif not offices and rec.get(aid, {}).get("doe_lead_office"):
                offices = [rec[aid]["doe_lead_office"], *rec[aid].get("doe_support_offices", [])]
                why = next((x["why"] for x in rec[aid]["supporting"] if x["agency"] in doe), "")
            offices = list(dict.fromkeys(offices))
            if offices:
                row["doe"] = {"lead": offices[0], "support": offices[1:], "why": why}
            out[aid] = row
    doc = {"_about": __doc__.split("\n\n", 2)[2].split("\n\nResearch input")[0].replace("\n", " "), "actions": out}
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    n_doe = sum(1 for r in out.values() if "doe" in r)
    n_sup = sum(1 for r in out.values() if r["supporting"])
    print(f"recommendations: {len(out)} actions, {n_sup} with supporting agencies, {n_doe} with DOE offices -> {OUT.relative_to(ROOT)}")
    return 0


def check(errors: list[str]) -> dict:
    """Every action has a row; agencies are in the registry and not named by the text; DOE offices are on the list;
    an action with no supporting agency says why; DOE offices only where DOE has a part."""
    doc = load(OUT)
    reg = load(REGISTRY)["agencies"]
    doe = {k for k, v in reg.items() if k == "doe" or v.get("parent") == "doe"}
    acts = {a["id"]: a for s in load(AGENCIES)["sections"] for a in s["actions"]}
    rows = doc["actions"]
    for aid in acts.keys() - rows.keys():
        errors.append(f"recommendations: {aid} has no row; run tools/recommend.py merge")
    for aid in rows.keys() - acts.keys():
        errors.append(f"recommendations: {aid} is not an action")
    for aid, r in rows.items():
        a = acts.get(aid)
        if not a:
            continue
        if not 3 <= len(r.get("key_action", "").split()) <= 8 or r["key_action"].endswith("."):
            errors.append(f"recommendations {aid}: key_action is 3 to 8 words with no period: {r.get('key_action')!r}")
        if len(r.get("open_questions", [])) > 3:
            errors.append(f"recommendations {aid}: at most 3 open questions")
        for q in r.get("open_questions", []):
            if not q.endswith("?") or len(q.split()) > 25:
                errors.append(f"recommendations {aid}: an open question is one question of 25 words or fewer: {q[:60]!r}")
        named = {x["agency"] for k in ("lead", "support") for x in a.get(k, [])}
        for x in r["supporting"]:
            if x["agency"] not in reg or x["agency"] in PLACEHOLDERS:
                errors.append(f"recommendations {aid}: unknown agency {x['agency']!r}")
            if x["agency"] in named:
                errors.append(f"recommendations {aid}: {x['agency']} is named in the text")
            if not x.get("why", "").strip():
                errors.append(f"recommendations {aid}: {x['agency']} has no reason")
        if not r["supporting"] and not r.get("none_why"):
            errors.append(f"recommendations {aid}: no supporting agency and no sentence saying why")
        if "doe" in r:
            for o in [r["doe"]["lead"], *r["doe"]["support"]]:
                if o not in DOE_OFFICES:
                    errors.append(f"recommendations {aid}: {o!r} is not a DOE office on the list")
            for o in DOE_OFFICES:
                if o in r["doe"]["why"] and o not in [r["doe"]["lead"], *r["doe"]["support"]]:
                    errors.append(f"recommendations {aid}: the reason names {o} but the row leaves it out")
            involved = named | {x["agency"] for x in r["supporting"]}
            if not involved & doe:
                errors.append(f"recommendations {aid}: DOE offices given but DOE has no part")
    return rows


def main() -> int:
    if (sys.argv[1:] or ["check"])[0] == "merge":
        return merge()
    errors: list[str] = []
    check(errors)
    for e in errors:
        print(e)
    print(f"recommendations: {len(errors)} error(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
