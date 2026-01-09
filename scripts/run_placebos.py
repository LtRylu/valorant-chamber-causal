"""Phase 4: robustness — placebo dates, bandwidth sensitivity, anticipation, region heterogeneity.

Outputs:
  results/placebo_<date>.json
  results/bandwidth_<outcome>.csv
  results/anticipation_<outcome>.csv
  results/region_heterogeneity.csv
  figures/04_placebo_grid.png
  figures/04_bandwidth.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.analysis import (
    FIGURES_DIR,
    PATCH_512,
    RESULTS_DIR,
    load_maps,
    run_its,
    weekly_outcomes,
)


PLACEBO_DATES = [
    pd.Timestamp("2022-09-26"),  # well within pre-period
    pd.Timestamp("2022-10-17"),
    pd.Timestamp("2023-04-10"),  # well within post-period (after all real patches)
    pd.Timestamp("2023-05-08"),
]

BANDWIDTHS = [4, 6, 8, 12]  # weeks each side


def placebo_block(weekly: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    rows = []
    for d in PLACEBO_DATES:
        for outcome in outcomes:
            res = run_its(weekly, outcome, d)
            if res is None:
                continue
            rows.append({
                "placebo_date": str(d.date()),
                "outcome": outcome,
                "level_shift": res.coef.get("post"),
                "se": res.se.get("post"),
                "p": res.pvalue.get("post"),
            })
    return pd.DataFrame(rows)


def bandwidth_block(weekly: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    rows = []
    for outcome in outcomes:
        for bw in BANDWIDTHS:
            window = weekly[
                (weekly["week"] >= PATCH_512 - pd.Timedelta(weeks=bw)) &
                (weekly["week"] <= PATCH_512 + pd.Timedelta(weeks=bw))
            ]
            res = run_its(window, outcome, PATCH_512, min_pre=2, min_post=2, hac_lag=2)
            if res is None:
                continue
            rows.append({
                "outcome": outcome,
                "bandwidth_weeks": bw,
                "level_shift": res.coef.get("post"),
                "se": res.se.get("post"),
                "p": res.pvalue.get("post"),
                "n_obs": res.n_obs,
            })
    return pd.DataFrame(rows)


def anticipation_block(weekly: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    """Drop the final 2 weeks pre-patch (anticipation period) and re-estimate.
    Effect should grow if pre-announcement contamination biased toward zero."""
    rows = []
    cutoff = PATCH_512 - pd.Timedelta(weeks=2)
    cleaned = weekly[(weekly["week"] < cutoff) | (weekly["week"] >= PATCH_512)]
    for outcome in outcomes:
        full = run_its(weekly, outcome, PATCH_512)
        clean = run_its(cleaned, outcome, PATCH_512)
        if full is None or clean is None:
            continue
        rows.append({
            "outcome": outcome,
            "naive_level_shift": full.coef.get("post"),
            "naive_se": full.se.get("post"),
            "clean_level_shift": clean.coef.get("post"),
            "clean_se": clean.se.get("post"),
        })
    return pd.DataFrame(rows)


def stratified_its(df_maps: pd.DataFrame, outcomes: list[str], by: str) -> pd.DataFrame:
    """ITS per stratum of `by` (e.g. 'tier' or 'region_bucket'). Reports availability for
    every stratum so the writeup can transparently flag which couldn't be fit and why."""
    from src.analysis import weekly_outcomes as _wk

    patch = PATCH_512
    rows = []
    for stratum, sub in df_maps.groupby(by):
        pre_n = (sub["week"] < patch).sum()
        post_n = (sub["week"] >= patch).sum()
        pre_weeks = sub.loc[sub["week"] < patch, "week"].nunique()
        if pre_weeks < 3 or post_n < 50:
            # Record the reason but emit no estimate.
            rows.append({"stratum_kind": by, "stratum": stratum,
                         "pre_n": int(pre_n), "post_n": int(post_n),
                         "pre_weeks": int(pre_weeks),
                         "outcome": "—", "level_shift": None, "se": None,
                         "p": None, "n_obs": 0,
                         "note": "skipped: insufficient pre-period coverage"})
            continue
        wk = _wk(sub)
        for outcome in outcomes:
            res = run_its(wk, outcome, patch, min_pre=3, min_post=3, hac_lag=3)
            if res is None:
                continue
            rows.append({
                "stratum_kind": by,
                "stratum": stratum,
                "pre_n": int(pre_n),
                "post_n": int(post_n),
                "pre_weeks": int(pre_weeks),
                "outcome": outcome,
                "level_shift": res.coef.get("post"),
                "se": res.se.get("post"),
                "p": res.pvalue.get("post"),
                "n_obs": res.n_obs,
                "note": "",
            })
    return pd.DataFrame(rows)


