"""SIGNAL FAMILIES (phase E d, owner's plan step 5): the retired strategy contestants' SIGNALS, kept as data families for the Arbiter.
(orb-long, donchian-long and plumbing-long were retired Dec 12 as strategies: "a strategy, not data; its signal becomes a data family".)

Each signal gives a value s in [-1, +1] for a coin at a decision hour, using only completed bars before it (no look-ahead):
  orb        +1 = the first close above a session's opening range (Asia 00, London 07, New York 13 UTC), -1 = the first close below it
  donchian   +1 = the first close above the 20-hour high, -1 = the first close below the 20-hour low
  plumbing   a PROXY for the owner's plumbing checklist: only 3 of its 7 checks exist for every coin every hour: exchange supply (market-wide
             BTC exchange netflow below its 30-day mean, daily, lagged a day), spot-led buying (spot vs futures, 24 h) and taker flow (last hour);
             the mean of their votes. Macro liquidity, gamma, skew, the volatility premium and the price map are NOT in it.
ONE DOOR: the family's odds = sigmoid(logit(raw odds) + side x s x K). The stack (rm/layers.py) learns how much (and which way) each
signal really counts, so K only sets the scale. Path into the Arbiter: contestant 'sig-<name>' (odds kind) -> its odds are recorded on
the ledger -> add-on test against the whole current Arbiter -> owner's Approve (layer:sig-<name>) -> stacked as a layer."""
import numpy as np

K = 1.0
H = 3600
WHAT = {
    "orb": "Opening-range breakout as a data family (was the orb-long strategy): +1 when a coin first closes above a session's first-hour range, -1 below it; races as a layer on the Arbiter's odds",
    "donchian": "20-hour breakout as a data family (was the donchian-long strategy): +1 on the first close above the 20-hour high, -1 below the 20-hour low; races as a layer on the Arbiter's odds",
    "plumbing": "Plumbing proxy as a data family (was plumbing-long): 3 of the owner's 7 checks that exist for every coin every hour (exchange supply, spot-led buying, taker flow); races as a layer on the Arbiter's odds",
}

def _lg(p):
    p = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3); return np.log(p / (1 - p))

def _breakouts(sig, J, coin, t):
    from .longs import orb_signal, donchian_signal
    T, O, Hh, Ll, Cc = J._bars(coin); j = int(np.searchsorted(T, int(t)))      # bars before index j are complete at decision time t
    if j < 30: return 0.0
    if sig == "orb":
        if orb_signal(T, Hh, Ll, Cc, j): return 1.0
        if orb_signal(T, -Ll, -Hh, -Cc, j): return -1.0                       # mirrored: first close below the range low
    else:
        if donchian_signal(Hh, Ll, Cc, j): return 1.0
        if donchian_signal(-Ll, -Hh, -Cc, j): return -1.0
    return 0.0

def _plumbing(J, i):
    P = J.P; v = []
    for col, sign in (("w_btcnet", -1.0), ("w_c_div24", 1.0), ("tk1", 1.0)):
        if col in P.columns:
            x = float(P[col].values[i])
            if np.isfinite(x) and x != 0: v.append(sign * np.sign(x))
    if not any(c in P.columns for c in ("w_btcnet", "w_c_div24", "tk1")): raise KeyError("plumbing proxy: none of its columns in the panel")
    return float(np.mean(v)) if v else 0.0

def value(sig, J, i):
    """s for one row; raises when the data is missing (the door reports it, never a silent 'no signal')"""
    if sig in ("orb", "donchian"): return _breakouts(sig, J, str(J.coin[i]), int(J.t[i]))
    if sig == "plumbing": return _plumbing(J, i)
    return 0.0

def prob_rows(sig, side, J, rows, raw):
    """THE DOOR: this signal family's odds for candidate rows"""
    if sig not in WHAT: return None
    sd = 1.0 if side == "long" else -1.0; s = []; bad = []
    for i in rows:
        try: s.append(value(sig, J, int(i)))
        except Exception as e: s.append(0.0); bad.append(f"{J.coin[int(i)]}: {str(e)[:60]}")
    if bad:                                                        # review: a shut door is visible in the health report
        from . import referee as RF
        RF.DOOR_ERRORS[f"sig:{sig}"] = f"{len(bad)} of {len(rows)} rows without data ({bad[0]})"
        if len(bad) == len(rows): return None
    return 1.0 / (1.0 + np.exp(-(_lg(raw) + sd * np.array(s, float) * K)))

def backfill(R, J, log=print):
    """once per signal family: its odds for scored ledger rows recorded before it was racing (the signal uses only bars before each
    call, so this is what it would have said then). Stored apart (archive 'ledger_sig') and merged by rm/layers.py when reading."""
    from . import archive, layers as LY
    S = LY.state(R); done = S.setdefault("sigBackfilled", {})
    todo = [n for n in WHAT if f"sig-{n}" in (R.get("chal") or {}) and f"sig-{n}" not in done]
    if not todo: return 0
    rows = [x for x in LY._scored(R) if x.get("prob") is not None and x.get("coin") and x.get("side") and x.get("t") is not None]
    t0 = min([x["t"] for x in rows] or [0]); m = J.t >= t0
    idx = {(str(c), int(t)): int(i) for c, t, i in zip(J.coin[m], J.t[m], np.flatnonzero(m))}
    out = {}; bad = 0
    for x in rows:
        i = idx.get((x["coin"], int(x["t"])))
        if i is None: continue
        for n in todo:
            if f"sig-{n}" in (x.get("cp") or {}): continue
            try: s_ = value(n, J, i)
            except Exception: bad += 1; continue                    # review: no data = no back-filled opinion (never a fake 'no signal')
            p = float(1.0 / (1.0 + np.exp(-(_lg(x["prob"]) + (1.0 if x["side"] == "long" else -1.0) * s_ * K))))
            out.setdefault((x["coin"], x["side"], x["t"]), {})[f"sig-{n}"] = {"p": round(p, 4)}
    if bad: log(f"signals: {bad} back-fill rows skipped (no data)")
    archive.keep("ledger_sig", [{"coin": k[0], "side": k[1], "t": k[2], "cp": v} for k, v in out.items()])
    for n in todo: done[n] = len(out)
    LY.SIG_CACHE.clear(); log(f"signals: back-filled {len(out)} ledger rows for {', '.join(todo)}")
    return len(out)
