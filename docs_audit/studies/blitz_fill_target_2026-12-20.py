"""Blitz target from the REAL fill (study only, nothing wired). Run: python3 -I this.py MEM.json TRADESNAP.jsonl.gz CACHE_DIR
Replays Blitz shorts on 1-minute Binance futures candles (data.binance.vision). Size/leverage untouched (30%/20x).
A = today: target = decision price*(1-1.125%), stop = decision price*(1+4%).  B = target from the fill price: fill*(1-1.125%), stop unchanged.
C = target AND stop from the fill (stop = fill*(1+4%)).  Fees: entry taker 0.05%, target maker 0.02%, stop/time taker 0.05% + 0.05% slip."""
import sys, json, gzip, io, zipfile, os, datetime as dt, collections
import numpy as np, requests
MEM, SNAP, CACHE = sys.argv[1:4]
TP, SP = 0.01125, 0.04
FT, FM, SLIP = 0.0005, 0.0002, 0.0005
os.makedirs(CACHE, exist_ok=True)
def day_klines(coin, day):
    f = f"{CACHE}/{coin}-{day}.npy"
    if os.path.exists(f): return np.load(f)
    u = f"https://data.binance.vision/data/futures/um/daily/klines/{coin}USDT/1m/{coin}USDT-1m-{day}.zip"
    r = requests.get(u, timeout=60)
    if r.status_code != 200: return None
    z = zipfile.ZipFile(io.BytesIO(r.content)); rows = []
    for ln in z.read(z.namelist()[0]).decode().splitlines():
        p = ln.split(",")
        if p[0] == "open_time": continue
        rows.append([int(p[0]) // 1000, float(p[1]), float(p[2]), float(p[3]), float(p[4])])
    a = np.array(rows); np.save(f, a); return a
def klines(coin, t0, t1):
    out = []
    d = dt.datetime.utcfromtimestamp(t0).date()
    while d <= dt.datetime.utcfromtimestamp(t1).date():
        a = day_klines(coin, d.isoformat())
        if a is None: return None
        out.append(a); d += dt.timedelta(days=1)
    a = np.vstack(out); return a[(a[:, 0] >= t0 - 60) & (a[:, 0] <= t1)]
def replay(k, tfill, fill, target, stop, tend):
    """short: minute bars after the fill minute; same-bar stop+target -> stop first (pessimistic)"""
    for T, O, H, L, C in k:
        if T < tfill - (tfill % 60) : continue
        if T > tend: break
        if T == tfill - (tfill % 60) and False: continue
        if H >= stop: x = stop * (1 + SLIP); return "stop", (fill - x) / fill - FT - FT
        if L <= target: return "target", (fill - target) / fill - FT - FM
    last = k[k[:, 0] <= tend][-1, 4] if len(k[k[:, 0] <= tend]) else fill
    x = last * (1 + SLIP); return "time", (fill - x) / fill - FT - FT
def boot(d, days, n=4000, rng=np.random.default_rng(1)):
    u = sorted(set(days)); g = {x: np.array([v for v, dd in zip(d, days) if dd == x]) for x in u}
    m = [np.mean(np.concatenate([g[x] for x in rng.choice(u, len(u))])) for _ in range(n)]
    return float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))
M = json.load(open(MEM))["referee"]
snap = {}
for l in gzip.open(SNAP, "rt"):
    r = json.loads(l); snap.setdefault(r["id"], {}).update({k: v for k, v in r.items() if k != "panel"})
rows = []
for x in M["real"]["closed"]:
    pid = x.get("pid")
    if not pid or pid not in snap or not x.get("fill"): continue
    s = snap[pid]; tf = int(dt.datetime.strptime(x["at"], "%Y-%m-%d %H:%M").replace(tzinfo=dt.timezone.utc).timestamp())
    rows.append(dict(id=pid, coin=x["coin"], t=s["t"], dec=s["paperEntry"], tfill=tf, fill=x["fill"], hold=s.get("maxHoldH") or 4, how=x["how"], usd=x["usd"], margin=x["margin"], src="real"))
print("real fills with snapshot:", len(rows))
def run(rows, label):
    res = collections.defaultdict(list); days = []; bad = 0
    for r in rows:
        end = r["t"] + int(r["hold"]) * 3600
        end = max(end, r["tfill"] + 3600)
        k = klines(r["coin"], r["tfill"] - 120, end + 120)
        if k is None or len(k) < 10: bad += 1; continue
        dec = r["dec"]; f = r["fill"]
        tgtA, stpA = dec * (1 - TP), dec * (1 + SP)
        A = replay(k, r["tfill"], f, tgtA, stpA, end)
        B = replay(k, r["tfill"], f, f * (1 - TP), stpA, end)
        Cc = replay(k, r["tfill"], f, f * (1 - TP), f * (1 + SP), end)
        res["A"].append(A); res["B"].append(B); res["C"].append(Cc); days.append(dt.datetime.utcfromtimestamp(r["tfill"]).strftime("%m-%d"))
        res["gap"].append((dec - f) / dec)
    n = len(days); print(f"\n== {label}: n={n} (skipped {bad}) mean fill-vs-decision gap {np.mean(res['gap'])*100:+.3f}% (positive = filled lower)")
    out = {}
    for v in "ABC":
        h = collections.Counter(a for a, _ in res[v]); y = np.array([b for _, b in res[v]]) * 100
        print(f"{v}: target {h['target']} stop {h['stop']} time {h['time']} | mean {y.mean():+.3f}% price = {y.mean()*20:+.1f}% ROE/trade | win {100*h['target']/n:.0f}%")
        out[v] = y
    for v in "BC":
        d = out[v] - out["A"]; lo, hi = boot(d, days)
        print(f"{v}-A per trade {d.mean():+.3f}% price ({d.mean()*20:+.2f}% ROE), day-block 95% [{lo:+.3f},{hi:+.3f}], better in {np.mean(d>0)*100:.0f}% / worse {np.mean(d<0)*100:.0f}%, half1 {d[:n//2].mean():+.3f} half2 {d[n//2:].mean():+.3f}")
    return out
if __name__ == "__main__":
    run(rows, "REAL fills (actual fill price and time)")
    # archive: all unique Blitz trades with a known decision price; fill after a lag at the 1-minute open
    arch = [s for s in snap.values() if s.get("paperEntry") and s.get("tEntry") and s["side"] == "SHORT"]
    print("\narchive unique trades:", len(arch))
    for lag in (0, 10, 20, 35):
        rr = []
        for s in arch:
            tf = s["tEntry"] + lag * 60
            k = klines(s["coin"], tf - 120, tf + 300)
            if k is None: continue
            m = k[k[:, 0] == tf - tf % 60]
            if not len(m): continue
            rr.append(dict(id=s["id"], coin=s["coin"], t=s["t"], dec=s["paperEntry"], tfill=tf, fill=float(m[0, 1]) * (1 - 0.0003), hold=s.get("maxHoldH") or 4, src="arch"))
        run(rr, f"ARCHIVE all Blitz shorts, fill {lag} min after the paper entry")
