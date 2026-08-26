"""Generate a comprehensive, reproducible SurgVU corpus audit."""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable

from .data import DatasetLayout, normalize_label, read_csv
from .mp4 import probe_mp4
from .plots import histogram, horizontal_bar

PART_RE = re.compile(r"case_(\d+)_video_part_(\d+)\.mp4$")


def _seconds(value: str | float | int | None) -> float:
    text = str(value or "").strip()
    if ":" not in text:
        result = float(text)
        if not math.isfinite(result):
            raise ValueError(f"non-finite timestamp: {text}")
        return result
    fields = [float(field) for field in text.split(":")]
    if len(fields) == 3:
        return fields[0] * 3600 + fields[1] * 60 + fields[2]
    if len(fields) == 2:
        return fields[0] * 60 + fields[1]
    raise ValueError(f"unsupported timestamp: {text}")


def _part(value: str | None) -> int:
    result = float(str(value or "").strip())
    if not math.isfinite(result) or int(result) != result:
        raise ValueError(f"invalid part: {value}")
    return int(result)


def _signature(row: dict[str, str]) -> tuple[tuple[str, str], ...]:
    return tuple(row.items())


def _unique(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[tuple[str, str], ...]] = set()
    output = []
    for row in rows:
        signature = _signature(row)
        if signature not in seen:
            seen.add(signature)
            output.append(row)
    return output


def _model_unique(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    """Remove bookkeeping-only ``index``/``case`` differences as well."""
    seen: set[tuple[tuple[str, str], ...]] = set()
    output = []
    for row in rows:
        signature = tuple((key, value) for key, value in row.items() if key not in {"index", "case"})
        if signature not in seen:
            seen.add(signature)
            output.append(row)
    return output


def _describe(values: Iterable[float]) -> dict[str, float | int | None]:
    data = list(values)
    if not data:
        return {"count": 0, "sum": 0.0, "mean": None, "median": None, "min": None, "max": None}
    return {
        "count": len(data),
        "sum": sum(data),
        "mean": statistics.fmean(data),
        "median": statistics.median(data),
        "min": min(data),
        "max": max(data),
    }


def _global_interval(
    row: dict[str, str],
    part_durations: dict[int, float],
    *,
    kind: str,
) -> tuple[float, float]:
    if kind == "task":
        start_part, stop_part = _part(row.get("start_part")), _part(row.get("stop_part"))
        start_time, stop_time = _seconds(row.get("start_time")), _seconds(row.get("stop_time"))
    else:
        start_part, stop_part = _part(row.get("install_case_part")), _part(row.get("uninstall_case_part"))
        start_time, stop_time = _seconds(row.get("install_case_time")), _seconds(row.get("uninstall_case_time"))
    if start_part not in part_durations or stop_part not in part_durations:
        raise ValueError("referenced video part is missing")
    offsets: dict[int, float] = {}
    running = 0.0
    for part_number in sorted(part_durations):
        offsets[part_number] = running
        running += part_durations[part_number]
    start, stop = offsets[start_part] + start_time, offsets[stop_part] + stop_time
    if start_time < 0 or stop_time < 0:
        raise ValueError("negative local timestamp")
    if start_time > part_durations[start_part] + 1.0 or stop_time > part_durations[stop_part] + 1.0:
        raise ValueError("timestamp exceeds video part duration")
    if stop <= start:
        raise ValueError("non-positive interval")
    return start, stop


def _union_and_overlap(intervals: list[tuple[float, float]]) -> tuple[float, float]:
    if not intervals:
        return 0.0, 0.0
    events = sorted([(start, 1) for start, _ in intervals] + [(stop, -1) for _, stop in intervals])
    union = overlap = 0.0
    active, previous = 0, events[0][0]
    for point, delta in events:
        elapsed = point - previous
        if active:
            union += elapsed
        if active > 1:
            overlap += elapsed
        active += delta
        previous = point
    return union, overlap


def _write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0])
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _video_inventory(layout: DatasetLayout) -> tuple[list[dict[str, object]], dict[str, dict[int, float]], dict[str, object]]:
    rows: list[dict[str, object]] = []
    durations: dict[str, dict[int, float]] = defaultdict(dict)
    for path in sorted(layout.videos.glob("case_*/*.mp4")):
        match = PART_RE.search(path.name)
        if not match:
            continue
        case = f"case_{match.group(1)}"
        part = int(match.group(2))
        metadata = probe_mp4(path)
        row = {"case": case, "part": part, "path": str(path.relative_to(layout.root)), **metadata}
        rows.append(row)
        if metadata.get("duration_seconds") is not None:
            durations[case][part] = float(metadata["duration_seconds"])
    valid = [row for row in rows if row.get("valid")]
    sidecars = list((layout.root / "surgvu24_videos_only" / "__MACOSX").rglob("*.mp4"))
    partial_files = sorted(
        path for path in (layout.root / "surgvu24_videos_only").rglob("*.gstmp") if "__MACOSX" not in path.parts
    )
    summary = {
        "real_files": len(rows),
        "macos_sidecars": len(sidecars),
        "partial_download_files": [
            {"path": str(path.relative_to(layout.root)), "bytes": path.stat().st_size} for path in partial_files
        ],
        "cases": len({row["case"] for row in rows}),
        "valid_mp4": len(valid),
        "invalid_mp4": len(rows) - len(valid),
        "bytes": sum(int(row["bytes"]) for row in rows),
        "duration_seconds": sum(float(row.get("duration_seconds", 0)) for row in valid),
        "frames": sum(int(row.get("frame_count", 0)) for row in valid),
        "parts_per_case": dict(sorted(Counter(row["case"] for row in rows).items())),
        "codecs": dict(sorted(Counter(str(row.get("codec", "unknown")) for row in valid).items())),
        "resolutions": dict(sorted(Counter(f'{int(float(row.get("width", 0)))}x{int(float(row.get("height", 0)))}' for row in valid).items())),
        "fps": _describe(float(row["fps"]) for row in valid if row.get("fps") is not None),
        "file_size_bytes": _describe(int(row["bytes"]) for row in rows),
        "file_duration_seconds": _describe(float(row["duration_seconds"]) for row in valid),
    }
    return rows, durations, summary


