# Breakout longs: past-year test (Dec 10, 2026)

Script: breakout_longs_2026-12-10.py (uses rm/longs.py's own orb_signal / donchian_signal). Data: OKX hourly candles, 23 coins,
Dec 2025 - Dec 2026 (TON failed to download, one coin not fetched). Entry at the decision hour's open; stop first when stop and
target are in the same hour; 0.35% round-trip costs; one trade per coin per day, no overlap.

| rule | trades | avg/trade | win | t | 1st half | 2nd half |
|---|---|---|---|---|---|---|
| orb-long | 947 | -0.302% | 35.6% | -4.28 | -0.354% | -0.248% |
| orb-long (no trend filter) | 5301 | -0.413% | 33.4% | -15.02 | -0.436% | -0.391% |
| orb-short | 1813 | -0.238% | 40.5% | -5.13 | -0.251% | -0.225% |
| orb-short (no trend filter) | 5454 | -0.320% | 37.8% | -12.10 | -0.306% | -0.334% |
| donchian-long | 318 | -0.201% | 39.9% | -1.06 | -0.144% | -0.258% |
| donchian-long (no trend filter) | 1509 | -0.363% | 36.8% | -4.30 | -0.145% | -0.583% |
| donchian-short | 584 | -0.134% | 40.8% | -0.93 | -0.365% | +0.096% |
| donchian-short (no trend filter) | 1665 | -0.278% | 39.8% | -3.43 | -0.444% | -0.110% |

Reading: both lose after costs; before costs orb-long ~ +0.05% and donchian-long ~ +0.15% a trade. The trend filter helps every
variant. Racing live anyway (owner asked); expect losses; donchian-long is the one a cheaper entry (maker) could rescue.
