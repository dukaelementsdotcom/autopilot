# Idea 2: limit-order (maker) entries, replayed on past entries (Dec 10, 2026)

225 past live-price entries (all accounts, 221 shorts, 4 longs). A post-only limit at the fill price or better by an offset, waiting N minutes, else market at minute N. Saving = price difference + fee difference (taker 0.05% vs maker 0.02%), in % of the position. Binance 1-minute spot prices, measured relative to the fill minute.

| better by | wait | filled | saving per trade | t |
|---|---|---|---|---|
| 0.00% | 5 min | 82% | -0.0185% | -2.03 |
| 0.00% | 10 min | 86% | -0.0238% | -2.12 |
| 0.00% | 15 min | 89% | -0.0137% | -1.29 |
| 0.00% | 30 min | 92% | -0.0110% | -0.92 |
| 0.05% | 5 min | 68% | -0.0124% | -1.07 |
| 0.05% | 10 min | 76% | -0.0131% | -0.91 |
| 0.05% | 15 min | 80% | -0.0014% | -0.10 |
| 0.05% | 30 min | 86% | +0.0020% | +0.11 |
| 0.10% | 5 min | 54% | -0.0117% | -0.88 |
| 0.10% | 10 min | 67% | -0.0098% | -0.58 |
| 0.10% | 15 min | 72% | +0.0054% | +0.31 |
| 0.10% | 30 min | 78% | -0.0014% | -0.06 |
| 0.20% | 5 min | 34% | -0.0085% | -0.54 |
| 0.20% | 10 min | 49% | -0.0021% | -0.10 |
| 0.20% | 15 min | 58% | +0.0150% | +0.67 |
| 0.20% | 30 min | 66% | -0.0069% | -0.23 |

Verdict: no saving. Fills are common, but the entries that do not fill are the ones where price ran in the trade's favour at once, so the market entry after waiting costs as much as the fees saved. Entries stay at market; the target exit stays a limit order (live since Dec 9).
