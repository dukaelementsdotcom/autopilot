# Week 1 of the squeeze lab (Dec 23-30 2026): autopsy, and how generation 2 was chosen
Data: all 2,152 closed trades of the 136 accounts (branch impulse), one-minute Bitget futures prices of the 50 coins, the recorder's liquidations, order book and premium since Nov 9. The rebuilt signals match 166 of 174 live
entries of the base and W15 triggers; the simulator reproduces 1,967 live trades (99.8 to 100% within 0.02%). "Before" = Nov 12 - Dec 22, six weeks nobody had looked at with these rules.

## What the week says
- All 136 accounts together lost before leverage: every exit shape is negative after costs (MICRO -0.17%, MID -0.16%, RUNNER -0.18% a trade).
- FUEL: no skill. 3,638 signals against coins drawn by lot: +0.004%. It fired about 500 times a day, three at a time were taken, each paid 0.11 to 0.15%. Costs alone cut its small-target accounts to about half. Upside down (inv.py, every signal): -0.42 to +0.07% a trade, no edge either.
- SPRING: worse than the lot (-0.07%). SPRING_LONG bought coins that kept falling against the market (-0.4 to -0.6% a trade beyond the market); 58 to 66% were stopped out. Upside down: +0.20 / -0.46% before, about 0 in week 1: no trap to exploit. Not wicks: after a stop only 22% of MID trades reached the target later.
- MICRO: wins +0.50%, loses 0.90%, needs 64% winners, had 52%. Negative on 8,851 signals in both periods (t -3.2 and -7.3).
- The winners are few trades: snap short W15 runner 7 trades; its BASE, X6 and X15 accounts are the SAME 4 trades; squeeze long W15 runner 17 trades (t 1.1); cool long runner 27 trades (t 0.3).
- THE SAME RULES BEFORE WEEK 1 LOST: snap short W15 -0.37%, squeeze long W15 -0.09%, cool long -0.63%, bounce long W15 -0.47%, Ising short -0.19% a trade (runner exit).
- W5, W10, W15, W30 do not differ in a way that lasts. 33 exit shapes: none makes the signals profitable (-0.08 to -0.46%).
- 22 readings x 11 triggers, 1,404 splits: 21 were clearly good before (t > 2), fewer than luck alone gives. One of the 21 stayed positive in week 1, on 6 trades.
## Generation 2 (rm/gen2.py, frozen Dec 30 before its first trade), same code run over the history, net a trade, before | week 1
SQZ5_LONG LOCK -0.05 | +0.07, TRAIL +0.17 | -0.23. SQZ10_LONG -0.04 | +0.12, +0.12 | -0.46. SNAP5_SHORT +0.09 | +0.24, -0.35 | +0.67. SNAP10_SHORT -0.31 | +0.89, -0.88 | +0.54 (kept because the owner asked for it).
DIPSQZ_LONG +0.06 | +0.22, +0.52 | -0.38. CROWDFLUSH_SHORT +0.10 | +0.49, +0.05 | +0.73. All six: LOCK -0.01, TRAIL +0.11 before; +0.20, -0.12 in week 1. No t above 1. Chosen on this data, so this is no evidence; at 30% x 20 nearly all these accounts would have shrunk.
LOCK and TRAIL against RUNNER on the same 4,846 signals: +0.01% before, +0.02 to +0.03% in week 1: not a difference.
## Budget
Total chance of a false pass stays under 5%: exam 2.25% (week 1 arms at half their old shares, generation 2 1%), fast reader 1.25% + 1.25%, 0.23% already used by the first 30 looks. Closed accounts still count as tested.
