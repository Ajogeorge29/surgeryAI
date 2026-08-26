#!/usr/bin/env python3
"""Record reachability and content hashes for the official SurgVU26 pages."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PAGES = (
    "surgvu26/",
    "getting-started/",
    "challenge-guidelines/",
    "important-dates/",
    "challenge-categories/",
    "data-description/",
    "evaluation-criteria/",
    "submission-instructions/",
    "previous-challenges-resources/",
    "prizes/",
    "organizing-committee/",
    "contact-us/",
    "data-download/",
    "challenge/statistics/",
    "evaluation/category-1-prelim-phase/leaderboard/",
    "evaluation/category-1-final-phase/leaderboard/",
    "evaluation/category-2-prelim-phase/leaderboard/",
    "evaluation/category-2-final-phase/leaderboard/",
)


class _TitleParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_title = False
        self.title: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title.append(data)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("reports/competition_snapshot.json"))
    args = parser.parse_args()
    base = "https://surgvu26.grand-challenge.org/"
    pages = []
    for slug in PAGES:
        url = base + slug
        item: dict[str, object] = {"url": url}
        try:
            response = urlopen(Request(url, headers={"User-Agent": "Mozilla/5.0 surgeryAI-audit/1.0"}), timeout=30)
            body = response.read()
            title = _TitleParser()
            title.feed(body.decode("utf-8", "replace"))
            item.update(status=response.status, bytes=len(body), sha256=hashlib.sha256(body).hexdigest(), title="".join(title.title).strip())
        except HTTPError as exc:
            item.update(status=exc.code, error=str(exc))
        except URLError as exc:
            item.update(status=None, error=str(exc))
        pages.append(item)
    payload = {"retrieved_at": datetime.now(timezone.utc).isoformat(), "pages": pages}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} ({sum(page.get('status') == 200 for page in pages)}/{len(pages)} accessible)")


if __name__ == "__main__":
    main()
