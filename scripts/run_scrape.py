"""Phase 0: scrape VLR.gg pro-tier matches in window 2022-09-01 .. 2023-05-31.

Stages:
  1. Walk /matches/results listing pages, build match index.
  2. Filter to pro-tier events (VCT, Champions Tour, Masters, Champions, Challengers, LCQ, Game Changers).
  3. Fetch each in-window pro match's detail page (cached on disk).

Resume-friendly: anything already cached is not re-fetched.
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.scrape import (
    BASE,
    INDEX_PATH,
    MatchStub,
    crawl_listing,
    fetch_match_pages,
    save_index,
)

START = "2022-09-01"
END = "2023-05-31"

# Tightened pro-tier filter. We deliberately EXCLUDE the regional "Challengers League"
# circuit (e.g. Italy Rinascimento, France Revolution, Indonesia Splits) because (a) they
# are tier-2 / tier-3 and (b) they did not exist in the pre-period — including them would
# give us a 277/2691 pre-vs-post imbalance with totally different populations on each side.
# What we keep:
#   * Champions Tour 2022/2023 (international + the new partnered regional Pacific/EMEA/
#     Americas leagues that *do* exist post-launch)
#   * Masters / Champions / LCQ
#   * Game Changers (women's pro circuit — exists in both periods)
#   * First Strike
PRO_EVENT_RE = re.compile(
    r"(VCT\b|Champions Tour\b|Masters\b|Valorant Champions \d|"
    r"LCQ|Last Chance Qualifier|Game Changers|First Strike)",
    re.IGNORECASE,
)


def main() -> None:
    print(f"[scrape] crawling listing pages, target window {START} .. {END}")
    t0 = time.time()
    in_window: list[MatchStub] = []
    n_pages = 0
    for stub in crawl_listing(start_page=1, max_page=400, stop_before_date=START):
        if stub.date and START <= stub.date <= END:
            in_window.append(stub)
        # crude page tick — crawler yields one stub at a time, so periodically log
        if len(in_window) % 200 == 0 and len(in_window):
            n_pages = max(n_pages, len(in_window) // 50)
    listings_dt = time.time() - t0
    print(f"[scrape] listings done in {listings_dt:.1f}s; {len(in_window)} stubs in window")

    # Filter to pro tier
    pro = [s for s in in_window if PRO_EVENT_RE.search(s.event or "")]
    print(f"[scrape] {len(pro)} pro-tier stubs after event-name filter")

    save_index(pro)
    print(f"[scrape] saved index to {INDEX_PATH}")

    print(f"[scrape] fetching {len(pro)} match detail pages (cached on disk)...")
    t1 = time.time()
    fetch_match_pages(pro)
    print(f"[scrape] match pages done in {time.time() - t1:.1f}s")


if __name__ == "__main__":
    main()
