"""What a section page of the law shows under its actions, each part closed until tapped:

- the passages of existing law the section changes, struck and inserted words in place (tools/asamended.py);
- how the section's text changed between the September 30 draft, the November 7 substitute and the signed text
  (data/bill/substitute_diff.json, substitute_notes.json and passed_changes.json);
- the summary, key points and quoted passages (data/bill/analysis.json and data/bill/signed_summaries.json).

The summaries in analysis.json were written and checked against the September 30 draft. A section page reads the
signed text, so a draft summary shows only where the section's words are the same in all three texts: the comparison
calls the section unchanged (or only renumbered) and no later wording change is listed for it. signed_summaries.json
holds the summaries read against the signed text: every section whose words changed, and any other section a later
read corrected. It wins over the draft summary. A section with neither is an error. A quoted passage must be in the signed section word for word.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

import asamended

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SAME = ("unchanged", "moved")  # statuses in substitute_diff.json whose words did not change
e = html.escape


def load(errors: list[str]) -> dict[str, dict]:
    """By signed section number: `code` (passages of existing law), `congress` (the section's path through the three
    texts) and `summary`."""
    diff = json.loads((DATA / "bill/substitute_diff.json").read_text(encoding="utf-8"))
    notes = json.loads((DATA / "bill/substitute_notes.json").read_text(encoding="utf-8"))
    late = json.loads((DATA / "bill/passed_changes.json").read_text(encoding="utf-8"))["changes"]
    analysis = json.loads((DATA / "bill/analysis.json").read_text(encoding="utf-8"))["sections"]
    passed = {s["number"]: asamended.norm(" ".join(l[2] for l in s["lines"]))
              for s in json.loads((DATA / "bill/passed_sections.json").read_text(encoding="utf-8"))["sections"]}
    signed = json.loads((DATA / "bill/signed_summaries.json").read_text(encoding="utf-8"))["sections"]
    code = asamended.redlines(errors)
    out: dict[str, dict] = {}
    for r in diff["rows"]:
        if not r.get("new"):
            continue
        n = r["new"]["n"]
        if n not in passed:
            errors.append(f"section_details: substitute_diff row {r['id']} is section {n}, which the signed text does not have")
            continue
        old = (r.get("old") or {}).get("n")
        after = [c for c in late if c["section"] == n]
        congress = {"status": r["status"], "id": r["id"], "draft": old, "struck": r.get("struck", 0), "inserted": r.get("inserted", 0),
                    "points": [p["t"] for p in notes.get(r["id"], {}).get("points", [])], "late": after}
        d: dict = {"code": code.get(n, []), "congress": congress}
        a = analysis.get(old) if old else None
        same = r["status"] in SAME and not after
        # A summary read against the signed text wins. A draft summary stands alone only where the words never changed.
        src = signed.get(n) or (a if same else None)
        if not src:
            errors.append(f"section_details: section {n} has no summary read against the signed text")
        else:
            quotes = [q for q in src["quotes"] if asamended.norm(q["text"]) in passed[n]]
            if n in signed and len(quotes) != len(src["quotes"]):
                errors.append(f"section_details: a quote in signed_summaries.json for section {n} is not in the signed text")
            d["summary"] = {"plain": src["plain"], "points": src["key_points"], "before": src.get("vs_current_law", ""), "quotes": quotes}
        out[n] = d
    for n in signed:
        if n not in out:
            errors.append(f"section_details: signed_summaries.json has section {n}, which the signed text does not have")
    for n in code:
        if n not in out:
            errors.append(f"section_details: statute_as_amended names section {n}, which the signed text does not have")
    return out


def first_sentence(text: str) -> str:
    """The first sentence of a summary. An abbreviation's period ("U.S. Code") does not end it."""
    m = re.search(r"(?<![A-Z])[.!?](?=\s+[A-Z])", text)
    return text[:m.end()] if m else text


def fold(label: str, tail: str, body: str, cls: str = "") -> str:
    return (f'<details class="dgroup{" " + cls if cls else ""}"><summary><span class="gd">{e(label)}</span>'
            f'<span class="ft">{e(tail)}</span></summary>{body}</details>')


