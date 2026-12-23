# Can the market climate be made to work? (Dec 23 2026)
Written BEFORE any data of this study was read.

**Why.** The climate model's direction forecast is close to guessing; its calm / wild forecast works a little; neither is used by anything.
Published work points the same way: how MUCH prices will move is forecastable (HAR: blending the last day, week and month), where they go mostly is not.

**Data.** Binance futures 1-hour candles (data.binance.vision), Jan 2020 to Nov 2026, 30 liquid coins; Deribit DVOL (Bitcoin's options fear gauge) from 2021.
EXPLORE = up to the end of 2023: features and settings may be chosen here. JUDGE = Jan 2024 to Nov 2026, opened ONCE with one frozen model.
Every forecast is walk-forward: refit each quarter on days whose outcome ended at least 2 days before.

**Question 1, the forecast.** Target: average volatility (high-low range based) over the next 1 and 3 days, per coin and for the market.
PASS if, on the judge years, the squared error of log volatility is at least 5% lower than the better of (a) the last 7 days repeating and (b) a plain HAR of the coin alone,
with the low end of the 95% range (blocks of 10 days) above 0, and better in each of 2024, 2025, 2026.

**Question 2, is it of any use to the Arbiter?** The Arbiter asks: does +2% come before the stop within 48 h? Base = a logistic model on what the brain already knows about volatility
(stop distance, volatility of 24 h, 72 h, 7 d, 30 d and their ratios, the market's 24-h volatility), longs and shorts apart. Test = base + the forecast.
PASS if log loss on the judge years falls with the low end of the 95% range (blocks of 10 days) above 0, for the average of both sides, and in at least 2 of the 3 years.

**Question 3, direction, one last honest look.** One frozen rule only, taken from the literature, not searched: the market is called UP when Bitcoin is above its 50-day average AND the weather
forecast for 3 days is calmer than the last 30 days, DOWN when below AND calm, NO CALL when wild. PASS if, on the judge years, called days earn on average more than 0.25% (costs) in the called
direction over 3 days with p <= 0.05 (blocks of 10 days). If it fails, direction stays unproven and is not used.

**What follows.** Q1 + Q2 pass -> the forecast becomes a data family ("witness-weather") that races for a place in the Arbiter's odds through the normal add-on test and the owner's Approve.
Q2 fails -> it is not wired into the odds. Nothing here changes a live trade by itself.

---
## Explore years (2021-2023), before the judge years were opened
- **The forecast works once it predicts the CHANGE from the coin's last 7 days** (levels drift down over the years and mislead a plain model). Error against "the last week repeats": -33% for 1 day,
  -24% for 3 days, -40% for the next 8 hours, better in every year. A small ridge model does it; trees add nothing.
- **The Arbiter's 48-hour question:** weather as a single "touch chance" is the best single volatility number, but on top of all the brain already knows it adds nothing (gain -0.0007, luck).
- **Blitz's own trade** (+1.125% within 8 hours): a small gain, 0.0008, p 0.06.
- **Position size in the Arbiter's book:** steadier risk, but the last 7 days do that as well, and Sharpe is no better (1.35 -> 1.22). DROPPED, not tested on the judge years.

## Frozen for the judge years (one run of judge.py)
Forecast: lib.REL, ridge 3000, all past data, refit each quarter, 2 days gap; for 8 hours lib.SREL.
Q1 comparison (b) is the stronger version of HAR (also on changes). Q2 test = the logistic base + the weather's touch chance (linear), as in explore4. Q3 as written above.
**Q2b (added now, before opening):** +1.125% before the stop within 8 hours, entries at 00 / 08 / 16 UTC, base = lib.KNOWN8, test = base + the 8-hour forecast. Same pass rule as Q2.
Q2 and Q2b each need the low end of a 95% range above 0 (2.5% luck each, 5% together).

---
## VERDICT on the judge years (January 2024 to November 2026, opened once; judge.out.txt)
| question | result | |
|---|---|---|
| Q1 forecast, per coin | error against "last week repeats" -40.7% (1 day), -30.2% (3 days); against HAR -21.9% / -15.1%, better in 2024, 2025 and 2026 | **PASS** |
| Q1 forecast, market | -46.5% / -33.1%; against HAR -27.6% / -18.2% | **PASS** |
| Q2 odds of +2% before the stop in 48 h | log loss 0.65612, gain 0.0010 (range 0.0002 to 0.0018), both sides, all three years | **PASS**, small |
| Q2b odds of +1.125% before the stop in 8 h | log loss 0.64001, gain 0.0033 (range 0.0025 to 0.0040), both sides, all three years | **PASS** |
| Q3 direction on calm days | -0.32% a call after costs, p 0.83 | **FAIL**: do not test direction rules on these years again |

What it does NOT show: a profit. Knowing how much price will move makes the odds more accurate; it does not say which way, so on its own it earns nothing (every group of entries still lost about its costs).
Base odds here were volatility only, not the Arbiter's real ones; whether it still adds something on top of the whole Arbiter is exactly what its race (add-on test) decides.
Not equal in the explore years: Q2 showed no gain there (-0.0007). The judge years decide by the rule written before, but this is a reason to expect a small effect.
Built: rm/weather.py (same model, hourly, 8 h / 1 day / 3 days), data family `weather`, squeeze-engine record, card, health check.
