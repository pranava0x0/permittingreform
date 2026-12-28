"""Shared bill-text helpers: locating a quote and splitting a section into paragraphs.

The build and the quote checker both import these, so a cite shown on the site
and a cite checked by the validator come from the same code.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SECTIONS = ROOT / "data/bill/sections.json"

WS_RE = re.compile(r"\s+")


def norm(text: str) -> str:
    """Collapse whitespace. Quote marks and dashes are compared exactly."""
    return WS_RE.sub(" ", text).strip()


def load_sections() -> dict:
    return json.loads(SECTIONS.read_text(encoding="utf-8"))


ABBREV = ("No.", "U.S.C.", "U.S.", "D.C.", "Sec.", "Secs.", "v.", "Cir.", "Inc.", "e.g.", "i.e.")
# A claim that the text is silent ("No export provisions.", "The text does not
# say what notice...") has no passage to cite. It counts as checked only when
# the summary review supports it with no evidence span, and only in these
# shapes: a short "No ..." fragment, or wording that says the text itself is
# silent. A substantive rule ("This permit does not expire", "No suit may rest
# on ...") still needs evidence.
_PREFIX = r"^(?:\[[^\]]*\]\s*)?(?:On the subject of [^:]*:\s*)?"
ABSENCE_RE = re.compile(
    _PREFIX + r"(?:No|None|Not)\b(?:\s+\S+){0,5}\s*\.?$"
    r"|\bThe text (?:does not|adds no|sets no|is silent)\b"
    r"|\b(?:does|do) not (?:name|mention|say)\b"
    r"|\bno express\b|\bwould no longer appear\b|\bunchanged\b|\bnot addressed\b|\bno change\b", re.I)


def is_absence(claim: str) -> bool:
    return bool(ABSENCE_RE.search(claim.strip().rstrip(";")))


def _split(text: str) -> list[str]:
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z0-9“'(])", text)
    merged: list[str] = []
    for part in parts:
        if merged and merged[-1].endswith(ABBREV):
            merged[-1] += " " + part
        else:
            merged.append(part)
    return [p.strip() for p in merged if p.strip()]


def sentence_paragraphs(text: str) -> list[list[str]]:
    """A summary as paragraphs of sentences, every word kept. The page renders
    this, and every sentence, however short, must carry a bill cite: "10 years."
    in a comparison cell says what the bill does as surely as a paragraph does."""
    return [_split(p) for p in text.split("\n\n") if p.strip()]


def sentences(text: str) -> list[str]:
    """The checkable claims in a summary: its sentences, an abbreviation not
    ending one."""
    return [s for para in sentence_paragraphs(text) for s in para]


def flat_index(lines: list[list]) -> tuple[str, list[int]]:
    """Join printed lines with single spaces; return the string and each line's start offset."""
    parts: list[str] = []
    starts: list[int] = []
    pos = 0
    for _, _, text in lines:
        t = norm(text)
        starts.append(pos)
        parts.append(t)
        pos += len(t) + 1
    return " ".join(parts), starts


def quote_hits(flat: str, q: str) -> list[int]:
    """Where a normalized quote starts in normalized text, as whole words: not inside a word or a number."""
    return [m.start() for m in re.finditer(re.escape(q), flat)
            if not (m.start() and (flat[m.start()-1].isalnum() or
                    re.search(r"[0-9][,.]$", flat[:m.start()])))
            and not (m.end() < len(flat) and (flat[m.end()].isalnum() or
                     re.match(r"[,.][0-9]", flat[m.end():])))]


def locate(lines: list[list], quote: str) -> dict | None:
    """Find a verbatim quote in a section. Returns its page and line span, or None."""
    flat, starts = flat_index(lines)
    q = norm(quote)
    if not q:
        return None
    hits = quote_hits(flat, q)
    if not hits:
        return None
    at = hits[0]
    end = at + len(q) - 1

    def line_at(offset: int) -> int:
        lo, hi = 0, len(starts) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if starts[mid] <= offset:
                lo = mid
            else:
                hi = mid - 1
        return lo

    a, b = line_at(at), line_at(end)
    return {"p1": lines[a][0], "l1": lines[a][1], "p2": lines[b][0], "l2": lines[b][1], "count": len(hits)}


ENUM_RE = re.compile(r"^“?\((?P<tok>[a-z]{1,2}|[A-Z]{1,2}|\d{1,2}|[ivxl]{2,8}|[IVXL]{2,8})\)")
SEC_START_RE = re.compile(r"^“?(SEC\.|SECTION|§)\s")
TERMINAL_RE = re.compile(r"([.;:—”]|[;,] and|[;,] or)$")


