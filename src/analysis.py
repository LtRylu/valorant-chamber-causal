"""Shared analysis helpers: weekly aggregation, ITS segmented regression, DiD panel."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CLEAN_PATH = ROOT / "data" / "clean" / "maps.parquet"
PATCHES_PATH = ROOT / "patches.csv"
RESULTS_DIR = ROOT / "results"
FIGURES_DIR = ROOT / "figures"
RESULTS_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

PATCH_512 = pd.Timestamp("2022-12-06")
PATCH_60 = pd.Timestamp("2023-01-10")
PATCH_604 = pd.Timestamp("2023-03-07")

SENTINELS = {"chamber", "killjoy", "cypher", "sage", "deadlock"}
# Deterministic order for assigning a single sentinel label per team-map row.
# Several teams pick TWO sentinels (e.g. Chamber + Killjoy on Bind); we tag the row by
# the first match in this fixed priority order rather than `next(iter(SENTINELS & s))`,
# which is non-deterministic across Python runs because of set iteration order.
SENTINEL_PRIORITY = ("chamber", "killjoy", "cypher", "sage", "deadlock")


def load_maps() -> pd.DataFrame:
    df = pd.read_parquet(CLEAN_PATH)
    df["date"] = pd.to_datetime(df["date"])
    df["week"] = pd.to_datetime(df["week"])
    return df


# --- per-team-side rows: convert one-row-per-map into two-rows-per-map (one per team) ----

def explode_team_side(df: pd.DataFrame) -> pd.DataFrame:
    """Return long-form: one row per (map, team) with that team's agents and round counts."""
    a = df.assign(
        side="A",
        team=df["team_a"],
        agents=df["team_a_agents"],
        rounds_won=df["team_a_score"],
        ct_won=df["team_a_ct"],
        t_won=df["team_a_t"],
        ot_won=df["team_a_ot"],
    )
    b = df.assign(
        side="B",
        team=df["team_b"],
        agents=df["team_b_agents"],
        rounds_won=df["team_b_score"],
        ct_won=df["team_b_ct"],
        t_won=df["team_b_t"],
        ot_won=df["team_b_ot"],
    )
    keep = [
        "match_id", "match_url", "date", "week", "event", "region_bucket",
        "patch_version", "map", "map_pick", "side", "team", "agents",
        "rounds_won", "ct_won", "t_won", "ot_won", "total_rounds",
    ]
    return pd.concat([a[keep], b[keep]], ignore_index=True)


# --- agent presence flags ---------------------------------------------------------

def agent_flags(team_long: pd.DataFrame) -> pd.DataFrame:
    """Add per-row indicator columns for each agent (e.g. 'has_chamber'=1)."""
    out = team_long.copy()
    out["agent_set"] = out["agents"].apply(lambda xs: set(xs) if isinstance(xs, (list, np.ndarray)) else set())
    out["has_chamber"] = out["agent_set"].apply(lambda s: "chamber" in s).astype(int)
    out["sentinel_pick"] = out["agent_set"].apply(
        lambda s: next((a for a in SENTINEL_PRIORITY if a in s), "none")
    )
    out["n_sentinels"] = out["agent_set"].apply(lambda s: len(SENTINELS & s))
    return out


# --- weekly aggregation -----------------------------------------------------------

def weekly_chamber_pickrate(df_maps: pd.DataFrame) -> pd.DataFrame:
    """Chamber pick rate = fraction of (map × team) slots featuring Chamber, by week."""
    long = explode_team_side(df_maps)
    long = agent_flags(long)
    g = long.groupby("week").agg(
        n_team_maps=("has_chamber", "size"),
        chamber_picks=("has_chamber", "sum"),
    )
    g["chamber_pick_rate"] = g["chamber_picks"] / g["n_team_maps"]
    return g.reset_index()


def weekly_sentinel_entropy(df_maps: pd.DataFrame) -> pd.DataFrame:
    """Shannon entropy (base 2) of sentinel-pick distribution by week.
    Higher = more diverse sentinel picks. Compute over team-map rows that include any sentinel.
    """
    long = explode_team_side(df_maps)
    long = agent_flags(long)
    long = long[long["sentinel_pick"] != "none"]
    rows = []
    for week, sub in long.groupby("week"):
        counts = sub["sentinel_pick"].value_counts(normalize=True)
        ent = -(counts * np.log2(counts)).sum()
        rows.append({"week": week, "sentinel_entropy": ent, "n_obs": len(sub)})
    return pd.DataFrame(rows).sort_values("week").reset_index(drop=True)


def weekly_defense_winrate(df_maps: pd.DataFrame) -> pd.DataFrame:
    """Defense (CT-side) round win rate by week.
    Sum CT rounds won across both teams / total non-OT rounds.
    """
    grp = df_maps.groupby("week").agg(
        ct_won=("def_rounds_won_total", "sum"),
        rounds_played=("def_rounds_played_total", "sum"),
        n_maps=("map", "size"),
    )
    grp["def_winrate"] = grp["ct_won"] / grp["rounds_played"].replace(0, np.nan)
    return grp.reset_index()


