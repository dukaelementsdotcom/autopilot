"""AFTER-SHOCK STUDY (owner, Dec 9, open item 1 = step 3). What does each kind of alarm usually lead to: a bounce or a continuation?
If one kind reliably leads to one of them, the Arbiter could trade the aftermath.

LEARNING ONLY. Nothing here opens a trade, changes an exit, a size or the live Arbiter's odds.

How it is tested (the same honesty rules as the risk search and the climate model):
  1. A short list of situations is declared up front (no fishing): down shocks, up shocks, the bigger half of each, shocks with a
     liquidation spike, and shocks that came after a run the same way ("extended") or the other way ("reversal").
     "Bigger" uses only EARLIER episodes' sizes (an expanding median), so it never peeks at the future.
  2. Each situation x hold (4 h, 24 h): the side (fade = bet on the bounce, follow = bet on the continuation) is picked on the OLDER
     half of the history, then graded on the NEWER half that the pick never saw, after costs (0.25% round trip + 0.1% shock slippage).
     Entry = the close of the shock hour (the first price a live run could act on). A 2-day gap separates the halves.
  3. The newer-half result must clear a day-block bootstrap AND a Holm correction for the number of situations tested.
  4. A proven situation then keeps a FORWARD paper record on alarms caught live. With 10+ live trades on 8+ days and a profit after
     costs, it goes under "Needs you" (Approve / Decline). Approve = it is built as a contestant in a reviewed change; nothing
     switches by itself. A situation that loses its proof drops back to learning."""
import time
import numpy as np, pandas as pd
from . import config as C

H, DAY = 3600, 86400
HOLDS = (4, 24)
SLIP = 0.001                       # same shock-hour slippage allowance as rm/shocks.py
MIN_NEW, MIN_NEW_DAYS = 15, 10     # newer half: at least this many episodes and separate days before a verdict
MIN_OLD = 15
ALPHA = 0.05
BIG_MIN_PRIOR = 20                 # "bigger" needs 20 earlier episodes to know what normal size is
GAP_DAYS = 2
FWD_N, FWD_DAYS = 10, 8            # forward (live) record needed before Needs you
DECLINE_QUIET = 14 * DAY

SITUATIONS = {
    "down":      ("down shocks", lambda E: E["dir"] < 0),
    "up":        ("up shocks", lambda E: E["dir"] > 0),
    "down-big":  ("bigger down shocks", lambda E: (E["dir"] < 0) & E.big),
    "up-big":    ("bigger up shocks", lambda E: (E["dir"] > 0) & E.big),
    "down-liq":  ("down shocks with a liquidation spike", lambda E: (E["dir"] < 0) & E.liq),
    "up-liq":    ("up shocks with a liquidation spike", lambda E: (E["dir"] > 0) & E.liq),
    "down-ext":  ("down shocks after a fall (extended)", lambda E: (E["dir"] < 0) & (E.pre24s > 0)),
    "down-rev":  ("down shocks after a rise (reversal)", lambda E: (E["dir"] < 0) & (E.pre24s < 0)),
    "up-ext":    ("up shocks after a rise (extended)", lambda E: (E["dir"] > 0) & (E.pre24s > 0)),
    "up-rev":    ("up shocks after a fall (reversal)", lambda E: (E["dir"] > 0) & (E.pre24s < 0)),
}

def cost(): return C.FEE + SLIP

# ── context known at the close of the shock hour ──────────────────────────────────────────────────────────────────────────
def context(E, btc):
    """adds: big (bigger than the median of EARLIER episodes' gap scores), liq (a liquidation spike fired too),
    pre24s (BTC's move over the 24 hours BEFORE the shock hour, signed by the shock's direction: + = it was already going that way)"""
    E = E.sort_values("h").reset_index(drop=True).copy()
    g = pd.to_numeric(E.get("s_gap"), errors="coerce") if "s_gap" in E else pd.Series(np.nan, index=E.index)
    prior_med = g.shift(1).expanding(min_periods=BIG_MIN_PRIOR).median()
    E["big"] = (g > prior_med).fillna(False).astype(bool)
    E["liq"] = E.kinds.fillna("").str.contains("liq").astype(bool)
    if btc is not None and len(btc):
        c1 = btc.reindex(E.h.values - H).values; c0 = btc.reindex(E.h.values - 25 * H).values      # closes of the bars before the shock bar
        E["pre24s"] = np.sign(E["dir"].values) * np.log(c1 / c0)
    else: E["pre24s"] = np.nan
    return E

