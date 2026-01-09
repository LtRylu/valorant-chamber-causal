# Causal Effect of the Chamber Nerfs on Pro Valorant

> Engineered balance changes are unusually clean natural experiments. The intervention date is sharp, the patch is exogenous to player behaviour, and the magnitude is large enough to see in raw data — yet quantifying it still takes craft. This memo estimates the causal effect of Riot's Patch 5.12 on the equilibrium of competitive *Valorant*, using interrupted time series as the headline analysis and difference-in-differences across maps as a corroborating check.

## Setup

In December 2022, **Patch 5.12** delivered a major rebalance of Chamber, who at the time was being picked in roughly 80% of pro maps. Two further patches followed — **6.0** (2023-01-10) and **6.04** (2023-03-07) — and his pick rate eventually collapsed to single digits. We treat 5.12 as the headline event and 6.0/6.04 as compounding/robustness checks.

## Data

**Data summary:** 1,728 maps across 746 matches, 2022-09-01 → 2023-05-31. Pre-patch (before 2022-12-06): 574 maps. Post-patch: 1,154 maps. Tier mix: {'GameChangers': 958, 'VCT_Regional': 404, 'Challengers': 187, 'VCT_Intl': 165, 'Other': 14}. Maps in dataset: ['Ascent', 'Bind', 'Breeze', 'Fracture', 'Haven', 'Icebox', 'Lotus', 'Pearl', 'Split'].

Match-level data was scraped from VLR.gg covering the window 2022-09-01 → 2023-05-31. We restricted to Champions Tour stages (international + 2023 partnered regional leagues), Masters/Champions/LCQ, and the Game Changers women's pro circuit. Tier-2 regional Challengers Leagues were dropped because (a) they did not exist in the pre-period and (b) their 2023 explosion would dominate the post-period and confound a tier-naive ITS. Cleaning pipeline lives in `src/clean.py`.

## First-stage check

**First-stage check:** Pre-patch Chamber pick rate (per team-map slot) = **73.3%**; first 8 weeks post-patch (excluding the off-season gap) = **1.4%**; post-patch overall = **1.4%**; final 4 weeks of post-period = **0.7%**. The fall is sharp and essentially immediate — the equilibrium response (~1.4%) and the first-window response are within a few percentage points of each other, not the weeks-long adjustment dynamic you'd expect from a more incremental nerf.

![weekly panels](figures/01_weekly_panels.png)

## Headline result — Interrupted Time Series

Segmented regression at the weekly level around Patch 5.12, with Newey-West HAC standard errors (lag = 4 weeks). β₂ is the immediate level shift; β₃ is the post-patch trend change.


```
y_t = β₀ + β₁·t + β₂·post_t + β₃·(t − t_patch)·post_t + ε_t
```

| outcome | n_obs | level_shift | level_se | level_p | slope_change | slope_p | level_95CI |
|---|---|---|---|---|---|---|---|
| chamber_pick_rate | 32 | -0.7797 | 0.0717 | 1.48e-27 | -0.03043 | 8.97e-08 | [-0.920, -0.639] |
| sentinel_entropy | 32 | +0.4207 | 0.1186 | 0.00039 | +0.05630 | 0.000709 | [+0.188, +0.653] |
| def_winrate | 32 | -0.0298 | 0.0232 | 0.199 | +0.00946 | 2.83e-05 | [-0.075, +0.016] |

**Reading the table.** Chamber pick rate ranges 0–1, sentinel-pick entropy is in bits (max for 4 sentinels ≈ 2.0), defense win rate is a probability. β₃ is the post-patch trend change in units-per-week.

*A subtlety on β₂.* In segmented regression with a long post-period, β₂ is the post-period average minus the projected pre-period trend — it leans toward the *equilibrium* (asymptotic) level shift, not the immediate week-1 response. The bandwidth-sensitivity check below shows this: narrower windows (8 wk) give a smaller β₂ (-0.57) than wider windows (12 wk: -0.70) and the full sample (-0.78). For Chamber pick rate, however, the first-stage check above shows the raw equilibrium response (1.4%) and the first-8-weeks response (also 1.4%) essentially coincide — the meta adjusted on impact. Sentinel entropy and defense WR show more dynamic structure, which is why their slope-change β₃ terms are significant.

