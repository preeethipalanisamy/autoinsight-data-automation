from __future__ import annotations

from getpass import getpass
from sqlalchemy import select
from app.core.database import Base, SessionLocal, engine
from app import models  # noqa: F401
from app.core.security import hash_password
from app.models import Customer


def main() -> int:
    Base.metadata.create_all(bind=engine)
    first = getpass("New administrator password (minimum 14 characters): ")
    second = getpass("Confirm password: ")
    if len(first) < 14:
        print("Password was not changed: use at least 14 characters.")
        return 2
    if first != second:
        print("Password was not changed: entries do not match.")
        return 2
    with SessionLocal() as db:
        admin = db.scalar(select(Customer).where(Customer.is_admin.is_(True), Customer.email == "admin@autoinsight.local"))
        if admin is None:
            print("Administrator account was not found. Start the app once to initialise the database.")
            return 1
        admin.password_hash = hash_password(first)
        db.commit()
    print("Administrator password updated successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