# ── statistics ────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _boot_p(vals, days, n=2000, seed=11):
    """one-sided day-block bootstrap: share of resampled means at or below zero (small = the profit is real)"""
    rng = np.random.default_rng(seed); ud = np.unique(days); by = [vals[days == d] for d in ud]; k = len(ud); ms = np.empty(n)
    for i in range(n):
        pick = rng.integers(0, k, k); ms[i] = np.concatenate([by[j] for j in pick]).mean()
    return float((ms <= 0).mean()), float(np.percentile(ms, 5))

def holm(ps):
    """Holm step-down adjusted p-values (dict key -> p)"""
    items = sorted(ps.items(), key=lambda kv: kv[1]); m = len(items); out = {}; run = 0.0
    for i, (k, p) in enumerate(items):
        run = max(run, min(1.0, (m - i) * p)); out[k] = run
    return out

def study(E, btc=None):
    """per situation x hold: side picked on the older half, graded unseen on the newer half. Returns (rows, split hour)."""
    if E is None or not len(E): return {}, None
    E = context(E, btc) if "big" not in E else E
    use = E[(E["dir"] != 0)]
    if not len(use): return {}, None
    split = int(np.median(use.h.values)) // DAY * DAY; c = cost(); rows = {}; ps = {}
    for key, (label, sel) in SITUATIONS.items():
        g0 = use[sel(use).values]
        for hold in HOLDS:
            col = f"cont{hold}"; k = f"{key}/{hold}h"
            g = g0[np.isfinite(pd.to_numeric(g0.get(col), errors="coerce"))] if col in g0 else g0.iloc[0:0]
            old = g[g.h < split - GAP_DAYS * DAY]; new = g[g.h >= split]
            r = {"label": label, "hold": hold, "n": int(len(g)), "nOld": int(len(old)), "nNew": int(len(new)),
                 "daysNew": int(len(np.unique(new.h.values // DAY))) if len(new) else 0}
            if len(g): r["contAll"] = round(float(g[col].mean()) * 100, 3); r["bounce"] = round(float((g[col] < 0).mean()), 2)
            if len(old) < MIN_OLD:
                r["verdict"] = f"learning ({len(old)}/{MIN_OLD} older episodes)"; rows[k] = r; continue
            m_old = float(old[col].mean()); side = 1 if m_old > 0 else -1
            r["side"] = "follow" if side > 0 else "fade"; r["netOld"] = round((side * m_old - c) * 100, 3)
            if side * m_old - c <= 0:
                r["verdict"] = "no edge after costs in the older half"; rows[k] = r; continue
            if len(new) < MIN_NEW or r["daysNew"] < MIN_NEW_DAYS:
                r["verdict"] = f"waiting for unseen episodes ({len(new)}/{MIN_NEW}, {r['daysNew']}/{MIN_NEW_DAYS} days)"; rows[k] = r; continue
            net = side * new[col].values.astype(float) - c
            p, lo5 = _boot_p(net, new.h.values // DAY)
            r["netNew"] = round(float(net.mean()) * 100, 3); r["winNew"] = round(float((net > 0).mean()), 2); r["p"] = round(p, 4); r["lo5"] = round(lo5 * 100, 3)
            ps[k] = p; rows[k] = r
    adj = holm(ps)
    for k, pa in adj.items():
        r = rows[k]; r["pAdj"] = round(pa, 4)
        r["proven"] = bool(pa < ALPHA and r["netNew"] > 0)
        r["verdict"] = (f"PROVEN on unseen episodes: {r['side']} for {r['hold']} h made {r['netNew']:+.2f}% a trade after costs" if r["proven"] else
                        f"not proven on unseen episodes ({r['netNew']:+.2f}% a trade, chance {pa:.2f} after correcting for {len(adj)} tests)")
    return rows, split

# ── forward record and Needs you ──────────────────────────────────────────────────────────────────────────────────────────
def forward(E, key, since):
    """the honest record: alarms caught LIVE (within 3 h) after the situation was proven, traded on paper with the proven side"""
    sit, hold = key.split("/"); hold = int(hold[:-1]); col = f"cont{hold}"
    if E is None or not len(E) or col not in E: return []
    live = E[E.get("live", pd.Series(False, index=E.index)).fillna(False).astype(bool) & (E.h >= since)]
    if not len(live): return []
    live = live[SITUATIONS[sit][1](live).values]
    return [int(h) for h in live.h.values]

def update(E, btc, mem, log=print, now=None, decisions=None):
    """the hourly step: study, keep proof dates and forward records, queue proven-and-confirmed situations under Needs you"""
    now = int(now or time.time())
    if E is None or not len(E): mem["aftershock"] = {"at": now, "status": "waiting for shock episodes"}; return mem["aftershock"]
    E = context(E, btc); rows, split = study(E, btc)
    old = mem.get("aftershock") or {}; proven_at = dict(old.get("provenAt") or {})
    R = mem.setdefault("referee", {}); pend = dict(R.get("aftershockPending") or {})
    if decisions is None:
        try:
            from .challengers import _owner_decisions
            decisions = _owner_decisions()
        except Exception: decisions = ({}, {})
    yes, no = decisions; c = cost(); fwd = {}
    for k, r in rows.items():
        if not r.get("proven"):
            proven_at.pop(k, None)
            if k in pend and not pend[k].get("approved"): pend.pop(k, None)
            continue
        since = proven_at.setdefault(k, now // H * H)
        side = 1 if r["side"] == "follow" else -1; col = f"cont{r['hold']}"
        hs = forward(E, k, since); got = E[E.h.isin(hs)]
        got = got[np.isfinite(pd.to_numeric(got[col], errors="coerce"))]
        net = side * got[col].values.astype(float) - c if len(got) else np.array([])
        f = {"since": since, "trades": int(len(net)), "days": int(len(np.unique(got.h.values // DAY))) if len(got) else 0,
             "netPerTrade": round(float(net.mean()) * 100, 3) if len(net) else None, "won": int((net > 0).sum()) if len(net) else 0}
        fwd[k] = f
        tag = f"aftershock:{k}"
        if tag in yes:
            pend.setdefault(k, {}).update({"approved": yes[tag], "label": r["label"], "side": r["side"], "hold": r["hold"]}); continue
        if tag in no:
            try: recent = now - time.mktime(time.strptime(no[tag][:16], "%Y-%m-%d %H:%M")) < DECLINE_QUIET
            except Exception: recent = True
            if recent: pend.pop(k, None); continue
        if f["trades"] >= FWD_N and f["days"] >= FWD_DAYS and (f["netPerTrade"] or 0) > 0:
            if k not in pend: log(f"after-shock: {k} proven on unseen history and {f['trades']} live trades ({f['netPerTrade']:+.2f}% each) -> waiting for the owner's approval")
            pend[k] = {"since": pend.get(k, {}).get("since") or time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)), "label": r["label"],
                       "side": r["side"], "hold": r["hold"], "unseen": r["netNew"], "unseenN": r["nNew"], "live": f["netPerTrade"], "liveN": f["trades"]}
        elif not pend.get(k, {}).get("approved"): pend.pop(k, None)
    for k in list(pend):
        if k not in rows and not pend[k].get("approved"): pend.pop(k, None)
    R["aftershockPending"] = pend
    n_proven = sum(1 for r in rows.values() if r.get("proven"))
    mem["aftershock"] = {"at": now, "status": "learning only: trades nothing, changes no exits, sizes or odds",
                         "split": split, "cost": round(c * 100, 2), "rows": rows, "provenAt": proven_at, "forward": fwd,
                         "proven": n_proven, "tests": sum(1 for r in rows.values() if "pAdj" in r)}
    log(f"   after-shock study: {n_proven} of {mem['aftershock']['tests']} graded situations proven on unseen episodes"
        + (f" ({', '.join(k for k, r in rows.items() if r.get('proven'))})" if n_proven else ""))
    return mem["aftershock"]
