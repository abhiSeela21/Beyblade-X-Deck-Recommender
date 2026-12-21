"""Create or reset a local account from the host terminal."""

import argparse
from getpass import getpass

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError

from app.accounts import password_hash, valid_username
from app.db import LocalAccount, LocalSession, make_session_factory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "reset-password"])
    parser.add_argument("username")
    args = parser.parse_args()
    username = args.username.lower()
    if not valid_username(username):
        parser.error("Start with a letter or digit. Use up to 64 letters, digits, dots, - or _.")
    password = getpass("Password (12–256 characters): ")
    if not 12 <= len(password) <= 256 or password != getpass("Confirm password: "):
        parser.error("Passwords must match and be 12–256 characters long.")
    factory = make_session_factory()
    try:
        with factory.begin() as session:
            if args.action == "create":
                session.add(LocalAccount(username=username, password_hash=password_hash(password)))
            else:
                account = session.scalar(
                    select(LocalAccount).where(LocalAccount.username == username).with_for_update()
                )
                if account is None:
                    parser.error("Account does not exist.")
                account.password_hash = password_hash(password)
                session.execute(delete(LocalSession).where(LocalSession.account_id == account.id))
    except IntegrityError:
        parser.error("That username already exists.")
    print(
        "Account created."
        if args.action == "create"
        else "Password reset. Existing sessions revoked."
    )


if __name__ == "__main__":
    main()
