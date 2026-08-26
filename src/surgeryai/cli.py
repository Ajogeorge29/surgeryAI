from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audit import audit
from .report import generate_report


def main() -> None:
    parser = argparse.ArgumentParser(prog="surgeryai")
    subparsers = parser.add_subparsers(dest="command", required=True)
    inspect_parser = subparsers.add_parser("audit", help="summarize local dataset and labels")
    inspect_parser.add_argument("--root", type=Path, default=Path(".."))
    report_parser = subparsers.add_parser("report", help="generate the complete audit, tables, and plots")
    report_parser.add_argument("--root", type=Path, default=Path(".."))
    report_parser.add_argument("--output", type=Path, default=Path("reports"))
    args = parser.parse_args()
    if args.command == "audit":
        print(json.dumps(audit(args.root), indent=2))
    elif args.command == "report":
        report = generate_report(args.root, args.output)
        print(json.dumps({"output": str(args.output.resolve()), "videos": report["video"]["real_files"]}, indent=2))


if __name__ == "__main__":
    main()
