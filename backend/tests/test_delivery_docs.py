"""M-027: the delivery guide and the README name only commands and files that exist.

A guide read on the day of delivery, on a clean machine, is the worst place to find a
command that was renamed. No database needed.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app import manage

ROOT = Path(__file__).resolve().parents[2]
GUIDES = ("README.md", "docs/DELIVERY.md", "docs/ACCEPTANCE.md", "docs/GUIDE-AR.md")


def _text(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")


def _make_targets() -> set[str]:
    return set(re.findall(r"^([a-z][a-z0-9-]*):", _text("Makefile"), flags=re.MULTILINE))


def _manage_commands() -> set[str]:
    # The parser's own list, so a command added or renamed in manage.py is seen here.
    found: set[str] = set()
    source = Path(manage.__file__).read_text(encoding="utf-8")
    found.update(re.findall(r'add_parser\("([a-z-]+)"', source))
    return found


@pytest.mark.parametrize("guide", GUIDES)
def test_every_make_command_in_a_guide_is_a_target(guide: str) -> None:
    named = set(re.findall(r"`make ([a-z][a-z0-9-]*)", _text(guide)))
    assert named <= _make_targets(), named - _make_targets()


@pytest.mark.parametrize("guide", GUIDES)
def test_every_manage_command_in_a_guide_exists(guide: str) -> None:
    named = set(re.findall(r"app\.manage ([a-z][a-z-]*)", _text(guide)))
    assert named <= _manage_commands(), named - _manage_commands()


@pytest.mark.parametrize("guide", GUIDES)
def test_every_document_a_guide_links_to_is_there(guide: str) -> None:
    base = (ROOT / guide).parent
    for target in re.findall(r"\]\(([^)#:]+\.md)\)", _text(guide)):
        assert (base / target).is_file(), target


def test_the_guides_name_both_roles_and_no_password() -> None:
    text = "\n".join(_text(g) for g in GUIDES)
    assert "--role resolver" in text and "--role owner" in text
    # Passwords are typed in the terminal, never written down (NN-11, D-030).
    assert not re.search(r"--password|PASSWORD=\S", text)


def test_a_backup_is_written_outside_the_repository() -> None:
    # A backup holds the client's real files (NN-11): it must not land where git can see it.
    line = next(row for row in _text("Makefile").splitlines() if row.startswith("BACKUP_DIR"))
    assert "$(HOME)" in line and "$(CURDIR)" not in line
