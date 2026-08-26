"""Dependency-free SVG charts used by the generated audit."""

from __future__ import annotations

import html
from pathlib import Path


PALETTE = ["#2563eb", "#0891b2", "#059669", "#65a30d", "#ca8a04", "#ea580c", "#dc2626", "#9333ea"]


def horizontal_bar(
    path: Path,
    title: str,
    values: list[tuple[str, float]],
    *,
    value_suffix: str = "",
    width: int = 1100,
) -> None:
    values = sorted(values, key=lambda pair: pair[1], reverse=True)
    row_height, left, right, top = 34, 310, 120, 72
    height = top + max(1, len(values)) * row_height + 48
    chart_width = width - left - right
    maximum = max((value for _, value in values), default=1) or 1
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="38" font-family="sans-serif" font-size="24" font-weight="700" fill="#111827">{html.escape(title)}</text>',
    ]
    for index, (label, value) in enumerate(values):
        y = top + index * row_height
        bar_width = chart_width * value / maximum
        color = PALETTE[index % len(PALETTE)]
        out.extend(
            [
                f'<text x="{left - 12}" y="{y + 19}" text-anchor="end" font-family="sans-serif" font-size="14" fill="#374151">{html.escape(label)}</text>',
                f'<rect x="{left}" y="{y + 3}" width="{bar_width:.2f}" height="22" rx="3" fill="{color}"/>',
                f'<text x="{left + bar_width + 8:.2f}" y="{y + 19}" font-family="sans-serif" font-size="13" fill="#111827">{value:,.2f}{html.escape(value_suffix)}</text>',
            ]
        )
    out.append('</svg>')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def histogram(path: Path, title: str, values: list[float], *, bins: int = 20, x_label: str = "") -> None:
    if not values:
        horizontal_bar(path, title, [])
        return
    low, high = min(values), max(values)
    step = (high - low) / bins if high > low else 1
    counts = [0] * bins
    for value in values:
        index = min(int((value - low) / step), bins - 1) if high > low else 0
        counts[index] += 1
    pairs = [(f"{low + i * step:.1f}–{low + (i + 1) * step:.1f} {x_label}".strip(), float(count)) for i, count in enumerate(counts)]
    horizontal_bar(path, title, pairs, value_suffix=" files")

