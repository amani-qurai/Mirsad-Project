"""M-026: what the security review fixed, pinned. No database needed."""

from __future__ import annotations

import datetime as dt
import io
import zipfile

import pytest

from app.errors import ErrorCode, MirsadError
from app.pipeline import readers
from app.pipeline.readers import read_bytes
from app.security import LoginThrottle

T0 = dt.datetime(2026, 12, 6, 12, 0, tzinfo=dt.UTC)


class Clock:
    def __init__(self) -> None:
        self.now = T0

    def __call__(self) -> dt.datetime:
        return self.now


def test_an_account_is_refused_after_too_many_wrong_passwords_until_the_window_passes() -> None:
    clock = Clock()
    throttle = LoginThrottle(5, dt.timedelta(minutes=15), clock)
    for _ in range(4):
        throttle.failed("rania")
    assert throttle.wait("rania") is None
    throttle.failed("rania")
    assert throttle.wait("rania") == dt.timedelta(minutes=15)
    assert throttle.wait("suha") is None  # one account's guesses do not lock another
    clock.now += dt.timedelta(minutes=10)
    assert throttle.wait("rania") == dt.timedelta(minutes=5)
    clock.now += dt.timedelta(minutes=5)
    assert throttle.wait("rania") is None


def test_a_right_password_clears_the_count() -> None:
    throttle = LoginThrottle(3, dt.timedelta(minutes=15), Clock())
    throttle.failed("rania")
    throttle.failed("rania")
    throttle.succeeded("rania")
    throttle.failed("rania")
    throttle.failed("rania")
    assert throttle.wait("rania") is None


def zip_of(size: int, name: str = "xl/worksheets/sheet1.xml") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, b"\0" * size)
    return buffer.getvalue()


@pytest.mark.parametrize("name", ["week.xlsx", "week.docx"])
def test_a_file_that_unpacks_too_large_is_refused_unread(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(readers, "UNPACKED_MAX_BYTES", 1_000_000)
    data = zip_of(2_000_000)
    assert len(data) < 10_000  # small on the way in: a "zip bomb" in miniature
    with pytest.raises(MirsadError) as raised:
        read_bytes(data, name)
    assert raised.value.code is ErrorCode.FILE_UNPACKS_TOO_LARGE
    assert raised.value.context == {"file": name, "max_mb": 0}
