"""THE JAMMED DOOR, the reading (Dec 24 2026; docs_audit/studies/concepts_2026-12-24). Runs in the hourly run, RECORD ONLY: it writes docs/door.json, which the paper lane
rm/inventions.py reads. Nothing that trades reads it.
  door    = open positions (OKX, dollars) / orders waiting within 2% of the price on both sides (our own recorder of Binance's book). Narrow = how many of its own normal
            swings (last 14 days) it is above its own average; 0 when it is wider than usual.
  losers  = price against the average entry of the positions opened in the last 3 days, in normal days of movement (cut at 3). Above 0 the shorts are losing, below 0 the longs.
  score   = losers x narrow. 2 or more = the shorts are losing and cannot get out."""
import json, os, time
import numpy as np, pandas as pd
from . import config as C

H, LOOK, NEED = 3600, 14 * 24, 200

def score(ou, oc, de):
    """ou, oc = open positions in dollars and in coins at the end of each of the last LOOK hours; de = average depth of those hours. (score, losers, narrow) or None"""
    with np.errstate(all="ignore"): ex = np.log(np.asarray(ou, float) / np.asarray(de, float)); px = np.asarray(ou, float) / np.asarray(oc, float); ex[~np.isfinite(ex)] = np.nan
    if np.isfinite(ex).sum() < NEED or not np.isfinite(ex[-3:]).any() or not np.isfinite(px[-1]): return None
    q = ex[np.isfinite(ex)]; narrow = (ex[-3:][np.isfinite(ex[-3:])][-1] - q.mean()) / (q.std() + 1e-9); a = np.diff(np.asarray(oc, float)[-73:]); p = px[-72:]; ok = np.isfinite(a) & np.isfinite(p) & (a > 0)
    vol = np.nanstd(np.diff(np.log(px))[-168:]) * 24 ** .5
    if not ok.any() or not vol > 0: return None
    lose = float(np.clip((np.log(px[-1]) - np.log((a[ok] * p[ok]).sum() / a[ok].sum())) / vol, -3, 3)); return round(lose * max(0.0, float(narrow)), 3), round(lose, 3), round(float(narrow), 3)

def read(t, dp, ox):
    """scores of all recorded coins at the full hour t: depth of finished hours, positions as shown at t"""
    out = {}; g = np.arange(t - LOOK * H, t, H)
    for c in sorted(set(dp.coin) & set(ox.coin) & set(C.COINS) - {"BTC"}):
        d = dp[(dp.coin == c) & (dp.t >= g[0]) & (dp.t < t)].drop_duplicates("t").set_index("t"); o = ox[(ox.coin == c) & (ox.t > g[0] - 2 * H) & (ox.t <= t)].drop_duplicates("t").set_index("t")
        o = o[["oi_usd", "oi_ccy"]].reindex(g + H).ffill(limit=2); s = score(o.oi_usd.values, o.oi_ccy.values, (d.b2 + d.a2).reindex(g).values)
        if s: out[c] = s
    return out

def publish(now=None, log=print):
    t = int(now or time.time()) // H * H; K = f"{C.STATE_DIR}/collect/"; dp = pd.read_parquet(K + "rec_depth.parquet", columns=["coin", "t", "b2", "a2"]); ox = pd.read_parquet(K + "ex_okx.parquet", columns=["coin", "t", "oi_usd", "oi_ccy"])
    s = read(t, dp, ox) if (ox.t == t).any() else {}; os.makedirs(C.DOCS_DIR, exist_ok=True)
    with open(f"{C.DOCS_DIR}/door.json", "w") as f: json.dump({"t": t, "scores": s}, f, separators=(",", ":"))
    log(f"door: {len(s)} coins read, {sum(v[0] >= 2 for v in s.values())} jammed with losing shorts"); return s