def weekly_outcomes(df_maps: pd.DataFrame) -> pd.DataFrame:
    """Combine all weekly outcomes into one frame keyed by week."""
    a = weekly_chamber_pickrate(df_maps)[["week", "chamber_pick_rate", "n_team_maps"]]
    b = weekly_sentinel_entropy(df_maps)[["week", "sentinel_entropy"]]
    c = weekly_defense_winrate(df_maps)[["week", "def_winrate", "n_maps"]]
    out = a.merge(b, on="week", how="outer").merge(c, on="week", how="outer")
    return out.sort_values("week").reset_index(drop=True)


# --- ITS regression --------------------------------------------------------------

@dataclass
class ITSResult:
    outcome: str
    patch_date: str
    n_obs: int
    coef: dict
    se: dict
    pvalue: dict
    fitted: pd.DataFrame  # week, y, yhat, lower, upper


def run_its(df_weekly: pd.DataFrame, outcome: str, patch_date: pd.Timestamp,
            min_pre: int = 4, min_post: int = 4, hac_lag: int = 4) -> Optional[ITSResult]:
    """Segmented regression with Newey-West HAC SEs.

    y_t = b0 + b1*t + b2*post_t + b3*(t - t_patch)*post_t + e_t
    """
    import statsmodels.api as sm

    d = df_weekly.dropna(subset=[outcome]).copy()
    d = d.sort_values("week").reset_index(drop=True)
    if len(d) < (min_pre + min_post):
        return None
    d["t"] = np.arange(len(d))
    t_patch = (d["week"] >= patch_date).idxmax() if (d["week"] >= patch_date).any() else None
    if t_patch is None or (d["week"] < patch_date).sum() < min_pre:
        return None
    d["post"] = (d["week"] >= patch_date).astype(int)
    d["t_minus_patch"] = (d["t"] - d.loc[t_patch, "t"]) * d["post"]
    X = sm.add_constant(d[["t", "post", "t_minus_patch"]])
    y = d[outcome].astype(float)
    model = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lag})
    yhat = model.predict(X)
    pred = model.get_prediction(X)
    summary = pred.summary_frame(alpha=0.05)
    fitted = pd.DataFrame({
        "week": d["week"].values,
        "y": y.values,
        "yhat": yhat.values,
        "lower": summary["mean_ci_lower"].values,
        "upper": summary["mean_ci_upper"].values,
        "post": d["post"].values,
    })
    return ITSResult(
        outcome=outcome,
        patch_date=str(patch_date.date()),
        n_obs=int(model.nobs),
        coef=model.params.to_dict(),
        se=model.bse.to_dict(),
        pvalue=model.pvalues.to_dict(),
        fitted=fitted,
    )


# --- DiD panel -------------------------------------------------------------------

def build_map_week_panel(df_maps: pd.DataFrame, outcome: str = "def_winrate") -> pd.DataFrame:
    """Aggregate to (map, week) with the requested outcome.

    For 'def_winrate', uses CT rounds won / non-OT rounds for that map-week.
    For 'sentinel_entropy', computes per (map, week).
    For 'chamber_pick_rate', team-map fraction.
    """
    if outcome == "def_winrate":
        g = df_maps.groupby(["map", "week"]).agg(
            ct=("def_rounds_won_total", "sum"),
            played=("def_rounds_played_total", "sum"),
            n_maps=("match_id", "size"),
        )
        g["y"] = g["ct"] / g["played"].replace(0, np.nan)
        return g.reset_index()
    if outcome == "chamber_pick_rate":
        long = explode_team_side(df_maps)
        long["has_chamber"] = long["agents"].apply(lambda xs: (0 if xs is None else int("chamber" in list(xs))))
        g = long.groupby(["map", "week"]).agg(
            picks=("has_chamber", "sum"),
            slots=("has_chamber", "size"),
        )
        g["y"] = g["picks"] / g["slots"]
        return g.reset_index()
    if outcome == "sentinel_entropy":
        long = explode_team_side(df_maps)
        long["sentinel_pick"] = long["agents"].apply(
            lambda xs: next((a for a in SENTINEL_PRIORITY
                             if xs is not None and a in list(xs)), "none")
        )
        rows = []
        for (m, w), sub in long.groupby(["map", "week"]):
            sub = sub[sub["sentinel_pick"] != "none"]
            if len(sub) < 4:
                continue
            counts = sub["sentinel_pick"].value_counts(normalize=True)
            ent = -(counts * np.log2(counts)).sum()
            rows.append({"map": m, "week": w, "y": ent, "n_obs": len(sub)})
        return pd.DataFrame(rows)
    raise ValueError(outcome)


def chamber_share_per_map(df_maps: pd.DataFrame, pre_end: pd.Timestamp = PATCH_512) -> pd.Series:
    """Pre-period chamber pick share by map (continuous DiD treatment intensity)."""
    long = explode_team_side(df_maps)
    long["has_chamber"] = long["agents"].apply(lambda xs: (0 if xs is None else int("chamber" in list(xs))))
    pre = long[long["week"] < pre_end]
    return pre.groupby("map")["has_chamber"].mean().rename("chamber_share_pre")
