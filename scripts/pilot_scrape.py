"""Pilot: walk a small slice of listing pages to estimate volume before the full crawl."""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.scrape import _parse_listing_html, fetch

PRO_RE = re.compile(
    r"\b(VCT|Champions Tour|Masters|Champions|Challengers|LCQ|Game Changers|"
    r"VRL|VCL|Pro League|Premier|First Strike)\b",
    re.IGNORECASE,
)


def main() -> None:
    # Sample several pages spanning our suspected window to estimate volume + tier mix.
    sample_pages = [220, 240, 260, 280, 300]
    total = 0
    pro = 0
    by_event_keyword: Counter[str] = Counter()
    date_min, date_max = "9999", "0000"
    for p in sample_pages:
        html = fetch(f"https://www.vlr.gg/matches/results/?page={p}")
        stubs = _parse_listing_html(html)
        total += len(stubs)
        for s in stubs:
            if s.date:
                date_min = min(date_min, s.date)
                date_max = max(date_max, s.date)
            if PRO_RE.search(s.event or ""):
                pro += 1
                # bucket by first matched keyword
                m = PRO_RE.search(s.event or "")
                if m:
                    by_event_keyword[m.group(1).lower()] += 1
        print(f"page {p}: {len(stubs)} stubs, dates "
              f"{min((s.date for s in stubs if s.date), default='?')} .. "
              f"{max((s.date for s in stubs if s.date), default='?')}")
    print(f"\nsample total: {total}, pro-tier: {pro} ({pro / max(total, 1):.0%})")
    print(f"date range across sample: {date_min} .. {date_max}")
    print("by keyword:", dict(by_event_keyword.most_common()))


if __name__ == "__main__":
    main()