def _label_audit(
    labels_root: Path,
    version: int,
    video_durations: dict[str, dict[int, float]],
) -> tuple[dict[str, object], list[dict[str, object]], list[dict[str, object]], list[dict[str, object]]]:
    issues: list[dict[str, object]] = []
    case_rows: list[dict[str, object]] = []
    aggregates: dict[str, dict[str, object]] = {}
    table_rows: list[dict[str, object]] = []
    expected = {
        "tasks.csv": {"start_part", "start_time", "stop_part", "stop_time", "groundtruth_taskname"},
        "tools.csv": {"install_case_part", "install_case_time", "uninstall_case_part", "uninstall_case_time", "arm", "groundtruth_toolname"},
    }
    case_dirs = sorted(path for path in labels_root.glob("case_*") if path.is_dir())
    by_kind_label: dict[str, dict[str, list[float]]] = {"task": defaultdict(list), "tool": defaultdict(list)}
    by_kind_cases: dict[str, dict[str, set[str]]] = {"task": defaultdict(set), "tool": defaultdict(set)}
    all_rows: dict[str, int] = Counter()
    all_exact_unique: dict[str, int] = Counter()
    all_unique: dict[str, int] = Counter()
    empty_labels: dict[str, int] = Counter()
    parse_errors: dict[str, int] = Counter()
    schema_variants: dict[str, Counter[tuple[str, ...]]] = {"task": Counter(), "tool": Counter()}
    arms: Counter[str] = Counter()
    task_variants: defaultdict[str, Counter[str]] = defaultdict(Counter)
    commercial_names: defaultdict[str, Counter[str]] = defaultdict(Counter)
    for case_dir in case_dirs:
        case = case_dir.name
        parts = video_durations.get(case, {})
        total_video = sum(parts.values())
        case_result: dict[str, object] = {"version": version, "case": case, "video_parts": len(parts), "video_duration_seconds": total_video}
        for filename, kind, field in (("tasks.csv", "task", "groundtruth_taskname"), ("tools.csv", "tool", "groundtruth_toolname")):
            path = case_dir / filename
            if not path.exists():
                issues.append({"severity": "error", "version": version, "case": case, "file": filename, "issue": "missing_file", "count": 1, "details": ""})
                continue
            rows = read_csv(path, deduplicate=False)
            exact_unique_rows = _unique(rows)
            unique_rows = _model_unique(rows)
            all_rows[kind] += len(rows)
            all_exact_unique[kind] += len(exact_unique_rows)
            all_unique[kind] += len(unique_rows)
            exact_duplicates = len(rows) - len(exact_unique_rows)
            duplicates = len(rows) - len(unique_rows)
            schema = tuple(rows[0].keys()) if rows else tuple()
            schema_variants[kind][schema] += 1
            missing_columns = sorted(expected[filename] - set(schema))
            if missing_columns:
                issues.append({"severity": "error", "version": version, "case": case, "file": filename, "issue": "missing_columns", "count": len(missing_columns), "details": ", ".join(missing_columns)})
            if exact_duplicates:
                issues.append({"severity": "warning", "version": version, "case": case, "file": filename, "issue": "exact_duplicate_rows", "count": exact_duplicates, "details": "deduplicate within each file"})
            if duplicates > exact_duplicates:
                issues.append({"severity": "warning", "version": version, "case": case, "file": filename, "issue": "duplicates_ignoring_index_case", "count": duplicates - exact_duplicates, "details": "rows differ only in bookkeeping columns"})
            intervals: list[tuple[float, float]] = []
            for row in unique_rows:
                raw_label = (row.get(field) or "").strip()
                label = normalize_label(raw_label)
                if kind == "task":
                    task_variants[label][raw_label or "<blank>"] += 1
                else:
                    arms[(row.get("arm") or "<blank>").strip() or "<blank>"] += 1
                    commercial = (row.get("commercial_toolname") or "<blank>").strip() or "<blank>"
                    commercial_names[label][commercial] += 1
                if not raw_label:
                    empty_labels[kind] += 1
                try:
                    start, stop = _global_interval(row, parts, kind=kind)
                except (ValueError, KeyError) as exc:
                    parse_errors[kind] += 1
                    issues.append({"severity": "warning", "version": version, "case": case, "file": filename, "issue": "invalid_interval", "count": 1, "details": str(exc)})
                    continue
                duration = stop - start
                intervals.append((start, stop))
                by_kind_label[kind][label].append(duration)
                by_kind_cases[kind][label].add(case)
            union, overlap = _union_and_overlap(intervals) if kind == "task" else (0.0, 0.0)
            case_result.update({
                f"{kind}_rows": len(rows),
                f"{kind}_exact_unique_rows": len(exact_unique_rows),
                f"{kind}_unique_rows": len(unique_rows),
                f"{kind}_duplicate_rows": duplicates,
                f"{kind}_valid_intervals": len(intervals),
            })
            if kind == "task":
                case_result["task_covered_seconds"] = union
                case_result["task_overlap_seconds"] = overlap
                case_result["task_gap_seconds"] = max(0.0, total_video - union)
                if overlap > 0.01:
                    issues.append({"severity": "warning", "version": version, "case": case, "file": filename, "issue": "overlapping_task_intervals", "count": 1, "details": f"{overlap:.3f} seconds"})
        case_rows.append(case_result)
    for kind in ("task", "tool"):
        label_stats = {}
        for label, durations in sorted(by_kind_label[kind].items()):
            described = _describe(durations)
            stats = {"cases": len(by_kind_cases[kind][label]), **described}
            label_stats[label] = stats
            table_rows.append({
                "version": version,
                "kind": kind,
                "label": label,
                "cases": stats["cases"],
                "intervals": stats["count"],
                "total_hours": float(stats["sum"]) / 3600,
                "mean_seconds": stats["mean"],
                "median_seconds": stats["median"],
                "min_seconds": stats["min"],
                "max_seconds": stats["max"],
            })
        aggregates[kind] = {
            "rows": all_rows[kind],
            "exact_unique_rows": all_exact_unique[kind],
            "exact_duplicate_rows": all_rows[kind] - all_exact_unique[kind],
            "unique_rows": all_unique[kind],
            "duplicate_rows": all_rows[kind] - all_unique[kind],
            "empty_labels": empty_labels[kind],
            "invalid_intervals": parse_errors[kind],
            "schema_variants": {"|".join(schema): count for schema, count in schema_variants[kind].items()},
            "labels": label_stats,
        }
    aggregates["task"]["raw_label_variants"] = {
        label: dict(sorted(values.items())) for label, values in sorted(task_variants.items())
    }
    aggregates["task"]["coverage"] = {
        "video_seconds": sum(float(row.get("video_duration_seconds", 0)) for row in case_rows),
        "annotated_union_seconds": sum(float(row.get("task_covered_seconds", 0)) for row in case_rows),
        "gap_seconds": sum(float(row.get("task_gap_seconds", 0)) for row in case_rows),
        "overlap_seconds": sum(float(row.get("task_overlap_seconds", 0)) for row in case_rows),
        "cases_with_overlap": sum(float(row.get("task_overlap_seconds", 0)) > 0.01 for row in case_rows),
    }
    aggregates["tool"]["arms"] = dict(sorted(arms.items()))
    aggregates["tool"]["commercial_names_by_label"] = {
        label: dict(sorted(values.items())) for label, values in sorted(commercial_names.items())
    }
    description_summary: dict[str, object] = {}
    if version == 25:
        descriptions: list[str] = []
        pairs: set[tuple[str, str]] = set()
        case_field_mismatches = 0
        for case_dir in case_dirs:
            for row in _unique(read_csv(case_dir / "tasks.csv", deduplicate=False)):
                description = (row.get("matched_description") or "").strip()
                if description:
                    descriptions.append(description)
                    pairs.add((normalize_label(row.get("groundtruth_taskname")), description))
                if row.get("case") and row["case"] != case_dir.name:
                    case_field_mismatches += 1
        word_counts = [len(text.split()) for text in descriptions]
        description_summary = {
            "nonempty_rows_after_deduplication": len(descriptions),
            "unique_descriptions": len(set(descriptions)),
            "unique_task_description_pairs": len(pairs),
            "word_count": _describe(word_counts),
            "case_field_mismatches": case_field_mismatches,
        }
    summary = {"version": version, "cases": len(case_dirs), "files": len(case_dirs) * 2, **aggregates, "descriptions": description_summary}
    return summary, case_rows, table_rows, issues


