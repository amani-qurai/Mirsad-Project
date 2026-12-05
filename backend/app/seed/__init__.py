"""Synthetic branch files, a year of them, as messy as the real ones (M-024, D-043).

The repository is public (NN-11), so nobody who opens it sees the client's data. This makes
files that *behave* like hers: the same eleven branches, the same headers, formats and
faults, so the data quality report, the questions screen and the branches screen are full
on first open, and every fault the system was built for shows up somewhere. Nothing here
is copied from a real file; names, prices and quantities are invented.

Deterministic: the same seed and range make the same bytes, so a test can pin them.

Each branch keeps its own export's faults (RANIA-MEETING, "File inventory"):

=========  ======  ============================================================
nablus     xlsx    the control: English names, DD/MM/YYYY
rafidia    xlsx    Arabic names, spelled differently from week to week
ramallah   xlsx    MM/DD/YYYY until its till update, DD/MM/YYYY after; names in
                   both languages; transaction numbers restart every week
albireh    csv     UTF-8 with a byte-order mark; YYYY-MM-DD
hebron     xlsx    Arabic headers; Arabic-Indic digits in about half the dates
jenin      csv     Windows-1256 (Arabic-Indic digits in names lost as "?"); a
                   separate discount column; one week sent twice, byte for byte;
                   eleven days shut in October, with no notice
tulkarem   docx    a hand-typed Word table from August, when its till died
qalqilya   xlsx    amounts before VAT (AMOUNT_EXVAT)
bethlehem  xls     a semicolon CSV with the wrong extension; shut for Christmas
jericho    xlsx    "5 Oct 2026" dates; refunds as positive amounts marked RTN
salfit     xlsx    two-digit years; RTN refunds; restarting numbers; opened March
=========  ======  ============================================================

And across all of them: lines with no product, a few with no date or no amount, a line
exported twice, a spelling the catalogue has not seen, a code on the wrong name.
"""

from __future__ import annotations

import csv
import datetime as dt
import io
import random
import re
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

import docx
import openpyxl

CENT = Decimal("0.01")
DAY = dt.timedelta(days=1)
FRIDAY = 4
VAT = Decimal("1.16")
AR_DIGITS = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")

# Household goods, invented prices (ILS). Arabic as a shop would write it, and English.
# Checked against the real files' product names (M-026): none of these is one of them, in
# either language, even after normalisation. A name in Arabic-Indic digits is there so
# Jenin's Windows-1256 loses it as "?", as the real file does (D-011).
PRODUCTS: tuple[tuple[str, str, str], ...] = (
    ("زبدية فواكه", "Fruit bowl", "45.00"), ("حامل مناشف", "Towel rail", "32.50"),
    ("مطحنة قهوة", "Coffee grinder", "89.00"), ("مرطبان زجاجي", "Glass jar", "14.00"),
    ("كاسات شاي ٦ قطع", "Tea glasses 6pc", "38.00"), ("حامل صحون", "Plate stand", "61.00"),
    ("حصيرة صلاة", "Prayer mat", "55.00"), ("قفازات فرن", "Oven gloves", "18.00"),
    ("مقلاة غير لاصقة", "Non-stick pan", "95.00"), ("سلة خبز", "Bread basket", "36.00"),
    ("مرآة حائط", "Wall mirror", "130.00"), ("حامل مظلات", "Umbrella stand", "29.00"),
    ("ميزان مطبخ", "Kitchen scale", "27.00"), ("مفرش طاولة", "Tablecloth", "42.00"),
    ("علاقة ملابس", "Clothes hangers", "18.00"), ("إبريق شاي", "Teapot", "58.00"),
    ("طقم سكاكين", "Knife set", "110.00"), ("لوح تقطيع", "Chopping board", "24.00"),
    ("مكنسة", "Broom", "22.00"), ("دلو", "Bucket", "15.00"), ("ممسحة أرضيات", "Floor mop", "26.00"),
    ("مقص مطبخ", "Kitchen scissors", "64.00"), ("مزهرية", "Vase", "47.00"),
    ("شمعة معطرة", "Scented candle", "19.50"), ("حافظة طعام", "Food container", "21.00"),
    ("مصفاة", "Colander", "17.00"), ("قدر ضغط", "Pressure cooker", "185.00"),
    ("مفرش سرير أطفال", "Cot sheet", "75.00"), ("بطانية", "Blanket", "120.00"),
    ("سلة مهملات", "Waste bin", "23.00"),
)