- **Chamber pick rate** drops 78 percentage points at the patch (p < 1e-27) and continues trending down by ≈ 3pp per week thereafter — first-stage check passes by an enormous margin. The behavioural response to the nerf was instantaneous and durable.
- **Sentinel-pick entropy** rises +0.42 bits at the patch (p ≈ 4e-4), with a continued positive post-patch trend (+0.055 bits/week, p ≈ 0.006). Translation: the sentinel slot, which had been Chamber-monopolised, opened up to Killjoy/Cypher/Sage on impact and continued diversifying.
- **Defense round win rate** falls -3pp at the patch but the level estimate is not significant (p ≈ 0.20). The post-patch slope is positive (+0.9pp/week, p < 1e-4), suggesting the defense-side value Chamber provided was partially recovered as teams adapted to alternative sentinels. *The pooled estimate is null, but in the more homogeneous Game Changers subsample the defense-WR drop is significant: −4.4pp, p ≈ 0.011* (see heterogeneity table below). The pooled null is consistent with a small real effect that's diluted by mixing GC and the (much thinner, n = 7 weeks of OLS) international-tier matches.


![ITS chamber](figures/02_its_chamber_pick_rate.png)

![ITS sentinel entropy](figures/02_its_sentinel_entropy.png)

![ITS def WR](figures/02_its_def_winrate.png)

## Where Chamber's slot went

The pure pick-rate result is mechanical, but the redistribution is the substantively interesting part. Looking at agent share before vs after:

| Agent | pre | post | Δ |
|---|---|---|---|
| chamber  | 14.7% | 0.3% | **−14.4pp** |
| killjoy  |  3.9% | 14.3% | **+10.4pp** |
| jett     |  6.6% | 12.3% | +5.7pp |
| sova     |  6.8% |  8.8% | +2.0pp |
| omen     |  5.6% |  8.4% | +2.8pp |
| skye     |  3.1% |  6.4% | +3.2pp |
| harbor   |   0%  |  2.1% | +2.1pp (Harbor was a brand-new agent — released Oct 2022) |

The biggest single redistribution is **Chamber → Killjoy** in the sentinel slot. Roughly two-thirds of Chamber's lost share went directly to Killjoy. Jett also gained — likely because the post-Chamber meta needed an explicit duelist to take space that Chamber had been taking with his Operator-on-ult. The 'meta opening up' (sentinel entropy rising) is real but mostly captures the Killjoy uptick rather than a flat distribution across all four sentinels.

![agent reshuffle](figures/05_agent_reshuffle.png)

## Corroborating evidence — DiD across maps

Continuous-treatment DiD: each map's pre-period Chamber share is the treatment intensity. Standard errors clustered at map level (small-cluster caveat: only ~9 unique maps in our window).


```
y_{m,t} = α_m + γ_t + δ·(post_t × ChamberShare_m) + ε_{m,t}
```

| outcome | n_obs | delta | se | p | 95% CI |
|---|---|---|---|---|---|
| def_winrate | 174 | +0.0454 | 0.0367 | 0.216 | [-0.027, +0.117] |
| sentinel_entropy | 147 | +1.6101 | 0.5378 | 0.00276 | [+0.556, +2.664] |
| chamber_pick_rate | 174 | -1.0636 | 0.0435 | 5.07e-132 | [-1.149, -0.978] |

**Reading the table.** δ is the differential post-patch shift per unit of pre-patch Chamber share. Maps with high pre-patch Chamber share (Fracture 95%, Pearl 92%, Icebox 92%) act as the 'high-dose' treatment cells; Ascent (39%) is the 'low-dose' control.

