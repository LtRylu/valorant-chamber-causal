# Causal Effect of the Chamber Nerfs on Pro Valorant — Full Project Plan

## The core idea, in one paragraph

In December 2022, Riot shipped Patch 5.12 — a major rebalance of Chamber, who at the time was picked in roughly 80% of pro Valorant maps. Over the following three months he was nerfed twice more (Patches 6.0 and 6.04), and his pick rate collapsed to single digits. You're going to estimate the causal effect of those nerfs on the pro meta — pick distributions, side win rates, Operator economy, and differential effects across maps — using interrupted time series as the headline analysis and difference-in-differences across maps as a corroborating second method. The story you're telling: "a designer made an explicit balance change, and here's what it actually did to the equilibrium of competitive play, measured rigorously."

## Why this is a good project

The reason the patch-as-natural-experiment framing is so clean: Riot's intervention is exogenous to player behavior. No one in the pro scene caused the patch; the patch caused changes in pro behavior. That's exactly the kind of identification real-world causal inference papers fight for and rarely get. Combine that with a magnitude of effect that's visible in every dataset you'd plot (Chamber went from 80% → 5%) and you have a project where the causal signal is unmissable, but the quantification requires real method work. That's the sweet spot — a question whose qualitative answer is obvious but whose quantitative answer takes craft.

For a DS recruiter audience, the project signals: you can scrape and clean real-world data, you understand identification (not just regression), you know multiple strategies and use them as cross-checks, and you do robustness work instead of taking the first significant p-value and shipping.

## The intervention and outcome variables

Treat Patch 5.12 (Dec 6, 2022) as the headline event. The follow-up patches (6.0 in Jan 2023, 6.04 in Mar 2023) are useful but should be modeled separately rather than lumped — otherwise you can't tell which nerf did what. The cleanest version of the project picks 5.12 and treats 6.0/6.04 as robustness checks ("does the effect persist or compound?").

Outcomes worth measuring, ordered roughly from least to most interesting:

The first-stage check is Chamber pick rate by week. This isn't an interesting outcome on its own — Chamber got nerfed, his pick rate fell, that's not news — but you have to show it cleanly because it confirms the treatment "took" and gives you the magnitude of the behavioral response.

