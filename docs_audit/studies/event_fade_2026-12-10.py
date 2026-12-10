import pandas as pd, numpy as np, requests, json, os, time
e = pd.read_parquet('/tmp/ev/collect/events.parquet')
e = e[e.kind.isin(["fomc", "cpi", "jobs", "ppi", "pce"]) & (e.src != "first-Friday rule")].drop_duplicates(["t", "kind"])
e = e[(e.t > 1504224000) & (e.t < time.time() - 7 * 3600)].sort_values("t")
def kl(sym, t0, n=1000):
    f = f"/tmp/ev/k/{sym}_{t0}.json"
    if os.path.exists(f): return json.load(open(f))
    for _ in range(3):
        try:
            k = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": sym, "interval": "1m", "startTime": t0 * 1000, "limit": n}, timeout=15).json()
            if isinstance(k, list): json.dump(k, open(f, "w")); return k
        except Exception: time.sleep(1)
    return None
rows = []
for _, ev in e.iterrows():
    t = int(ev.t)
    for sym in ("BTCUSDT", "ETHUSDT"):
        pre = kl(sym, t - 24 * 3600, 1000); post = kl(sym, t, 400)
        if not pre or not post or len(post) < 300: continue
        c_pre = np.array([float(x[4]) for x in pre]); r15 = np.diff(np.log(c_pre[::15]))
        sd15 = r15.std() if len(r15) > 20 else np.nan
        o = float(post[0][1]); c = np.array([float(x[4]) for x in post])
        m0 = c[14] / o - 1
        z = abs(np.log(1 + m0)) / sd15 if sd15 and sd15 > 0 else np.nan
        sgn = np.sign(m0); out = {"t": t, "kind": ev.kind, "sym": sym, "m0": m0, "z": z}
        for h in (1, 2, 4):
            j = 14 + 60 * h
            if j < len(c): out[f"fade{h}"] = -sgn * (c[j] / c[14] - 1) - 0.0025; out[f"follow{h}"] = sgn * (c[j] / c[14] - 1) - 0.0025
        rows.append(out)
d = pd.DataFrame(rows); d.to_parquet("/tmp/ev/fade.parquet")
print("events x coins:", len(d), "| events:", d.t.nunique(), "| from", pd.to_datetime(d.t.min(), unit="s").date(), "to", pd.to_datetime(d.t.max(), unit="s").date())
def boot(v, n=2000):
    v = np.asarray(v); rng = np.random.default_rng(0)
    b = [rng.choice(v, len(v)).mean() for _ in range(n)]; return v.mean(), np.percentile(b, 5), np.percentile(b, 95)
for zmin in (0, 2, 3, 4):
    g = d[d.z >= zmin]
    if len(g) < 20: continue
    print(f"\n== first 15 minutes at least {zmin}x the day's normal 15-min move: {len(g)} cases ({g.t.nunique()} events)")
    for h in (1, 2, 4):
        for side in ("fade", "follow"):
            m, lo, hi = boot(g[f"{side}{h}"].dropna() * 100)
            print(f"   {side:6s} {h}h: {m:+.3f}%  [{lo:+.3f} {hi:+.3f}]  after 0.25% costs")
g = d[d.z >= 3]
print("\nby event type (z>=3, fade 2h):", g.groupby("kind")["fade2"].agg(["count", "mean"]).round(4).to_dict())
