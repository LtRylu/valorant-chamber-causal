"""Phase 1: weekly descriptive plots, multi-panel.

Generates:
  figures/01_weekly_panels.png   — Chamber pick rate, sentinel entropy, defense WR
  results/weekly_outcomes.csv    — for downstream analysis
"""
from __future__ import annotations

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
    weekly_outcomes,
)


def main() -> None:
    df = load_maps()
    print(f"[descriptives] {len(df)} map rows; weeks {df['week'].min().date()} .. {df['week'].max().date()}")
    weekly = weekly_outcomes(df)
    weekly.to_csv(RESULTS_DIR / "weekly_outcomes.csv", index=False)
    print(weekly.head(8))

    fig, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True)

    panels = [
        ("chamber_pick_rate", "Chamber pick rate (per team-map slot)", axes[0]),
        ("sentinel_entropy", "Sentinel-pick Shannon entropy (bits)", axes[1]),
        ("def_winrate", "Defense (CT) round win rate", axes[2]),
    ]
    for col, title, ax in panels:
        d = weekly.dropna(subset=[col])
        ax.plot(d["week"], d[col], marker="o", lw=1.4, color="#1f4e79")
        ax.set_title(title)
        ax.grid(alpha=0.3)
        for patch_date, label, color in [
            (PATCH_512, "5.12", "#c0392b"),
            (PATCH_60, "6.0", "#e67e22"),
            (PATCH_604, "6.04", "#f1c40f"),
        ]:
            ax.axvline(patch_date, ls="--", color=color, alpha=0.85)
            ax.text(patch_date, ax.get_ylim()[1] * 0.95, label, color=color,
                    ha="left", va="top", fontsize=9)
    axes[-1].set_xlabel("Week")
    fig.suptitle("Weekly outcomes around the Chamber nerf patches", y=0.995)
    fig.tight_layout()
    out_png = FIGURES_DIR / "01_weekly_panels.png"
    fig.savefig(out_png, dpi=140)
    print(f"[descriptives] wrote {out_png}")


if __name__ == "__main__":
    main()