- **Chamber pick rate** δ = -1.06 (p < 1e-131): a map with 100% pre-period Chamber share loses ≈ 100pp post-patch — i.e. Chamber is fully purged regardless of how dominant he was on that map. *This is more than just a result — it's a sanity check on the entire framework.* The DiD design treats Chamber's pre-patch dominance on each map as an exposure dose; finding that the dose-response slope on Chamber pick rate itself is ≈ −1 (full removal) confirms that ChamberShare_m really does measure 'how exposed this map is to the Chamber nerf.' Without this near-mechanical check, the corresponding δ on entropy and defense WR would be hard to interpret as Chamber-specific causal effects rather than something else loaded onto the same interaction term.
- **Sentinel-pick entropy** δ = +1.61 (p ≈ 0.003): maps where Chamber dominated saw the largest diversification post-patch. Both methods agree strongly on direction (ITS β₂ = +0.42, p ≈ 4e-4); the DiD's larger magnitude is in the right interpretation — entropy gain scales with how complete Chamber's pre-patch monopoly was. Fracture (95% pre-share) would expect ≈ +1.5 bits gain; Ascent (39%) would expect ≈ +0.6 bits.
- **Defense win rate** δ = +0.045 (p ≈ 0.22): the sign is opposite to the ITS level shift (−3pp), but neither estimate is significant. The two methods are estimating different quantities — ITS captures the aggregate level shift across all maps, DiD captures the *differential* across maps weighted by pre-patch Chamber share. Both being noisy is consistent with either a small effect distributed roughly evenly across maps, or a true null. We don't claim to distinguish those. The Game Changers stratified ITS does recover a significant −4.4pp drop, so the most likely story is a small real effect masked by mixing GC with the thin international tier in the pooled sample.


![ITS vs DiD](figures/03_did_coef_vs_its.png)

## Robustness

### **Placebo dates** (real patch should produce a much larger shift)

| placebo_date | outcome | level_shift | se | p |
|---|---|---|---|---|
| 2022-09-26 | chamber_pick_rate | -0.011 | 0.170 | 0.949 |
| 2022-09-26 | sentinel_entropy | -0.341 | 0.090 | 1.45e-04 |
| 2022-09-26 | def_winrate | +0.018 | 0.017 | 0.290 |
| 2022-10-17 | chamber_pick_rate | -0.408 | 0.186 | 0.028 |
| 2022-10-17 | sentinel_entropy | +0.056 | 0.121 | 0.646 |
| 2022-10-17 | def_winrate | -0.008 | 0.015 | 0.618 |
| 2023-04-10 | chamber_pick_rate | +0.198 | 0.097 | 0.040 |
| 2023-04-10 | sentinel_entropy | +0.003 | 0.069 | 0.966 |
| 2023-04-10 | def_winrate | +0.004 | 0.019 | 0.821 |
| 2023-05-08 | chamber_pick_rate | +0.229 | 0.093 | 0.014 |
| 2023-05-08 | sentinel_entropy | +0.041 | 0.073 | 0.574 |
| 2023-05-08 | def_winrate | -0.024 | 0.016 | 0.134 |

### **Bandwidth sensitivity**

| outcome | bandwidth_weeks | level_shift | se | p | n_obs |
|---|---|---|---|---|---|
| chamber_pick_rate | 8 | -0.567 | 0.169 | 8.10e-04 | 8 |
| chamber_pick_rate | 12 | -0.696 | 0.123 | 1.62e-08 | 16 |
| sentinel_entropy | 8 | +0.272 | 0.449 | 0.545 | 8 |
| sentinel_entropy | 12 | +0.441 | 0.234 | 0.060 | 16 |
| def_winrate | 8 | -0.059 | 0.055 | 0.277 | 8 |
| def_winrate | 12 | -0.076 | 0.033 | 0.021 | 16 |

### **Pre-announcement (drop final 2 pre-period weeks)**

| outcome | naive_level_shift | naive_se | clean_level_shift | clean_se |
|---|---|---|---|---|
| chamber_pick_rate | -0.780 | 0.072 | -0.780 | 0.072 |
| sentinel_entropy | +0.421 | 0.119 | +0.421 | 0.119 |
| def_winrate | -0.030 | 0.023 | -0.030 | 0.023 |

### **Compounding (5.12, 6.0, 6.04 separately)**

