#!/usr/bin/env python3
"""Fail if a document in the repository carries a figure that looks like the client's money.

Non-negotiable 11: the repository is public. The client's files never enter it (.gitignore),
but her figures did, quoted in the decisions log as evidence: branch totals to the agora
(M-026, D-044). This gate stops the next one. A result is written as a relation ("to the
agora", "exactly twice the refunds"), never as the amount.

What it looks for, in every tracked Markdown file: an amount of ten thousand or more,
written with separators, that has agorot (1,424,662.21) or a currency mark beside it
(ILS 612,000, ₪116,731). Worked examples (the client's "worth ILS 2,100") and our own
costs (hosting, ILS 1,175 a year) are below that and pass; so do counts of rows (20,921).

Usage:
    python scripts/check_public_repo.py [root]

Exit codes: 0 clean, 1 a figure found (each one is printed with its file and line).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# Ten thousand or more, written with separators: a branch's week, not a worked example.
_LARGE = r"(?:\d{2,3}(?:,\d{3})+|\d(?:,\d{3}){2,})"
FIGURE = re.compile(
    rf"\b{_LARGE}\.\d{{2}}\b"  # 1,424,662.21 · 38,336.11
    rf"|(?:ILS|₪)\s?{_LARGE}"  # ILS 612,000 · ₪116,731.15
    rf"|\b{_LARGE}\s?(?:ILS|₪)"  # 612,000 ILS
)


def documents(root: Path) -> list[Path]:
    try:
        tracked = subprocess.run(["git", "ls-files", "*.md"], cwd=root, capture_output=True, text=True, check=True)
        return [root / line for line in tracked.stdout.splitlines() if line]
    except (OSError, subprocess.CalledProcessError):
        return sorted(root.rglob("*.md"))


def findings(paths: list[Path]) -> list[str]:
    found = []
    for path in paths:
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for match in FIGURE.finditer(line):
                found.append(f"{path}:{number}: {match.group()}")
    return found


def main(argv: list[str]) -> int:
    root = Path(argv[0]) if argv else Path(__file__).resolve().parents[1]
    found = findings(documents(root))
    for line in found:
        print(line)
    if found:
        print(f"check_public_repo: {len(found)} figure(s) that look like the client's money (NN-11, D-044)")
        return 1
    print("check_public_repo: ok -- no client figures in the documents")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