def _variant(name: str, rng: random.Random) -> str:
    """The same Arabic name as a till operator might type it another day: the spellings
    domain/arabic folds together (alef and hamza forms, taa marbuta, alef maksura)."""
    out = name
    if rng.random() < 0.5:
        out = out.replace("إ", "ا").replace("أ", "ا")
    if rng.random() < 0.5:
        out = " ".join(w[:-1] + "ه" if w.endswith("ة") else w for w in out.split(" "))
    return out


@dataclass(frozen=True)
class Branch:
    code: str
    header: tuple[str, ...]
    kind: str  # xlsx, csv, csv-as-xls, docx
    date: Callable[[dt.date, dt.date], str]  # (sale day, week start) → text
    names: str  # en, ar, ar-variants, mixed
    volume: int  # lines a week, before the season
    refunds: str = "negative"  # or "rtn"
    ex_vat: bool = False
    discount: bool = False
    restart_numbers: bool = False
    opened: dt.date | None = None
    hand_recorded_from: dt.date | None = None
    shut: tuple[tuple[dt.date, dt.date], ...] = ()
    encoding: str = "utf-8"
    delimiter: str = ","


def _ddmmyyyy(day: dt.date, _: dt.date) -> str:
    return day.strftime("%d/%m/%Y")


RAMALLAH_TILL_UPDATE = dt.date(2026, 10, 17)  # MM/DD before this week, DD/MM after
JENIN_SENT_TWICE = dt.date(2026, 10, 3)  # its week sent again as "-FINAL", byte for byte (D-008)
STAMP = dt.datetime(2026, 1, 1)  # every Office file's own dates, so the same seed makes the same bytes


def _ramallah(day: dt.date, week: dt.date) -> str:
    return day.strftime("%m/%d/%Y" if week < RAMALLAH_TILL_UPDATE else "%d/%m/%Y")


def _hebron(day: dt.date, _: dt.date) -> str:
    text = day.strftime("%d/%m/%Y")
    # About half in Arabic-Indic digits: odd days, so the same file holds both.
    return text.translate(AR_DIGITS) if day.day % 2 else text


def _jericho(day: dt.date, _: dt.date) -> str:
    return f"{day.day} {day.strftime('%b %Y')}"


EN_HEADER = ("TXN_ID", "TRX_DATE", "ITEM_NO", "ITEM_NAME", "QTY", "NET_AMOUNT", "NOTES")
AR_HEADER = ("رقم العملية", "التاريخ", "رمز الصنف", "اسم الصنف", "الكمية", "المبلغ", "ملاحظات")