The substantive outcomes are sentinel meta diversity (Shannon entropy of sentinel picks per match — did the meta open up?), defense-side round win rate (Chamber was a defense-anchoring agent; did defense win rates drop?), Operator buy and round-win rate (Chamber's ultimate was effectively a free Operator, so Operator economy should have shifted), and map win-rate distributions (differential effects across maps).

Pick two to three of these as your headline outcomes. Sentinel diversity and defense win rate are probably the strongest pair — they're both directly affected by the mechanism and both have intuitive interpretations a non-Valorant reader can follow.

## Phase 0 — Data acquisition

This is the highest-uncertainty phase, so do it first.

VLR.gg is the canonical data source. They publish match results, agent compositions per map, side win rates, and round-level economic data for essentially every meaningful pro match. Scrape responsibly: respect their robots.txt, throttle to ~1 request per second, cache aggressively so you don't re-hit pages during development. Use requests + BeautifulSoup for static pages or Playwright/Selenium if anything is JS-rendered. Save raw HTML to disk first; parse later. This separates the I/O bottleneck from the analysis bottleneck and lets you re-parse without re-scraping.

The window you want is roughly September 2022 through May 2023 — three months pre-patch, six months post — covering all three Chamber nerfs and giving you enough pre-period for trend estimation. At VCT-tier match volume, this should yield ~1,500–3,000 maps depending on how broadly you scope tournament tier.

Build a clean match-level dataset with one row per map, columns including: date, region, tournament, team A/B, map, agent compositions on each side, side win counts, total rounds, and any round-level data you can get cheaply. Save as parquet. Document patch dates separately in a small CSV (`patches.csv` with columns date, patch_version, notes).

Sanity-check the dataset before moving on: total maps per week should be reasonably stable except for tournament-break periods. A sudden drop or spike usually means a scraper bug, not a meta shift.

## Phase 1 — Descriptive analysis

Before any inference, plot. Make a multi-panel figure with weekly time series of every candidate outcome. Mark patch dates with vertical lines. You're looking for which outcomes show visible discontinuities at patch dates and which don't.

You'll find that Chamber pick rate falls off a cliff (the first-stage check). Sentinel diversity should rise visibly. Defense win rate might dip. Operator round counts might drop. Some outcomes will show ambiguous patterns — those are the ones that need formal modeling to settle.

This phase produces no inferential claims, just calibrated intuition. But it's also where you decide which outcomes are worth modeling and which aren't. If sentinel diversity shows no visible shift even at the eyeball level, it's not going to suddenly produce a clean significant result — drop it.

## Phase 2 — Interrupted time series (headline analysis)

This is the main inferential method.

Aggregate to weekly observations. For each headline outcome, fit a segmented regression of the form:

```
y_t = β0 + β1·t + β2·post_t + β3·(t − t_patch)·post_t + ε_t
```

where `t` is week number, `post_t` is 1 after the patch and 0 before, and the interaction term lets the post-patch trend differ in slope from the pre-patch trend. β2 is the immediate jump at the patch; β3 is the change in trajectory.

Two technical issues to handle properly. First, time series data is autocorrelated — last week's defense win rate tells you something about this week's. Naive OLS standard errors are too narrow. Use Newey-West HAC standard errors with a small lag (4–8 weeks is reasonable for weekly data). Second, there's likely seasonality from VCT format — Champions, Masters, regional finals all happen at calendar-fixed times. Either include tournament-tier or week-of-year fixed effects, or stick to a window where the tournament structure is roughly comparable across pre and post.

The headline figures from this phase: a single panel per outcome showing the data, the fitted segmented regression, and confidence bands on the post-patch counterfactual. Mark the patch date prominently.

## Phase 3 — Difference-in-differences across maps (corroborating analysis)

ITS gives you "did things change?" but doesn't help you isolate Chamber-specific effects from other simultaneous patch changes. DiD across maps does.

The logic: compute Chamber's pre-patch pick share on each map. He was over-represented on Haven, Breeze, and Pearl, and under-represented on Fracture, Bind, and Split. Maps where Chamber was a meta pillar should see bigger shifts in your outcome variable than maps where he wasn't. That differential is your treatment effect.

Specification:

```
y_{m,t} = α_m + γ_t + δ·(post_t × ChamberShare_m) + ε_{m,t}
```

where α_m is map fixed effects, γ_t is time fixed effects, ChamberShare_m is Chamber's pre-patch pick share on map m (continuous), and δ is the coefficient of interest. δ tells you how much more the outcome shifted on Chamber-heavy maps relative to Chamber-light maps after the patch.

The continuous-treatment version is preferable to a binary "treated/control map" split because it uses more information and is less sensitive to threshold choice. Cluster standard errors at the map level.

Validate the parallel-trends assumption: in the pre-period, Chamber-heavy and Chamber-light maps should move together on the outcome of interest. Plot pre-period trends grouped by Chamber pick share. If they diverge before the patch, your DiD is on shaky ground and you need to talk about that honestly.

If ITS and DiD give similar magnitude estimates with overlapping confidence intervals, that's the strongest possible result: two methods with different assumptions agreeing. If they disagree, you have to figure out why — and the figuring-out is itself a great section of the writeup.

## Phase 4 — Robustness and placebo tests

This is the section that separates a portfolio project from a serious causal inference project.

**Placebo tests at fake patch dates.** Pick three or four "patch dates" that aren't real patches — say, late September 2022, mid-October 2022, mid-February 2023 (between real patches). Run the same ITS analysis at each. You should find no effect. If your method produces "significant" effects at random fake dates, your real estimate is suspect.

**Bandwidth sensitivity.** Re-run the analysis with windows of 6 weeks pre/post, 8 weeks, 12 weeks. The estimate should be stable. If it depends heavily on bandwidth, report that and discuss why.

**Pre-announcement contamination.** Riot announces patches a week or two ahead in patch notes. Players may start adjusting before the patch ships. Check: does the pre-period show a downward trend in Chamber pick rate in the final 1–2 weeks before the patch? If so, exclude those weeks and re-estimate. The estimate should get larger (since you're cleaning out anticipatory contamination from your "pre" baseline).

**Confounding from other patch changes.** Patch 5.12 wasn't only a Chamber nerf. List the other changes (weapon adjustments, Killjoy buffs, whatever) and argue why they're unlikely to drive your specific outcome. The DiD-across-maps design is your strongest defense here, because non-Chamber changes don't predict Chamber-share on each map.

**Region heterogeneity.** Do the effects look similar in EMEA, Americas, Pacific, and Pac? If one region drives the entire effect, that's a story (slower meta adaptation in one region) but also a caveat.

## Phase 5 — Writeup

Internal-memo style, like switchback. Sections: Setup (the patch and the question), Data, First-stage check (Chamber pick rate fell), Headline result (ITS on chosen outcomes), Corroborating evidence (DiD across maps), Robustness (placebo tests, bandwidth, pre-announcement), What this leaves out, What I'd do next.

Open with the framing I gave you earlier — "competitive games are clean natural experiments" — so a non-gamer recruiter sees the methods project, not a Valorant meta analysis.

The headline figure should be the ITS plot for whichever outcome had the strongest discontinuity. The second figure should be the DiD scatter or coefficient plot showing the differential effect across maps.

## Stretch goals (pick at most one)

The **compounding-effect analysis**: model 5.12, 6.0, and 6.04 as three separate events and estimate the effect of each. Did the second nerf compound on the first, or were diminishing returns?

The **structural meta-shift analysis**: instead of measuring outcomes, measure shifts in agent co-pick networks (which agents tend to be picked together) before and after, using something like cosine similarity between agent-composition vectors per match.

The **"what should the patch have been" analysis**: use the post-patch equilibrium pick rates to back out what Chamber's relative power level was post-nerf, and compare to other agents.

Don't do all three. Pick one if you have time. The base project is already plenty.

## Tech stack

Python, requests + BeautifulSoup (or Playwright if VLR has rendered content), pandas, numpy, statsmodels (especially for OLS with `cov_type='HAC'` for Newey-West SEs), linearmodels for panel regression in the DiD, matplotlib for figures. Cache scraped HTML to disk via simple file-based caching or requests-cache. Use pyarrow/parquet for the cleaned dataset.

Repo structure mirroring switchback: `src/scrape.py`, `src/clean.py`, `src/analysis.py`, `notebooks/exploration.ipynb`, `scripts/run_its.py`, `scripts/run_did.py`, `scripts/run_placebos.py`, `figures/`, `results/`, `WRITEUP.md`.

## How to present it

Same template as switchback. README with headline figures and the framing paragraph. Long-form blog post on your site (the Notebook section if you populate it) treating the project as a worked example of patch-as-natural-experiment methodology. GitHub link in your resume's projects section.

The two-minute interview pitch: "I scraped pro Valorant match data around the December 2022 patch that nerfed an over-represented agent, used interrupted time series and difference-in-differences across maps to estimate the causal effect on side win rates and meta diversity, validated with placebo tests at fake patch dates, and confirmed both methods agree on roughly an X-point shift in [outcome]. The framing is that engineered balance changes are unusually clean natural experiments — sharp intervention dates, exogenous to player behavior — and game data is a good substrate for practicing identification on real-world questions."
