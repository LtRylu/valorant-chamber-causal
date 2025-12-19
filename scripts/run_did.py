"""Phase 3: difference-in-differences across maps.

Continuous-treatment DiD: y_{m,t} = a_m + g_t + d * (post_t * ChamberShare_m) + e
where ChamberShare_m is each map's pre-patch Chamber pick share (continuous intensity).

Outputs:
  results/did_<outcome>.txt    — regression summary
  results/did_summary.csv      — δ + SE + p across outcomes
  figures/03_did_pretrends.png — event-study style pre-trends check
  figures/03_did_coef.png      — coefficient plot vs ITS
"""
from __future__ import annotations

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
    build_map_week_panel,
    chamber_share_per_map,
    load_maps,
)


def did_continuous(panel: pd.DataFrame, share: pd.Series, patch: pd.Timestamp) -> dict:
    """Two-way FE with map-clustered SEs.
    Implemented manually with within-transformation for portability;
    statsmodels OLS with clustered SEs handles inference.
    """
    import statsmodels.api as sm

    d = panel.merge(share.reset_index(), on="map", how="inner").dropna(subset=["y"])
    d["post"] = (pd.to_datetime(d["week"]) >= patch).astype(int)
    d["interaction"] = d["post"] * d["chamber_share_pre"]
    # Two-way FE via dummies (acceptable for our N).
    map_dum = pd.get_dummies(d["map"], prefix="m", drop_first=True)
    week_dum = pd.get_dummies(d["week"].astype(str), prefix="w", drop_first=True)
    X = pd.concat([d[["interaction"]], map_dum, week_dum], axis=1).astype(float)
    X = sm.add_constant(X)
    y = d["y"].astype(float)
    groups = d["map"]
    model = sm.OLS(y, X).fit(cov_type="cluster", cov_kwds={"groups": groups})
    return {
        "n_obs": int(model.nobs),
        "delta": float(model.params["interaction"]),
        "se": float(model.bse["interaction"]),
        "p": float(model.pvalues["interaction"]),
        "ci_low": float(model.conf_int().loc["interaction", 0]),
        "ci_high": float(model.conf_int().loc["interaction", 1]),
    }


def event_study_pretrends(panel: pd.DataFrame, share: pd.Series, outcome_label: str) -> None:
    """Group maps into terciles by pre-period Chamber share; plot weekly outcome trend per group."""
    s = share.dropna()
    cuts = pd.qcut(s, q=3, labels=["Low Chamber", "Mid Chamber", "High Chamber"])
    group = pd.DataFrame({"map": s.index, "tercile": cuts.values})
    d = panel.merge(group, on="map").dropna(subset=["y"])
    fig, ax = plt.subplots(figsize=(10, 5))
    palette = {"Low Chamber": "#7fb069", "Mid Chamber": "#e6a800", "High Chamber": "#c0392b"}
    for tercile, sub in d.groupby("tercile"):
        weekly = sub.groupby("week")["y"].mean()
        ax.plot(weekly.index, weekly.values, marker="o", lw=1.5,
                color=palette[tercile], label=tercile)
    ax.axvline(PATCH_512, ls="--", color="black", alpha=0.7)
    ax.set_title(f"Pre-trends by map's pre-period Chamber share — {outcome_label}")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / f"03_did_pretrends_{outcome_label}.png", dpi=140)
    plt.close(fig)


def main() -> None:
    df = load_maps()
    share = chamber_share_per_map(df)
    print("[did] map Chamber pre-period share:")
    print(share.sort_values(ascending=False).to_string())

    outcomes = ["def_winrate", "sentinel_entropy", "chamber_pick_rate"]
    rows = []
    for outcome in outcomes:
        panel = build_map_week_panel(df, outcome=outcome)
        if panel.empty:
            print(f"[did] no panel for {outcome}")
            continue
        res = did_continuous(panel, share, PATCH_512)
        rows.append({"outcome": outcome, **res})
        (RESULTS_DIR / f"did_{outcome}.json").write_text(
            __import__("json").dumps({"outcome": outcome, **res}, indent=2, default=str)
        )
        event_study_pretrends(panel, share, outcome)
    summary = pd.DataFrame(rows)
    summary.to_csv(RESULTS_DIR / "did_summary.csv", index=False)
    print(summary.to_string(index=False))

    # Coefficient comparison plot: DiD δ vs ITS post-shift, per outcome
    its_summary_path = RESULTS_DIR / "its_summary.csv"
    if its_summary_path.exists():
        its = pd.read_csv(its_summary_path)
        comp = summary.merge(its, on="outcome", how="inner")
        if not comp.empty:
            fig, ax = plt.subplots(figsize=(9, 4 + 0.5 * len(comp)))
            ys = np.arange(len(comp))
            ax.errorbar(comp["delta"], ys - 0.15,
                        xerr=1.96 * comp["se"], fmt="o", color="#c0392b",
                        capsize=4, label="DiD δ (post × ChamberShare)")
            ax.errorbar(comp["level_shift_post"], ys + 0.15,
                        xerr=1.96 * comp["level_shift_se"], fmt="s", color="#1f4e79",
                        capsize=4, label="ITS post (level shift)")
            ax.axvline(0, color="grey", lw=0.8)
            ax.set_yticks(ys)
            ax.set_yticklabels(comp["outcome"])
            ax.legend()
            ax.set_title("ITS level shift vs DiD differential — point estimates with 95% CI")
            ax.grid(alpha=0.3)
            fig.tight_layout()
            fig.savefig(FIGURES_DIR / "03_did_coef_vs_its.png", dpi=140)
            plt.close(fig)


if __name__ == "__main__":
    main()
