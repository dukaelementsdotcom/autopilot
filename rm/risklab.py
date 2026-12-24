"""RISK SEARCH (owner, Dec 9): "an educated, intelligent brute force over risk-management combinations until we find the sweet spot".

What is searched (owner rule Dec 11: size is FIXED at 30% margin, 20x): how Blitz should EXIT the Arbiter's graded calls - target, stop width and
maximum hold - one trade at a time, the same mechanics as the Blitz Lab arms (stop checked first in a bar, time exit at the close,
config.FEE per round trip, a full loss never more than the margin).
Why "educated": the grid is centred on Blitz's own live settings (30% margin, 20x, +22.5% on margin, the Arbiter's stop, 48 h), so the
question is always "what beats what you already run", and every combination is judged the honest way:
  - the entries are the Arbiter's graded calls on its FINAL-EXAM months, which its brain never trained on (out of sample)
  - the search picks on the OLDER half of those months and is graded on the NEWER half it never saw (walk-forward)
  - with hundreds of combinations the best one is partly luck, so it also reports how often the first half's top 20 ended up below
    the median on the second half ("overfit share": 50% means the search found nothing real)
Graduation: if the pick beats Blitz's own settings on the unseen half, it becomes a live Blitz Lab arm ("search best"). Any lab arm with
20+ closed live trades that beats Blitz per trade without a deeper drawdown is put under "Needs you" for the owner's Approve."""
import time, itertools, numpy as np
from . import config as C

H = 3600
MARGINS = (0.3,)                          # owner rule (Dec 11): Blitz's size is FIXED at 30% margin, 20x - never searched, raced or proposed
LEVS = (20,)
ROES = (0.10, 0.15, 0.225, 0.30, 0.40, 0.60, 0.80, 1.00)   # target as a share of the margin; price target = roe / leverage (exits are what is searched)
STOPX = (0.5, 0.75, 1.0)                  # times the Arbiter's volatility stop (max 4%): at the fixed 20x a full stop stays under 80% of the margin, so leverage is never cut
HOLDS = (6, 12, 24)                       # Blitz itself holds until the next session change (4-12 h): 12 is its baseline
BLITZ = {"margin": 0.3, "lev": 20, "roe": 0.225, "stopx": 1.0, "hold": 12}
MAX_LOSS = 0.9                            # leverage is cut per trade so a full stop never costs more than 90% of the margin
MAX_DD = 100.0                            # Dec 12: size is the owner's fixed choice (30%/20x), so drawdown is REPORTED, not used to exclude exits
EVERY = 6                                 # one look every 6 hours on the exam months (keeps the scoring around a minute)
GRAD_TRADES = 20

def grid():
    return [dict(margin=m, lev=l, roe=r, stopx=s, hold=h) for m, l, r, s, h in itertools.product(MARGINS, LEVS, ROES, STOPX, HOLDS)]

def first_exit(Hh, Ll, Cl, entry, sd, tgt, sl, hold):
    """vectorised over entries. Hh/Ll/Cl: [n, 72] bars AFTER entry. Returns (raw price return before costs, bars used).
    Stop is checked first within a bar; at the hold limit the trade closes at that bar's close; NaN bars (no data) end it at the last close."""
    n, K = Hh.shape; k = min(hold, K)
    sl_px = entry * (1 - sd * sl); tp_px = entry * (1 + sd * tgt)
    hs = np.where(sd[:, None] > 0, Ll[:, :k] <= sl_px[:, None], Hh[:, :k] >= sl_px[:, None])
    ht = np.where(sd[:, None] > 0, Hh[:, :k] >= tp_px[:, None], Ll[:, :k] <= tp_px[:, None])
    fs = np.where(hs.any(1), hs.argmax(1), k); ft = np.where(ht.any(1), ht.argmax(1), k)
    raw = np.empty(n); used = np.empty(n, int)
    stop_first = (fs <= ft) & (fs < k); tgt_first = (ft < fs) & (ft < k)
    raw[stop_first] = -sl[stop_first]; used[stop_first] = fs[stop_first] + 1
    raw[tgt_first] = tgt[tgt_first]; used[tgt_first] = ft[tgt_first] + 1
    rest = ~(stop_first | tgt_first)
    if rest.any():
        cl = Cl[rest, :k]; last = np.where(np.isfinite(cl).any(1), k - 1 - np.argmax(np.isfinite(cl[:, ::-1]), 1), 0)
        px = cl[np.arange(rest.sum()), last]; raw[rest] = sd[rest] * (np.nan_to_num(px, nan=entry[rest]) / entry[rest] - 1); used[rest] = last + 1
    return raw, used

