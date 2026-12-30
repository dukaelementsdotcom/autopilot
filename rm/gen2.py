"""GENERATION 2 of the squeeze engine (paper only, forward only). Rules fixed Dec 30 2026, before any of its trades. Week 1 (Dec 23-30) and the recorder's six weeks before it (Nov 12 - Dec 22) were used to CHOOSE
these rules, so nothing in them counts as proof; every account here starts at $500 with its first trade after registration. Study: docs_audit/studies/week1_2026-12-30.

Built on rm/impulse.py's own burst detector (10x normal, 90% one side, $100,000), with a shorter window and three live confirmations read at the close of the same 5-minute bar:
  BOOK  the order book leans our way now (over 3%) and leans more our way than 30 minutes ago      FLOW  at least 53% of the last 5 minutes' volume was aggressive on our side
ENTRIES (the detector waits 2 hours on a coin before it calls the same entry again)
  SQZ5_LONG, SQZ10_LONG     shorts squeezed within 5 / 10 minutes + BOOK + FLOW. Buy at the birth of the squeeze.
  SNAP5_SHORT, SNAP10_SHORT the squeeze (measured in 5 / 10 minutes) is used up + BOOK + FLOW. Sell short.
  DIPSQZ_LONG               shorts squeezed within 15 minutes while the middle coin is 1% or more DOWN over 24 hours: the crowd is short after a red day. Buy.
  CROWDFLUSH_SHORT          longs flushed within 10 minutes while the coin's futures premium (middle exchange of OKX, Bitget, Gate, Hyperliquid) is 0.02% or more above its own 24-hour average: longs are still crowded. Sell short.
EXITS (both replace MICRO; same stop as MID and RUNNER: 3 x hourly volatility, 0.8% to 3%; 72 hours at most)
  LOCK   target +5%. At +1.2% the stop moves to +0.3%, then keeps 80% of the best gain (RUNNER: at +1.5%, keeps 50%).
  TRAIL  target +10%. Once the best gain is 2 x hourly volatility the stop moves to +0.15%, then follows 2 x hourly volatility behind the best gain: calm coins tight, wild coins loose.
A missing reading means no trade."""
import numpy as np, pandas as pd
from . import impulse as I
from .impulse import BAR, H, DAY
BOOK_MIN, FLOW_MIN, DIP, CROWD = 0.03, 0.03, -0.01, 0.0002

def tables(K, book, upto):
    """order-book lean, 5-minute aggressive share and the middle coin's 24-hour change on one grid; every row uses its own bar and earlier ones only"""
    coins = list(K); g = np.arange(upto - 2 * DAY, upto + 1, BAR, dtype="int64") if len(book) == 0 else np.arange(min(int(book.t.min()), upto - 2 * DAY), upto + 1, BAR, dtype="int64")
    kl = pd.concat([pd.DataFrame({q: K[c][q] for q in ("t", "c", "v", "tb")}).assign(coin=c) for c in coins]); kl = kl[kl.t <= upto].drop_duplicates(["coin", "t"], keep="last")
    W = lambda d, q: d.pivot(index="t", columns="coin", values=q).reindex(index=g, columns=coins).astype(float)
    c, v, tb = W(kl, "c"), W(kl, "v"), W(kl, "tb"); bk = W(book[book.t <= upto].drop_duplicates(["coin", "t"], keep="last"), "imb") if len(book) else c * np.nan
    day = c / c.shift(288) - 1; return {"t0": int(g[0]), "coins": {x: i for i, x in enumerate(coins)}, "book": bk.to_numpy(), "flow": (tb / v.where(v > 0) - 0.5).to_numpy(), "day": day.median(axis=1).where(day.notna().sum(axis=1) >= 10).to_numpy()}

def confirm(W, coin, t, sd):
    """BOOK and FLOW at the bar that starts at t"""
    j, i = (t - W["t0"]) // BAR, W["coins"][coin]
    if j < 6: return False
    b, a, f = W["book"][j, i], W["book"][j - 6, i], W["flow"][j, i]; return bool(sd * b > BOOK_MIN and sd * (b - a) > 0 and sd * f >= FLOW_MIN)

def premium(vb, coin, now):
    """the coin's futures premium now minus its own average of the last 24 hours, middle exchange; None = not enough readings"""
    if vb is None or not len(vb): return None
    d = vb[(vb.coin == coin) & (vb.t <= now) & (vb.t > now - DAY)].sort_values("t"); q = [c for c in d.columns if c.startswith("bs_")]
    if len(d) < 144 or d.t.iloc[-1] < now - 900: return None
    m = d[q].astype(float); m = m.median(axis=1).where(m.notna().sum(axis=1) >= 2); return float(m.iloc[-1] - m.mean()) if np.isfinite(m.iloc[-1]) else None

RIDE = {1: {"SQZ_LONG": "SQZ5_LONG", "SNAP_SHORT": "SNAP5_SHORT"}, 2: {"SQZ_LONG": "SQZ10_LONG", "SNAP_SHORT": "SNAP10_SHORT", "FLUSH_SHORT": "CROWDFLUSH_SHORT"}, 3: {"SQZ_LONG": "DIPSQZ_LONG"}}
def orders(K, liq, book, upto, S, born, vb=None, crowd=None, cap=I.CATCHUP):
    """new orders since the last look. S = this module's saved record; crowd(coin, time) can replace the premium table (studies)"""
    out = []; W = tables(K, book, upto); crowd = crowd or (lambda c, t: premium(vb, c, t))
    for n, names in RIDE.items():
        for o in I.scan(I.features(K, liq, book, upto, n), K, S.setdefault(f"n{n}", {}), born, cap=cap):
            name = names.get(o["trigger"])
            if not name: continue
            t = o["te"] - BAR; sd = I.TRIGGERS[name]
            if name == "DIPSQZ_LONG": d = W["day"][(t - W["t0"]) // BAR]; ok = bool(d <= DIP); o["m"]["day"] = round(float(d), 4) if np.isfinite(d) else None
            elif name == "CROWDFLUSH_SHORT": p = crowd(o["coin"], o["te"]); ok = p is not None and p >= CROWD; o["m"]["prem"] = None if p is None else round(p, 6)
            else: ok = confirm(W, o["coin"], t, sd)
            if ok: out.append({**o, "trigger": name, "variant": "BASE"})
    return out
