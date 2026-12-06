"""M-025: `manage sample-file` writes one synthetic branch file, as the seed makes it.

The end-to-end tests upload it, and so can anyone trying an upload by hand: a real
branch file never needs to leave the client's machine to test one (NN-11). No database.
"""

from __future__ import annotations

import datetime as dt

import pytest

from app import manage
from app.pipeline.readers import read_bytes
from app.seed import generate


def test_it_writes_the_seed_file_for_that_branch_and_week(capsysbinary: pytest.CaptureFixture[bytes]) -> None:
    assert manage.main(["sample-file", "hebron", "2026-11-28"]) == 0
    out = capsysbinary.readouterr()
    expected = generate(dt.date(2026, 11, 28), 1, only=("hebron",))[0]
    assert out.out == expected.data
    assert out.err.decode().strip() == "hebron-2026-11-28.xlsx"


def test_the_file_reads_like_any_upload(capsysbinary: pytest.CaptureFixture[bytes]) -> None:
    manage.main(["sample-file", "nablus", "2026-11-28"])
    out = capsysbinary.readouterr()
    table = read_bytes(out.out, out.err.decode().strip())
    assert len(table.rows) > 10


@pytest.mark.parametrize(("branch", "week", "why"), [
    ("gaza", "2026-11-28", "There is no branch gaza"),
    ("nablus", "2026-11-27", "starts on a Saturday"),
])
def test_it_refuses_what_it_cannot_make(branch: str, week: str, why: str,
                                        capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        manage.main(["sample-file", branch, week])
    assert why in str(stopped.value)
