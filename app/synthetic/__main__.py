"""Command line: python -m app.synthetic"""

import argparse
import sys
from datetime import date
from pathlib import Path

from app.synthetic.dataset import DEFAULT_SEED, generate
from app.synthetic.write import write_dataset


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m app.synthetic",
        description="Generate synthetic shipment PDFs and ground truth.",
    )
    parser.add_argument("--output", type=Path, default=Path("data/synthetic/v1"))
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--scale", type=int, default=1, help="40 shipments per unit (default 1)"
    )
    parser.add_argument(
        "--generation-date",
        type=date.fromisoformat,
        default=date.today(),
        help="recorded in the manifest only (YYYY-MM-DD)",
    )
    parser.add_argument(
        "--force", action="store_true", help="replace an earlier generated dataset"
    )
    args = parser.parse_args(argv)
    try:
        manifest = write_dataset(
            generate(args.seed, args.scale),
            args.output,
            seed=args.seed,
            scale=args.scale,
            generation_date=args.generation_date,
            force=args.force,
        )
    except (FileExistsError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    counts = manifest["counts"]
    print(
        f"Wrote {counts['shipments']} shipments and {counts['documents']} PDFs "
        f"({counts['clean']} clean) to {args.output}"
    )
    print(f"Splits: {counts['by_split']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
