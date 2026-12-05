"""scripts/check_public_repo.py: no figure that looks like the client's money in a public
document (NN-11, M-026, D-044)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_public_repo.py"
_spec = importlib.util.spec_from_file_location("check_public_repo", SCRIPT)
assert _spec and _spec.loader
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)


@pytest.mark.parametrize("line", [
    "branch totals ₪1,424,662.21 without Tulkarem",
    "ILS 38,336.11 in rejected rows",
    "all six Qalqilya files held — ILS 612,000 visible",
    "Qalqilya 116,731.15",
    "about 612,000 ILS",
])
def test_the_clients_figures_are_caught(line: str, tmp_path: Path) -> None:
    doc = tmp_path / "notes.md"
    doc.write_text(line, encoding="utf-8")
    assert check.findings([doc])


@pytest.mark.parametrize("line", [
    "includes 34 rows with no product, worth ILS 2,100",  # the client's worked example
    "budgeted at ILS 1,175 for the year",  # our own hosting cost
    "| Uploaded | 20,921 | the CLI figure |",  # a count of rows
    "`1,234.50` and `1.234,50`",  # a parsing example
    "₪250K on an axis",
])
def test_examples_costs_and_counts_pass(line: str, tmp_path: Path) -> None:
    doc = tmp_path / "notes.md"
    doc.write_text(line, encoding="utf-8")
    assert check.findings([doc]) == []


def test_the_repository_itself_is_clean() -> None:
    assert check.main([str(SCRIPT.parents[1])]) == 0