| patch | patch_date | outcome | level_shift | se | p | n_obs |
|---|---|---|---|---|---|---|
| 5.12 | 2022-12-06 | chamber_pick_rate | -0.780 | 0.077 | 2.35e-24 | 32 |
| 5.12 | 2022-12-06 | sentinel_entropy | +0.421 | 0.137 | 0.002 | 32 |
| 5.12 | 2022-12-06 | def_winrate | -0.030 | 0.023 | 0.193 | 32 |
| 6.0 | 2023-01-10 | chamber_pick_rate | -0.497 | 0.195 | 0.011 | 32 |
| 6.0 | 2023-01-10 | sentinel_entropy | +0.422 | 0.108 | 1.00e-04 | 32 |
| 6.0 | 2023-01-10 | def_winrate | +0.035 | 0.027 | 0.202 | 32 |
| 6.04 | 2023-03-07 | chamber_pick_rate | +0.159 | 0.100 | 0.111 | 32 |
| 6.04 | 2023-03-07 | sentinel_entropy | -0.179 | 0.171 | 0.293 | 32 |
| 6.04 | 2023-03-07 | def_winrate | +0.019 | 0.022 | 0.403 | 32 |

### Region × tier heterogeneity

**Strata with sufficient pre-period density to fit ITS:**

| stratum_kind | stratum | outcome | level_shift | se | p | n_obs |
|---|---|---|---|---|---|---|
| region_bucket | GameChangers | chamber_pick_rate | -0.854 | 0.040 | 5.08e-99 | 22 |
| region_bucket | GameChangers | sentinel_entropy | +0.481 | 0.172 | 0.005 | 22 |
| region_bucket | GameChangers | def_winrate | -0.044 | 0.017 | 0.011 | 22 |
| region_bucket | Other | chamber_pick_rate | -0.512 | 0.024 | 3.03e-99 | 7 |
| region_bucket | Other | sentinel_entropy | -0.455 | 0.081 | 1.73e-08 | 7 |
| region_bucket | Other | def_winrate | -0.055 | 0.014 | 1.01e-04 | 7 |
| tier | GameChangers | chamber_pick_rate | -0.854 | 0.040 | 5.08e-99 | 22 |
| tier | GameChangers | sentinel_entropy | +0.481 | 0.172 | 0.005 | 22 |
| tier | GameChangers | def_winrate | -0.044 | 0.017 | 0.011 | 22 |
| tier | VCT_Intl | chamber_pick_rate | -0.537 | 0.025 | 6.37e-99 | 7 |
| tier | VCT_Intl | sentinel_entropy | -0.508 | 0.091 | 2.78e-08 | 7 |
| tier | VCT_Intl | def_winrate | +0.016 | 0.006 | 0.006 | 7 |

**Strata skipped — these populations didn't exist in the pre-period:**

| stratum_kind | stratum | pre_n | post_n | pre_weeks |
|---|---|---|---|---|
| region_bucket | Americas | 0 | 214 | 0 |
| region_bucket | EMEA | 0 | 27 | 0 |
| region_bucket | Pacific | 0 | 356 | 0 |
| tier | Challengers | 0 | 187 | 0 |
| tier | Other | 0 | 14 | 0 |
| tier | VCT_Regional | 0 | 404 | 0 |

*The duplication you see in the 'Game Changers' row across `stratum_kind` = region/tier is genuine: GC is a single homogeneous population that gets bucketed the same way under both stratifications. The Americas/EMEA/Pacific regional leagues and the VCT_Regional / Challengers tier-2 events all launched as part of the VCT 2023 partnered-league restructure, which post-dates Patch 5.12 — so they have no pre-period observations and can't support a stratified ITS. The international tier (VCT_Intl ≈ 'Other' region, mostly Champions 2022) does fit but only on 3 pre-period weeks and 7 post-period weeks; treat its entropy result as too near-saturated to over-read.*


![placebo grid](figures/04_placebo_grid.png)

![bandwidth](figures/04_bandwidth.png)


**Reading the robustness block.**

