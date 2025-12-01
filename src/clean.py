"""Phase 0 cleaner: parse cached match HTML into one-row-per-map dataset.

Schema (data/clean/maps.parquet):
  match_id, match_url, date, week, event, region, region_bucket,
  patch_version, map, map_pick (PICK/DECIDER/None),
  team_a, team_b,
  team_a_agents (list[str]), team_b_agents (list[str]),
  team_a_score, team_b_score,            # total round wins
  team_a_ct, team_a_t, team_a_ot,        # half breakdowns
  team_b_ct, team_b_t, team_b_ot,
  total_rounds, has_overtime,
  chamber_in_match (bool, either side picked Chamber).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

import pandas as pd
from bs4 import BeautifulSoup, Tag

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / "data" / "raw_html"
INDEX_PATH = ROOT / "data" / "raw" / "match_index.json"
OUT_PATH = ROOT / "data" / "clean" / "maps.parquet"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

# Sentinels: agents who fill the "sentinel" role (relevant for Phase 1 entropy outcome).
# Chamber is a sentinel; the entropy of sentinel choices is what we expect to widen post-nerf.
SENTINELS = {"chamber", "killjoy", "cypher", "sage", "deadlock"}  # deadlock added post-window — fine
DUELISTS = {"jett", "raze", "phoenix", "reyna", "yoru", "neon", "iso"}
INITIATORS = {"sova", "skye", "kayo", "breach", "fade", "gekko"}
CONTROLLERS = {"omen", "brimstone", "viper", "astra", "harbor"}

PATCH_RE = re.compile(r"Patch\s+(\d+\.\d+)", re.IGNORECASE)


@dataclass
class MapRow:
    match_id: str
    match_url: str
    date: str
    event: str
    patch_version: str
    map: str
    map_pick: Optional[str]
    team_a: str
    team_b: str
    team_a_agents: list[str]
    team_b_agents: list[str]
    team_a_score: int
    team_b_score: int
    team_a_ct: int
    team_a_t: int
    team_a_ot: int
    team_b_ct: int
    team_b_t: int
    team_b_ot: int
    total_rounds: int
    has_overtime: bool


def _safe_int(s: str) -> int:
    try:
        return int(re.sub(r"[^0-9-]", "", s) or 0)
    except ValueError:
        return 0


def _slug(url: str) -> str:
    import hashlib
    h = hashlib.sha1(url.encode()).hexdigest()[:16]
    tail = re.sub(r"[^a-zA-Z0-9]+", "_", url.rsplit("/", 1)[-1])[:60]
    return f"{h}_{tail}.html"


def _parse_patch(soup: BeautifulSoup) -> str:
    header = soup.select_one(".match-header")
    if header:
        m = PATCH_RE.search(header.get_text(" ", strip=True))
        if m:
            return m.group(1)
    return ""


def _parse_team_block(team_div: Tag) -> tuple[int, int, int, int]:
    """Return (score, ct, t, ot) from a vm-stats-game-header .team div."""
    score = team_div.select_one(".score")
    ct = team_div.select_one(".mod-ct")
    tt = team_div.select_one(".mod-t")
    ot = team_div.select_one(".mod-ot")
    return (
        _safe_int(score.get_text(strip=True)) if score else 0,
        _safe_int(ct.get_text(strip=True)) if ct else 0,
        _safe_int(tt.get_text(strip=True)) if tt else 0,
        _safe_int(ot.get_text(strip=True)) if ot else 0,
    )


def parse_match(match_id: str, match_url: str, date_str: str, event: str, html: str) -> list[MapRow]:
    soup = BeautifulSoup(html, "lxml")
    patch = _parse_patch(soup)
    rows: list[MapRow] = []
    games = soup.select(".vm-stats-game")
    for g in games:
        gid = g.get("data-game-id", "")
        if gid == "all" or not gid:
            continue
        # Map name and pick label live in `.map`
        map_div = g.select_one(".map")
        if not map_div:
            continue
        raw_text = map_div.get_text(" ", strip=True)
        # The text is like "Haven PICK 1:00:21" or "Bind 0:51:33" or skip if "N/A"
        if not raw_text or raw_text.startswith("N/A"):
            continue
        # Extract just the map name (first token), and the pick tag if any.
        tokens = raw_text.split()
        if not tokens:
            continue
        map_name = tokens[0]
        # Sometimes the map name has multiple words? Valorant maps are single-word (Haven, Bind, Split,
        # Ascent, Icebox, Breeze, Fracture, Pearl, Lotus, Sunset, Abyss). Single token is safe.
        pick_tag = None
        for tag in ("PICK", "DECIDER", "BAN"):
            if tag in tokens:
                pick_tag = tag
                break
        # Skip "TBD" / placeholder rows
        if map_name.upper() in {"TBD", "N/A"}:
            continue
        # Team blocks
        teams = g.select(".vm-stats-game-header .team")
        if len(teams) < 2:
            continue
        team_a_name_el = teams[0].select_one(".team-name")
        team_b_name_el = teams[1].select_one(".team-name")
        team_a_name = team_a_name_el.get_text(" ", strip=True) if team_a_name_el else "TeamA"
        team_b_name = team_b_name_el.get_text(" ", strip=True) if team_b_name_el else "TeamB"
        a_score, a_ct, a_t, a_ot = _parse_team_block(teams[0])
        b_score, b_ct, b_t, b_ot = _parse_team_block(teams[1])
        # Skip games that look like they didn't actually play (all zeros)
        if a_score == 0 and b_score == 0 and a_ct == 0 and b_ct == 0:
            continue
        # Agent comps: the overview table has 10 player rows; rows 0-4 = team A, 5-9 = team B.
        agent_imgs = g.select("table.wf-table-inset.mod-overview tr td.mod-agents img")
        agents = [(img.get("alt") or "").strip().lower() for img in agent_imgs]
        agents = [a for a in agents if a]
        if len(agents) < 10:
            # Some matches might have missing agent data; skip rather than guess.
            continue
        team_a_agents = agents[:5]
        team_b_agents = agents[5:10]
        rows.append(MapRow(
            match_id=match_id,
            match_url=match_url,
            date=date_str,
            event=event,
            patch_version=patch,
            map=map_name,
            map_pick=pick_tag,
            team_a=team_a_name,
            team_b=team_b_name,
            team_a_agents=team_a_agents,
            team_b_agents=team_b_agents,
            team_a_score=a_score,
            team_b_score=b_score,
            team_a_ct=a_ct,
            team_a_t=a_t,
            team_a_ot=a_ot,
            team_b_ct=b_ct,
            team_b_t=b_t,
            team_b_ot=b_ot,
            total_rounds=a_score + b_score,
            has_overtime=(a_ot + b_ot) > 0,
        ))
    return rows


def _tier_bucket(event: str) -> str:
    """Coarse tier classification.
    VCT_Intl: Masters / Champions / LCQ — top international.
    VCT_Regional: Champions Tour 2023 partnered leagues (Americas, EMEA, Pacific).
    Challengers: regional Challengers Leagues / VRL / VCL.
    GameChangers: women's circuit pro events.
    Other: anything we don't recognise (likely tier-3 / college / community).
    """
    e = (event or "").lower()
    if "game changers" in e:
        return "GameChangers"
    if any(k in e for k in ["masters", "champions tour 2023: lock//in", "lock in",
                            "valorant champions 2023", "valorant champions 2022", "lcq"]):
        return "VCT_Intl"
    if "champions tour 2023" in e and any(k in e for k in ["league", "americas", "emea", "pacific"]):
        return "VCT_Regional"
    if any(k in e for k in ["challengers", "vrl", "vcl", "pro league", "premier"]):
        return "Challengers"
    if "first strike" in e:
        return "Challengers"
    return "Other"


def _region_bucket(event: str) -> str:
    e = (event or "").lower()
    if "game changers" in e:
        return "GameChangers"
    pacific_kw = ["pacific", "korea", " kr/", "/kr", " jp/", "japan", "thailand", "indonesia",
                  "vietnam", "philippines", "singapore", " sea", "/sea", "oceania", " oce",
                  "south asia", "garuda", "sakura cup", "mineski"]
    if any(k in e for k in pacific_kw):
        return "Pacific"
    emea_kw = ["emea", "europe", "turkey", " mena", "spain", "france", "dach", "italy",
               "polski", "poland", " uk ", "northern europe", "portugal", "german",
               "valorant regional league france", "valorant regional league spain"]
    if any(k in e for k in emea_kw):
        return "EMEA"
    americas_kw = ["americas", "north america", "brazil", "latam", " lan ", "lcn",
                   "vcl na", "vcl brazil", "toronto", "college valorant", "trinity trials",
                   "summer gauntlet", "fgc valorant"]
    if any(k in e for k in americas_kw):
        return "Americas"
    if any(k in e for k in ["china", " cn ", "vcl cn"]):
        return "China"
    return "Other"


def main() -> None:
    if not INDEX_PATH.exists():
        raise SystemExit("No match index found. Run scripts/run_scrape.py first.")
    stubs = json.loads(INDEX_PATH.read_text(encoding="utf-8"))
    print(f"[clean] {len(stubs)} matches in index")
    all_rows: list[MapRow] = []
    n_missing = 0
    n_parsed = 0
    for stub in stubs:
        cache_path = CACHE_DIR / _slug(stub["url"])
        if not cache_path.exists():
            n_missing += 1
            continue
        try:
            html = cache_path.read_text(encoding="utf-8", errors="replace")
            rows = parse_match(stub["match_id"], stub["url"], stub["date"], stub["event"], html)
            all_rows.extend(rows)
            n_parsed += 1
        except Exception as e:
            print(f"[clean] parse failed for {stub['url']}: {e}")
    print(f"[clean] parsed {n_parsed} matches into {len(all_rows)} map rows; {n_missing} missing cache files")
    if not all_rows:
        raise SystemExit("No rows parsed; aborting.")
    df = pd.DataFrame([asdict(r) for r in all_rows])
    # Date columns
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df.dropna(subset=["date"])
    # Week starts Monday
    df["week"] = df["date"].dt.to_period("W-SUN").dt.start_time
    df["region_bucket"] = df["event"].apply(_region_bucket)
    df["tier"] = df["event"].apply(_tier_bucket)
    df["chamber_in_match"] = df.apply(
        lambda r: ("chamber" in r["team_a_agents"]) or ("chamber" in r["team_b_agents"]),
        axis=1,
    )
    df["chamber_team_a"] = df["team_a_agents"].apply(lambda xs: "chamber" in xs)
    df["chamber_team_b"] = df["team_b_agents"].apply(lambda xs: "chamber" in xs)
    df["operator_in_use_unknown"] = True  # placeholder; round-level Op data not parsed
    # Defense win rate: rounds won on CT side / total CT rounds played.
    # Each team's CT rounds played = opponent's T rounds. So for the "match level" defense win rate,
    # average across both teams for unbiased estimate.
    df["def_rounds_won_a"] = df["team_a_ct"]
    df["def_rounds_played_a"] = df["team_a_ct"] + df["team_b_t"]
    df["def_rounds_won_b"] = df["team_b_ct"]
    df["def_rounds_played_b"] = df["team_b_ct"] + df["team_a_t"]
    df["def_rounds_won_total"] = df["team_a_ct"] + df["team_b_ct"]
    df["def_rounds_played_total"] = df["total_rounds"] - df["team_a_ot"] - df["team_b_ot"]
    df.to_parquet(OUT_PATH, index=False)
    print(f"[clean] wrote {len(df)} rows -> {OUT_PATH}")
    # Sanity counts by week
    weekly = df.groupby("week").size().rename("n_maps")
    print(weekly.head(20))
    print("...")
    print(weekly.tail(10))


if __name__ == "__main__":
    main()
