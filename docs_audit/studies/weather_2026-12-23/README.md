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
