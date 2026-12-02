#!/usr/bin/env python3
"""Read a House roll-call vote from the Clerk's XML, and fetch a new one.

  python3 tools/house_roll_call.py 332            # fetch roll 332 into data/votes/house/ and print its record
  python3 tools/house_roll_call.py 332 --offline  # re-read the committed file; no network

The XML for every House roll call in data/votes.json (`house_roll_calls`) is committed under
data/votes/house/. The build re-reads each file and fails if the tally, the result or any member's vote
in votes.json differs from it. Members are keyed by Bioguide id, the Clerk's `name-id`, so a name the
Clerk shortens ("Boyle (PA)") never has to be matched by hand. `question` (plain words) is written by hand.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/votes/house"
URL = "https://clerk.house.gov/evs/{year}/roll{number:03d}.xml"
# Fields of a house_roll_calls entry that are copied from the XML and must equal it.
COPIED = ("number", "date", "official_question", "result", "yeas", "nays", "present", "not_voting")
# The Clerk's vote words, in the order the page lists them.
CAST = ("Yea", "Nay", "Present", "Not Voting")


def read(path: Path) -> dict:
    """The fields votes.json copies from one House roll-call XML file."""
    root = ElementTree.parse(path).getroot()
    meta = root.find("vote-metadata")

    def text(node, tag: str) -> str:
        return " ".join((node.findtext(tag) or "").split())

    totals = meta.find("vote-totals/totals-by-vote")
    members = []
    for rv in root.iter("recorded-vote"):
        leg = rv.find("legislator")
        vote = text(rv, "vote")
        # The Clerk writes "Aye"/"No" on a recorded vote and "Yea"/"Nay" on a yea-and-nay vote; keep one vocabulary.
        vote = {"Aye": "Yea", "No": "Nay"}.get(vote, vote)
        members.append([leg.get("name-id"), " ".join((leg.text or "").split()), leg.get("party"), leg.get("state"), vote])
    return {
        "number": int(text(meta, "rollcall-num")),
        "date": datetime.strptime(text(meta, "action-date"), "%d-%b-%Y").strftime("%Y-%m-%d"),
        "time": text(meta, "action-time"),
        "legis": text(meta, "legis-num"),
        "official_question": text(meta, "vote-question"),
        "result": text(meta, "vote-result"),
        "yeas": int(text(totals, "yea-total") or 0),
        "nays": int(text(totals, "nay-total") or 0),
        "present": int(text(totals, "present-total") or 0),
        "not_voting": int(text(totals, "not-voting-total") or 0),
        "members": members,
    }


def differences(rc: dict, raw: dict) -> list[str]:
    """What a votes.json House roll call says that the Clerk's XML does not."""
    out = [f"{key} is {rc.get(key)!r}, the Clerk's file says {raw[key]!r}" for key in COPIED if rc.get(key) != raw[key]]
    ours = {m[0]: (m[2], m[3], m[4]) for m in rc["members"]}
    theirs = {m[0]: (m[2], m[3], m[4]) for m in raw["members"]}
    for who in sorted(set(ours) | set(theirs)):
        if who not in theirs:
            out.append(f"{who} is not in the Clerk's file")
        elif who not in ours:
            out.append(f"{who} is in the Clerk's file and missing here")
        elif ours[who] != theirs[who]:
            out.append(f"{who} is {ours[who]} here and {theirs[who]} in the Clerk's file")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("number", type=int, help="the House roll-call number")
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--offline", action="store_true", help="re-read the committed XML instead of fetching it")
    args = ap.parse_args()
    url = URL.format(year=args.year, number=args.number)
    path = RAW / f"roll{args.number}.xml"
    if not args.offline:
        req = urllib.request.Request(url, headers={"User-Agent": "permittingreform-tracker"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            body = resp.read()
        if b"<rollcall-vote>" not in body:
            print(f"house_roll_call: {url} did not return a roll-call file", file=sys.stderr)
            return 2
        RAW.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    rec = read(path)
    rec["url"] = url
    print(json.dumps(rec, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