def tier_block(df_maps: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    return stratified_its(df_maps, outcomes, by="tier")


def compounding_block(df_maps: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    """Run ITS at each of the three nerf dates (5.12, 6.0, 6.04) separately.
    Tells us whether the second/third nerf compounded or hit diminishing returns."""
    from src.analysis import weekly_outcomes as _wk
    rows = []
    weekly = _wk(df_maps)
    for patch_label, patch_dt in [("5.12", PATCH_512),
                                   ("6.0", pd.Timestamp("2023-01-10")),
                                   ("6.04", pd.Timestamp("2023-03-07"))]:
        for outcome in outcomes:
            res = run_its(weekly, outcome, patch_dt, min_pre=3, min_post=3, hac_lag=3)
            if res is None:
                continue
            rows.append({
                "patch": patch_label,
                "patch_date": str(patch_dt.date()),
                "outcome": outcome,
                "level_shift": res.coef.get("post"),
                "se": res.se.get("post"),
                "p": res.pvalue.get("post"),
                "n_obs": res.n_obs,
            })
    return pd.DataFrame(rows)


def region_block(df_maps: pd.DataFrame, outcomes: list[str]) -> pd.DataFrame:
    return stratified_its(df_maps, outcomes, by="region_bucket")


def main() -> None:
    df = load_maps()
    weekly = weekly_outcomes(df)
    outcomes = ["chamber_pick_rate", "sentinel_entropy", "def_winrate"]

    placebos = placebo_block(weekly, outcomes)
    placebos.to_csv(RESULTS_DIR / "placebos.csv", index=False)
    print("--- placebos ---")
    print(placebos.to_string(index=False))

    bandwidth = bandwidth_block(weekly, outcomes)
    bandwidth.to_csv(RESULTS_DIR / "bandwidth.csv", index=False)
    print("--- bandwidth ---")
    print(bandwidth.to_string(index=False))

    anticipation = anticipation_block(weekly, outcomes)
    anticipation.to_csv(RESULTS_DIR / "anticipation.csv", index=False)
    print("--- anticipation ---")
    print(anticipation.to_string(index=False))

    region = region_block(df, outcomes)
    region.to_csv(RESULTS_DIR / "region_heterogeneity.csv", index=False)
    print("--- region heterogeneity ---")
    print(region.to_string(index=False))

    tier = tier_block(df, outcomes)
    tier.to_csv(RESULTS_DIR / "tier_heterogeneity.csv", index=False)
    print("--- tier heterogeneity ---")
    print(tier.to_string(index=False))

    compounding = compounding_block(df, outcomes)
    compounding.to_csv(RESULTS_DIR / "compounding_patches.csv", index=False)
    print("--- compounding effects (5.12, 6.0, 6.04) ---")
    print(compounding.to_string(index=False))

    # --- placebo plot: a grid of small ITS subplots, real vs fake patch dates ---
    if not placebos.empty:
        fake_dates = sorted(placebos["placebo_date"].unique())
        n_fake = len(fake_dates)
        fig, axes = plt.subplots(len(outcomes), n_fake + 1,
                                 figsize=(3.2 * (n_fake + 1), 2.6 * len(outcomes)),
                                 sharey="row", sharex=True)
        if axes.ndim == 1:
            axes = axes[None, :]
        for i, outcome in enumerate(outcomes):
            real = run_its(weekly, outcome, PATCH_512)
            if real is not None:
                f = real.fitted
                axes[i, 0].plot(f["week"], f["y"], "o", ms=3, color="#444")
                axes[i, 0].plot(f["week"], f["yhat"], color="#c0392b", lw=1.4)
                axes[i, 0].axvline(PATCH_512, ls="--", color="black")
                axes[i, 0].set_title(f"REAL  {outcome}\nshift={real.coef.get('post'):.3f}")
            for j, dstr in enumerate(fake_dates):
                d = pd.to_datetime(dstr)
                res = run_its(weekly, outcome, d)
                ax = axes[i, j + 1]
                if res is not None:
                    f = res.fitted
                    ax.plot(f["week"], f["y"], "o", ms=3, color="#444")
                    ax.plot(f["week"], f["yhat"], color="#1f4e79", lw=1.4)
                    ax.axvline(d, ls="--", color="grey")
                    ax.set_title(f"placebo {dstr}\nshift={res.coef.get('post'):.3f}")
        for ax in axes.flat:
            ax.grid(alpha=0.3)
        fig.suptitle("Placebo grid: real patch (col 1) vs fake dates", y=0.995)
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / "04_placebo_grid.png", dpi=140)
        plt.close(fig)

    # --- bandwidth sweep plot ---
    if not bandwidth.empty:
        fig, ax = plt.subplots(figsize=(8, 5))
        for outcome, sub in bandwidth.groupby("outcome"):
            ax.errorbar(sub["bandwidth_weeks"], sub["level_shift"],
                        yerr=1.96 * sub["se"], marker="o", capsize=4, label=outcome)
        ax.axhline(0, color="grey", lw=0.8)
        ax.set_xlabel("Bandwidth (weeks each side)")
        ax.set_ylabel("Estimated level shift at patch")
        ax.set_title("Bandwidth sensitivity")
        ax.legend()
        ax.grid(alpha=0.3)
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / "04_bandwidth.png", dpi=140)
        plt.close(fig)


if __name__ == "__main__":
    main()
