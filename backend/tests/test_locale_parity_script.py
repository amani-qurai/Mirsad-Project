"""scripts/check_locale_parity.py: the NN-1 gate, including placeholders (M-002).

A key present in both files is not enough: an Arabic sentence that dropped {total}
renders without its number. The gate compares the ICU arguments of every key.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_locale_parity.py"
_spec = importlib.util.spec_from_file_location("check_locale_parity", SCRIPT)
assert _spec and _spec.loader
parity = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(parity)


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("plain text", set()),
        ("{file} has no data rows.", {"file"}),
        ("{file} has {count, plural, one {# table} other {# tables}}.", {"file", "count"}),
        # branch text is not an argument, even when it is one bare word
        ("{count, plural, one {table} other {tables}}", {"count"}),
        ("{e, select, week {In {period}.} other {Read as written.}}", {"e", "period"}),
        ("{n, number, ::currency/ILS} and {x}", {"n", "x"}),
        ("It's '{literal}' and {real}", {"real"}),
        ("السطر {line} فيه {count, plural, one {خطأ} two {خطآن} other {# أخطاء}}", {"line", "count"}),
    ],
)
def test_icu_arguments(message: str, expected: set[str]) -> None:
    assert parity.icu_arguments(message) == expected


def _write(tmp_path: Path, ar: dict, en: dict) -> Path:
    (tmp_path / "ar.json").write_text(json.dumps(ar, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "en.json").write_text(json.dumps(en), encoding="utf-8")
    return tmp_path


def test_matching_placeholders_pass(tmp_path: Path) -> None:
    d = _write(tmp_path, {"r": {"k": "في {file} عدد {rows}"}}, {"r": {"k": "{file} has {rows}"}})
    assert parity.main(["x", str(d)]) == 0


def test_dropped_placeholder_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    d = _write(
        tmp_path,
        {"r": {"k": "خصمنا الخصم من {rows} صفًا"}},  # {total} dropped
        {"r": {"k": "Deducted on {rows} rows, worth {total}"}},
    )
    assert parity.main(["x", str(d)]) == 1
    assert "r.k: only in ar: - | only in en: total" in capsys.readouterr().err


def test_renamed_placeholder_fails(tmp_path: Path) -> None:
    d = _write(tmp_path, {"k": "السطر {row}"}, {"k": "Line {line}"})
    assert parity.main(["x", str(d)]) == 1


def test_missing_key_still_fails(tmp_path: Path) -> None:
    d = _write(tmp_path, {"a": "أ"}, {"a": "a", "b": "b"})
    assert parity.main(["x", str(d)]) == 1


def test_the_real_catalogues_pass() -> None:
    messages = SCRIPT.parents[1] / "frontend" / "messages"
    assert parity.main(["x", str(messages)]) == 0
