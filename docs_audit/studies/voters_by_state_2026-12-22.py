"""VOTERS x SIDE x MARKET STATE (owner Dec 22: "how one fades in every market while the other shines"). Read-only.
Material: every scored candidate call (ledger_hist Aug 21-Nov 9 = the RISING market, brain-unseen; ledger Nov 9-now = the falling one), one per coin, side, 6 h.
Measure = MONEY, not hits: average profit after costs (0.25%) of the third of calls a voter likes most minus the third it likes least, ranked inside the same
hour (so 'the whole market moved' is taken out) = SELECTION; and ranked across all hours of that state = TIMING. Range = 90%, whole days resampled."""
import json, sys, time, collections, numpy as np
R = json.load(open(sys.argv[1]))["referee"]; rows = {}
for f in sys.argv[2:]:
    for l in open(f):
        x = json.loads(l); rows[(x["coin"], x["side"], x["t"])] = x
for x in R["ledger"]: rows[(x["coin"], x["side"], x["t"])] = x
X = [x for x in rows.values() if x.get("y") is not None and x.get("ret") is not None and x.get("fams") and x.get("reg")]
t = np.array([x["t"] for x in X]); side = np.array([x["side"] for x in X]); reg = np.array([x["reg"] for x in X]); ret = np.array([x["ret"] for x in X], float)
hist = np.array([bool(x.get("hist")) for x in X]); cut = max(x['t'] for x in X if x['y'] == 1 and abs(x['ret'] - 0.019) < 1e-6); ret = np.where((t <= cut) & ~hist, ret - 0.0015, ret)      # the archive's older rows were booked at the old 0.10% cost
fams = ["positioning", "flow", "trend", "volatility", "leverage", "realmoney", "mood", "invented", "similar"]; P = {f: np.array([x["fams"].get(f, np.nan) for x in X], float) for f in fams}
P["ALL (raw odds)"] = np.array([x["prob"] for x in X], float); P["odds - break-even"] = P["ALL (raw odds)"] - np.array([x["be"] for x in X], float)
rng = np.random.default_rng(3); print(len(X), "calls", time.strftime("%F", time.gmtime(t.min())), "to", time.strftime("%F", time.gmtime(t.max())))
def tern(v, g):
    """top / bottom third flag inside each group g"""
    o = np.zeros(len(v), int); s = np.lexsort((v, g)); gs = g[s]; st = np.flatnonzero(np.r_[True, gs[1:] != gs[:-1]]); en = np.r_[st[1:], len(gs)]
    for a, b in zip(st, en):
        n = b - a
        if n < 6: continue
        k = n // 3; o[s[a:a + k]] = -1; o[s[b - k:b]] = 1
    return o
def spread(o, r, d):
    u, inv = np.unique(d, return_inverse=True); f = lambda m, w: np.bincount(inv[m], w[m] if w is not None else None, len(u)).astype(float)
    a, na, b, nb = f(o == 1, r), f(o == 1, None), f(o == -1, r), f(o == -1, None); ix = rng.integers(0, len(u), (1500, len(u)))
    m = a[ix].sum(1) / np.maximum(na[ix].sum(1), 1) - b[ix].sum(1) / np.maximum(nb[ix].sum(1), 1); return a.sum() / max(na.sum(), 1) - b.sum() / max(nb.sum(), 1), np.percentile(m, 5), np.percentile(m, 95), a.sum() / max(na.sum(), 1)
out = {}
for sd in ("long", "short"):
    print(f"\n=== {sd.upper()} ===  average profit of ALL candidates per state:", {g: f"{ret[(side == sd) & (reg == g)].mean() * 100:+.2f}% (n {int(((side == sd) & (reg == g)).sum())}, days {len(np.unique(t[(side == sd) & (reg == g)] // 86400))})" for g in ("up-calm", "up-wild", "down-calm", "down-wild")})
    for kind in ("SELECTION", "TIMING"):
        print(f"-- {kind}: top third minus bottom third, % per trade [90% range]; * = range excludes 0")
        for f, v in P.items():
            line = f"{f:18s}"
            for g in ("up-calm", "up-wild", "down-calm", "down-wild"):
                m = (side == sd) & (reg == g) & np.isfinite(v); o = tern(v[m], t[m] if kind == "SELECTION" else np.zeros(m.sum(), int)); s, a, b, top = spread(o, ret[m], t[m] // 86400)
                line += f" {g}: {s*100:+.2f} [{a*100:+.2f},{b*100:+.2f}]{'*' if a > 0 or b < 0 else ' '}|"; out[f"{sd}|{kind}|{f}|{g}"] = [round(float(z) * 100, 3) for z in (s, a, b, top)]
            print(line)
json.dump(out, open("/tmp/dis/voters.json", "w"))
