"""VLR.gg scraper: paginates /matches/results, caches raw HTML to disk, then fetches per-match detail pages.

Resume-friendly: any URL whose hash is already cached on disk is skipped.
Throttled at ~1 request/sec to be polite (robots.txt does not require it; courtesy).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "raw_html"
INDEX_PATH = ROOT / "data" / "raw" / "match_index.json"
BASE = "https://www.vlr.gg"
UA = "Mozilla/5.0 (research; portfolio causal-inference project; contact: iiryantoloneii@gmail.com)"
THROTTLE_SECONDS = 1.0

CACHE_DIR.mkdir(parents=True, exist_ok=True)
INDEX_PATH.parent.mkdir(parents=True, exist_ok=True)


def _slug(url: str) -> str:
    """Stable filename for a URL — first 16 chars of sha1, plus a human-readable hint."""
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    tail = re.sub(r"[^a-zA-Z0-9]+", "_", url.rsplit("/", 1)[-1])[:60]
    return f"{h}_{tail}.html"


_last_request_at = 0.0


def fetch(url: str, *, force: bool = False) -> str:
    """Fetch a URL with disk caching + throttle. Returns HTML text."""
    global _last_request_at
    cache_path = CACHE_DIR / _slug(url)
    if cache_path.exists() and not force:
        return cache_path.read_text(encoding="utf-8", errors="replace")
    elapsed = time.time() - _last_request_at
    if elapsed < THROTTLE_SECONDS:
        time.sleep(THROTTLE_SECONDS - elapsed)
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=30)
    _last_request_at = time.time()
    resp.raise_for_status()
    cache_path.write_text(resp.text, encoding="utf-8")
    return resp.text


# --- listing page parsing -------------------------------------------------------------

@dataclass
class MatchStub:
    match_id: str
    url: str
    date: str  # ISO YYYY-MM-DD
    event: str
    team_a: str
    team_b: str


_DATE_HEADER_RE = re.compile(
    r"\b(?P<weekday>Mon|Tue|Wed|Thu|Fri|Sat|Sun)[a-z]*,?\s+"
    r"(?P<month>Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+"
    r"(?P<day>\d{1,2}),?\s+(?P<year>\d{4})",
    re.IGNORECASE,
)
_MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], start=1)}


def _parse_listing_html(html: str) -> list[MatchStub]:
    """Parse a /matches/results page. Listings span multiple wf-card day-groups."""
    soup = BeautifulSoup(html, "lxml")
    out: list[MatchStub] = []
    current_date: str | None = None
    # Walk all date labels and match anchors together, in document order.
    nodes = soup.select(".wf-label.mod-large, a.match-item")
    for el in nodes:
        classes = el.get("class") or []
        if "wf-label" in classes:
            m = _DATE_HEADER_RE.search(el.get_text(" ", strip=True))
            if m:
                current_date = (
                    f"{m.group('year')}-{_MONTHS[m.group('month')[:3].lower()]:02d}-{int(m.group('day')):02d}"
                )
            continue
        if "match-item" in classes:
            href = el.get("href", "")
            if not href.startswith("/"):
                continue
            mid_match = re.match(r"/(\d+)/", href)
            if not mid_match:
                continue
            mid = mid_match.group(1)
            event_el = el.select_one(".match-item-event")
            event = event_el.get_text(" ", strip=True) if event_el else ""
            teams = [
                t.get_text(" ", strip=True)
                for t in el.select(".match-item-vs-team-name .text-of")
            ]
            team_a = teams[0] if teams else ""
            team_b = teams[1] if len(teams) > 1 else ""
            out.append(MatchStub(
                match_id=mid,
                url=BASE + href.split("?")[0],
                date=current_date or "",
                event=event,
                team_a=team_a,
                team_b=team_b,
            ))
    return out


def crawl_listing(start_page: int = 1, max_page: int = 800,
                  stop_before_date: str = "2022-09-01") -> Iterator[MatchStub]:
    """Walk /matches/results pages forward (forward = older). Stop once we cross stop_before_date.

    VLR's listing is ordered newest-first, so increasing page = older matches.
    """
    for page in range(start_page, max_page + 1):
        url = f"{BASE}/matches/results/?page={page}"
        html = fetch(url)
        stubs = _parse_listing_html(html)
        if not stubs:
            return
        # If every dated stub on this page is older than our cutoff, stop.
        dated = [s for s in stubs if s.date]
        if dated and max(s.date for s in dated) < stop_before_date:
            return
        for s in stubs:
            yield s


def collect_match_index(start_date: str = "2022-09-01",
                        end_date: str = "2023-05-31") -> list[MatchStub]:
    """Walk listings, return match stubs whose date is within [start_date, end_date]."""
    out: list[MatchStub] = []
    for stub in crawl_listing(stop_before_date=start_date):
        if stub.date and start_date <= stub.date <= end_date:
            out.append(stub)
    return out


def save_index(stubs: list[MatchStub]) -> None:
    payload = [s.__dict__ for s in stubs]
    INDEX_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_index() -> list[MatchStub]:
    if not INDEX_PATH.exists():
        return []
    return [MatchStub(**d) for d in json.loads(INDEX_PATH.read_text(encoding="utf-8"))]


def fetch_match_pages(stubs: Iterable[MatchStub]) -> None:
    """Fetch the canonical match URL for each stub. Per-map data is on the same page."""
    n_total = 0
    n_fetched = 0
    for stub in stubs:
        n_total += 1
        cache_path = CACHE_DIR / _slug(stub.url)
        if not cache_path.exists():
            fetch(stub.url)
            n_fetched += 1
        if n_total % 50 == 0:
            print(f"  match pages: {n_total} processed, {n_fetched} new fetched")
    print(f"done: {n_total} processed, {n_fetched} new fetched")