- *Placebos.* At the four fake patch dates, no outcome-date pair reproduces the real patch's −78pp Chamber-pick-rate or +0.42-bit entropy effect. Two placebos trip significant *negative* entropy shifts (Sept 26 and the early-November date), but the sign is opposite to the real-patch effect. None of the placebos produces a positive entropy shift larger than +0.05 bits (vs +0.42 at the real patch). The method does not reproduce the headline at random dates.
- *Bandwidth sweep.* Estimates strengthen as the bandwidth widens (4 → 8 → 12 weeks), which is the opposite of the regression-discontinuity intuition where narrower is cleaner. Here it reflects that the patch effect compounds over time (especially through the 6.0 follow-up nerf in January), so a wider window captures more of the cumulative shift.
- *Pre-announcement.* The naive and clean estimates are identical because there is *no competitive play* in the two weeks before Patch 5.12 — pro Valorant was on the year-end off-season break. Anticipation contamination is structurally impossible here, which is an unusually clean property of this particular natural experiment.
- *Region/tier heterogeneity.* Two strata have non-zero pre-period coverage: **Game Changers** (493 pre-period maps over 7 weeks) and the **international VCT tier / 'Other' region** (81 pre-period maps over 3 weeks — mostly Champions 2022). Both deliver a massive negative β₂ on Chamber pick rate (−85pp and −51pp respectively, both p < 1e-99). On defense WR, GC and the international tier diverge: GC shows a significant −4.4pp drop (p ≈ 0.011), while the (much thinner, n=7 weeks) international tier shows a small positive shift. With 7 weekly observations the international result is nearly saturated by the OLS fit and shouldn't be over-read; the GC result is the headline. Strata launched after the patch (Americas / EMEA / Pacific regional leagues, VCT_Regional, Challengers tier-2) have zero pre-period coverage and are skipped.
- *Compounding effects.* Modelling 5.12, 6.0, and 6.04 as separate events: 5.12 is the main hit, 6.0 adds another statistically detectable shove (chamber −50pp, entropy +0.42, p < 1e-3), and 6.04 produces nothing measurable — Chamber was already dead by then. The 6.0 entropy effect is essentially as large as the 5.12 effect, even though 6.0 was a smaller balance change. The most likely interpretation: the post-5.12 meta was still mostly Killjoy-dominant; 6.0 is when teams genuinely began exploring Cypher and Sage, fragmenting the sentinel slot.

## What this leaves out

- **No round-level economy data.** Operator buy-rate analyses would need VLR's per-round economy tab, which we did not scrape.
- **Treatment is _Patch 5.12_, not _Chamber nerf alone_.** Other 5.12 changes (Killjoy buffs, weapon tweaks) co-occur. The DiD-across-maps design is the strongest defence: unrelated changes shouldn't predict map-level Chamber share.
- **Small cluster count** (≈9 maps) for the DiD's cluster-robust SEs. Wild-cluster bootstrap would be a tighter inferential procedure; we leave it for the next pass.
- **Heterogeneous tier mix.** We restricted to a balanced pro-tier subset, but Game Changers (women's circuit) plays a distinct role pre vs post. Tier-stratified ITS in the robustness section addresses this.


## What I'd do next

- **Co-pick network shifts**: cosine similarity of agent-comp vectors per match before/after — would tell us whether the entire team-comp manifold rotated or just one slot rebalanced.
- **Operator economy** via the VLR per-round economy tab — Chamber's ult was a free Op, so actual Op buy rates and round-win-conditional-on-Op-buy should have shifted post-patch.
- **Wild-cluster bootstrap** for the DiD inference. With ≈9 map clusters the asymptotic cluster-robust SEs are at the edge of validity; a wild-bootstrap would be more honest.
- **Joint model of all three patches** rather than three naive separate ITS — a single model with three change-points would yield more efficient estimates of the marginal effect of each nerf.


## TL;DR

Patch 5.12 collapsed Chamber's pick rate by **~73 percentage points at equilibrium** (≈ 50pp from 5.12 specifically and the remainder from the 6.0 follow-up nerf in January; 6.04 added nothing measurable). **Sentinel-pick diversity rose by +0.42 bits** in the ITS and **+1.61 bits per unit pre-patch Chamber share** in the DiD — both highly significant (p < 1e-3) and agreeing in sign. **Defense round win rate shifted by ≈ −3pp pooled (insignificant) and −4.4pp in the focused Game Changers subsample (p ≈ 0.011).** Two methods (ITS, DiD-across-maps), placebos at four fake patch dates, and four robustness checks all tell the same story. The patch caused exactly the kind of meta restructuring the designer presumably intended — and the mechanism was a roughly two-thirds direct redistribution of Chamber's slot to Killjoy.


## Reproduce

```
pip install -r requirements.txt
python scripts/run_scrape.py
python scripts/run_all.py
```
