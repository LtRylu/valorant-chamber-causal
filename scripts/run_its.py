"""Phase 2: interrupted time series, segmented regression with Newey-West HAC SEs.

For each headline outcome, fits the model around Patch 5.12 (Dec 6, 2022).
Outputs:
  results/its_<outcome>.json           — coefficients + SEs + p-values
  figures/02_its_<outcome>.png         — fitted plot with patch line and CI band
  results/its_summary.csv              — wide table of effects
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.analysis import (
    FIGURES_DIR,
    PATCH_512,
    PATCH_60,
    PATCH_604,
    RESULTS_DIR,
    load_maps,
    run_its,
    weekly_outcomes,
)


def plot_its(res, ax) -> None:
    f = res.fitted
    pre = f[f["post"] == 0]
    post = f[f["post"] == 1]
    ax.scatter(pre["week"], pre["y"], color="#3b6ea8", s=22, alpha=0.85, label="pre-patch")
    ax.scatter(post["week"], post["y"], color="#c0392b", s=22, alpha=0.85, label="post-patch")
    ax.plot(pre["week"], pre["yhat"], color="#3b6ea8", lw=2)
    ax.plot(post["week"], post["yhat"], color="#c0392b", lw=2)
    ax.fill_between(f["week"], f["lower"], f["upper"], color="grey", alpha=0.15)
    ax.axvline(pd.to_datetime(res.patch_date), ls="--", color="black")
    ax.set_title(f"{res.outcome}: ITS around patch {res.patch_date}")
    ax.grid(alpha=0.3)
    ax.legend(loc="best", fontsize=8)


def main() -> None:
    df = load_maps()
    weekly = weekly_outcomes(df)

    headline = ["chamber_pick_rate", "sentinel_entropy", "def_winrate"]
    summary_rows = []
    for outcome in headline:
        res = run_its(weekly, outcome, PATCH_512)
        if res is None:
            print(f"[its] skipping {outcome}: insufficient data")
            continue
        # Save coef table
        out = {
            "outcome": res.outcome,
            "patch_date": res.patch_date,
            "n_obs": res.n_obs,
            "coef": res.coef,
            "se": res.se,
            "pvalue": res.pvalue,
        }
        (RESULTS_DIR / f"its_{outcome}.json").write_text(json.dumps(out, indent=2, default=str))
        # Plot
        fig, ax = plt.subplots(figsize=(9.5, 5))
        plot_its(res, ax)
        fig.tight_layout()
        fig.savefig(FIGURES_DIR / f"02_its_{outcome}.png", dpi=140)
        plt.close(fig)
        summary_rows.append({
            "outcome": outcome,
            "n_obs": res.n_obs,
            "level_shift_post": res.coef.get("post"),
            "level_shift_se": res.se.get("post"),
            "level_shift_p": res.pvalue.get("post"),
            "slope_change": res.coef.get("t_minus_patch"),
            "slope_change_se": res.se.get("t_minus_patch"),
            "slope_change_p": res.pvalue.get("t_minus_patch"),
        })

    summary = pd.DataFrame(summary_rows)
    summary.to_csv(RESULTS_DIR / "its_summary.csv", index=False)
    print(summary.to_string(index=False))
    print(f"[its] artefacts in {RESULTS_DIR} and {FIGURES_DIR}")


if __name__ == "__main__":
    main()