def runs(segments: list[tuple[str, str]]) -> str:
    """Runs as HTML. A space parts struck words from the words that replace them."""
    out, last = [], ""
    for kind, text in segments:
        t = e(text).replace("\n", "<br>")
        if kind == "eq":
            out.append(t)
        else:
            out.append((" " if kind == "ins" and last == "del" else "") + f"<{kind}>{t}</{kind}>")
        last = kind
    return "".join(out)


def code_fold(code: list[dict]) -> str:
    if not code:
        return ""
    rows = []
    for p in code:
        cite = (f'<a href="{e(p["source"])}">{e(p["law"])}</a>' if p["source"] else e(p["law"])) if p["law"] else ""
        label = " · ".join(filter(None, [cite, "new text" if p["new"] else ""]))
        lead = "".join(f'<span class="uctx">{e(c)}</span>' for c in p["context"])
        rows.append(f'<li class="orow" id="c-{e(p["id"])}"><span class="who">{label}</span>{lead}<p class="usc">{runs(p["segments"])}</p></li>')
    k = len(code)
    key = '<p class="fold-p key"><del>struck</del> <ins>inserted</ins> · existing law as the U.S. Code reads at govinfo</p>'
    return fold("What it changes in the U.S. Code", f'{k} passage{"" if k == 1 else "s"}', f'{key}<ol class="orows">{"".join(rows)}</ol>', "dfold")


def congress_part(c: dict, app: str, section: str) -> str:
    """The section's path from the September 30 draft to the signed text: a fold where it changed, one line where
    it did not."""
    was = f" (Sec. {e(c['draft'])} in the draft)" if c["draft"] and c["draft"] != section else ""
    if c["status"] in SAME and not c["late"]:
        return f'<p class="src">Same words in the September 30 draft{was}, the November 7 substitute and the signed text.</p>'
    body = []
    if c["status"] == "new":
        tail = "added November 7"
        body.append('<p class="fold-p">The September 30 draft had no such section. The sponsors added it in their November 7 substitute.</p>')
    elif c["status"] == "edited":
        tail = "edited November 7"
        body.append(f'<p class="fold-p">The November 7 substitute struck {c["struck"]} word{"" if c["struck"] == 1 else "s"} of the '
                    f'September 30 draft{was} and inserted {c["inserted"]}.</p>')
    else:
        tail = "edited before passage"
    if c["points"]:
        body.append(f'<ul class="fold-p pts">{"".join(f"<li>{e(t)}</li>" for t in c["points"])}</ul>')
    for ch in c["late"]:
        body.append(f'<p class="fold-p">After November 7: {e(ch["note"])}</p>'
                    f'<p class="fold-p usc"><del>{e(ch["old"])}</del> <ins>{e(ch["new"])}</ins></p>')
    if c["status"] == "edited":
        body.append(f'<p class="fold-p"><a href="../{app}#/amendments/sec/{e(c["id"])}">Every edit, word by word</a></p>')
    return fold("How the text changed in Congress", tail, "".join(body), "dfold")


def summary_fold(s: dict | None) -> str:
    if not s:
        return ""
    body = [f'<p class="fold-p">{e(s["plain"])}</p>']
    if s["points"]:
        body.append(f'<ul class="fold-p pts">{"".join(f"<li>{e(t)}</li>" for t in s["points"])}</ul>')
    if s["before"]:
        body.append(f'<p class="fold-p"><b>Against earlier law.</b> {e(s["before"])}</p>')
    for q in s["quotes"]:
        body.append(f'<blockquote class="fold-q">{e(q["text"])}<span class="who">{e(q["why"])}</span></blockquote>')
    k = len(s["quotes"])
    tail = "AI-written" + (f' · {k} quote{"" if k == 1 else "s"}' if k else "")
    return fold("Summary and key text", tail, "".join(body), "dfold")


def lede(d: dict) -> str:
    s = d.get("summary")
    return f'<p class="lede">{e(first_sentence(s["plain"]))}</p>' if s else ""


def folds(d: dict, app: str, section: str) -> str:
    return "".join([code_fold(d["code"]), summary_fold(d.get("summary")), congress_part(d["congress"], app, section)])
