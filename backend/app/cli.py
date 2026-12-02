"""Administrative CLI for JobAgent backend operations (e.g., bootstrapping Admin accounts)."""

import argparse
import sys
from typing import List, Optional

from app.core.database import Base, SessionLocal, engine
import app.models  # noqa: F401
from app.services.admin_bootstrap_service import bootstrap_admin_account


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="JobAgent Admin CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    create_admin = subparsers.add_parser(
        "create-admin",
        help="Create a new ADMIN account or promote an existing user to ADMIN.",
    )
    create_admin.add_argument("--email", required=True, help="Admin email address")
    create_admin.add_argument("--password", default=None, help="Password (required when creating a new user)")
    create_admin.add_argument("--full-name", default=None, help="Display full name")
    create_admin.add_argument(
        "--promote",
        action="store_true",
        help="Allow promoting an existing USER account to ADMIN without changing password",
    )

    args = parser.parse_args(argv)
    if args.command == "create-admin":
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            user, status = bootstrap_admin_account(
                db,
                email=args.email,
                password=args.password,
                full_name=args.full_name,
                promote_existing=bool(args.promote or args.password is None),
                source="cli",
            )
            print(f"[create-admin] status={status} email={user.email} role={user.role} id={user.id}")
            return 0
        except Exception as exc:
            print(f"[create-admin] error: {exc}", file=sys.stderr)
            return 1
        finally:
            db.close()

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