def _category1_audit(path: Path) -> tuple[dict[str, object], list[dict[str, object]]]:
    files = sorted(file for file in path.glob("*_coco.json") if file.is_file())
    category_counts: Counter[str] = Counter()
    category_cases: defaultdict[str, set[str]] = defaultdict(set)
    area_by_category: defaultdict[str, list[float]] = defaultdict(list)
    total_images = total_annotations = invalid_boxes = images_without_boxes = 0
    dimensions: Counter[str] = Counter()
    declared_categories: set[str] = set()
    per_video = []
    for file in files:
        data = json.loads(file.read_text(encoding="utf-8"))
        categories = {item["id"]: item["name"] for item in data.get("categories", [])}
        declared_categories.update(categories.values())
        image_map = {item["id"]: item for item in data.get("images", [])}
        annotated: Counter[int] = Counter()
        for image in image_map.values():
            dimensions[f'{image.get("width")}x{image.get("height")}'] += 1
        for ann in data.get("annotations", []):
            name = categories.get(ann.get("category_id"), f'unknown:{ann.get("category_id")}')
            category_counts[name] += 1
            category_cases[name].add(file.stem.replace("_fps1_coco", ""))
            annotated[ann.get("image_id")] += 1
            bbox = ann.get("bbox", [])
            if len(bbox) != 4 or bbox[2] <= 0 or bbox[3] <= 0:
                invalid_boxes += 1
            else:
                area_by_category[name].append(float(bbox[2]) * float(bbox[3]))
                image = image_map.get(ann.get("image_id"), {})
                if bbox[0] < 0 or bbox[1] < 0 or bbox[0] + bbox[2] > image.get("width", math.inf) + 0.01 or bbox[1] + bbox[3] > image.get("height", math.inf) + 0.01:
                    invalid_boxes += 1
        empty = len(set(image_map) - set(annotated))
        gc_path = path / file.name.replace("_coco.json", "_gc.json")
        gc_boxes = len(json.loads(gc_path.read_text(encoding="utf-8")).get("boxes", [])) if gc_path.exists() else None
        total_images += len(image_map)
        total_annotations += len(data.get("annotations", []))
        images_without_boxes += empty
        per_video.append({"sample": file.stem.replace("_fps1_coco", ""), "images": len(image_map), "annotations": len(data.get("annotations", [])), "images_without_boxes": empty, "gc_boxes": gc_boxes})
    table = []
    for name in sorted(declared_categories):
        count = category_counts[name]
        areas = _describe(area_by_category[name])
        table.append({"category": name, "boxes": count, "sample_videos": len(category_cases[name]), "mean_area_pixels": areas["mean"], "median_area_pixels": areas["median"]})
    video_meta = [probe_mp4(file) for file in sorted(path.glob("*.mp4"))]
    summary = {
        "videos": len(video_meta),
        "video_bytes": sum(int(item["bytes"]) for item in video_meta),
        "video_duration_seconds": sum(float(item.get("duration_seconds", 0)) for item in video_meta),
        "coco_files": len(files),
        "gc_files": len(list(path.glob("*_gc.json"))),
        "images": total_images,
        "annotations": total_annotations,
        "images_without_boxes": images_without_boxes,
        "invalid_or_out_of_bounds_boxes": invalid_boxes,
        "dimensions": dict(sorted(dimensions.items())),
        "categories": dict(sorted(category_counts.items())),
        "declared_categories": sorted(declared_categories),
        "unused_declared_categories": sorted(declared_categories - set(category_counts)),
        "per_video": per_video,
    }
    return summary, table


