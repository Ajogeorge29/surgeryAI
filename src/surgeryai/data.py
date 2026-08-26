"""Dataset discovery, normalization, and temporal-label helpers."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


TASK_NAMES = (
    "other",
    "range of motion",
    "rectal artery/vein",
    "retraction and collision avoidance",
    "skills application",
    "suspensory ligaments",
    "suturing",
    "uterine horn",
)


def normalize_label(value: str | None, *, empty: str = "other") -> str:
    """Normalize known label drift while preserving meaningful punctuation."""
    cleaned = (value or "").strip().lower()
    return cleaned if cleaned and cleaned != "nan" else empty


def read_csv(path: Path, *, deduplicate: bool = True) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    if not deduplicate:
        return rows
    seen: set[tuple[tuple[str, str], ...]] = set()
    unique = []
    for row in rows:
        signature = tuple(row.items())
        if signature not in seen:
            unique.append(row)
            seen.add(signature)
    return unique


@dataclass(frozen=True)
class DatasetLayout:
    root: Path
    videos: Path
    labels24: Path
    labels25: Path
    category1_samples: Path
    category2_samples: Path

    @classmethod
    def discover(cls, root: Path) -> "DatasetLayout":
        root = root.expanduser().resolve()
        return cls(
            root=root,
            videos=root / "surgvu24_videos_only" / "surgvu24",
            labels24=root / "surgvu24_labels_updated_v2" / "labels",
            labels25=root / "SURGVU25_cat2_train_labels" / "SURGVU25_train_labels",
            category1_samples=root / "cat1_test_set_public",
            category2_samples=root / "SURGVU25_cat_2_sample_set_public",
        )

    def cases(self, label_version: int = 25) -> Iterator[Path]:
        base = self.labels25 if label_version == 25 else self.labels24
        yield from sorted(p for p in base.glob("case_*") if p.is_dir())


def task_at(rows: list[dict[str, str]], part: int, seconds: float) -> str:
    """Return the task active at a video-part timestamp; gaps become ``other``."""
    for row in rows:
        start_part = int(float(row["start_part"]))
        stop_part = int(float(row["stop_part"]))
        start = float(row["start_time"])
        stop = float(row["stop_time"])
        after_start = part > start_part or (part == start_part and seconds >= start)
        before_stop = part < stop_part or (part == stop_part and seconds < stop)
        if after_start and before_stop:
            return normalize_label(row.get("groundtruth_taskname"))
    return "other"

