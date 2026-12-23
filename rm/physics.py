"""TAPE PHYSICS (paper only, forward only): new triggers and a router for the 5-minute lane. Rules fixed Dec 23 2026 before any result of theirs was looked at;
only HOW OFTEN they fire was checked. Every number at bar T uses bars that closed by T's end (+ the exchanges' open interest read at that moment). Nothing here trades real money.

Per coin and 5-minute bar: r = log price change, f = net aggressive buying in dollars (2 x taker buys - volume), sd = spread of r over 24 h, tb3 = share of aggressive buying over 15 min.

1 HAWKES  forced selling / buying that breeds more of itself. y = liquidations of one side / their own 7-day normal per bar (ending 1 h ago; floor $200; capped at 30).
          Memory E(t) = d E(t-1) + (1-d) y(t). Branching ratio eta = slope of y(t) on E(t-1), weighted to the last hours (half-life 2 h), 0 to 1.5; d is whichever of
          0.3, 0.6, 0.8, 0.9 explains the tape best; decay beta = -ln(d) / 5 per minute. Expected next bar: L = mu + eta E(t).
          HAWKES_LONG (shorts forced out): L >= 5, eta >= 0.8 and up 0.1 or more in an hour, that side >= 80% of the last 15 minutes and >= $50,000, price up over 15 min.
          HAWKES_SHORT = the mirror with longs forced out. 
          COOL_SHORT: such a critical state of forced buying within the last 6 h, now it stopped breeding: the last 30 minutes brought half or less of what the model
          expected for them, and L <= 20% of its 6-hour peak, price 1% or more above where it began, tb3 < 48%.
          COOL_LONG = the mirror (tb3 > 52%).
2 KYLE    price moved per dollar (Kyle's lambda = sum(f r) / sum(f f)): last hour against last 24 h.
          KYLE_LONG: impact ratio >= 3, flow and price agree over the hour (correlation >= 0.5), sell orders waiting near the price down to 60% or less of the 30 minutes before,
          book skew >= +0.2 (skew = (bids - asks) / (bids + asks) = the microprice's distance from the middle in half-spreads), last bar bought and up. KYLE_SHORT = the mirror.
3 ROUTER  Hurst exponent H: half the slope of log variance on log horizon over 5 min, 15 min, 1 h, 4 h, last 48 h. Order S: entropy (0 to 1) of the four combinations of open interest
          up / down and price up / down over 6 h. HTREND: H > 0.55 and S <= 0.97 -> squeeze and flush rides with MID and RUNNER. HFADE: H < 0.45 -> snap-backs and bounces with the micro exits.

OUR OWN INVENTIONS
4 FUEL (stop-hunt game + reservoir). Every rise in open interest is new positions opened at that bar's price; aggressive buyers are taken as the leveraged longs, sellers as the shorts.
          Each batch would be liquidated 1.5%, 3.5% or 9.5% away (50x, 25x, 10x; weights 0.3, 0.4, 0.3). Levels the price has touched since are burnt; every fall in open interest drains
          all remaining batches alike. Fuel above / below = what still sits within 1.5% of the price. FUEL_LONG: fuel above >= 3 x fuel below and >= 0.3% of open interest, price up by half
          a normal 15-minute move or more, tb3 >= 52%: price is drawn to where forced buyers are. FUEL_SHORT = the mirror. Needs 6 h of open interest.
5 ISING (phase transition of the crowd). Each coin is a spin s = tanh of its taker imbalance in its own normal units; M = average spin. Near a tipping point M swings more
          (susceptibility X = coins x variance of M over 1 h). When X >= 2 x its 24-hour middle, |M| over 15 min >= 0.15, 65% or more of the coins point the same way (order) and the market moves the same way, trade the strongly coupled coin (correlation with the others' M over 24 h >= 0.25) that lags most: its 30-minute move is at least half
          a normal move behind what its beta says. ISING_LONG if M > 0, ISING_SHORT if M < 0; one coin per bar.
6 SPRING (absorption capacitor). Pushing that does not move the price is stored: e = f / its 24-h average volume - k r / sd (k fitted over 24 h). Charge Q leaks with a 1-hour half-life.
          SPRING_LONG: within 15 minutes Q was 2.5 or more of its own 24-hour spreads BELOW zero (heavy selling absorbed), Q now turns up, the last bar is up and bought, and price is
          not more than one normal hourly move below an hour ago. SPRING_SHORT = the mirror.

Each trigger waits 2 hours on a coin before it fires again."""
import numpy as np, pandas as pd
from .impulse import BAR, H, PHYSICS as TRIGGERS

