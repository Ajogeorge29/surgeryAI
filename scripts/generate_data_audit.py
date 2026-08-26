#!/usr/bin/env python3
"""Generate reports/data_audit.json, CSV tables, Markdown, and SVG plots."""

from __future__ import annotations

import argparse
from pathlib import Path

from surgeryai.report import generate_report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".."), help="workspace root containing the datasets")
    parser.add_argument("--output", type=Path, default=Path("reports"), help="report output directory")
    args = parser.parse_args()
    report = generate_report(args.root, args.output)
    print(f"Audited {report['video']['real_files']} videos and wrote {args.output.resolve()}")


if __name__ == "__main__":
    main()

