"""THE DIAL, CONFIRMATION. FROZEN AND COMMITTED BEFORE IT WAS RUN ON THESE YEARS (see the git history).

RULE (one configuration, no choices left): every day at 00:00 UTC each coin gets a lean between fully short and fully long:
  lean = trend + 0.5 x crowd.   trend = average over 7, 14, 28, 56, 112 days of (move / normal move over that time), each clipped to -1.5..1.5 and divided by 1.5
  crowd = how CHEAP it is to be long this coin compared with the other coins (3-day funding, z-score across coins, clipped to -2..2, halved): cheap = long, dear = short
  weight = lean x (40% yearly risk / the coin's own volatility) / sqrt(number of coins) x calm, calm = 3.5% / daily volatility, at most 1.5
  a coin's weight is changed only when it is off by more than 2% of the account.
  Universe: the 24 coins with the most dollar volume over the 30 days before (delisted coins included; no stablecoins, metals, stocks, indices, oil).
Costs 0.125% of every amount traded (0.25% a round trip) + funding really paid / received.
DATA it was not chosen on: F = futures 2020-04 .. 2022-12; P = spot 2017-10 .. 2020-02 (no funding existed: crowd = 0; no funding cost). The breakout studies used
these years for a different rule, so I already knew that trends existed in them: a fair caution, printed here.
LEVELS, fixed in advance (28-day blocks, F and P joined, each scaled to the same volatility):
  PROVEN    = p x 6 <= 0.05 (this is the sixth test on this data), F > 0 and P > 0, and > 0 in rising, flat AND falling markets
  SUPPORTED = p <= 0.05, F > 0 and P > 0, and > 0 in at least two of the three market types with the third not below -10% a year at 40% yearly risk
  otherwise FAILED.   Market type = Bitcoin's 28 days before: above +5% rising, below -5% falling, else flat.
Reported only: filled one hour late; double costs; the parts alone; long and short halves."""
import sys, os, json, numpy as np, pandas as pd, importlib.util
def imp(n, f): sp = importlib.util.spec_from_file_location(n, __file__.replace("dial_confirm", f)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
X = imp("lib", "long_edge2_lib"); D = imp("d", "dial_lib"); out = {}
def rule(G, uni, btc, parts="all"):
    T, vol, f = G["trend"], G["vol"], G["fund"]; live = uni & np.isfinite(T) & np.isfinite(vol); N = np.maximum(live.sum(0), 1); c = np.where(live, f, np.nan)
    with np.errstate(all="ignore"): cz = -(c - np.nanmean(c, 0)) / (np.nanstd(c, 0) + 1e-9)
    cz = np.clip(np.nan_to_num(cz), -2, 2) / 2; lean = {"all": T + .5 * cz, "trend": T, "crowd": .5 * cz}[parts]; lean = np.maximum(lean, 0) if parts == "x" else lean
    return np.where(live, .40 / 365 ** .5 / vol / N ** .5 * np.clip(.035 / vol, 0, 1.5) * lean, 0.0)
def fills(O, C, h=0): n, m = O.shape; d = m // 24; o = O[:, :d * 24].reshape(n, d, 24)[:, :, h]; c = C[:, :d * 24].reshape(n, d, 24)[:, :, 23]; nx = np.isnan(o[:, 1:]) & np.isfinite(c[:, :-1]); o = o.copy(); o[:, 1:][nx] = c[:, :-1][nx]; return o      # a coin that stops trading is sold at its last close
def judge(nm, O, C, FR, uni, b, lo, hi):
    op, cl, fd = D.daily(O, C, FR); G = D.signals(cl, fd); op = fills(O, C); q = slice(lo, hi); r28 = G["r28"][b][q]; reg = np.where(r28 > .05, 0, np.where(r28 < -.05, 2, 1)); W = rule(G, uni, b)
    def go(W, o=op, cost=D.COST): return D.port(o, fd, W, cost=cost, band=.02)
    r, tv, net, gr = go(W); r = r[q]; sc = .40 / (r.std() * 365 ** .5); R = [r[reg == g] * sc for g in range(3)]
    print(f"\n{nm}: {D.fmt(D.stats(r))} | coins {int((W[:, q] != 0).any(1).sum())}, a day traded {tv[q].mean():.2f}, gross {gr[q].mean():.2f}, lean {net[q].min():+.2f}..{net[q].max():+.2f}")
    print("   at 40% yearly risk, a year: " + " | ".join(f"{n} {x.mean()*36500:+.0f}% ({len(x)} d)" for n, x in zip(("rising", "flat", "falling"), R)))
    for t, w, kw in (("one hour late", W, dict(o=fills(O, C, 1))), ("double costs", W, dict(cost=2 * D.COST)), ("trend part alone", rule(G, uni, b, "trend"), {}), ("crowd part alone", rule(G, uni, b, "crowd"), {}), ("long half", np.maximum(W, 0), {}), ("short half", np.minimum(W, 0), {})): print(f"   {t:18s}", D.fmt(D.stats(go(w, **kw)[0][q])))
    np.save(sys.argv[4] + f"/dial_{nm[0]}.npy", np.column_stack([r, reg])); return r * sc, reg
S, Z, FR, F8, rk = X.load(sys.argv[1], 24); no = set(sys.argv[3].split(",")) | {"BZ", "CL"}; uni = (rk <= 24) & ~np.array([s[:-4] in no for s in S])[:, None]
rF, gF = judge("F futures 2020-22", Z["O"].astype(float), Z["C"].astype(float), FR.astype(float), uni, S.index("BTCUSDT"), X.hr("2020-04-01") // 24, X.hr("2023-01-01") // 24)
T0 = int(pd.Timestamp("2017-08-01", tz="UTC").timestamp()); NH = 24 * 943; A, nm = [], []
for f in sorted(os.listdir(sys.argv[2])):
    a = np.load(f"{sys.argv[2]}/{f}")
    if len(a) < 1500: continue
    z = np.full((5, NH), np.nan); ix = ((a[:, 0] - T0) // 3600).astype(int); ok = (ix >= 0) & (ix < NH) & (a[:, 5] > 0); z[:, ix[ok]] = a[ok, 1:6].T; A.append(z); nm.append(f[:-4])
A = np.array(A); v = A[:, 4].reshape(len(nm), -1, 24); dv = np.nansum(v, 2); dv[np.isfinite(v).sum(2) < 20] = np.nan; u = pd.DataFrame(pd.DataFrame(dv.T).rolling(30, min_periods=30).mean().shift(1).values.T).rank(ascending=False).values <= 24
rP, gP = judge("P spot 2017-20", A[:, 0], A[:, 3], np.zeros_like(A[:, 0]), u, nm.index("BTCUSDT"), 61, 943)
r = np.concatenate([rP, rF]); g = np.concatenate([gP, gF]); s = D.stats(r); m = [float(r[g == k].mean() * 365) for k in range(3)]; print("\nJOINED:", D.fmt(s), "| rising, flat, falling a year:", [f"{x*100:+.0f}%" for x in m])
both = rP.mean() > 0 and rF.mean() > 0; v = "PROVEN" if 6 * s["p"] <= .05 and both and min(m) > 0 else "SUPPORTED" if s["p"] <= .05 and both and sum(x > 0 for x in m) >= 2 and min(m) > -.10 else "FAILED"; print("p x 6 =", round(min(1, 6 * s["p"]), 4), "=>", v)
json.dump(dict(stats=s, states=m, verdict=v), open(sys.argv[5], "w"), indent=1)
