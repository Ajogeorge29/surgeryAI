#!/usr/bin/env python3
"""Perform structural checks on SurgVU26 prediction JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def validate_category1(payload: object) -> list[str]:
    errors = []
    if not isinstance(payload, dict):
        return ["root must be a JSON object"]
    if payload.get("type") != "Multiple 2D bounding boxes":
        errors.append("type must be 'Multiple 2D bounding boxes'")
    if payload.get("version") != {"major": 1, "minor": 0}:
        errors.append("version must be {'major': 1, 'minor': 0}")
    boxes = payload.get("boxes")
    if not isinstance(boxes, list):
        return errors + ["boxes must be a list"]
    for index, box in enumerate(boxes):
        prefix = f"boxes[{index}]"
        if not isinstance(box, dict):
            errors.append(f"{prefix} must be an object")
            continue
        if not isinstance(box.get("name"), str) or not box["name"].startswith("slice_nr_"):
            errors.append(f"{prefix}.name must begin with slice_nr_")
        probability = box.get("probability")
        if not isinstance(probability, (int, float)) or not 0 <= probability <= 1:
            errors.append(f"{prefix}.probability must be within [0, 1]")
        corners = box.get("corners")
        if not isinstance(corners, list) or len(corners) != 4:
            errors.append(f"{prefix}.corners must contain four points")
            continue
        for point_index, point in enumerate(corners):
            if not isinstance(point, list) or len(point) != 3 or point[2] != 0.5:
                errors.append(f"{prefix}.corners[{point_index}] must be [x, y, 0.5]")
    return errors


def validate_category2(payload: object) -> list[str]:
    # The official page still says final format details are forthcoming. The
    # 2025 sample container emits one JSON string answer per input clip.
    return [] if isinstance(payload, str) and payload.strip() else ["Category 2 output must currently be a non-empty JSON string"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("category", choices=("1", "2"))
    parser.add_argument("paths", type=Path, nargs="+")
    args = parser.parse_args()
    failed = False
    for path in args.paths:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            errors = validate_category1(payload) if args.category == "1" else validate_category2(payload)
        except (OSError, json.JSONDecodeError) as exc:
            errors = [str(exc)]
        if errors:
            failed = True
            print(f"FAIL {path}")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"OK   {path}")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()

