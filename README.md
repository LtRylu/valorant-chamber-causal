# Causal Effect of the Chamber Nerfs on Pro Valorant

Estimating the causal impact of Riot's Patch 5.12 (Dec 6, 2022) — the headline rebalance of agent **Chamber**, who was being picked in roughly 80% of pro Valorant maps before the patch — on the equilibrium of competitive play.

> Engineered balance changes are unusually clean natural experiments: the intervention date is sharp, the patch is exogenous to player behaviour, and the magnitude is large enough to see in raw data, yet quantification still takes craft. This project uses **interrupted time series** as the headline analysis and **difference-in-differences across maps** (continuous treatment via pre-period Chamber pick share) as a corroborating method, with placebo, bandwidth, anticipation, and tier-stratification robustness checks.

## Headline numbers

| Outcome | ITS β₂ at patch | DiD δ (post × ChamberShare_m) |
|---|---|---|
| Chamber pick rate | **−78pp** (p < 1e-27) | **−1.06** (p < 1e-131) |
| Sentinel-pick entropy | **+0.42 bits** (p ≈ 4e-4) | **+1.61 bits** (p ≈ 0.003) |
| Defense (CT) round win rate | −3pp (p ≈ 0.20) — pooled / **−4.4pp (p ≈ 0.011) in GC subsample** | +4.5pp (p ≈ 0.22) |

**Pre-patch Chamber pick rate: 73.3%. Post-patch overall: 1.4%.** The patch took.

![weekly panels](figures/01_weekly_panels.png)

The two methods agree on the headline story (a massive Chamber-pick-rate collapse plus meaningful sentinel-slot diversification), and disagree only on the borderline-insignificant defense-WR effect. Both methods exclude any interpretation in which the patch was a non-event.

See **[WRITEUP.md](WRITEUP.md)** for the full memo.

## Why the design works

- **Sharp intervention.** Patch 5.12 shipped on a single day (2022-12-06). No diffuse adoption.
- **Exogeneity.** Pro players did not cause the patch — Riot's balance team did. Player-side responses to the patch are caused by it, not the other way round.
- **No anticipation contamination.** Pro Valorant was on its year-end off-season break for the two weeks before the patch — there's literally no competitive play in the period where pre-announcement effects would normally bias the pre-baseline. This is an unusually clean property of the natural experiment.
- **Two methods that fail differently.** ITS exploits the time discontinuity; DiD-across-maps exploits cross-sectional variation in treatment intensity. They have different assumptions and different threats to validity, so agreement is meaningful corroboration.

## Repo layout

```
src/
  scrape.py          throttled VLR.gg fetcher with disk cache
  clean.py           HTML → match-level parquet
  analysis.py        weekly aggregation, ITS, DiD helpers
scripts/
  run_scrape.py      Phase 0 — listings + per-match HTML
  refilter_index.py  re-trim the index by event tier
  run_clean.py       Phase 0 — parquet build
  run_descriptives.py Phase 1
  run_its.py         Phase 2 — segmented regression w/ Newey-West HAC
  run_did.py         Phase 3 — continuous-treatment DiD, map-clustered SEs
  run_placebos.py    Phase 4 — placebos, bandwidth, anticipation, region/tier, compounding
  fill_writeup.py    regenerates WRITEUP.md from results/
  run_all.py         end-to-end pipeline runner
notebooks/
  exploration.ipynb  free-form poking
data/
  raw_html/          cached pages (gitignored)
  raw/               match index
  clean/             maps.parquet (1,728 rows)
figures/             headline + supporting plots
results/             coefficient tables, JSON model artefacts
patches.csv          intervention dates (5.12, 6.0, 6.04)
```

## Reproduce

```
pip install -r requirements.txt
python scripts/run_scrape.py        # ~30–45 min on first run; resumes from cache
python scripts/run_all.py           # cleans + runs full analysis pipeline
```

## Interview pitch (~2 min)

I scraped pro Valorant match data around the December 2022 patch that nerfed an over-represented agent, used interrupted time series and difference-in-differences across maps to estimate the causal effect on side win rates and meta diversity, validated with placebos at fake patch dates plus bandwidth/anticipation/tier-stratification robustness, and confirmed both methods agree on roughly a 78-percentage-point collapse in pick rate (p < 1e-27) and a 0.42-bit jump in sentinel-pick entropy (p < 1e-3, with the DiD-across-maps version giving +1.61 bits per unit of pre-patch Chamber share). The framing is that engineered balance changes are unusually clean natural experiments — sharp intervention dates, exogenous to player behaviour, and in this particular case zero anticipation contamination because pro Valorant was on its year-end off-season break the two weeks before the patch shipped.