def enum_level(tok: str, last: dict) -> int:
    """Indent level for a bill enumerator: (a) 1, (1) 2, (A) 3, (i) 4, (I) 5, (aa) 6, (AA) 7."""
    if tok.isdigit():
        return 2
    if tok.islower():
        if len(tok) == 1:
            if tok in "ivx" and last.get(1) != chr(ord(tok) - 1):
                return 4
            return 1
        if len(set(tok)) == 1 and tok[0] not in "ivx":
            return 6
        if len(set(tok)) == 1 and last.get(6) == chr(ord(tok[0]) - 1) * 2:
            return 6
        return 4
    if len(tok) == 2 and len(set(tok)) == 1 and (last.get(3) == "Z" or last.get(3) == chr(ord(tok[0]) - 1) * 2):
        return 3
    if len(tok) == 1:
        if tok in "IVX" and last.get(3) != chr(ord(tok) - 1):
            return 5
        return 3
    if len(set(tok)) == 1 and tok[0] not in "IVX":
        return 7
    return 5


def paragraphs(lines: list[list]) -> list[list]:
    """Group printed lines into paragraphs: [page, line, level, text].

    A paragraph starts at a line that opens with an enumerator or a section
    heading, when the line before it ended a clause. A cross-reference that
    merely wraps to the start of a line ('subsection' / '(a)(2)...') does not
    start one, because the line before it does not end a clause.
    """
    out: list[list] = []
    last: dict = {}
    prev_text = ""
    level = 0
    for page, line_no, text in lines:
        t = norm(text)
        if not t:
            continue
        m = ENUM_RE.match(t)
        sec = SEC_START_RE.match(t)
        opens_quote = t.startswith("“")
        prev_ends = (not out) or bool(TERMINAL_RE.search(out[-1][3])) or bool(SEC_START_RE.match(out[-1][3]))
        if (not out) or (prev_ends and (m or sec or opens_quote)):
            if sec:
                level = 0
            elif m:
                if prev_text.endswith((":", "—")):
                    last.pop(1, None)
                    last.pop(3, None)
                level = enum_level(m.group("tok"), last)
                tok = m.group("tok")
                last[level] = tok
                for deeper in [k for k in last if k > level]:
                    del last[deeper]
            elif out:
                level = max(1, min(level, 2))
            out.append([page, line_no, level, t])
        else:
            out[-1][3] += " " + t
        prev_text = t
    return out


def enclosing(lines: list[list], quote: str) -> tuple[list[list], int, int] | None:
    """The paragraphs of a section and the first and last index of the run that holds a verbatim quote: every
    paragraph the quote touches, plus every subparagraph under the first or last one when it ends in a lead-in
    (':' or '—'), so a list comes whole.
    None when the quote is not in the section."""
    paras = paragraphs(lines)
    flat, starts = "", []
    for p in paras:
        starts.append(len(flat))
        flat += p[3] + " "
    q = norm(quote)
    hits = quote_hits(flat, q) if q else []
    if not hits:
        return None
    at = hits[0]
    i = max(k for k, s in enumerate(starts) if s <= at)
    j = max(k for k, s in enumerate(starts) if s <= at + len(q) - 1)
    if paras[j][3].endswith((":", "—")) or paras[i][3].endswith((":", "—")):
        while j + 1 < len(paras) and paras[j + 1][2] > paras[i][2]:
            j += 1
    return paras, i, j


def enclosing_text(lines: list[list], quote: str) -> str | None:
    """The full statutory text around a verbatim quote (see enclosing), one paragraph per line."""
    hit = enclosing(lines, quote)
    return "\n".join(p[3] for p in hit[0][hit[1]:hit[2] + 1]) if hit else None


# Short names for the acts the bill amends most; any other act keeps its full name.
ACT_ABBR = {
    "Federal Power Act": "FPA", "National Environmental Policy Act of 1969": "NEPA", "NEPA": "NEPA",
    "Comprehensive Environmental Response, Compensation, and Liability Act of 1980": "CERCLA",
    "Federal Water Pollution Control Act": "CWA", "Endangered Species Act of 1973": "ESA",
    "Outer Continental Shelf Lands Act": "OCSLA", "Clean Air Act": "CAA", "Energy Policy Act of 2005": "EPAct 2005",
    "Infrastructure Investment and Jobs Act": "IIJA", "Atomic Energy Act of 1954": "AEA", "Natural Gas Act": "NGA",
    "Federal Land Policy and Management Act of 1976": "FLPMA", "Coastal Zone Management Act of 1972": "CZMA",
    "Mineral Leasing Act": "MLA", "Nuclear Energy Innovation and Modernization Act": "NEIMA",
}
AMENDS_RE = re.compile(r"(?:([Ss]ection) ([0-9][0-9A-Za-z-]*(?: [a-z]\.)?)((?:\([0-9A-Za-z]+\))*)|(?:[Pp]art|[Tt]itle|[Ss]ubtitle|[Cc]hapter) [0-9A-Z][^ ]*) "
                       r"of (?:the )?(Public Law \d+[–-]\d+|(?:[A-Z][\w’'-]*|of|and|the|for|on|\d{1,4}|,| )+?)\s*\(")