def simulate(E, raw, used, lev_eff, margin, t_lo=None, t_hi=None):
    """one trade at a time, best call first; compounding. E: entries sorted by (t, -ev). Returns growth stats."""
    t = E["t"]; m = np.ones(len(t), bool)
    if t_lo is not None: m &= t >= t_lo
    if t_hi is not None: m &= t < t_hi
    idx = np.flatnonzero(m); eq = 1.0; peak = 1.0; dd = 0.0; free_at = -1; n = 0; wins = 0; logs = []
    for i in idx:
        if t[i] < free_at: continue
        net = max(-1.0, lev_eff[i] * (raw[i] - C.FEE)); g = margin * net
        eq *= 1 + g; n += 1; wins += net > 0; logs.append(np.log1p(g)); free_at = t[i] + used[i] * H
        peak = max(peak, eq); dd = max(dd, (1 - eq / peak) * 100)
    span = ((t_hi or t.max() + H) - (t_lo or t.min())) / (30 * 86400)
    mo = (eq ** (1 / span) - 1) * 100 if span > 0 and eq > 0 else -100.0
    return {"trades": n, "won": round(100 * wins / n, 1) if n else None, "growthPct": round((eq - 1) * 100, 1), "monthlyPct": round(mo, 2), "maxDD": round(dd, 1),
            "perTrade": round(float(np.mean(logs)) * 100, 3) if logs else None}

def entries(J, B, R, log=print):
    """the Arbiter's graded calls on its final-exam months (the brain never trained on them), best expected value first per hour"""
    from . import referee as RF, shorts as SH
    hold0 = int((B.get("split") or [0, J.hold0])[1]); t_end = int(J.t.max()) - 72 * H
    live = RF.liquid_coins(J)
    rows = np.flatnonzero((J.t >= hold0) & (J.t <= t_end) & (J.t % (EVERY * H) == 0) & np.isin(J.coin, list(live)) & np.isfinite(J.dvol) & np.isfinite(J.Cl))
    if not len(rows): return None
    S = RF.score(J, B, rows); REG = RF.regimes(J, np.unique(J.t[rows]))
    K = RF._cands(J, B, R, None, SH._entry_cfg(R, history=True), rows, S, REG)      # past months: no live-state leakage (review, Dec 9)
    out = []
    for side, sdn in (("long", 1), ("short", -1)):
        if side not in K: continue
        g = np.asarray(K[side]["grade"]); ok = np.flatnonzero([bool(x) for x in g])
        for p in ok: out.append((int(J.t[rows[p]]), -float(K[side]["ev"][p]), int(rows[p]), sdn, float(RF.stop_pct(J.dvol[rows[p]]))))
    out.sort(); seen = set(); E = []
    for t, nev, i, sdn, stp in out:                       # one call per coin per hour (its better side)
        if (t, int(i)) in seen: continue
        seen.add((t, int(i))); E.append((t, i, sdn, stp))
    if not E: return None
    t = np.array([e[0] for e in E], np.int64); I = np.array([e[1] for e in E]); sd = np.array([e[2] for e in E], float); stp = np.array([e[3] for e in E])
    # the 72 bars after each entry
    Hh = np.full((len(E), 72), np.nan); Ll = Hh.copy(); Cl = Hh.copy(); entry = J.Cl[I].astype(float)
    key = {}
    for c in np.unique(J.coin[I]):
        m = np.flatnonzero(J.coin == c); key[c] = (J.t[m], m)
    for j, i in enumerate(I):
        tt, m = key[J.coin[i]]; a = np.searchsorted(tt, J.t[i] + H); b = min(a + 72, len(tt))
        rr = m[a:b]; ok = (J.t[rr] - J.t[i]) <= 72 * H; rr = rr[ok]
        Hh[j, :len(rr)] = J.H[rr]; Ll[j, :len(rr)] = J.L[rr]; Cl[j, :len(rr)] = J.Cl[rr]
    return {"t": t, "sd": sd, "stop": stp, "entry": entry, "H": Hh, "L": Ll, "C": Cl, "from": int(t.min()), "to": int(t.max())}