N = 576; DAYB, HOURB = 288, 12; COOLDOWN = 2 * H
DELTAS = (0.3, 0.6, 0.8, 0.9); YCAP, YFLOOR = 30.0, 200.0
L_HOT, ETA_HOT, ETA_RISE, BREED_COLD, SHARE, USD, COLD, COOL_MOVE = 5.0, 0.8, 0.1, 0.5, 0.8, 50_000.0, 0.2, 0.01
K_RATIO, K_CORR, K_DEPL, K_SKEW = 3.0, 0.5, 0.6, 0.2
H_TREND, H_FADE, S_ORDER, HZ = 0.55, 0.45, 0.97, (1, 3, 12, 48)
F_REACH, F_RATIO, F_MIN, F_BARS, F_MOVE = 0.015, 3.0, 0.003, 72, 0.5
F_LEVELS = ((0.015, 0.3), (0.035, 0.4), (0.095, 0.3))
I_CHI, I_ALIGN, I_FIELD, I_J, I_LAG = 2.0, 0.65, 0.15, 0.25, 0.5
Q_LEAK, Q_HIT = 0.5 ** (1 / 12), 2.5

def _div(a, b): return a / b.where(b.abs() > 1e-12) if hasattr(b, "where") else a / np.where(np.abs(b) > 1e-12, b, np.nan)

def hawkes(usd):
    """branching ratio, decay and expected next bar of one side's liquidations; usd = dollars per bar (frame: bars x coins)"""
    norm = usd.shift(HOURB).rolling(7 * DAYB, min_periods=2 * DAYB).mean().clip(lower=YFLOOR); y = (usd / norm).clip(upper=YCAP); Y = y.fillna(0.0).to_numpy(); best = None
    for d in DELTAS:
        E = np.zeros_like(Y); e = np.zeros(Y.shape[1])
        for i in range(len(Y)): e = d * e + (1 - d) * Y[i]; E[i] = e
        E = pd.DataFrame(E, y.index, y.columns); X = E.shift(1).where(y.notna()); w = dict(halflife=24, min_periods=48, ignore_na=True)
        mx, my = X.ewm(**w).mean(), y.where(X.notna()).ewm(**w).mean(); cxy = (X * y).ewm(**w).mean() - mx * my; vx = (X * X).ewm(**w).mean() - mx ** 2; vy = (y.where(X.notna()) ** 2).ewm(**w).mean() - my ** 2
        eta = (cxy / vx.where(vx > 1e-9)).clip(0, 1.5).fillna(0.0).where(mx.notna()); r2 = (cxy.clip(lower=0) ** 2 / (vx * vy).where(vx * vy > 1e-12)).fillna(0.0); lam = (my - eta * mx).clip(lower=0) + eta * E
        cur = [r2.to_numpy(), eta.to_numpy(), lam.to_numpy(), np.full(Y.shape, -np.log(d) / 5)]
        if best is None: best = cur
        else:
            up = cur[0] > best[0]; best = [np.where(up, a, b) for a, b in zip(cur, best)]
    f = lambda a: pd.DataFrame(a, y.index, y.columns)
    lam = f(best[2]); breed = y.fillna(0.0).rolling(6).sum() / lam.shift(1).rolling(6).sum().clip(lower=1e-9)          # what came / what was expected; eta itself stays high for hours after a burst
    return {"eta": f(best[1]), "lam": lam, "breed": breed, "beta": f(best[3]).where(y.notna())}

