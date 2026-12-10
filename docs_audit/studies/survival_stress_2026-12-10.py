import requests, json, os, time, numpy as np, datetime as dt
W = {"May 2021 crash": ("2021-05-10", "2021-05-24"), "LUNA collapse": ("2022-05-07", "2022-05-16"), "FTX collapse": ("2022-11-06", "2022-11-14"),
     "Aug 2024 carry unwind": ("2024-08-02", "2024-08-09"), "Nov 2026 sell-off": ("2026-11-01", "2026-11-09"),
     "Jan 2021 DOGE squeeze": ("2021-01-27", "2021-02-06"), "Oct 2023 BTC squeeze": ("2023-10-20", "2023-10-26"), "Nov 2024 election rally": ("2024-11-05", "2024-11-13")}
COINS = ["BTC", "ETH", "SOL", "DOGE", "XRP", "LINK", "AVAX"]
def ts(d): return int(dt.datetime.fromisoformat(d).replace(tzinfo=dt.timezone.utc).timestamp())
def kl(sym, a, b):
    f = f"/tmp/st/k/{sym}_{a}_{b}.npy"
    if os.path.exists(f): return np.load(f)
    out = []; s = a
    while s < b:
        for _ in range(3):
            try: k = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": sym, "interval": "1m", "startTime": s * 1000, "endTime": b * 1000 - 1, "limit": 1000}, timeout=20).json(); break
            except Exception: k = None; time.sleep(1)
        if not isinstance(k, list) or not k: break
        out += [[int(x[0]) // 1000, float(x[1]), float(x[2]), float(x[3]), float(x[4])] for x in k]; s = out[-1][0] + 60
    a_ = np.array(out); np.save(f, a_); return a_
STOP, TGT, HOLD, LIQ, LW, COST = 0.04, 0.011, 5 * 60, 0.15, 6.0, 0.0035
res = {}
rng = np.random.default_rng(0)
for name, (a, b) in W.items():
    A, B = ts(a), ts(b); rows = []
    for c in COINS:
        k = kl(c + "USDT", A, B)
        if len(k) < 2000: continue
        O, Hh, Ll, Cc = k[:, 1], k[:, 2], k[:, 3], k[:, 4]
        for side in (-1, 1):
            for i in rng.integers(0, len(k) - HOLD - 1, 300):
                e = O[i]; stop = e * (1 - side * STOP); tgt = e * (1 + side * TGT); r = None; slip = 0.0; worst = 0.0
                for j in range(i, i + HOLD):
                    adv = (Hh[j] / e - 1) if side < 0 else (1 - Ll[j] / e); worst = max(worst, adv)
                    if (side < 0 and Hh[j] >= stop) or (side > 0 and Ll[j] <= stop):
                        fill = max(stop, Cc[j]) if side < 0 else min(stop, Cc[j])       # a stop-market fills during that minute: at the stop or at the minute's close if worse
                        r = side * (fill / e - 1); slip = abs(fill / stop - 1); break
                    if (side < 0 and Ll[j] <= tgt) or (side > 0 and Hh[j] >= tgt): r = TGT; break
                if r is None: r = side * (Cc[i + HOLD - 1] / e - 1)
                rows.append((side, r, slip, worst))
    R_ = np.array(rows); res[name] = R_
    for side, lab in ((-1, "short"), (1, "long")):
        x = R_[R_[:, 0] == side]
        if not len(x): continue
        wal = LW * (x[:, 1] - COST); st = x[x[:, 1] <= -STOP + 1e-9]
        print(f"{name:24s} {lab:5s} n={len(x):4d} stopped {len(st)/len(x)*100:4.0f}%  worst slip past stop {x[:,2].max()*100:5.2f}%  "
              f"worst wallet hit {wal.min()*100:+6.1f}%  liquidation-size move before stop: {(x[:,3] >= LIQ).mean()*100:.1f}%  avg wallet/trade {wal.mean()*100:+.1f}%", flush=True)
np.save("/tmp/st/res.npy", np.array([0]))