def search(E, log=print):
    t0 = time.time(); mid = int(np.median(E["t"])); res = []; cache = {}
    for g in grid():
        sl = np.clip(E["stop"] * g["stopx"], 0.004, 0.12); lev_eff = np.minimum(g["lev"], np.floor(MAX_LOSS / sl)).clip(1)
        tgt = g["roe"] / g["lev"] * np.ones(len(sl))
        k = (round(g["roe"] / g["lev"], 6), g["stopx"], g["hold"])
        if k not in cache: cache[k] = first_exit(E["H"], E["L"], E["C"], E["entry"], E["sd"], tgt, sl, g["hold"])
        raw, used = cache[k]
        a = simulate(E, raw, used, lev_eff, g["margin"], None, mid); b = simulate(E, raw, used, lev_eff, g["margin"], mid, None)
        res.append({"cfg": g, "first": a, "second": b})
    ok = [r for r in res if r["first"]["trades"] >= GRAD_TRADES and r["first"]["maxDD"] <= MAX_DD]
    ok.sort(key=lambda r: -r["first"]["monthlyPct"])
    med2 = float(np.median([r["second"]["monthlyPct"] for r in res]))
    top = ok[:20]; over = round(100 * np.mean([r["second"]["monthlyPct"] < med2 for r in top]), 0) if top else None
    base = next(r for r in res if all(r["cfg"][k] == v for k, v in BLITZ.items()))
    pick = next((r for r in top if r["second"]["trades"] >= GRAD_TRADES // 2 and r["second"]["maxDD"] <= MAX_DD), None)
    beats = bool(pick and pick["second"]["monthlyPct"] > base["second"]["monthlyPct"] and pick["second"]["monthlyPct"] > 0 and (over is None or over < 50))
    log(f"   risk search: {len(res)} combinations on {len(E['t'])} graded calls in {time.time() - t0:.0f} s; overfit share {over}%; "
        f"pick {pick and pick['cfg']} unseen {pick and pick['second']['monthlyPct']}%/month vs Blitz settings {base['second']['monthlyPct']}%/month")
    return {"n": len(res), "calls": int(len(E["t"])), "from": E["from"], "to": E["to"], "split": mid, "overfitShare": over, "blitz": base, "pick": pick,
            "top": top[:8], "beatsBlitz": beats, "secs": round(time.time() - t0, 1)}

def maybe_run(J, mem, log=print, time_left=1e9):
    """weekly (after the brain's weekly retrain), time-gated; the result drives the 'search best' Blitz Lab arm"""
    R = mem.setdefault("referee", {}); old = R.get("riskLab") or {}
    from . import referee as RF
    B = RF.load()
    if B is None: return
    stamp = B.get("trainedAt")
    gsig = f"{MARGINS}{LEVS}{ROES}{STOPX}{HOLDS}{BLITZ}"                  # Dec 12: a new grid (fixed size) re-runs at once instead of waiting a week
    if old.get("brain") == stamp and old.get("at") and old.get("grid") == gsig: return
    if time_left < 5 * 60: log("risk search: postponed (not enough time this run)"); return
    E = entries(J, B, R, log)
    if E is None or len(E["t"]) < 4 * GRAD_TRADES: R["riskLab"] = {"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "brain": stamp, "why": "too few graded calls in the exam months"}; return
    out = search(E, log); out.update(at=time.strftime("%Y-%m-%d %H:%M", time.gmtime()), brain=stamp, grid=gsig)
    R["riskLab"] = out

def arm_cfg(R):
    """the live Blitz Lab arm for the search's pick, only when it beat Blitz's own settings on the unseen half"""
    rl = (R or {}).get("riskLab") or {}
    if not rl.get("beatsBlitz") or not rl.get("pick"): return None
    g = rl["pick"]["cfg"]
    if g.get("margin") != 0.3 or g.get("lev") != 20: return None        # a pick from before the fixed-size rule (Dec 12) never races
    return {"label": f"Search best: {g['margin']:.0%} margin · {g['lev']}x · +{g['roe']:.1%} on margin · stop {g['stopx']}x vol · {g['hold']}h cap",
            "kind": "search", "margin": g["margin"], "lev": g["lev"], "tgt": g["roe"] / g["lev"], "stopx": g["stopx"], "hold": g["hold"], "sig": f"{g}"}

def _dd(acct):
    """deepest fall (%) of an account's cash after each closed trade (Blitz's referee account keeps no running drawdown)"""
    if acct.get("maxDD") is not None: return float(acct["maxDD"])
    eq = [acct.get("start") or 500.0] + [x["after"] for x in acct.get("closed") or [] if x.get("after") is not None]
    pk, dd = eq[0], 0.0
    for e in eq: pk = max(pk, e); dd = max(dd, (1 - e / pk) * 100 if pk > 0 else 0)
    return dd

def _fall(trades, share=0.30):
    """deepest fall (%) of an account that puts `share` of itself as margin into each of these closed trades, one after the other"""
    eq = pk = 1.0; dd = 0.0
    for x in sorted(trades, key=lambda x: x.get("t_out") or x.get("t_in") or 0): eq *= max(0.0, 1 + share * x["ret_pct"] / 100); pk = max(pk, eq); dd = max(dd, 1 - eq / pk)
    return 100 * dd

def graduation(mem, R, log=print):
    """a lab arm with 20+ closed trades that beats Blitz per trade (mean result on the margin per trade, same period) without a deeper drawdown is
    queued for the owner's Approve in R['labPending']; one that falls behind leaves the queue"""
    bl = (mem.get("blitz") or {}).get("arms") or {}; bz = ((R.get("chal") or {}).get("blitz") or {}).get("acct") or {}
    pend = R.setdefault("labPending", {})
    try:
        from .challengers import _owner_decisions
        yes, no = _owner_decisions()
    except Exception: yes, no = {}, {}
    for k, a in bl.items():
        if f"lab:{k}" in no:
            try: recent = time.time() - time.mktime(time.strptime(no[f"lab:{k}"][:16], "%Y-%m-%d %H:%M")) < 14 * 86400
            except Exception: recent = True
            if recent: pend.pop(k, None); continue                          # declined: not asked again for 14 days
        cl = a.get("closed") or []
        if len(cl) < GRAD_TRADES: pend.pop(k, None); continue
        ctl0 = bl.get("blitz_control") or {}
        t0 = max(min(x["t_in"] for x in cl), min([x["t_in"] for x in (ctl0.get("closed") or [])] or [0]))   # audit: the same stretch for both (each keeps 200 trades)
        cl = [x for x in cl if x["t_in"] >= t0]
        if not cl: pend.pop(k, None); continue
        mine = float(np.mean([x["ret_pct"] / 100 for x in cl]))                       # result on the margin, per trade
        if k == "blitz_control": continue                                    # the control arm IS Blitz's exits: it is the yardstick, never a candidate
        ctl = bl.get("blitz_control") or {}                                    # review Dec 12: judged against Blitz's own exits run the SAME simulated way
        theirs_c = [x for x in (ctl.get("closed") or []) if (x.get("t_in") or 0) >= t0]
        if len(theirs_c) < 5: pend.pop(k, None); continue
        theirs = theirs_c; their = float(np.mean([x["ret_pct"] / 100 for x in theirs_c]))
        dd_ok = _fall(cl) <= _fall(theirs_c) + 10                              # Dec 25 review: both falls over the SAME stretch (was: each arm's whole life)
        days_ = max(1.0, (max(x.get("t_out") or x["t_in"] for x in cl + theirs_c) - t0) / 86400)      # audit Dec 13: trade-count rule for exits:
        day_ok = sum(x["ret_pct"] for x in cl) / days_ >= sum(x["ret_pct"] for x in theirs_c) / days_   # it must also earn at least as much a DAY; Dec 25 review: in % of the margin, not dollars (a late starter stakes more dollars)
        if f"lab:{k}" in yes and k in pend: pend[k]["approved"] = yes[f"lab:{k}"]; continue      # approved: waits for the reviewed switch of Blitz's settings
        if mine > their and dd_ok and day_ok:
            if k not in pend: log(f"risk lab: {k} beats Blitz per trade ({mine * 100:+.1f}% vs {their * 100:+.1f}% on the margin a trade) -> waiting for the owner's approval")
            pend[k] = {"since": pend.get(k, {}).get("since") or time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "label": a.get("label"),
                       "perTrade": round(mine * 100, 2), "blitzPerTrade": round(their * 100, 2), "trades": len(cl), "blitzTrades": len(theirs),
                       "perDay": round(len(cl) / days_, 2), "blitzPerDay": round(len(theirs) / days_, 2), **({"skipped": a.get("nSkipped") or 0} if "nSkipped" in a else {})}
        else: pend.pop(k, None)
