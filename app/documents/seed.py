"""Command line: python -m app.documents.seed

Creates the synthetic shipments SHP-0001 onwards so that documents can be
uploaded to them. It reads no generated files, so no answers can leak in.
Running it again adds only what is missing.
"""

import argparse
import sys

from sqlalchemy.orm import Session

from app.config import Settings
from app.db import repository
from app.db.session import make_engine


def seed(session: Session, count: int) -> int:
    """Add missing shipments and return how many were added."""
    if not 1 <= count <= 9999:
        raise ValueError("count must be between 1 and 9999")
    added = 0
    for number in range(1, count + 1):
        reference = f"SHP-{number:04d}"
        if repository.get_shipment(session, reference) is None:
            repository.add_shipment(session, reference)
            added += 1
    return added


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.documents.seed")
    parser.add_argument("--count", type=int, default=40)
    args = parser.parse_args(argv)
    engine = make_engine(Settings().url())
    try:
        with Session(engine) as session, session.begin():
            added = seed(session, args.count)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    finally:
        engine.dispose()
    print(f"Added {added} shipments ({args.count - added} already existed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
