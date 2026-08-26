"""Fast, dependency-free audit of the local SurgVU corpus."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

from .data import DatasetLayout, normalize_label, read_csv


def audit(root: Path) -> dict[str, object]:
    layout = DatasetLayout.discover(root)
    report: dict[str, object] = {
        "root": str(layout.root),
        "videos": len(list(layout.videos.glob("case_*/*.mp4"))),
    }
    for version, labels in ((24, layout.labels24), (25, layout.labels25)):
        cases = sorted(labels.glob("case_*"))
        section: dict[str, object] = {"cases": len(cases)}
        for filename, field in (("tasks.csv", "groundtruth_taskname"), ("tools.csv", "groundtruth_toolname")):
            raw_rows = []
            duplicate_count = 0
            for case in cases:
                path = case / filename
                if path.exists():
                    case_rows = read_csv(path, deduplicate=False)
                    raw_rows.extend(case_rows)
                    duplicate_count += len(case_rows) - len({tuple(row.items()) for row in case_rows})
            values = Counter(normalize_label(row.get(field)) for row in raw_rows)
            section[filename] = {
                "rows": len(raw_rows),
                "exact_duplicates": duplicate_count,
                "labels": dict(sorted(values.items())),
            }
        report[f"labels{version}"] = section
    return report
