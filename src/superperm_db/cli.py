"""Command line for listing, finding, adding and checking entries."""

import argparse
import json
import sys
from pathlib import Path

from superperm_db.database import DEFAULT_ROOT, Entry, SuperpermDatabase
from superperm_db.kernel import derive_kernel
from superperm_db.metadata import Metadata

CHECKS = {
    "all": SuperpermDatabase.check,
    "structure": SuperpermDatabase.check_structure,
    "validity": SuperpermDatabase.check_validity,
    "uniqueness": SuperpermDatabase.check_uniqueness,
}


def _describe(entry: Entry) -> str:
    """Summarize an entry on one line."""
    meta = entry.metadata
    fields = (
        entry.id,
        f"n={entry.n}",
        str(entry.length),
        f"repeats={meta.repeated_permutations}",
        meta.discovery_date or "undated",
        ", ".join(meta.discovery_author),
        meta.other_database_ids.get("superpermutations.com") or "-",
    )
    return "\t".join(fields)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="superperm-db", description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="data folder")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="report every problem in the database")
    check.add_argument("name", nargs="?", choices=CHECKS, default="all")
    listing = commands.add_parser("list", help="list entries")
    listing.add_argument("-n", type=int, help="number of symbols")
    listing.add_argument("--length", type=int)
    find = commands.add_parser("find", help="look up a sequence, relabeled or reversed")
    find.add_argument("file", type=Path, help="file holding only the sequence")
    kernel = commands.add_parser("kernel", help="derive the Egan kernel of a sequence")
    kernel.add_argument("file", type=Path, help="file holding only the sequence")
    add = commands.add_parser("add", help="add a sequence")
    add.add_argument("file", type=Path, help="file holding only the sequence")
    add.add_argument("metadata", type=Path, help="JSON file with every metadata field")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one command and return the exit status."""
    args = _parser().parse_args(argv)
    try:
        db = SuperpermDatabase(args.root)
        if args.command == "check":
            problems = CHECKS[args.name](db)
            for problem in problems:
                print(problem, file=sys.stderr)
            print(f"{args.name}: {len(db)} entries, {len(problems)} problems")
            return 1 if problems else 0
        if args.command == "list":
            for entry in db.entries(args.n, args.length):
                print(_describe(entry))
            return 0
        sequence = args.file.read_text(encoding="utf-8").strip()
        if args.command == "kernel":
            kernel = derive_kernel(sequence)
            print(kernel.text or kernel.note)
            return 0 if kernel.text else 1
        if args.command == "find":
            found = db.find(sequence)
            print(_describe(found) if found else "not found")
            return 0 if found else 1
        metadata = Metadata.from_dict(json.loads(args.metadata.read_text(encoding="utf-8")))
        print(_describe(db.add(sequence, metadata)))
        return 0
    except (OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
