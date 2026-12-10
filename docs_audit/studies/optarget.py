import json, numpy as np, collections, requests
H = 3600; COST = 0.0025
R = json.load(open('/tmp/mem_full.json'))['referee']
d = requests.get("https://www.deribit.com/api/v2/public/get_volatility_index_data", params={"currency": "BTC", "start_timestamp": 1762300000000 + 365*86400*1000 - 6*86400*1000,
                 "end_timestamp": 1796900000000, "resolution": 3600}, timeout=30).json()["result"]["data"]
dvol = {int(r[0]) // 1000: float(r[4]) for r in d}
print("DVOL hours", len(dvol), min(dvol) if dvol else None)
def load(c):
    try: dd = json.load(open(f"/tmp/okx/{c}.json"))
    except Exception: return None
    if len(dd) < 1000: return None
    k = sorted(int(x) for x in dd); a = np.array([dd[str(x)] for x in k]); return {"T": np.array(k) // 1000, "O": a[:, 0], "H": a[:, 1], "L": a[:, 2], "C": a[:, 3]}
B = {}; btc = load("BTC")
def rv(b, j, n=168):
    r = np.diff(np.log(b["C"][max(0, j - n):j])); return r.std() * np.sqrt(8760) if len(r) > 24 else np.nan
calls = [x for x in R["ledger"] if x.get("y") is not None and x["side"] == "short" and "champion" in x.get("cp", {})]
rows = []
for x in calls:
    c = x["coin"]
    if c not in B: B[c] = load(c)
    b = B[c]
    if b is None: continue
    j = int(np.searchsorted(b["T"], x["t"] + H))
    if j >= len(b["T"]) or b["T"][j] != x["t"] + H or j + 48 > len(b["T"]): continue
    jb = int(np.searchsorted(btc["T"], x["t"] + H)); dv = dvol.get(int(x["t"]))
    if dv is None or jb >= len(btc["T"]): continue
    beta = rv(b, j) / rv(btc, jb); e = b["O"][j]; stop = e * (1 + x["stop"])
    im24 = dv / 100 * np.sqrt(24 / 8760) * beta; rv24 = rv(b, j) * np.sqrt(24 / 8760)
    if not np.isfinite(beta) or not np.isfinite(rv24): continue
    path = [(b["H"][k], b["L"][k], b["C"][k]) for k in range(j, j + 48)]
    def res(T):
        tg = e * (1 - T)
        for hi, lo, cl in path:
            if hi >= stop: return -x["stop"] - COST
            if lo <= tg: return T - COST
        return (1 - path[-1][2] / e) - COST
    out = {"t": x["t"], "traded": x["cp"]["champion"]["p"] >= x["need"], "fixed 2%": res(0.02), "fixed 1.1%": res(0.011)}
    for k in (0.5, 0.75, 1.0, 1.5):
        out[f"options x{k}"] = res(float(np.clip(k * im24, 0.004, 0.08))); out[f"past vol x{k}"] = res(float(np.clip(k * rv24, 0.004, 0.08)))
    rows.append(out)
print("short calls replayed:", len(rows), "| days", len({r['t'] // 86400 for r in rows}), "| traded by the Arbiter:", sum(r['traded'] for r in rows))
def boot(G, key, n=2000):
    days = collections.defaultdict(list)
    for r in G: days[r["t"] // 86400].append(r[key])
    D = list(days.values()); rng = np.random.default_rng(0); m = np.mean([v for d in D for v in d])
    bs = [np.mean([v for i in rng.integers(0, len(D), len(D)) for v in D[i]]) for _ in range(n)]
    return m, np.percentile(bs, 5), np.percentile(bs, 95)
keys = [k for k in rows[0] if k not in ("t", "traded")]
for lab, G in (("all short calls", rows), ("calls the Arbiter would trade", [r for r in rows if r["traded"]])):
    print(f"\n== {lab} ({len(G)}): average return per call after 0.25% cost (no leverage)")
    base = np.array([r["fixed 2%"] for r in G])
    for k in keys:
        m, lo, hi = boot(G, k); dlt = np.array([r[k] for r in G]) - base
        print(f"   {k:16s} {m*100:+.3f}%  [{lo*100:+.3f} {hi*100:+.3f}]   vs fixed 2%: {dlt.mean()*100:+.3f}%")
