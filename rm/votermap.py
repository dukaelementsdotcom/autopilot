"""VOTER MAP (owner, Dec 22: "how the current voters fit into both the long and the short signals ... how one fades in every market while the other shines").
For every group, side and market state: the average profit after costs of the third of the candidate calls the group liked MOST minus the third it liked LEAST, inside the
same hour (so a move of the whole market is taken out). Above 0 = it picks the better coins there; below 0 = it points the wrong way there. The range is 90%, whole
days resampled; 'helps' / 'hurts' only when the whole range is on one side of 0. Material: every scored candidate, traded or not. Once a day. It changes nothing."""
import time, numpy as np
STATES = ("up-calm", "up-wild", "down-calm", "down-wild"); MIN_DAYS, MIN_CALLS, EVERY = 15, 600, 20 * 3600

def thirds(v, g):
    """+1 = top third, -1 = bottom third of v inside each group g (groups of fewer than 6 are left out)"""
    o = np.zeros(len(v), int); s = np.lexsort((v, g)); gs = np.asarray(g)[s]
    if not len(s): return o
    st = np.flatnonzero(np.r_[True, gs[1:] != gs[:-1]])
    for a, b in zip(st, np.r_[st[1:], len(gs)]):
        k = (b - a) // 3
        if b - a >= 6: o[s[a:a + k]] = -1; o[s[b - k:b]] = 1
    return o

def spread(o, r, day, B=1000, seed=3):
    u, inv = np.unique(day, return_inverse=True); f = lambda m, w=None: np.bincount(inv[m], None if w is None else w[m], len(u)).astype(float)
    a, na, b, nb = f(o == 1, r), f(o == 1), f(o == -1, r), f(o == -1)
    if not na.sum() or not nb.sum(): return None
    ix = np.random.default_rng(seed).integers(0, len(u), (B, len(u))); m = a[ix].sum(1) / np.maximum(na[ix].sum(1), 1) - b[ix].sum(1) / np.maximum(nb[ix].sum(1), 1)
    return a.sum() / na.sum() - b.sum() / nb.sum(), float(np.percentile(m, 5)), float(np.percentile(m, 95))

def rows(R):
    from . import archive
    out = {}
    for x in archive.read("ledger_hist") + archive.read("ledger") + (R.get("ledger") or []):
        if x.get("y") is not None and x.get("ret") is not None and x.get("fams") and x.get("reg") in STATES: out[(x["coin"], x["side"], x["t"])] = x
    return list(out.values())

def update(R, now=None, log=print, data=None, force=False):
    now = now or time.time(); V = R.get("voterMap") or {}
    if not force and V.get("t") and now - V["t"] < EVERY: return V
    X = rows(R) if data is None else data
    if not X: return V
    t = np.array([x["t"] for x in X]); side = np.array([x["side"] for x in X]); reg = np.array([x["reg"] for x in X]); ret = np.array([float(x["ret"]) for x in X])
    old = np.array([int(x["y"]) == 1 and abs(float(x["ret"]) - 0.019) < 1e-6 for x in X]); hist = np.array([bool(x.get("hist")) for x in X])
    if old.any(): ret = np.where((t <= t[old].max()) & ~hist, ret - 0.0015, ret)                       # rows booked before Dec 7 carried the old 0.10% cost: all on today's 0.25%
    fams = sorted({f for x in X[-2000:] for f in x["fams"]}); cells = {}; base = {}
    for s in ("long", "short"):
        for g in STATES:
            m = (side == s) & (reg == g); nd = len(np.unique(t[m] // 86400)); base[f"{s}|{g}"] = {"n": int(m.sum()), "days": nd, "avg": round(float(ret[m].mean()) * 100, 2) if m.any() else None}
            if m.sum() < MIN_CALLS or nd < MIN_DAYS: continue
            for f in fams:
                v = np.array([x["fams"].get(f) if x["fams"].get(f) is not None else np.nan for x, k in zip(X, m) if k], float); ok = np.isfinite(v)
                r = spread(thirds(v[ok], t[m][ok]), ret[m][ok], t[m][ok] // 86400) if ok.sum() >= MIN_CALLS else None
                if r: cells[f"{f}|{s}|{g}"] = {"d": round(float(r[0]) * 100, 2), "lo": round(r[1] * 100, 2), "hi": round(r[2] * 100, 2), "v": "helps" if r[1] > 0 else "hurts" if r[2] < 0 else ""}
    R["voterMap"] = {"t": now, "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(now)), "from": int(t.min()), "to": int(t.max()), "fams": fams, "cells": cells, "base": base}
    log(f"voter map: {len(X)} calls, {sum(c['v'] == 'helps' for c in cells.values())} helping and {sum(c['v'] == 'hurts' for c in cells.values())} hurting cells of {len(cells)}"); return R["voterMap"]