def hurst(r, at):
    """per coin, H from the bars up to row `at` (last 48 h, at least 24 h)"""
    x = r.iloc[max(0, at - N + 1):at + 1].to_numpy(); ok = np.isfinite(x).sum(0) >= DAYB; c = np.vstack([np.zeros(x.shape[1]), np.nancumsum(x, 0)]); v = np.array([np.mean((c[q:] - c[:-q]) ** 2, 0) for q in HZ])
    q = np.log(HZ); q = q - q.mean()
    with np.errstate(divide="ignore", invalid="ignore"): out = (q[:, None] * np.log(v)).sum(0) / (q ** 2).sum() / 2
    return np.where(ok & np.isfinite(out), out, np.nan)

def entropy4(doi, r, at, bars=72, least=36):
    """per coin: how evenly the four (open interest, price) directions are mixed; 1 = pure disorder"""
    a, b = doi.iloc[max(0, at - bars + 1):at + 1].to_numpy(), r.iloc[max(0, at - bars + 1):at + 1].to_numpy(); out = np.full(a.shape[1], np.nan)
    for i in range(a.shape[1]):
        ok = np.isfinite(a[:, i]) & np.isfinite(b[:, i]) & (a[:, i] != 0) & (b[:, i] != 0); n = ok.sum()
        if n < least: continue
        c = np.bincount((a[ok, i] > 0) * 2 + (b[ok, i] > 0), minlength=4); p = c[c > 0] / n; out[i] = min(1.0, (-(p * np.log(p)).sum() + (len(p) - 1) / (2 * n)) / np.log(4))
    return out

def fuel(c, h, l, tb, doi, oi, at):
    """(fuel above, fuel below) as a share of open interest, per coin at row `at`"""
    lo = max(0, at - DAYB + 1); C_, Hh, Ll, B, D, O = (x.iloc[lo:at + 1].to_numpy() for x in (c, h, l, tb, doi, oi)); n, m = C_.shape; up, dn = np.full(m, np.nan), np.full(m, np.nan)
    for i in range(m):
        d = np.nan_to_num(D[:, i]); px = C_[-1, i]; o = O[-1, i]
        if np.isfinite(D[:, i]).sum() < F_BARS or not np.isfinite(px) or not o > 0: continue
        drain = 1 + np.clip(np.minimum(d, 0) / np.where(O[:, i] > 0, O[:, i], np.nan), -1, 0); drain = np.nan_to_num(drain, nan=1.0); left = np.r_[np.cumprod(drain[::-1])[::-1][1:], 1.0]
        hi = np.r_[np.fmax.accumulate(np.nan_to_num(Hh[:, i], nan=-np.inf)[::-1])[::-1][1:], -np.inf]; lw = np.r_[np.fmin.accumulate(np.nan_to_num(Ll[:, i], nan=np.inf)[::-1])[::-1][1:], np.inf]
        new = np.maximum(d, 0) * left; b = np.nan_to_num(B[:, i], nan=0.5); u = v = 0.0
        for dist, w in F_LEVELS:
            S, G = C_[:, i] * (1 + dist), C_[:, i] * (1 - dist)
            u += w * np.nansum(np.where((S > px) & (S <= px * (1 + F_REACH)) & (hi < S), new * (1 - b), 0)); v += w * np.nansum(np.where((G < px) & (G >= px * (1 - F_REACH)) & (lw > G), new * b, 0))
        up[i], dn[i] = u / o, v / o
    return up, dn

