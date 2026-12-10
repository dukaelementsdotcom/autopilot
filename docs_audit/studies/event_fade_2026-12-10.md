# Idea 8: fade (or follow) the first move after US macro releases, Dec 10 2026

Fed decisions, CPI, jobs, PPI and PCE releases since Sep 2017 (532 events), BTC and ETH 1-minute prices (Binance spot). Move in the first 15 minutes after the release; then trade against it (fade) or with it (follow) from minute 15, held 1/2/4 hours, after 0.25% costs. 'z' = the first 15 minutes divided by that day's normal 15-minute move. 90% intervals by bootstrap.

```
events x coins: 1064 | events: 531 | from 2017-09-01 to 2026-12-09

== first 15 minutes at least 0x the day's normal 15-min move: 1064 cases (531 events)
   fade   1h: -0.193%  [-0.248 -0.137]  after 0.25% costs
   follow 1h: -0.307%  [-0.363 -0.252]  after 0.25% costs
   fade   2h: -0.164%  [-0.239 -0.092]  after 0.25% costs
   follow 2h: -0.336%  [-0.408 -0.261]  after 0.25% costs
   fade   4h: -0.201%  [-0.303 -0.104]  after 0.25% costs
   follow 4h: -0.299%  [-0.396 -0.197]  after 0.25% costs

== first 15 minutes at least 2x the day's normal 15-min move: 273 cases (163 events)
   fade   1h: -0.259%  [-0.390 -0.118]  after 0.25% costs
   follow 1h: -0.241%  [-0.382 -0.110]  after 0.25% costs
   fade   2h: -0.189%  [-0.371 -0.006]  after 0.25% costs
   follow 2h: -0.311%  [-0.494 -0.129]  after 0.25% costs
   fade   4h: -0.110%  [-0.352 +0.130]  after 0.25% costs
   follow 4h: -0.390%  [-0.630 -0.148]  after 0.25% costs

== first 15 minutes at least 3x the day's normal 15-min move: 168 cases (104 events)
   fade   1h: -0.290%  [-0.471 -0.110]  after 0.25% costs
   follow 1h: -0.210%  [-0.390 -0.029]  after 0.25% costs
   fade   2h: -0.212%  [-0.472 +0.028]  after 0.25% costs
   follow 2h: -0.288%  [-0.528 -0.028]  after 0.25% costs
   fade   4h: -0.132%  [-0.468 +0.198]  after 0.25% costs
   follow 4h: -0.368%  [-0.698 -0.032]  after 0.25% costs

== first 15 minutes at least 4x the day's normal 15-min move: 116 cases (70 events)
   fade   1h: -0.251%  [-0.489 +0.010]  after 0.25% costs
   follow 1h: -0.249%  [-0.510 -0.011]  after 0.25% costs
   fade   2h: -0.201%  [-0.509 +0.121]  after 0.25% costs
   follow 2h: -0.299%  [-0.621 +0.009]  after 0.25% costs
   fade   4h: -0.105%  [-0.527 +0.329]  after 0.25% costs
   follow 4h: -0.395%  [-0.829 +0.027]  after 0.25% costs

by event type (z>=3, fade 2h): {'count': {'cpi': 64, 'fomc': 38, 'jobs': 33, 'pce': 15, 'ppi': 18}, 'mean': {'cpi': -0.0029, 'fomc': -0.0034, 'jobs': -0.0011, 'pce': -0.0023, 'ppi': 0.0014}}
```

Verdict: no edge. After big first moves both fading and following lose after costs; before costs fading a big move earns about +0.1% over 4 hours, less than the 0.25% a round trip costs. Crypto prices these releases efficiently on the hour scale. Not built.