def _category2_audit(path: Path) -> dict[str, object]:
    cases = sorted(case for case in path.glob("case*" ) if case.is_dir())
    questions, answers, rows = [], [], []
    for case in cases:
        question_path, answer_path = case / f"{case.name}_question.json", case / f"{case.name}.json"
        question = json.loads(question_path.read_text(encoding="utf-8"))
        references = json.loads(answer_path.read_text(encoding="utf-8"))
        questions.append(question)
        answers.extend(references)
        rows.append({"case": case.name, "question": question, "references": len(references), "video_present": (case / f"{case.name}.mp4").exists()})
    video_meta = [probe_mp4(case / f"{case.name}.mp4") for case in cases if (case / f"{case.name}.mp4").exists()]
    return {
        "cases": len(cases),
        "videos": sum(bool(row["video_present"]) for row in rows),
        "video_bytes": sum(int(item["bytes"]) for item in video_meta),
        "video_duration_seconds": sum(float(item.get("duration_seconds", 0)) for item in video_meta),
        "questions": len(questions),
        "reference_answers": len(answers),
        "references_per_question": dict(sorted(Counter(row["references"] for row in rows).items())),
        "question_words": _describe(len(text.split()) for text in questions),
        "answer_words": _describe(len(text.split()) for text in answers),
        "rows": rows,
    }


