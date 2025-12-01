"""Quick summary of the cleaned dataset — counts, coverage, agent pick rates by period."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.analysis import PATCH_512, RESULTS_DIR, explode_team_side, load_maps


def main() -> None:
    df = load_maps()
    print(f"=== rows: {len(df)} maps ===")
    print(f"date range: {df['date'].min().date()} -> {df['date'].max().date()}")
    print(f"unique events: {df['event'].nunique()}")
    print(f"unique maps: {sorted(df['map'].unique())}")
    print(f"region split:\n{df['region_bucket'].value_counts()}")
    print(f"patches seen:\n{df['patch_version'].value_counts().head(10)}")

    print("\n=== weekly map counts ===")
    print(df.groupby("week").size().describe())

    long = explode_team_side(df)
    long["period"] = (long["week"] >= PATCH_512).map({True: "post", False: "pre"})
    agents = long.assign(agent=long["agents"]).explode("agent")
    pre_total = (agents["period"] == "pre").sum()
    post_total = (agents["period"] == "post").sum()
    rates = (agents.groupby(["period", "agent"]).size()
             .unstack(0).fillna(0))
    rates["pre_share"] = rates.get("pre", 0) / pre_total
    rates["post_share"] = rates.get("post", 0) / post_total
    rates["delta"] = rates["post_share"] - rates["pre_share"]
    print("\n=== top 10 agent pick-rate decreases (pre - post) ===")
    print(rates.sort_values("delta").head(10).round(3))
    print("\n=== top 10 agent pick-rate increases ===")
    print(rates.sort_values("delta", ascending=False).head(10).round(3))

    rates.to_csv(RESULTS_DIR / "agent_pickrate_change.csv")
    print(f"\nwrote {RESULTS_DIR / 'agent_pickrate_change.csv'}")

    # Build a labeled scatter: pre share vs delta for every agent.
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(10, 6))
    keep = rates.dropna(subset=["pre_share", "post_share"]).copy()
    keep = keep[(keep["pre_share"] > 0.005) | (keep["post_share"] > 0.005)]
    colors = ["#c0392b" if d < 0 else "#27ae60" for d in keep["delta"]]
    sizes = 50 + 600 * keep["pre_share"].abs()
    ax.scatter(keep["pre_share"], keep["delta"], c=colors, s=sizes, alpha=0.75, edgecolor="black")
    for agent, row in keep.iterrows():
        ax.annotate(agent, (row["pre_share"], row["delta"]),
                    xytext=(4, 4), textcoords="offset points", fontsize=9)
    ax.axhline(0, color="grey", lw=0.8)
    ax.set_xlabel("Pre-patch pick share")
    ax.set_ylabel("Δ pick share (post − pre)")
    ax.set_title("Agent reshuffle around Patch 5.12 — Chamber's slot redistributes to Killjoy + Jett")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / "05_agent_reshuffle.png", dpi=140)
    print("wrote figures/05_agent_reshuffle.png")


if __name__ == "__main__":
    main()
