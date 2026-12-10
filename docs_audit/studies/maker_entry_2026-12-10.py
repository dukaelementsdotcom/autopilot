"""Idea 2: would a resting post-only limit entry beat a market entry? Replays every past live-price entry on Binance 1-minute
prices (spot, measured relative to the price at the fill minute, so the spot/futures gap cancels)."""
import json, time, calendar, requests, numpy as np
H = 3600; TAKER, MAKER = 0.0005, 0.0002
rows = json.load(open("/tmp/entries.json"))
def kl(coin, t0, n=40):
    for sym, mul in [(coin, 1.0)] + ([(coin[4:], 1000.0)] if coin.startswith("1000") else []):
        try:
            r = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": f"{sym}USDT", "interval": "1m", "startTime": t0 * 1000, "limit": n}, timeout=15)
            k = r.json()
            if isinstance(k, list) and k: return [(int(x[0]) // 1000, float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in k]
        except Exception: pass
    return None
OFFS = [0.0, 0.0005, 0.001, 0.002]; WAITS = [5, 10, 15, 30]
res = {(o, w): [] for o in OFFS for w in WAITS}; used = 0
for r in rows:
    ft = calendar.timegm(time.strptime(r["at"], "%Y-%m-%d %H:%M")) + 30 if r.get("at") else (r.get("ft") or r["t"] + H + 1200)
    m0 = (int(ft) // 60 + 1) * 60
    k = kl(r["coin"], m0 - 60, 40)
    if not k or len(k) < 31: continue
    ref = k[0][4]                                   # price at the fill minute (its close)
    sd = -1 if r["side"] == "SHORT" else 1          # short sells: a better price is higher
    used += 1
    for o in OFFS:
        lim = ref * (1 - sd * o)
        for w in WAITS:
            fill = None
            for (t, op, hi, lo, cl) in k[1:1 + w]:
                if (sd < 0 and hi > lim * 1.0001) or (sd > 0 and lo < lim * 0.9999): fill = lim; break
            if fill is not None: gain = o + (TAKER - MAKER); filled = 1
            else:
                q = k[w][4]; gain = -sd * (q / ref - 1) * -1 if False else (sd * (ref / q - 1) if sd > 0 else (q / ref - 1)); filled = 0
            res[(o, w)].append((gain, filled))
    time.sleep(0.05)
print("entries replayed:", used)
print(f"{'better by':>9} {'wait':>5} {'filled':>7} {'avg saving per trade (% of position)':>38}  t")
out = []
for (o, w), v in res.items():
    g = np.array([x[0] for x in v]); f = np.mean([x[1] for x in v])
    t = g.mean() / (g.std() / np.sqrt(len(g))) if len(g) > 2 else 0
    out.append({"offset": o, "wait": w, "filled": round(f, 3), "saving": round(g.mean() * 100, 4), "t": round(t, 2), "n": len(g)})
    print(f"{o*100:8.2f}% {w:4d}m {f*100:6.1f}% {g.mean()*100:+37.4f}%  {t:+.2f}")
json.dump({"entries": used, "results": out}, open("/tmp/maker/result.json", "w"))