def measure(K, liq, depth, oi, upto):
    """everything the triggers need, frames of bars x coins that end at bar `upto`. depth = minute rows (c, t, b1, a1); oi = snapshots (t, coin, oi_*), a snapshot at t is the state when bar t opens"""
    coins = list(K); grid = np.arange(upto - (N - 1) * BAR, upto + 1, BAR, dtype="int64")
    kl = pd.concat([pd.DataFrame({q: K[c][q] for q in ("t", "o", "h", "l", "c", "v", "tb")}).assign(coin=c) for c in coins]); kl = kl[(kl.t >= grid[0]) & (kl.t <= upto)].drop_duplicates(["coin", "t"], keep="last")
    W = kl.pivot(index="t", columns="coin").reindex(grid); P = {q: W[q].reindex(columns=coins).astype(float) for q in ("h", "l", "c", "v", "tb")}; c = P["c"]
    r = np.log(c).diff(); f = (2 * P["tb"] - P["v"]) * c; vol = P["v"] * c; share = _div(P["tb"], P["v"]); sd = r.rolling(DAYB, min_periods=DAYB // 2).std()
    M = {"t": grid, "coins": coins, **P, "r": r, "f": f, "vol": vol, "share": share, "sd": sd, "tb3": _div(P["tb"].rolling(3).sum(), P["v"].rolling(3).sum())}
    if liq is not None and len(liq):
        g = np.arange(int(liq.t.min()), upto + 1, BAR, dtype="int64"); q = liq[liq.t <= upto].drop_duplicates(["coin", "t"], keep="last")
        for side, col in (("S", "liqS"), ("L", "liqL")):
            u = q.pivot(index="t", columns="coin", values=col).reindex(index=g, columns=coins).fillna(0.0).astype(float); hk = hawkes(u); M["u" + side] = u.reindex(grid)
            for k, x in hk.items(): M[k + side] = x.reindex(grid)
    if depth is not None and len(depth):
        d = depth.assign(t5=depth.t // BAR * BAR); d = d[(d.t5 <= upto) & d.c.isin(coins)]
        for k in ("b1", "a1"): M[k] = d.assign(x=pd.to_numeric(d[k], errors="coerce")).groupby(["t5", "c"]).x.mean().unstack().reindex(index=grid, columns=coins).astype(float)
    if oi is not None and len(oi):
        d = oi[oi.t <= upto + BAR].drop_duplicates(["coin", "t"], keep="last"); g = np.append(grid, upto + BAR); tot = 0.0; ch = 0.0; seen = 0
        for k in [k for k in d.columns if k.startswith("oi_")]:                       # coins, not dollars; a change counts only where the same exchange answered twice in a row
            x = d.pivot(index="t", columns="coin", values=k).reindex(index=g, columns=coins).astype(float).to_numpy(); px = np.vstack([np.full((1, len(coins)), np.nan), c.to_numpy()]); q = x / px
            dq = q[1:] - q[:-1]; ch = ch + np.nan_to_num(dq); seen = seen + np.isfinite(dq); tot = tot + np.nan_to_num(q[1:])
        F_ = lambda a: pd.DataFrame(a, grid, coins); M["doi"] = F_(np.where(seen >= 2, ch, np.nan)); M["oi"] = F_(np.where(tot > 0, tot, np.nan))
    return M

def router(M, at=-1):
    """{coin: (H, S)} at one bar"""
    at = at % len(M["t"]); Hx = hurst(M["r"], at); S = entropy4(M["doi"], M["r"], at) if "doi" in M else np.full(len(M["coins"]), np.nan)
    return {c: (float(a), float(b)) for c, a, b in zip(M["coins"], Hx, S)}

def route_ok(name, hs):
    """True / False, or None when the inputs are missing"""
    if hs is None or not np.isfinite(hs[0]): return None
    if name == "HFADE": return hs[0] < H_FADE
    return None if not np.isfinite(hs[1]) else hs[0] > H_TREND and hs[1] <= S_ORDER

def fires(M, at=-1):
    """[(trigger, coin, details)] at one bar, before the 2-hour wait"""
    at = at % len(M["t"]); out = []; coins = M["coins"]; z = lambda k, i=at: M[k].iloc[i].to_numpy() if k in M and i >= 0 else np.full(len(coins), np.nan); num = lambda x: round(float(x), 5) if np.isfinite(x) else None
    win = lambda k, n: M[k].iloc[max(0, at - n + 1):at + 1]
    def add(trig, mask, **m):
        for i in np.flatnonzero(mask): out.append((trig, coins[i], {k: num(v[i]) for k, v in m.items()}))
    with np.errstate(all="ignore"):
        c, tb3, sd, r1 = z("c"), z("tb3"), z("sd"), z("r"); r3 = c / z("c", at - 3) - 1; r6 = c / z("c", at - 6) - 1
        if "lamS" in M:                                                              # 1 Hawkes
            for s, o, ride, cool, sg in (("S", "L", "HAWKES_LONG", "COOL_SHORT", 1), ("L", "S", "HAWKES_SHORT", "COOL_LONG", -1)):
                eta, lam = z("eta" + s), z("lam" + s); a, b = win("u" + s, 3).sum().to_numpy(), win("u" + o, 3).sum().to_numpy(); beta = z("beta" + s)
                add(ride, (lam >= L_HOT) & (eta >= ETA_HOT) & (eta - z("eta" + s, at - HOURB) >= ETA_RISE) & (a / (a + b) >= SHARE) & (a >= USD) & (sg * r3 > 0), eta=eta, beta=beta, lam=lam, usd=a, r3=r3)
                hot = ((win("lam" + s, 72) >= L_HOT) & (win("eta" + s, 72) >= ETA_HOT)).to_numpy(); first = np.where(hot.any(0), hot.argmax(0), 0); px0 = np.where(hot.any(0), win("c", 72).to_numpy()[first, np.arange(len(coins))], np.nan)
                add(cool, hot.any(0) & (z("breed" + s) <= BREED_COLD) & (lam <= COLD * win("lam" + s, 72).max().to_numpy()) & (sg * (c / px0 - 1) >= COOL_MOVE) & (tb3 < 0.48 if sg > 0 else tb3 > 0.52), eta=eta, beta=beta, lam=lam, breed=z("breed" + s), move=c / px0 - 1, tb3=tb3)
        if "b1" in M:                                                                # 2 Kyle
            f, r = M["f"], M["r"]; kyle = lambda n: (win("f", n) * win("r", n)).sum().to_numpy() / (win("f", n) ** 2).sum().to_numpy(); ratio = kyle(12) / kyle(DAYB); ok24 = win("f", DAYB).notna().sum().to_numpy() >= DAYB // 2
            corr = win("f", 12).corrwith(win("r", 12)).to_numpy(); b, a = z("b1"), z("a1"); skew = (b - a) / (b + a); prev = lambda k: M[k].iloc[max(0, at - 6):at]
            for trig, sg, ahead in (("KYLE_LONG", 1, "a1"), ("KYLE_SHORT", -1, "b1")):
                p = prev(ahead); depl = z(ahead) / p.mean().where(p.notna().sum() >= 4).to_numpy()
                add(trig, ok24 & (kyle(DAYB) > 0) & (ratio >= K_RATIO) & (corr >= K_CORR) & (depl <= K_DEPL) & (sg * skew >= K_SKEW) & (sg * z("f") > 0) & (sg * r1 > 0), impact=ratio, corr=corr, depl=depl, skew=skew)
        if "doi" in M:                                                               # 4 fuel
            up, dn = fuel(M["c"], M["h"], M["l"], M["share"], M["doi"], M["oi"], at); mv = r3 / (sd * np.sqrt(3))
            add("FUEL_LONG", (up >= F_RATIO * dn) & (up >= F_MIN) & (mv >= F_MOVE) & (tb3 >= 0.52), above=up, below=dn, move=mv, tb3=tb3); add("FUEL_SHORT", (dn >= F_RATIO * up) & (dn >= F_MIN) & (mv <= -F_MOVE) & (tb3 <= 0.48), above=up, below=dn, move=mv, tb3=tb3)
        X = win("share", N) * 2 - 1; n = len(X)                                       # 5 Ising
        if n > DAYB + 12 and len(coins) >= 10:
            mu, sg_ = X.rolling(DAYB, min_periods=DAYB // 2).mean(), X.rolling(DAYB, min_periods=DAYB // 2).std(); s = np.tanh((X - mu) / sg_.where(sg_ > 0)); cnt = s.notna().sum(axis=1); m = s.mean(axis=1)
            chi = cnt * m.rolling(12).var(); base = chi.iloc[-DAYB:].median(); field = m.iloc[-3:].mean(); s3 = s.iloc[-3:].mean(); align = (np.sign(s3) == np.sign(field)).sum() / max(1, s3.notna().sum()); R = win("r", DAYB); mk = R.mean(axis=1); rm = mk.iloc[-6:].sum(); g = np.sign(field)
            if chi.iloc[-1] >= I_CHI * base > 0 and align >= I_ALIGN and abs(field) >= I_FIELD and g * rm > 0:
                sl = s.iloc[-DAYB:]; k = cnt.iloc[-DAYB:]; J = np.array([sl[q].corr((m.iloc[-DAYB:] * k - sl[q]) / (k - 1)) for q in coins]); beta = (R.mul(mk, axis=0).mean() / (mk ** 2).mean()).to_numpy()
                lag = g * (np.log1p(r6) - beta * rm) / (sd * np.sqrt(6)); good = (J >= I_J) & (lag <= -I_LAG)
                if good.any(): i = int(np.argmin(np.where(good, lag, np.inf))); add("ISING_LONG" if g > 0 else "ISING_SHORT", np.arange(len(coins)) == i, chi=np.full(len(coins), chi.iloc[-1] / base), align=np.full(len(coins), align), field=np.full(len(coins), field), J=J, lag=lag)
        a = win("f", N) / win("vol", N).rolling(DAYB, min_periods=DAYB // 2).mean(); b = win("r", N) / win("sd", N); roll = lambda x: x.rolling(DAYB, min_periods=DAYB // 2).mean()   # 6 spring
        k = roll(a * b) / roll(b * b); e = (a - k * b); q = e.fillna(0.0).to_numpy(); Q = np.zeros_like(q); y = np.zeros(q.shape[1])
        for i in range(len(q)): y = Q_LEAK * y + q[i]; Q[i] = y
        Q = pd.DataFrame(Q, e.index, e.columns).where(e.notna()); zq = (Q / Q.rolling(DAYB, min_periods=DAYB // 2).std()); w3 = zq.iloc[-3:]; turn = (Q.iloc[-1] - Q.iloc[-2]).to_numpy() if len(Q) > 1 else np.full(len(coins), np.nan); hr = np.log(c / z("c", at - 12)) / (sd * np.sqrt(12))
        for trig, sg, ext in (("SPRING_LONG", 1, w3.min().to_numpy()), ("SPRING_SHORT", -1, w3.max().to_numpy())):
            add(trig, (sg * ext <= -Q_HIT) & (sg * turn > 0) & (sg * r1 > 0) & (sg * (z("share") - 0.5) > 0) & (sg * hr >= -1), charge=ext, turn=turn, hour=hr)
    return out

def orders(M, S, born, now, fresh=600):
    """new orders of the bars that closed within the last `fresh` seconds and were not looked at before; S = this module's saved record"""
    out = []; T = M["t"]; last = S.get("last", 0); fired = S.setdefault("fired", {}); cnt = S.setdefault("counts", {})
    for at in range(len(T) - 1 - fresh // BAR, len(T)):
        t = int(T[at])
        if t <= last or t < born or now - (t + BAR) > fresh: continue
        for trig, coin, m in fires(M, at):
            k = f"{coin}|{trig}"
            if t - fired.get(k, -10 ** 12) < COOLDOWN: continue
            fired[k] = t; cnt[trig] = cnt.get(trig, 0) + 1; out.append({"trigger": trig, "variant": "BASE", "coin": coin, "te": t + BAR, "m": m})
        S["last"] = t
    for k in [k for k, t in fired.items() if t < T[-1] - DAYB * BAR]: fired.pop(k)
    return out
