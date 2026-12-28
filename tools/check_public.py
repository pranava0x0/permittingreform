#!/usr/bin/env python3
"""The repository is public: fail on personal paths, computer names, private emails and keys.

  python3 tools/check_public.py                    # every tracked file
  python3 tools/check_public.py --commits RANGE    # also the names, emails and messages of those commits
  git config core.hooksPath tools/hooks            # once per clone: run it before every push

The patterns are general, so the check itself reveals nothing. Findings print the place, never the text.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "home folder path": rb"/Users/[A-Za-z]|/home/(?!user\b|runner\b)[a-z]+/|-Users-[A-Za-z]",
    "computer name": rb"\b[Mm]ac ?[Mm]ini\b|\b[Mm]ac ?[Bb]ook|\.mynetworksettings\.com",
    "session branch name": rb"\bjam/[a-z0-9]+(?:-[a-z0-9]+)+",
    "session or project link": rb"claude\.ai/code/(?:session_|project/)\w",
    "key or token": rb"\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_\w{30,}|\bsk-(?:ant|proj)-[\w-]{20,}"
                    rb"|\bsk-[A-Za-z0-9]{32,}|\bAIza[\w-]{35}|-----BEGIN [A-Z ]*PRIVATE KEY",
}
CHECKS = {what: re.compile(p) for what, p in PATTERNS.items()}
SKIP = {"tools/check_public.py", "tests/test_public_text.py"}  # they hold the patterns and made-up examples
AUTHORS = {"pranava0x0", "GitHub", "github-actions[bot]", "dependabot[bot]"}


def git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def findings(where: str, data: bytes) -> list[str]:
    return [f"{where}:{data.count(bytes([10]), 0, m.start()) + 1}: {what}"
            for what, check in CHECKS.items() for m in check.finditer(data)]


def tracked() -> list[str]:
    names = [n for n in git("ls-files", "-z").decode().split("\0") if n and n not in SKIP and (ROOT / n).is_file()]
    if len(names) < 100:
        raise SystemExit(f"git listed only {len(names)} files, so nothing was really checked")
    return names


def commit_findings(sha: str, meta: str) -> list[str]:
    """`meta` is author name, author email, committer name, committer email, then the message."""
    a_name, a_mail, c_name, c_mail, message = meta.split("\n", 4)
    out = [f"{sha}: commit name is not on the list of allowed names" for n in {a_name, c_name} if n not in AUTHORS]
    out += [f"{sha}: commit email is not a no-reply address" for m in {a_mail, c_mail}
            if not re.search(r"(^|[.@])(users\.noreply\.github\.com|noreply@github\.com)$", m)]
    if re.search(r"^co-authored-by:", message, re.I | re.M):
        out.append(f"{sha}: message names a co-author; credit an agent in plain words instead")
    return out + findings(f"{sha} message", message.encode())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--commits", metavar="RANGE", nargs=argparse.REMAINDER)
    args = ap.parse_args()
    names, found = tracked(), []
    for n in names:
        found += findings(n, (ROOT / n).read_bytes())
    checked = 0
    if args.commits:
        for sha in git("rev-list", *args.commits).decode().split():
            checked += 1
            found += commit_findings(sha[:9], git("log", "-1", "--format=%an%n%ae%n%cn%n%ce%n%B", sha).decode())
    print(f"check_public: {len(names)} files, {checked} commits, {len(found)} finding(s)")
    for f in found[:40]:
        print("  " + f)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
