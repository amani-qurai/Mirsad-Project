"""The synthetic year (M-024, D-043): the same bytes every time, readable by the real
readers, and carrying each branch's own faults. No database needed."""

from __future__ import annotations

import datetime as dt
import re

import pytest

from app.pipeline.headers import map_headers
from app.pipeline.readers import read_bytes
from app.seed import BRANCHES, generate

LAST = dt.date(2026, 10, 31)


@pytest.fixture(scope="module")
def files() -> list:
    return generate(LAST, 10, scale=0.5)


def test_the_same_seed_makes_the_same_bytes(files: list) -> None:
    again = generate(LAST, 10, scale=0.5)
    assert [(f.name, f.data) for f in files] == [(f.name, f.data) for f in again]
    assert [f.data for f in generate(LAST, 10, seed=7, scale=0.5)] != [f.data for f in files]


def test_every_file_is_read_and_every_column_is_known(files: list) -> None:
    for f in files:
        table = read_bytes(f.data, f.name)
        mapping = map_headers(table)
        assert table.rows, f.name
        assert mapping.columns, f.name


def test_the_files_are_named_as_the_branches_name_theirs(files: list) -> None:
    for f in files:
        assert re.fullmatch(rf"{f.branch}-{f.week.isoformat()}(-FINAL)?\.(xlsx|csv|xls|docx)", f.name)
    assert {f.name.rsplit(".", 1)[1] for f in files if f.branch == "bethlehem"} == {"xls"}


def dates(f) -> set[str]:
    table = read_bytes(f.data, f.name)
    column = 0 if f.name.endswith(".docx") else 1
    return {r.cells[column] for r in table.rows if r.cells[column]}


def test_nobody_sells_on_a_friday(files: list) -> None:
    nablus = [f for f in files if f.branch == "nablus"]
    for f in nablus:
        for text in dates(f):
            assert dt.datetime.strptime(text, "%d/%m/%Y").date().weekday() != 4


def test_each_branch_keeps_its_own_faults(files: list) -> None:
    by = {(f.branch, f.week): f for f in files}
    hebron = dates(by[("hebron", LAST)])
    assert any(re.search("[٠-٩]", d) for d in hebron) and any(re.search("[0-9]", d) for d in hebron)
    assert by[("jenin", LAST)].data.decode("cp1256")  # Windows-1256, not UTF-8
    assert by[("albireh", LAST)].data.startswith(b"\xef\xbb\xbf")  # a byte-order mark
    assert b";" in by[("bethlehem", LAST)].data.splitlines()[0]
    assert all(re.fullmatch(r"\d{2}/\d{2}/\d{2}", d) for d in dates(by[("salfit", LAST)]))
    assert all(re.fullmatch(r"\d{1,2} [A-Z][a-z]{2} \d{4}", d) for d in dates(by[("jericho", LAST)]))
    assert "AMOUNT_EXVAT" in read_bytes(by[("qalqilya", LAST)].data, "q.xlsx").header
    assert by[("tulkarem", LAST)].name.endswith(".docx")  # hand-typed since August
    july = generate(dt.date(2026, 7, 25), 1, scale=0.3, only=("tulkarem",))
    assert july[0].name.endswith(".xlsx")  # a till until then


def test_ramallah_changes_its_date_order_at_the_till_update(files: list) -> None:
    before = dates(next(f for f in files if f.branch == "ramallah" and f.week == dt.date(2026, 10, 10)))
    after = dates(next(f for f in files if f.branch == "ramallah" and f.week == dt.date(2026, 10, 24)))
    assert any(int(d[:2]) <= 12 and int(d[3:5]) > 12 for d in before)  # MM/DD
    assert any(int(d[:2]) > 12 for d in after)  # DD/MM


def test_jenins_closed_days_have_no_sales(files: list) -> None:
    # Shut 10–21 October: no file for the week of the 10th, and the next one starts on the 22nd.
    assert not [f for f in files if f.branch == "jenin" and f.week == dt.date(2026, 10, 10)]
    week = next(f for f in files if f.branch == "jenin" and f.week == dt.date(2026, 10, 17))
    sold = {dt.datetime.strptime(d, "%d-%m-%Y").date() for d in dates(week)}
    assert sold and all(d > dt.date(2026, 10, 21) for d in sold)


def test_one_jenin_week_arrives_twice_byte_for_byte(files: list) -> None:
    finals = [f for f in files if f.name.endswith("-FINAL.csv")]
    assert len(finals) == 1
    first = next(f for f in files if f.branch == "jenin" and f.week == finals[0].week and f is not finals[0])
    assert first.data == finals[0].data


def test_salfit_sends_nothing_before_it_opened() -> None:
    early = generate(dt.date(2026, 3, 14), 4, scale=0.3)
    assert [f.week for f in early if f.branch == "salfit"] == [dt.date(2026, 3, 7), dt.date(2026, 3, 14)]


def test_eleven_branches() -> None:
    assert len(BRANCHES) == 11
