"""Accounts, from the terminal (M-007, D-030). Passwords are typed, never in a file (NN-11).

    python -m app.manage create-user rania --role resolver --name "رانيا"
    python -m app.manage set-password rania
    python -m app.manage seed              # a year of synthetic files, into an empty database
    python -m app.manage sample-file nablus 2026-11-28 > nablus-2026-11-28.xlsx

Or from the repository root: ``make user USERNAME=rania ROLE=resolver NAME="رانيا"``.
"""

from __future__ import annotations

import argparse
import datetime as dt
import getpass
import sys

from app.db import engine
from app.models import ROLES
from app.repositories import users as repo
from app.security import MIN_PASSWORD_LENGTH, hash_password


def _password() -> str:
    first = getpass.getpass("Password: ")
    if len(first) < MIN_PASSWORD_LENGTH:
        sys.exit(f"The password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if getpass.getpass("Again: ") != first:
        sys.exit("The two passwords are not the same.")
    return first


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.manage")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("--role", choices=ROLES, required=True)
    create.add_argument("--name", required=True, help="the name shown in the interface")
    reset = commands.add_parser("set-password")
    reset.add_argument("username")
    seed = commands.add_parser("seed", help="load a year of synthetic branch files (M-024)")
    seed.add_argument("--last-week", type=dt.date.fromisoformat, default=dt.date(2026, 11, 28),
                      help="the Saturday the last week starts on")
    seed.add_argument("--weeks", type=int, default=52)
    seed.add_argument("--scale", type=float, default=1.0, help="lines per week, relative to the default")
    sample = commands.add_parser("sample-file",
                                 help="write one synthetic branch file to standard output, to upload by hand (M-025)")
    sample.add_argument("branch")
    sample.add_argument("week", type=dt.date.fromisoformat, help="the Saturday the week starts on")
    args = parser.parse_args(argv)

    if args.command == "sample-file":
        return _sample_file(args.branch, args.week)

    if args.command == "seed":
        return _seed(args.last_week, args.weeks, args.scale)

    # Developer console, not user-facing: English is fine here (NN-1 covers the interface).
    password_hash = hash_password(_password())
    with engine().begin() as conn:
        if args.command == "create-user":
            repo.create(conn, username=args.username.lower(), display_name=args.name, role=args.role,
                        password_hash=password_hash)
            print(f"Created {args.username} ({args.role}).")
        elif not repo.set_password(conn, args.username.lower(), password_hash):
            sys.exit(f"There is no user {args.username}.")
        else:
            print(f"Password changed for {args.username}.")
    return 0


def _seed(last_week: dt.date, weeks: int, scale: float) -> int:
    from app.seed import generate
    from app.seed.load import NotEmpty, load

    files = generate(last_week, weeks, scale=scale)
    try:
        load(engine(), files, lambda i, n, name: print(f"[{i}/{n}] {name}", flush=True))
    except NotEmpty:
        sys.exit("The database already holds uploads. Seed a fresh one: nothing is deleted to make room.")
    print(f"Loaded {len(files)} synthetic files. Create the two accounts with `make user`.")
    return 0


def _sample_file(branch: str, week: dt.date) -> int:
    """One branch's synthetic file for one week, as the seed would make it: bytes on standard
    output, its name on standard error. Nothing is stored; uploading it is the point."""
    from app.seed import BRANCHES, generate

    if branch not in {b.code for b in BRANCHES}:
        sys.exit(f"There is no branch {branch}. Known: {', '.join(b.code for b in BRANCHES)}.")
    try:
        files = generate(week, 1, only=(branch,))
    except ValueError as error:
        sys.exit(str(error))
    if not files:
        sys.exit(f"{branch} sends no file for the week of {week.isoformat()}.")
    print(files[0].name, file=sys.stderr)
    sys.stdout.buffer.write(files[0].data)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