BRANCHES: tuple[Branch, ...] = (
    Branch("nablus", EN_HEADER, "xlsx", _ddmmyyyy, "en", 70),
    Branch("rafidia", EN_HEADER, "xlsx", _ddmmyyyy, "ar-variants", 55),
    Branch("ramallah", ("Transaction", "Date", "ITEM_NO", "Description", "Qty", "Amount", "Remarks"), "xlsx",
           _ramallah, "mixed", 65, restart_numbers=True),
    Branch("albireh", ("txn_id", "date", "item_no", "item_name", "qty", "amount", "notes"), "csv",
           lambda d, _: d.isoformat(), "ar", 55, encoding="utf-8-sig"),
    Branch("hebron", AR_HEADER, "xlsx", _hebron, "ar", 70),
    Branch("jenin", AR_HEADER[:6] + ("الخصم", "ملاحظات"), "csv", lambda d, _: d.strftime("%d-%m-%Y"), "ar", 60,
           discount=True, encoding="cp1256", shut=((dt.date(2026, 10, 10), dt.date(2026, 10, 21)),)),
    Branch("tulkarem", AR_HEADER, "xlsx", _ddmmyyyy, "ar", 30, hand_recorded_from=dt.date(2026, 8, 1)),
    Branch("qalqilya", ("TXN", "DATE", "CODE", "PRODUCT", "QTY", "AMOUNT_EXVAT", "NOTE"), "xlsx", _ddmmyyyy, "en", 40,
           ex_vat=True),
    Branch("bethlehem", ("Txn", "Date", "Code", "Product", "Qty", "Amount", "Notes"), "csv-as-xls", _ddmmyyyy,
           "mixed", 50, delimiter=";", shut=((dt.date(2025, 12, 24), dt.date(2025, 12, 26)),)),
    Branch("jericho", ("Trans No", "Trans Date", "Item Code", "Item Description", "Quantity", "Value", "Notes"),
           "xlsx", _jericho, "en", 35, refunds="rtn"),
    Branch("salfit", ("TXN_ID", "DATE", "ITEM_NO", "ITEM", "QTY", "AMOUNT", "NOTES"), "xlsx",
           lambda d, _: d.strftime("%d/%m/%y"), "mixed", 30, refunds="rtn", restart_numbers=True,
           opened=dt.date(2026, 3, 7)),
)
TULKAREM_HAND = ("التاريخ", "الصنف", "الكمية", "المبلغ", "ملاحظات")


@dataclass(frozen=True)
class SeedFile:
    branch: str
    week: dt.date
    name: str
    data: bytes


def weeks(last_week: dt.date, count: int) -> list[dt.date]:
    """``count`` trading weeks (Saturday starts), the last one starting on ``last_week``."""
    if last_week.weekday() != 5:
        raise ValueError("a trading week starts on a Saturday")
    return [last_week - 7 * DAY * i for i in range(count - 1, -1, -1)]


def generate(last_week: dt.date, count: int = 52, seed: int = 2026, scale: float = 1.0,
             only: tuple[str, ...] | None = None) -> list[SeedFile]:
    """Every branch's file for each week, in the order they would arrive: week by week."""
    rng = random.Random(seed)
    files: list[SeedFile] = []
    numbers = {b.code: 60000 + 1000 * i for i, b in enumerate(BRANCHES)}
    for week in weeks(last_week, count):
        season = 1 + 0.15 * _wave(week)  # a gentle year: busier in spring and before winter
        for b in BRANCHES:
            if only and b.code not in only:
                continue
            if b.opened and week + 6 * DAY < b.opened:
                continue
            lines = list(_lines(b, week, rng, max(3, round(b.volume * season * scale)), numbers))
            if not lines:
                continue  # shut all week (Jenin in October): a branch with nothing to send sends nothing
            hand = b.hand_recorded_from is not None and week >= b.hand_recorded_from
            data, ext = _write(b, lines, hand)
            files.append(SeedFile(b.code, week, f"{b.code}-{week.isoformat()}.{ext}", data))
            if b.code == "jenin" and week == JENIN_SENT_TWICE:
                files.append(SeedFile(b.code, week, f"{b.code}-{week.isoformat()}-FINAL.{ext}", data))
    return files


def _wave(week: dt.date) -> float:
    import math
    return math.sin((week.timetuple().tm_yday / 365) * 2 * math.pi)


