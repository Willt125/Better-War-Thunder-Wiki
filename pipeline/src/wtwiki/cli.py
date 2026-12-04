from __future__ import annotations

import argparse
import os
import sys
from datetime import date
from pathlib import Path

from .build import build, write
from .check import check_content, load_inputs
from .datamine import Datamine
from .gate import Overrides
from .history import WINDOW_START, scan
from .markers import MarkerTable
from .shop import CATEGORIES

PIPELINE_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = PIPELINE_DIR.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="wtwiki")
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="build vehicle data from a datamine checkout")
    b.add_argument("--datamine", type=Path, default=os.environ.get("WT_DATAMINE"),
                   help="git clone of the datamine with history (default: $WT_DATAMINE)")
    b.add_argument("--ref", default="HEAD",
                   help="datamine commit or branch to start from (default: HEAD); the build uses "
                        "the latest live build at or before it")
    b.add_argument("--since", type=date.fromisoformat, default=WINDOW_START,
                   help=f"start of the history window (default: {WINDOW_START})")
    b.add_argument("--out", type=Path, default=REPO_DIR / "generated" / "data")
    b.add_argument("--report", type=Path, default=REPO_DIR / "generated" / "reports",
                   help="where the maintainers-only release-gate report goes")
    b.add_argument("--as-of", type=date.fromisoformat, default=date.today(),
                   help="release-gate date, YYYY-MM-DD (default: today)")
    b.add_argument("--overrides", type=Path, default=PIPELINE_DIR / "config" / "release_overrides.toml")
    b.add_argument("--markers", type=Path, default=PIPELINE_DIR / "config" / "name_markers.toml",
                   help="descriptions of the symbols in vehicle names")
    b.add_argument("--category", action="append", choices=sorted(set(CATEGORIES.values())),
                   help="only these categories (repeatable; default: all)")

    c = sub.add_parser("check-content", help="fail if articles mention vehicles that aren't released")
    c.add_argument("--content", type=Path, default=REPO_DIR / "content")
    c.add_argument("--data", type=Path, default=REPO_DIR / "generated" / "data")
    c.add_argument("--report", type=Path, default=REPO_DIR / "generated" / "reports")

    args = parser.parse_args(argv)
    if args.command == "check-content":
        findings = check_content(args.content, *load_inputs(args.data, args.report))
        for f in findings:
            print(f, file=sys.stderr)
        print(f"checked {args.content}: {len(findings)} problem(s)")
        return 1 if findings else 0

    if args.datamine is None:
        parser.error("--datamine is required (or set WT_DATAMINE)")

    history = scan(args.datamine, args.ref, args.since)
    dm = Datamine(args.datamine, ref=history.latest.sha)
    print(f"latest live build: {history.latest.version} ({history.latest.date})")
    result = build(dm, history, args.as_of, Overrides.load(args.overrides), set(args.category or []),
                   MarkerTable.load(args.markers))
    write(result, args.out, args.report)

    m = result.meta
    print(f"datamine {m['datamine_version']}, as of {m['as_of']}: "
          f"{m['vehicle_count']} vehicles written to {args.out}")
    print(f"held back by the release gate: {len(result.excluded)} (see {args.report / 'release_gate.json'})")
    for w in result.warnings:
        print(f"warning: {w}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