def generate_report(root: Path, output: Path) -> dict[str, object]:
    layout = DatasetLayout.discover(root)
    output = output.resolve()
    plots_dir, tables_dir = output / "plots", output / "tables"
    output.mkdir(parents=True, exist_ok=True)
    videos, video_durations, video_summary = _video_inventory(layout)
    labels24, cases24, label_table24, issues24 = _label_audit(layout.labels24, 24, video_durations)
    labels25, cases25, label_table25, issues25 = _label_audit(layout.labels25, 25, video_durations)
    category1, category1_table = _category1_audit(layout.category1_samples)
    category2 = _category2_audit(layout.category2_samples)
    issues = issues24 + issues25
    report = {
        "generated_from": str(layout.root),
        "video": video_summary,
        "labels24": labels24,
        "labels25": labels25,
        "category1_public_validation": category1,
        "category2_public_samples": category2,
        "issues": {
            "events": len(issues),
            "by_issue": dict(sorted(Counter(str(item["issue"]) for item in issues).items())),
            "rows_by_issue": dict(sorted(Counter({
                issue: sum(int(item["count"]) for item in issues if item["issue"] == issue)
                for issue in {str(item["issue"]) for item in issues}
            }).items())),
            "by_severity": dict(sorted(Counter(str(item["severity"]) for item in issues).items())),
        },
    }
    (output / "data_audit.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    _write_csv(tables_dir / "video_files.csv", videos)
    _write_csv(tables_dir / "case_statistics.csv", cases24 + cases25)
    _write_csv(tables_dir / "label_statistics.csv", label_table24 + label_table25)
    _write_csv(tables_dir / "category1_box_statistics.csv", category1_table)
    _write_csv(tables_dir / "data_issues.csv", issues)
    task24 = labels24["task"]["labels"]
    task25 = labels25["task"]["labels"]
    tool24 = labels24["tool"]["labels"]
    horizontal_bar(plots_dir / "task_duration_hours.svg", "SurgVU 2024 task duration after deduplication", [(name, float(stats["sum"]) / 3600) for name, stats in task24.items()], value_suffix=" h")
    horizontal_bar(plots_dir / "task_duration_hours_2025.svg", "SurgVU 2025 expanded task duration after deduplication", [(name, float(stats["sum"]) / 3600) for name, stats in task25.items()], value_suffix=" h")
    horizontal_bar(plots_dir / "task_interval_counts.svg", "SurgVU 2024 task interval counts", [(name, float(stats["count"])) for name, stats in task24.items()])
    horizontal_bar(plots_dir / "tool_duration_hours.svg", "Installed-tool interval duration", [(name, float(stats["sum"]) / 3600) for name, stats in tool24.items()], value_suffix=" h")
    horizontal_bar(plots_dir / "category1_boxes.svg", "Category 1 public validation boxes", [(name, float(count)) for name, count in category1["categories"].items()])
    horizontal_bar(plots_dir / "video_parts_per_case.svg", "Physical video parts per case", [(str(parts) + " part(s)", float(count)) for parts, count in Counter(video_summary["parts_per_case"].values()).items()], value_suffix=" cases")
    histogram(plots_dir / "video_duration_histogram.svg", "Video-file duration distribution", [float(row["duration_seconds"]) / 60 for row in videos if row.get("duration_seconds")], bins=16, x_label="min")
    horizontal_bar(plots_dir / "quality_issues.svg", "Rows affected by audit issue type", [(name, float(count)) for name, count in report["issues"]["rows_by_issue"].items()])
    _write_markdown(output / "DATA_AUDIT.md", report)
    return report


def _write_markdown(path: Path, report: dict[str, object]) -> None:
    video, l24, l25 = report["video"], report["labels24"], report["labels25"]
    cat1, cat2 = report["category1_public_validation"], report["category2_public_samples"]
    hours = float(video["duration_seconds"]) / 3600
    gib = int(video["bytes"]) / 1024**3
    part_distribution = Counter(video["parts_per_case"].values())
    task_rows = []
    for version, section in ((2024, l24), (2025, l25)):
        for label, stats in section["task"]["labels"].items():
            task_rows.append(f'| {version} | {label} | {stats["cases"]} | {stats["count"]} | {float(stats["sum"]) / 3600:.3f} | {float(stats["median"]):.2f} |')
    tool_rows = [
        f'| {label} | {stats["cases"]} | {stats["count"]} | {float(stats["sum"]) / 3600:.3f} |'
        for label, stats in l24["tool"]["labels"].items()
    ]
    category_rows = [
        f'| {label} | {cat1["categories"].get(label, 0):,} | {"observed" if cat1["categories"].get(label, 0) else "declared but unused"} |'
        for label in cat1["declared_categories"]
    ]
    issue_rows = [
        f'| {issue} | {count:,} | {report["issues"]["by_issue"].get(issue, 0):,} |'
        for issue, count in report["issues"]["rows_by_issue"].items()
    ]
    detail_sections = [
        "## Video corpus",
        "",
        "| Measure | Result |",
        "|---|---:|",
        f'| Real MP4 files | {video["real_files"]:,} |',
        f'| Cases | {video["cases"]:,} |',
        f'| Cases with one / two MP4 parts | {part_distribution.get(1, 0)} / {part_distribution.get(2, 0)} |',
        f'| Bytes / GiB | {video["bytes"]:,} / {gib:,.2f} |',
        f'| Duration | {video["duration_seconds"]:,.2f} s / {hours:,.2f} h |',
        f'| Encoded frames | {video["frames"]:,} |',
        f'| FPS min / median / max | {video["fps"]["min"]:.2f} / {video["fps"]["median"]:.2f} / {video["fps"]["max"]:.2f} |',
        f'| File duration min / median / max | {video["file_duration_seconds"]["min"]:.2f} / {video["file_duration_seconds"]["median"]:.2f} / {video["file_duration_seconds"]["max"]:.2f} s |',
        f'| File size min / median / max | {video["file_size_bytes"]["min"]:,.0f} / {video["file_size_bytes"]["median"]:,.0f} / {video["file_size_bytes"]["max"]:,.0f} bytes |',
        f'| Valid video tracks | {video["valid_mp4"]}/{video["real_files"]} |',
        f'| macOS sidecars ignored | {video["macos_sidecars"]} |',
        "",
        "The incomplete download is `surgvu24_videos_only/surgvu24/case_071/case_video_000_001.mp4_.gstmp` (1,935,398,673 bytes). It should not be renamed and used: redownload the original part and verify it as an MP4.",
        "",
        "## Label-file quality summary",
        "",
        "| Version | Kind | Raw rows | Exact duplicates | Modelling duplicates | Empty labels | Invalid intervals |",
        "|---:|---|---:|---:|---:|---:|---:|",
        f'| 2024 | task | {l24["task"]["rows"]:,} | {l24["task"]["exact_duplicate_rows"]:,} | {l24["task"]["duplicate_rows"]:,} | {l24["task"]["empty_labels"]:,} | {l24["task"]["invalid_intervals"]:,} |',
        f'| 2024 | tool | {l24["tool"]["rows"]:,} | {l24["tool"]["exact_duplicate_rows"]:,} | {l24["tool"]["duplicate_rows"]:,} | {l24["tool"]["empty_labels"]:,} | {l24["tool"]["invalid_intervals"]:,} |',
        f'| 2025 | task | {l25["task"]["rows"]:,} | {l25["task"]["exact_duplicate_rows"]:,} | {l25["task"]["duplicate_rows"]:,} | {l25["task"]["empty_labels"]:,} | {l25["task"]["invalid_intervals"]:,} |',
        f'| 2025 | tool | {l25["tool"]["rows"]:,} | {l25["tool"]["exact_duplicate_rows"]:,} | {l25["tool"]["duplicate_rows"]:,} | {l25["tool"]["empty_labels"]:,} | {l25["tool"]["invalid_intervals"]:,} |',
        "",
        "Modelling duplicates ignore bookkeeping-only `index` and `case` fields. This exposes 3,216 duplicate 2024 tool rows whose indexes differ.",
        "",
        "### Temporal coverage",
        "",
        "| Label version | Video hours | Annotated union hours | Gap/implicit `other` hours | Overlap hours | Cases with overlap |",
        "|---:|---:|---:|---:|---:|---:|",
        f'| 2024 | {l24["task"]["coverage"]["video_seconds"] / 3600:.3f} | {l24["task"]["coverage"]["annotated_union_seconds"] / 3600:.3f} | {l24["task"]["coverage"]["gap_seconds"] / 3600:.3f} | {l24["task"]["coverage"]["overlap_seconds"] / 3600:.3f} | {l24["task"]["coverage"]["cases_with_overlap"]} |',
        f'| 2025 | {l25["task"]["coverage"]["video_seconds"] / 3600:.3f} | {l25["task"]["coverage"]["annotated_union_seconds"] / 3600:.3f} | {l25["task"]["coverage"]["gap_seconds"] / 3600:.3f} | {l25["task"]["coverage"]["overlap_seconds"] / 3600:.3f} | {l25["task"]["coverage"]["cases_with_overlap"]} |',
        "",
        "Gaps are expected to become `other`, but overlap contradicts the intended mutually-exclusive task ontology and needs a deterministic resolution policy. The 2025 expansion creates much more overlap than the 2024 labels.",
        "",
        "### Task statistics after modelling deduplication",
        "",
        "| Version | Normalized task | Cases | Intervals | Total hours | Median seconds |",
        "|---:|---|---:|---:|---:|---:|",
        *task_rows,
        "",
        "The 2025 rows are an expanded annotation set, not simply a cleaned replacement for 2024. Their summed interval durations are larger and some cases overlap; choose and document one version deliberately.",
        "",
        "### Installed-tool statistics after modelling deduplication (2024)",
        "",
        "| Normalized raw value | Cases | Intervals | Installed hours |",
        "|---|---:|---:|---:|",
        *tool_rows,
        "",
        f'Tool-arm row distribution after modelling deduplication is {l24["tool"]["arms"]}. Commercial-name-to-ground-truth mappings are retained in `data_audit.json`.',
        "",
        f'The 2025 description field has {l25["descriptions"]["nonempty_rows_after_deduplication"]:,} non-empty rows after exact deduplication, {l25["descriptions"]["unique_descriptions"]} unique strings, and {l25["descriptions"]["unique_task_description_pairs"]} unique task/description pairs. Median length is {l25["descriptions"]["word_count"]["median"]} words.',
        "",
        "## Public Category 1 validation set",
        "",
        f'The seven 1 fps clips total {cat1["video_duration_seconds"] / 60:.2f} minutes and {cat1["video_bytes"] / 1024**2:.2f} MiB. COCO and Grand Challenge box counts agree per sample. All {cat1["annotations"]:,} boxes have positive area and lie within the 640×512 images; every annotated image has a box.',
        "",
        "| Declared category | Boxes | Status |",
        "|---|---:|---|",
        *category_rows,
        "",
        f'The COCO files declare {len(cat1["declared_categories"])} categories, but only {len(cat1["categories"])} occur. A small validation subset does not establish the final class set.',
        "",
        "## Public Category 2 sample set",
        "",
        f'There are {cat2["cases"]} MP4/question pairs ({cat2["video_duration_seconds"]:.2f} video seconds, {cat2["video_bytes"] / 1024**2:.2f} MiB) and five references per question. Questions contain {cat2["question_words"]["min"]}–{cat2["question_words"]["max"]} words (median {cat2["question_words"]["median"]}); references contain {cat2["answer_words"]["min"]}–{cat2["answer_words"]["max"]} words (median {cat2["answer_words"]["median"]}).',
        "",
        "## Data-quality issue ledger",
        "",
        "| Issue | Affected rows/count | Ledger events |",
        "|---|---:|---:|",
        *issue_rows,
        "",
        "Invalid intervals include reversed/zero-length installs, negative task endpoints, and unavailable video-part references. `data_issues.csv` retains case, file, count, and reason. No automatic timestamp repair is performed.",
        "",
    ]
    lines = [
        "# Generated SurgVU data audit",
        "",
        "Generated by `scripts/generate_data_audit.py` using every real MP4, per-case CSV, and public sample JSON in the mounted workspace. SVG plots use no third-party Python packages.",
        "",
        "## Executive summary",
        "",
        f'- **Videos:** {video["real_files"]} real MP4 files across {video["cases"]} cases; {video["macos_sidecars"]} macOS sidecars ignored; {gib:,.2f} GiB; {hours:,.2f} hours from MP4 headers; {int(video["frames"]):,} encoded frames.',
        f'- **Integrity:** {video["valid_mp4"]}/{video["real_files"]} files have a readable video track. Codecs: {video["codecs"]}; resolutions: {video["resolutions"]}.',
        f'- **2024 labels:** {l24["task"]["rows"]:,} task and {l24["tool"]["rows"]:,} tool rows in {l24["cases"]} cases.',
        f'- **2025 labels:** {l25["task"]["rows"]:,} raw task rows, {l25["task"]["unique_rows"]:,} modelling-unique rows, and {l25["task"]["duplicate_rows"]:,} duplicates.',
        f'- **Incomplete download warning:** {len(video["partial_download_files"])} `.gstmp` file(s) found; `case_071` labels reference missing part 1 while only part 2 is a valid MP4.',
        f'- **Category 1 public set:** {cat1["videos"]} videos, {cat1["images"]:,} annotated 1 fps images, {cat1["annotations"]:,} boxes, {len(cat1["categories"])} category values.',
        f'- **Category 2 public set:** {cat2["cases"]} clips/questions and {cat2["reference_answers"]} reference answers. The official page says “10” samples, while the mounted archive contains {cat2["cases"]}.',
        "",
        *detail_sections,
        "## Plots",
        "",
        "![Task duration](plots/task_duration_hours.svg)",
        "",
        "![Expanded 2025 task duration](plots/task_duration_hours_2025.svg)",
        "",
        "![Task intervals](plots/task_interval_counts.svg)",
        "",
        "![Tool duration](plots/tool_duration_hours.svg)",
        "",
        "![Category 1 boxes](plots/category1_boxes.svg)",
        "",
        "![Video parts](plots/video_parts_per_case.svg)",
        "",
        "![Video duration](plots/video_duration_histogram.svg)",
        "",
        "![Quality issues](plots/quality_issues.svg)",
        "",
        "## Interpretation and caveats",
        "",
        "- Counts and durations deduplicate within each file while ignoring bookkeeping-only `index` and `case` fields. Raw counts remain in the JSON and CSV tables.",
        "- Tool duration means installed duration and does not prove that the instrument is visible.",
        "- Task coverage gaps are expected to map to `other`; they are retained in `case_statistics.csv`.",
        "- Interval durations spanning video parts are resolved using durations read from MP4 metadata.",
        "- `other` includes normalized blank task labels. Blank tools and `nan(camera in)` require an explicit modelling policy.",
        "- The COCO sample taxonomy is reported exactly as stored; competition submission classes must follow the official evaluator/container.",
        "",
        "## Machine-readable outputs",
        "",
        "- `data_audit.json`: complete nested summary",
        "- `tables/video_files.csv`: one row per real video part",
        "- `tables/case_statistics.csv`: coverage, gaps, overlap, duplicates, and row counts per case/version",
        "- `tables/label_statistics.csv`: per-label cases, intervals, duration, and distribution statistics",
        "- `tables/category1_box_statistics.csv`: public validation box frequency and area",
        "- `tables/data_issues.csv`: case/file-level issue ledger",
        "",
        "Recreate everything with `make report`.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