def _lines(b: Branch, week: dt.date, rng: random.Random, volume: int, numbers: dict[str, int]) -> Iterator[list[str]]:
    days = [week + DAY * i for i in range(7)]
    days = [d for d in days if d.weekday() != FRIDAY and not any(a <= d <= z for a, z in b.shut)
            and (b.opened is None or d >= b.opened)]
    if not days:
        return
    number = 1 if b.restart_numbers else numbers[b.code]
    previous: list[str] | None = None
    for _ in range(volume):
        day = rng.choice(days)
        index = rng.randrange(len(PRODUCTS))
        ar, en, price = PRODUCTS[index]
        code = f"{index + 1:04d}"
        name = _name(b, ar, en, rng)
        qty = rng.choice((1, 1, 1, 2, 2, 3, 4))
        amount = (Decimal(price) * qty).quantize(CENT)
        if b.ex_vat:
            amount = (amount / VAT).quantize(CENT, ROUND_HALF_UP)
        note, discount = "", Decimal(0)
        if b.discount and rng.random() < 0.2:
            discount = (amount * Decimal("0.1")).quantize(CENT)
        roll = rng.random()
        if roll < 0.03:  # a refund
            if b.refunds == "rtn":
                note = "RTN"
            else:
                amount = -amount
        elif roll < 0.06:  # no product written down
            name, code = "", ""
        elif roll < 0.064:
            day = None  # type: ignore[assignment]
        elif roll < 0.068:
            amount = None  # type: ignore[assignment]
        elif roll < 0.071:  # a spelling the catalogue has not seen
            name = (ar + " كبيرة") if b.names != "en" else (en + " XL")
        elif roll < 0.073 and code:  # a code on the wrong name
            code = f"{(index + 7) % len(PRODUCTS) + 1:04d}"
        row = [
            str(number), b.date(day, week) if day else "", code, name, str(qty),
            "" if amount is None else str(amount),
        ]
        if b.discount:
            row.append(str(discount) if discount else "")
        row.append(note)
        yield row
        # Now and then the till exports the same line twice.
        if previous is not None and rng.random() < 0.004:
            yield list(previous)
        previous = row
        number += 1
    if not b.restart_numbers:
        numbers[b.code] = number


def _name(b: Branch, ar: str, en: str, rng: random.Random) -> str:
    if b.names == "en":
        return en
    if b.names == "ar":
        return ar
    if b.names == "ar-variants":
        return _variant(ar, rng)
    return en if rng.random() < 0.5 else ar


def _write(b: Branch, lines: list[list[str]], hand: bool) -> tuple[bytes, str]:
    if hand:
        return _docx(lines), "docx"
    rows = [list(b.header), *lines]
    if b.kind == "xlsx":
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = "Sales"
        for row in rows:
            # Text cells, as the real exports store them: the file never answers the date question.
            sheet.append([c if c != "" else None for c in row])
        buffer = io.BytesIO()
        book.properties.created = book.properties.modified = STAMP
        book.save(buffer)
        return _stable(buffer.getvalue()), "xlsx"
    text = io.StringIO()
    csv.writer(text, delimiter=b.delimiter, lineterminator="\r\n").writerows(rows)
    # cp1256 has no Arabic-Indic digits: they are lost at source as "?", as in Jenin's (D-011).
    data = text.getvalue().encode(b.encoding, errors="replace")
    return data, "xls" if b.kind == "csv-as-xls" else "csv"


def _docx(lines: list[list[str]]) -> bytes:
    """Tulkarem's hand-typed weeks: a Word table, no transaction numbers, no codes."""
    document = docx.Document()
    document.add_paragraph("مبيعات الأسبوع — فرع طولكرم")
    kept = [[r[1], r[3], r[4], r[5], r[6]] for r in lines]
    table = document.add_table(rows=len(kept) + 1, cols=len(TULKAREM_HAND))
    for c, title in enumerate(TULKAREM_HAND):
        table.cell(0, c).text = title
    for r, row in enumerate(kept, 1):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    document.core_properties.created = document.core_properties.modified = STAMP
    buffer = io.BytesIO()
    document.save(buffer)
    return _stable(buffer.getvalue())


def _stable(data: bytes) -> bytes:
    """The same archive with every entry dated STAMP: Office files are zip files, and a zip
    records when each part was written."""
    source, out = zipfile.ZipFile(io.BytesIO(data)), io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
        for item in source.infolist():
            info = zipfile.ZipInfo(item.filename, date_time=STAMP.timetuple()[:6])
            info.compress_type = zipfile.ZIP_DEFLATED
            part = source.read(item.filename)
            if item.filename == "docProps/core.xml":  # openpyxl stamps "modified" as it saves
                part = re.sub(rb"(<dcterms:(?:created|modified)[^>]*>)[^<]*", rb"\g<1>2026-01-01T00:00:00Z", part)
            target.writestr(info, part)
    return out.getvalue()