# "The Federal Power Act is amended", "The Act of February 5, 1948 (62 Stat. 17), is amended", "The first section of ...".
WHOLE_ACT_RE = re.compile(r"\b[Tt]he (first section of the )?((?:(?:[A-Z][\w’'-]*|of|and|the|for|on|\d{4}|,) )*?Act"
                          r"(?: of (?:[A-Z][a-z]+ \d{1,2}, )?\d{4})?)(?: \([^)]*(?:\([^)]*\)[^)]*)*\))*,? is amended")
USC_RE = re.compile(r"[Ss]ection ([0-9][0-9A-Za-z-]*)((?:\([0-9A-Za-z]+\))*) of title (\d+), United States Code")
QSEC_RE = re.compile(r"^“+(?:SEC\.|§)\s*([0-9][0-9A-Za-z-]*)\.")
# A sentence that changes an act. A sentence that only refers to one ("to carry out section 7 of the Endangered
# Species Act") does not make the text after it part of that act.
AMENDING_RE = re.compile(r"\bis (?:further )?amended\b|\bby (?:striking|inserting|adding|redesignating)\b")
INTO_RE = re.compile(r"^\([0-9A-Za-z]+\) in (?:subsection|paragraph|subparagraph|clause|subclause) ((?:\([0-9A-Za-z]+\))+)")


def cite(lines: list[list], bill_section: str, index: int) -> str:
    """Where paragraph `index` of a bill section sits: '§2103 FPA §224(a)' for text the section writes into an
    act, '§2108(b)(1)' for the bill's own text. Built from the amending instruction ('Section 104(k) of ...',
    'in paragraph (2)') and the enumerators above the paragraph."""
    act = sec = None
    base, into, qpath, bpath = "", {}, {}, {}
    for k, (_, _, level, t) in enumerate(paragraphs(lines)[:index + 1]):
        quoted = t.startswith("“")
        m = ENUM_RE.match(t)
        here = False
        if quoted:
            h = QSEC_RE.match(t)
            if h:
                sec, base, into, qpath = h.group(1), "", {}, {}
            elif m:
                qpath = {lv: tok for lv, tok in qpath.items() if lv < level}
                qpath[level] = m.group("tok")
        else:
            qpath = {}
            if m:
                bpath = {lv: tok for lv, tok in bpath.items() if lv < level}
                bpath[level] = m.group("tok")
                into = {lv: tok for lv, tok in into.items() if lv < level}
            amending = bool(AMENDING_RE.search(t))
            # Words the instruction inserts or strikes ("“... under section 104(a) of the ... Act”") name no target.
            bare = re.sub(r"“[^”]*”", "“”", t)
            u, a, w = (USC_RE.search(bare), AMENDS_RE.search(bare), WHOLE_ACT_RE.search(bare)) if amending else (None, None, None)
            i = INTO_RE.match(t)
            if u:
                act, sec, base, into, here = f"{u.group(3)} U.S.C.", u.group(1), u.group(2), {}, True
            elif a:
                act, into = a.group(4).strip(" ,"), {}
                sec, base = (a.group(2).replace(" ", "").rstrip("."), a.group(3)) if a.group(1) else (None, "")
                here = bool(sec)
            elif w:
                act, sec, base, into = w.group(2).strip(" ,"), ("1" if w.group(1) else None), "", {}
            elif i:
                into[level] = i.group(1)
            if amending and not (u or a or w) and re.search(r"\b(?:[Ss]ection|[Tt]itle|[Pp]art) \S+ of\b", bare):
                act = sec = None  # it amends a law this parser cannot name: cite the bill's own numbering
            # An instruction that itself changes words ("(1) in subparagraph (A), by striking ...") sits in the act.
            here = here or bool(amending and act and sec and not (u or a or w))
        if k == index:
            if (quoted or here) and act:
                name = ACT_ABBR.get(act, act)
                if not sec:
                    return f"§{bill_section} {name}"
                into_ = into
                toks = re.findall(r"\(([0-9A-Za-z]+)\)", base + "".join(into_[lv] for lv in sorted(into_)))
                rest = [qpath[lv] for lv in sorted(qpath)]
                if toks and rest and toks[-1] == rest[0]:
                    rest = rest[1:]
                elif toks and rest and enum_level(toks[-1], {}) == enum_level(rest[0], {}):
                    toks = toks[:-1]  # "in clause (i)" then a new "(ii)": a sibling of the clause, not inside it
                return f"§{bill_section} {name} §{sec}" + "".join(f"({x})" for x in toks + rest)
            return f"§{bill_section}" + "".join(f"({bpath[lv]})" for lv in sorted(bpath))
    return f"§{bill_section}"


def review_fingerprint() -> str:
    """Bind summary-check coverage to its complete set of input documents."""
    paths = ["bill/sections.json", "bill/analysis.json", "compare.json", "overview.json", "communities.json", "datacenters.json",
             "prior_bills/speed_act_hr4776_eh.json", "prior_bills/epra_2024_s4753_rs.json"]
    h = hashlib.sha256()
    for name in paths:
        h.update(name.encode())
        h.update((ROOT / "data" / name).read_bytes())
    return h.hexdigest()
