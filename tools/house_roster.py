#!/usr/bin/env python3
"""Fetch the Clerk of the House's member list into data/house/roster.json.

  python3 tools/house_roster.py            # fetch the Clerk's XML, save it, and rewrite the roster
  python3 tools/house_roster.py FILE.xml   # read a saved copy instead; no network

The Clerk's XML is saved beside the roster as data/house/MemberData.xml, as fetched. A test parses
that file again and compares the result with roster.json, so the member count and each member's
party and district can be checked offline. To re-parse the saved copy, pass its path.

data/house.json names a member by Bioguide id only. The build takes the name, party, state
and district from this roster, and counts the voting members with no statement on record
against it, so the page never types a member's party or district by hand.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
ROSTER = ROOT / "data/house/roster.json"
RAW = ROOT / "data/house/MemberData.xml"
URL = "https://clerk.house.gov/xml/lists/MemberData.xml"
# Delegates and the Resident Commissioner sit in the House and cannot vote on passage.
NON_VOTING = ("Delegate", "Resident Commissioner")


def read(raw: bytes) -> dict:
    root = ElementTree.fromstring(raw)
    published = datetime.strptime(root.attrib["publish-date"], "%B %d, %Y").strftime("%Y-%m-%d")
    members, vacant = [], []
    for m in root.find("members"):
        info = m.find("member-info")
        state = info.find("state").attrib["postal-code"]
        district = (info.findtext("district") or "").strip()
        seat = "".join(c for c in district if c.isdigit()) or "AL"  # "At Large", "Delegate" and "Resident Commissioner" have no number
        if not (info.findtext("bioguideID") or "").strip():
            vacant.append(f"{state}-{seat}")
            continue
        # [Bioguide id, name as the Clerk prints it, party, state, district, votes on passage]
        members.append([info.findtext("bioguideID").strip(), " ".join(info.findtext("official-name").split()),
                        info.findtext("party").strip(), state, seat, district not in NON_VOTING])
    return {"source": URL, "published": published, "vacant": vacant, "members": sorted(members, key=lambda r: (r[3], r[4].zfill(2)))}


def render(doc: dict) -> str:
    """The roster file's text: one member per line, so a seat change is a one-line diff."""
    body = ",\n".join(json.dumps(r, ensure_ascii=False) for r in doc["members"])
    head = json.dumps({k: doc[k] for k in ("source", "published", "vacant")}, ensure_ascii=False)[:-1]
    return f'{head}, "members": [\n{body}\n]}}\n'


def main() -> int:
    if len(sys.argv) > 1:
        raw = Path(sys.argv[1]).read_bytes()
    else:
        req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read()
    doc = read(raw)
    if len(doc["members"]) < 400:
        print(f"house_roster: only {len(doc['members'])} members read; the Clerk's file may have changed shape", file=sys.stderr)
        return 1
    ROSTER.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_bytes(raw)  # the bytes the roster was read from, kept as the evidence for it
    ROSTER.write_text(render(doc), encoding="utf-8")
    voting = sum(1 for r in doc["members"] if r[5])
    print(f"house_roster: {len(doc['members'])} members ({voting} vote on passage), {len(doc['vacant'])} vacant seats, Clerk's list of {doc['published']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
