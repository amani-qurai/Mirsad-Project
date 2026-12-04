"""Accounts, from the terminal (M-007, D-030). Passwords are typed, never in a file (NN-11).

    python -m app.manage create-user rania --role resolver --name "رانيا"
    python -m app.manage set-password rania

Or from the repository root: ``make user USERNAME=rania ROLE=resolver NAME="رانيا"``.
"""

from __future__ import annotations

import argparse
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
    args = parser.parse_args(argv)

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


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
