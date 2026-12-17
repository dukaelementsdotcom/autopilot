"""TRADE SNAPSHOTS (owner, Dec 17: "make sure everything is being collected at the time of trading, every indicator we can collect, so on the
Dec 21 session we see clear data and make decisions").  RECORD ONLY: nothing here reads back into a decision, an order, a stop or a size.

Three append-only archive files (state/archive/*.jsonl.gz, see rm/archive.py), one record per trade per kind, all keyed by the Blitz trade id
"COIN|signal-hour" (the same id the real copy uses, so the paper trade and the real trade link up):
  tradesnap        written the run the trade opens (one for the Blitz paper trade, one for the real trade): the whole panel row of the coin at the signal
                   hour (every column, NaN = null), market context at that moment (squeeze guard, liquidations, order book, funding, premium, BTC moves,
                   breadth, events, time of day) and the Arbiter's view (family odds, each group's push, contestant / witness odds, B-bar, BTC rule)
  tradesnap_path   written once 60 minutes of 1-minute prices exist after the entry: moves at 1/5/15/30/60 min, best and worst point of the first hour,
                   when stop / target would have been touched, and the wait_see decision for the same signal
  tradesnap_exit   written when the trade has closed: exit reason, price, dollars for paper and real, hours held, best and worst point of the whole hold
load() joins the three into one table.  run() is called from rm/run.py inside safe(), after the trading pass and the memory checkpoint; it never raises
and keeps to a time budget of BUDGET_S seconds."""
import os, json, time, math, calendar, threading, datetime as dt
import numpy as np, pandas as pd
from . import config as C, archive

H = 3600; MIN = 60
BUDGET_S = 18                          # whole run() (owner: <= 20 s)
FETCH_TIMEOUT = 10                     # one 1-minute price download is abandoned after this many seconds
MAX_FETCH = 6                          # downloads per run (the rest waits for the next run)
BACKFILL_FROM = "2026-12-09"           # owner: the real account started Dec 9
DONE_CAP = 400; PEND_CAP = 220
HIGH = ("fomc", "cpi", "jobs", "ppi", "gdp", "pce", "retail", "expiry_q", "expiry_m", "earn_mega")      # market-wide events that move everything
COIN_EV = ("unlock", "bn_delist", "bn_list")
PATH_MINUTES = (1, 5, 15, 30, 60)
K_ENTRY, K_PATH, K_EXIT = "tradesnap", "tradesnap_path", "tradesnap_exit"
KEEP = lambda n: f"{C.STATE_DIR}/collect/{n}"
fetch_1m = None                         # set lazily to rm.blitz.fetch_1m (tests replace it)

# ───────────────────────────── small helpers ─────────────────────────────
def _f(v, nd=6):
    """finite number -> plain float (6 significant digits); anything else -> None (JSON null)"""
    try:
        v = float(v)
        return float(f"{v:.{nd}g}") if math.isfinite(v) else None
    except Exception: return None

def pid_of(p): return f"{p['coin']}|{int(p['t'])}"
def _utc(t): return time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(t))) if t else None
def _sd(side): return 1 if str(side).upper() == "LONG" else -1

def _pq(name, cols=None, filters=None):
    """one parquet file of the recorder (None when missing / unreadable / empty); only the asked columns and rows are read"""
    p = KEEP(name)
    if not os.path.exists(p): return None
    try:
        import pyarrow.parquet as pq
        df = pq.read_table(p, columns=cols, filters=filters).to_pandas()
        return df if len(df) else None
    except Exception: return None

def _entry_time(acct, p):
    """seconds: when the trade really started (Blitz: its live-price fill moment, else the hour close; real: the order moment)"""
    if acct == "real":
        if p.get("t0ms"): return int(p["t0ms"]) // 1000 + 1
        try: return calendar.timegm(time.strptime(p["at"], "%Y-%m-%d %H:%M"))
        except Exception: pass
    return int(p.get("ft") or int(p["t"]) + H)

def _bounded(fn, secs, *a):
    """run fn(*a) but give up after `secs` seconds (the thread is abandoned; a download that hangs must never hold the run)"""
    box = []
    def go():
        try: box.append(fn(*a))
        except Exception: box.append(None)
    th = threading.Thread(target=go, daemon=True); th.start(); th.join(max(0.5, secs))
    return box[0] if box else None

def _fetcher():
    global fetch_1m
    if fetch_1m is None:
        from .blitz import fetch_1m as f; fetch_1m = f
    return fetch_1m

# ───────────────────────────── the panel row ─────────────────────────────
def panel_row(J, coin, t):
    """EVERY column of the coin's panel row at the signal hour (raw and p_* ranks, events, witnesses ...; only the future outcome labels L_/S_ are left out),
    NaN/inf = None. None when that hour is not in the panel."""
    P = getattr(J, "P", None)
    if P is None: return None
    idx = np.flatnonzero((np.asarray(J.coin) == coin) & (np.asarray(J.t) == int(t)))
    if not len(idx): return None
    r = P.iloc[int(idx[0])]; out = {}
    for c, v in r.items():
        c = str(c)
        if c.startswith(("L_", "S_")) or c in ("coin", "t"): continue
        out[c] = v if isinstance(v, str) else _f(v)
    return out

# ───────────────────────────── market context at the entry moment ─────────────────────────────
def _liq(coin, te, ctx):
    lo = te - 3 * H
    d5 = _pq("rec5m_liq.parquet", ["coin", "t", "liqL", "liqS"], [("t", ">=", lo), ("t", "<=", te)])
    out = {}
    if d5 is not None:
        c = d5[d5.coin == coin]
        out["coin5m"] = [[int(r.t), _f(r.liqL, 5), _f(r.liqS, 5)] for r in c.itertuples()][-40:]
        for hrs in (1, 3):
            w = c[c.t > te - hrs * H]; out[f"coin{hrs}h"] = {"long": _f(w.liqL.sum(), 5), "short": _f(w.liqS.sum(), 5)}
            m = d5[d5.t > te - hrs * H]; out[f"market{hrs}h"] = {"long": _f(m.liqL.sum(), 5), "short": _f(m.liqS.sum(), 5), "coins": int(m.coin.nunique())}
        tot = d5.assign(x=d5.liqL.fillna(0) + d5.liqS.fillna(0)).groupby("coin").x.sum().sort_values(ascending=False).head(3)
        out["marketTop3h"] = {k: _f(v, 5) for k, v in tot.items()}
        out["market30m"] = [_f(d5[(d5.t > lo + i * 1800) & (d5.t <= lo + (i + 1) * 1800)][["liqL", "liqS"]].fillna(0).sum().sum(), 5) for i in range(6)]
    dh = _pq("rec_liq.parquet", ["coin", "t", "liqL", "liqS", "liqN"], [("coin", "==", coin), ("t", ">=", te - 6 * H), ("t", "<=", te)])
    if dh is not None: out["coinHourly"] = [[int(r.t), _f(r.liqL, 5), _f(r.liqS, 5), _f(r.liqN, 5)] for r in dh.itertuples()][-8:]
    ctx["liquidations"] = out or None

def _book(coin, te, ctx):
    out = {}
    b = _pq("rec5m_book.parquet", ["coin", "t", "imb"], [("coin", "==", coin), ("t", ">=", te - 3600), ("t", "<=", te)])
    if b is not None:
        b = b.sort_values("t"); out["imb5m"] = [[int(r.t), _f(r.imb, 4)] for r in b.itertuples()][-12:]; out["imbLatest"] = _f(b.imb.iloc[-1], 4); out["imbAt"] = int(b.t.iloc[-1])
    d = _pq("rec_depth.parquet", None, [("coin", "==", coin), ("t", "<=", te), ("t", ">=", te - 6 * H)])
    if d is not None:
        r = d.sort_values("t").iloc[-1]; out["hourly"] = {"t": int(r["t"]), **{str(k): _f(v, 5) for k, v in r.items() if k not in ("coin", "t", "h")}}
    ctx["book"] = out or None

def _funding(coin, te, ctx):
    out = {}
    f = _pq("rec_funding.parquet", ["coin", "t", "fr", "prem"], [("t", "<=", te), ("t", ">=", te - 6 * H)])
    if f is not None:
        last = f[f.t == f.t.max()]; c = last[last.coin == coin]
        out["binanceHourT"] = int(f.t.max()); out["marketMedianFr"] = _f(last.fr.median(), 5); out["marketMedianPremBp"] = _f(last.prem.median(), 5)
        if len(c):
            out["binanceFr"] = _f(c.fr.iloc[0], 5); out["binancePremBp"] = _f(c.prem.iloc[0], 5)
            out["frRankAmongCoins"] = _f((last.fr < c.fr.iloc[0]).mean(), 3)
    p = _pq("rec5m_prem.parquet", ["coin", "t", "prem"], [("coin", "==", coin), ("t", "<=", te), ("t", ">=", te - 1800)])
    if p is not None: p = p.sort_values("t"); out["prem5mBp"] = _f(p.prem.iloc[-1], 5); out["prem5mAt"] = int(p.t.iloc[-1])
    ctx["funding"] = out or None

def _events(coin, te, ctx):
    E = _pq("events.parquet", ["t", "kind", "name", "coin"])
    if E is None: ctx["events"] = None; return
    E["t"] = E.t.astype("int64"); out = {}
    def pick(df, key):
        nx = df[df.t > te].sort_values("t").head(1); pv = df[df.t <= te].sort_values("t").tail(1)
        if len(nx): out[key + "Next"] = {"kind": nx.kind.iloc[0], "name": str(nx.name.iloc[0]), "hours": round((int(nx.t.iloc[0]) - te) / H, 2)}
        if len(pv): out[key + "Prev"] = {"kind": pv.kind.iloc[0], "name": str(pv.name.iloc[0]), "hoursAgo": round((te - int(pv.t.iloc[0])) / H, 2)}
    pick(E[E.kind.isin(HIGH)], "market")
    pick(E[E.kind.isin(COIN_EV) & (E.coin == coin)], "coin")
    out["marketNext24h"] = sorted({str(k) for k in E[(E.t > te) & (E.t <= te + 24 * H)].kind})
    ctx["events"] = out or None

def _market(J, coin, t, ctx):
    t = int(t); m = np.asarray(J.t) == t; P = J.P; cc = np.asarray(J.coin)[m]
    def pct(x): return None if x is None or not math.isfinite(x) else round((math.exp(x) - 1) * 100, 3)
    def col(c): return P[c].values[m].astype(float) if c in P.columns else None
    b = {}
    for w in (1, 4, 24):
        v = col(f"r{w}")
        if v is None: continue
        i = np.flatnonzero(cc == "BTC"); b[f"btc{w}h"] = pct(float(v[i[0]])) if len(i) else None
        j = np.flatnonzero(cc == coin); b[f"coin{w}h"] = pct(float(v[j[0]])) if len(j) else None
        ok = np.isfinite(v); b[f"up{w}h"] = _f(float((v[ok] > 0).mean()), 3) if ok.any() else None
        if w == 4: b["median4hPct"] = pct(float(np.median(v[ok]))) if ok.any() else None; b["breadthCoins"] = int(ok.sum())
    ctx["btcAndBreadth"] = b
    sp = {}
    row = ctx.get("_row") or {}
    for c in ("basis", "basis24", "sshare", "sshare7", "stimb24", "timb1", "timb4", "timb24", "w_c_div24", "w_c_div72", "w_c_dz", "w_c_spot72", "w_c_perp72", "hlprem", "hlprem24", "hlfund24"):
        if c in row: sp[c] = row[c]
    ctx["spotVsFutures"] = sp or None

def _clock(t_sig, te):
    g = time.gmtime(int(te)); hr = g.tm_hour
    return {"hourUTC": hr, "dow": g.tm_wday, "session": "Asia" if hr < 7 else "London" if hr < 13 else "New York" if hr < 21 else "Late"}

def _squeeze(R):
    s = (R or {}).get("squeeze") or {}
    return {k: s.get(k) for k in ("at", "hour", "liqx", "share", "wave", "waves14d", "fed", "fundingMedian", "crowded", "why", "note") if k in s} or None

def context(J, R, coin, t, te, row=None):
    """everything around the trade at the entry moment te (recorder files are read up to te, so a late snapshot still sees the right minutes)"""
    ctx = {"_row": row or {}}; errs = []
    for name, fn, args in (("squeeze", lambda: ctx.__setitem__("squeeze", _squeeze(R)), ()), ("liquidations", _liq, (coin, te, ctx)), ("book", _book, (coin, te, ctx)),
                           ("funding", _funding, (coin, te, ctx)), ("events", _events, (coin, te, ctx)), ("market", _market, (J, coin, t, ctx))):
        try: fn(*args)
        except Exception as e: errs.append(f"{name}: {type(e).__name__}: {str(e)[:60]}")
    ctx.pop("_row", None); ctx["clock"] = _clock(t, te); ctx["regime"] = (R or {}).get("regimeNow")
    if errs: ctx["errors"] = errs
    return ctx

# ───────────────────────────── the Arbiter's view ─────────────────────────────
def _ledger_row(R, coin, side, t, deep=False):
    side = str(side).lower(); rows = list((R or {}).get("ledger") or [])
    for x in reversed(rows):
        if x.get("coin") == coin and x.get("side") == side and int(x.get("t", -1)) == int(t): return x
    if deep:
        try:
            for x in reversed(archive.read("ledger")):
                if x.get("coin") == coin and x.get("side") == side and int(x.get("t", -1)) == int(t): return x
        except Exception: pass
    return None

def arbiter_view(R, coin, side, t, p=None, deep=False):
    from . import voters as V, bbar as BB
    side_l = str(side).lower(); led = _ledger_row(R, coin, side_l, t, deep); out = {}
    fams = (p or {}).get("fams") or (led or {}).get("fams")
    out["fams"] = fams
    try:
        pu = V.pushes(fams, side_l, (R or {}).get("model"), (R or {}).get("damp")); out["pushes"] = pu; out["topVoter"] = V.top(pu)
    except Exception as e: out["pushesError"] = str(e)[:80]
    if led:
        out["ledger"] = {k: led.get(k) for k in ("prob", "be", "need", "grade", "base", "nfor", "nag", "reg", "unf", "rules", "stop", "px")}
        out["contestantOdds"] = led.get("cp")                       # champion, every contestant and witness: {"p": odds, "g": grade, ...}
    card = (p or {}).get("card")
    if card: out["card"] = {"for": card.get("for"), "against": card.get("against"), "similar": card.get("similar"), "rules": card.get("rules")}
    try: out["bbar"] = {"raiseOn": bool(BB.raise_on(R)), "state": ((R or {}).get("bbarChange") or {}).get("state")}
    except Exception: out["bbar"] = None
    out["btcRule"] = (R or {}).get("btcRule")
    return out

# ───────────────────────────── A. entry snapshot ─────────────────────────────
def entry_record(acct, pid, p, bl, J, R, now, backfill=False):
    """one 'tradesnap' record. p = the position (Blitz open/closed item or real position); bl = the Blitz position of the same id (for a real record)"""
    coin = p["coin"]; t = int(p["t"]) if "t" in p else int(pid.split("|")[1]); side = str(p["side"]).upper(); sd = _sd(side)
    te = _entry_time(acct, p); src = bl or p
    row = panel_row(J, coin, t)
    if row is None and (p.get("entryFeat") or (bl or {}).get("entryFeat")): row = dict((p.get("entryFeat") or bl["entryFeat"]).get("snap") or {}); rowNote = "panel hour missing: numbers from the entry record"
    else: rowNote = None if row is not None else "panel row not available"
    paper = _f(p.get("paperEntry") or (bl or {}).get("entry"), 8) if acct == "real" else _f(p.get("entry"), 8)
    rec = {"id": pid, "account": acct, "backfill": bool(backfill), "coin": coin, "side": side, "t": t, "tEntry": te, "entryUtc": _utc(te), "lateMin": round(max(0, now - te) / 60) if not backfill else None,
           "paperEntry": paper, "stop": _f(p.get("stop"), 8), "target": _f(p.get("target"), 8), "lev": p.get("lev"), "margin": _f(p.get("margin"), 6),
           "stopPct": _f(src.get("stopPct")), "tgtPct": _f(src.get("tgtPct")), "maxHoldH": src.get("maxHold"), "prob": _f(src.get("prob")), "be": _f(src.get("be")),
           "edge": _f((src.get("prob") or 0) - (src.get("be") or 0)) if src.get("prob") is not None and src.get("be") is not None else None, "grade": src.get("grade"),
           "nFor": len((src.get("card") or {}).get("for") or []) if src.get("card") else None, "nAgainst": len((src.get("card") or {}).get("against") or []) if src.get("card") else None,
           "regime": (R or {}).get("regimeNow") if not backfill else (((src.get("entryFeat") or {}).get("regime")) or None), "fillVia": src.get("fill") if acct == "blitz" else None,
           "notional": _f(src.get("notional"))}
    if acct == "real":
        fill = _f(p.get("fill"), 8); rec["fill"] = fill; rec["qty"] = _f(p.get("qty")); rec["adopted"] = bool(p.get("adopted"))
        rec["slipAdversePct"] = round(sd * (fill / paper - 1) * 100, 4) if fill and paper else None      # + = we paid worse than Blitz's decision price
        if p.get("error"): rec["error"] = str(p["error"])[:120]
    rec["panel"] = row; rec["panelNote"] = rowNote
    ctx = context(J, R, coin, t, te, row)
    if backfill: ctx["squeeze"] = None; ctx["regime"] = rec["regime"]; ctx["note"] = "backfill: squeeze guard / regime state at that hour was not saved"
    rec["ctx"] = ctx
    rec["arbiter"] = arbiter_view(R, coin, side, t, bl or p, deep=backfill)
    if backfill: rec["arbiter"]["bbar"] = None; rec["arbiter"]["btcRule"] = None
    return rec

def _done_set(R):
    s = {x for x in (R.get("tradesnapDone") or [])}
    try: s |= {f"{r['account']}|{r['id']}" for r in archive.read(K_ENTRY)}
    except Exception: pass
    return s

def _scan(R, now, with_closed_age=6 * H):
    """(account, pid, position, 'open'|'closed') for Blitz and the real account; closed ones only when they started recently (older ones are the backfill's)"""
    out = []; A = (((R.get("chal") or {}).get("blitz")) or {}).get("acct") or {}
    for p in A.get("open") or []:
        if "coin" in p and "t" in p: out.append(("blitz", pid_of(p), p, "open"))
    for p in (A.get("closed") or [])[-30:]:
        if "coin" in p and "t" in p and now - _entry_time("blitz", p) <= with_closed_age: out.append(("blitz", pid_of(p), p, "closed"))
    X = R.get("real") or {}
    for p in (X.get("pos") or {}).values():
        if p.get("coin") and p.get("pid"): out.append(("real", p["pid"], {**p, "t": int(p["pid"].split("|")[1])}, "open"))
    for p in (X.get("closed") or [])[-10:]:
        if p.get("coin") and p.get("pid"):
            q = {**p, "t": int(p["pid"].split("|")[1])}
            if now - _entry_time("real", q) <= with_closed_age: out.append(("real", p["pid"], q, "closed"))
    return out

def _blitz_index(R):
    A = (((R.get("chal") or {}).get("blitz")) or {}).get("acct") or {}
    return {pid_of(p): p for p in (A.get("closed") or [])[-60:] + (A.get("open") or []) if "coin" in p and "t" in p}

def _pend_add(R, pid, p, acct, rec, bf=False):
    """remember what the path and exit records need; one entry per trade id. A real trade with a known fill sets the timing and reference (the path is then
    measured from the real fill); otherwise the paper trade does"""
    P = R.setdefault("tradesnapPend", {}); q = P.get(pid)
    if q is None: q = P[pid] = {"coin": p["coin"], "sd": _sd(p["side"]), "t": int(rec["t"]), "path": False, "exit": False, "bl": False, "rl": False, "bf": bool(bf), "tries": 0, "xtries": 0}
    q["rl" if acct == "real" else "bl"] = True
    real_fill = acct == "real" and rec.get("fill")
    ref = rec["fill"] if real_fill else rec.get("paperEntry")
    if ref and not q["path"] and (real_fill or not q.get("ref")):
        q.update(te=int(rec["tEntry"]), ref=ref, basis="real" if real_fill else "paper", stop=rec.get("stop"), target=rec.get("target"))
    if len(P) > PEND_CAP:
        for k in sorted(P, key=lambda k: P[k]["t"])[:len(P) - PEND_CAP]: P.pop(k, None)

def stage_entries(R, J, now, st, deadline, log=print):
    done = _done_set(R); fresh = []; bl_idx = _blitz_index(R)
    for acct, pid, p, status in _scan(R, now):
        key = f"{acct}|{pid}"
        if key in done or time.time() > deadline: continue
        try:
            rec = entry_record(acct, pid, p, bl_idx.get(pid) if acct == "real" else None, J, R, now)
            archive.keep(K_ENTRY, [rec]); done.add(key); fresh.append(key); st["new"] += 1
            _pend_add(R, pid, p, acct, rec)
        except Exception as e: st["errors"].append(f"entry {key}: {type(e).__name__}: {str(e)[:80]}")
    R["tradesnapDone"] = (list(R.get("tradesnapDone") or []) + fresh)[-DONE_CAP:]

# ───────────────────────────── B. price path after the entry ─────────────────────────────
def _bars(coin, a, b, ref, fetch, secs):
    """1-minute bars [a, b) put on the reference price scale (the minute closing at `a`+60 is not needed: the bar closing at a is matched to ref when it exists)"""
    rows = _bounded(fetch, secs, coin, a - 60, b)
    if not rows: return None, False
    by = {r[0]: r for r in rows}; k = 1.0; scaled = False
    if (a - 60) in by and by[a - 60][4] > 0: k = ref / by[a - 60][4]; scaled = True
    return {t: (t, o * k, h * k, l * k, c * k) for t, (_, o, h, l, c) in by.items() if t >= a}, scaled

def path_stats(bars, E, sd, ref, n_min, stop=None, target=None):
    """moves (% in our favour: + = our way) at PATH_MINUTES, best / worst point and the minute they happened (1 = the first minute), first touch of stop / target"""
    out = {"moves": {}, "bars": 0}; best = (None, None); worst = (None, None); hit_s = hit_t = None
    for k in PATH_MINUTES:
        if k > n_min: continue
        b = bars.get(E + (k - 1) * MIN); out["moves"][f"m{k}"] = round(sd * (b[4] / ref - 1) * 100, 4) if b else None
    for i in range(n_min):
        b = bars.get(E + i * MIN)
        if not b: continue
        out["bars"] += 1; fav = sd * ((b[2] if sd > 0 else b[3]) / ref - 1) * 100; adv = sd * ((b[3] if sd > 0 else b[2]) / ref - 1) * 100
        if best[0] is None or fav > best[0]: best = (fav, i + 1)
        if worst[0] is None or adv < worst[0]: worst = (adv, i + 1)
        if hit_s is None and stop and ((sd > 0 and b[3] <= stop) or (sd < 0 and b[2] >= stop)): hit_s = i + 1
        if hit_t is None and target and ((sd > 0 and b[2] >= target) or (sd < 0 and b[3] <= target)): hit_t = i + 1
    out.update(maxFavPct=_f(best[0], 5), maxFavMin=best[1], maxAdvPct=_f(worst[0], 5), maxAdvMin=worst[1], stopTouchMin=hit_s, targetTouchMin=hit_t)
    return out

def _wait_see(mem, coin, t):
    """what the wait_see arm did with the same signal (it decides at minute 15 of the NEXT hour, so this is read in the path stage)"""
    arm = (((mem or {}).get("blitz") or {}).get("arms") or {}).get("wait_see") or {}
    for k in ("pending",):
        for x in arm.get(k) or []:
            if x.get("coin") == coin and int(x.get("t", -1)) == int(t): return {"state": "pending", "ref": x.get("ref")}
    for x in arm.get("skipped") or []:
        if x.get("coin") == coin and int(x.get("t", -1)) == int(t): return {"state": "skipped", "move15Pct": x.get("move_pct"), "moves": x.get("moves")}
    for x in (arm.get("open") or []) + (arm.get("closed") or []):
        if x.get("coin") == coin and int(x.get("t", x.get("t_in", -1))) == int(t):
            return {"state": "entered" if "pnl" not in x else "entered and closed", "move15Pct": x.get("move15") if "move15" in x else x.get("move15_pct"), "moves": x.get("moves"),
                    **({"pnl": x.get("pnl"), "why": x.get("why")} if "pnl" in x else {})}
    return None

def _real_fill(R, pid):
    X = R.get("real") or {}
    for p in list((X.get("pos") or {}).values()) + list(X.get("closed") or []):
        if p.get("pid") == pid: return _f(p.get("fill"), 8)
    return None

def stage_paths(R, mem, now, st, deadline, state):
    fetch = _fetcher()
    for pid, q in sorted(R.get("tradesnapPend", {}).items(), key=lambda kv: kv[1]["t"]):
        if q["path"] or not q.get("ref") or not q.get("te"): continue
        E = int(q["te"]) // MIN * MIN
        if now < E + H + 2 * MIN: continue                                                           # 60 full minutes are not in yet
        left = deadline - time.time()
        if left < 3 or state["fetch"] >= MAX_FETCH: break
        state["fetch"] += 1; q["tries"] = q.get("tries", 0) + 1
        bars, scaled = _bars(q["coin"], E, E + H, q["ref"], fetch, min(FETCH_TIMEOUT, left - 1))
        if not bars:
            if q["tries"] < 4: continue                                                              # tried again next run
            rec = {"id": pid, "coin": q["coin"], "t": q["t"], "basis": q["basis"], "tEntry": q["te"], "backfill": q["bf"], "error": "no 1-minute prices available", "tries": q["tries"]}
        else:
            ps = path_stats(bars, E, q["sd"], q["ref"], 60, q.get("stop"), q.get("target"))
            rec = {"id": pid, "coin": q["coin"], "side": "LONG" if q["sd"] > 0 else "SHORT", "t": q["t"], "tEntry": q["te"], "basis": q["basis"], "ref": q["ref"], "backfill": q["bf"],
                   "scaledToRef": scaled, **ps, "waitSee": _wait_see(mem, q["coin"], q["t"]), "realFill": _real_fill(R, pid)}
        archive.keep(K_PATH, [rec]); q["path"] = True; st["path"] += 1

# ───────────────────────────── exit record ─────────────────────────────
def _closed_items(R):
    A = (((R.get("chal") or {}).get("blitz")) or {}).get("acct") or {}
    bl = {pid_of(p): p for p in (A.get("closed") or []) if "coin" in p and "t" in p}
    try:
        for p in archive.read("blitz_trades")[-400:]: bl.setdefault(pid_of(p), p)
    except Exception: pass
    rl = {p["pid"]: p for p in ((R.get("real") or {}).get("closed") or []) if p.get("pid")}
    return bl, rl

def _paper_exit(p, te):
    return {"how": p.get("how"), "exit": _f(p.get("exit"), 8), "exitT": p.get("exitT"), "usd": p.get("usd"), "pct": p.get("pct"), "roe": p.get("roe"),
            "hours": round((int(p["exitT"]) - te) / H, 2) if p.get("exitT") else None, "mfePct": _f((p.get("mfe") or 0) * 100, 4), "maePct": _f((p.get("mae") or 0) * 100, 4)}

def _real_exit(p, te):
    try: ct = calendar.timegm(time.strptime(p["closedAt"], "%Y-%m-%d %H:%M"))
    except Exception: ct = None
    return {"how": p.get("how"), "exit": _f(p.get("exit"), 8), "usd": p.get("usd"), "fill": _f(p.get("fill"), 8), "closedAt": p.get("closedAt"), "closeT": ct, "hours": round((ct - te) / H, 2) if ct else None}

def stage_exits(R, now, st, deadline, state):
    fetch = _fetcher(); bl, rl = _closed_items(R); P = R.get("tradesnapPend", {})
    for pid, q in sorted(P.items(), key=lambda kv: kv[1]["t"]):
        if q["exit"] or not q.get("te"): continue
        pb, pr = bl.get(pid), rl.get(pid)
        if not (pb or pr): continue
        if (q["bl"] and not pb) or (q["rl"] and not pr):                                            # one account closed, the other is still open: wait up to 3 h, then record what exists
            first = min(x for x in ((pb or {}).get("exitT"), _real_exit(pr, q["te"])["closeT"] if pr else None) if x) if any(((pb or {}).get("exitT"), _real_exit(pr, q["te"])["closeT"] if pr else None)) else now
            if now - first < 3 * H: continue
        te = int(q["te"]); rec = {"id": pid, "coin": q["coin"], "side": "LONG" if q["sd"] > 0 else "SHORT", "t": q["t"], "tEntry": te, "backfill": q["bf"]}
        if pb is not None: rec["paper"] = _paper_exit(pb, te)
        if pr is not None: rec["real"] = _real_exit(pr, te)
        end = (rec.get("real") or {}).get("closeT") or (rec.get("paper") or {}).get("exitT") or now
        rec["hoursHeld"] = round((int(end) - te) / H, 2)
        left = deadline - time.time()
        if left > 4 and state["fetch"] < MAX_FETCH and q.get("ref"):                                 # best / worst point of the whole hold, minute by minute (up to 1000 minutes)
            E = te // MIN * MIN; n = int(min(1000, max(1, (int(end) - E) // MIN))); state["fetch"] += 1
            bars, scaled = _bars(q["coin"], E, E + n * MIN, q["ref"], fetch, min(FETCH_TIMEOUT, left - 1))
            if bars:
                ps = path_stats(bars, E, q["sd"], q["ref"], n); rec["hold"] = {k: ps[k] for k in ("maxFavPct", "maxFavMin", "maxAdvPct", "maxAdvMin", "bars")}; rec["hold"].update(minutes=n, truncated=(int(end) - E) // MIN > 1000, scaledToRef=scaled)
            else:
                q["xtries"] = q.get("xtries", 0) + 1
                if q["xtries"] < 3: continue
                rec["hold"] = None
        elif left <= 4 or state["fetch"] >= MAX_FETCH:
            if q.get("xtries", 0) < 3: q["xtries"] = q.get("xtries", 0) + 1; continue                # no time this run: next run
        archive.keep(K_EXIT, [rec]); q["exit"] = True; st["exit"] += 1
    for pid in [k for k, q in P.items() if q["path"] and q["exit"]]: P.pop(pid, None)

# ───────────────────────────── D. backfill ─────────────────────────────
def stage_backfill(R, J, now, st, deadline):
    bf = R.setdefault("tradesnapBackfill", {})
    if bf.get("done"): return
    t_from = calendar.timegm(time.strptime(BACKFILL_FROM, "%Y-%m-%d"))
    done = _done_set(R); fresh = []; cand = []
    A = (((R.get("chal") or {}).get("blitz")) or {}).get("acct") or {}; seen = set()
    blitz = list(A.get("closed") or [])
    try: blitz = archive.read("blitz_trades") + blitz
    except Exception: pass
    for p in blitz:
        if "coin" in p and "t" in p and int(p["t"]) >= t_from and pid_of(p) not in seen: seen.add(pid_of(p)); cand.append(("blitz", pid_of(p), p))
    for p in (R.get("real") or {}).get("closed") or []:
        if p.get("coin") and p.get("pid") and int(p["pid"].split("|")[1]) >= t_from: cand.append(("real", p["pid"], {**p, "t": int(p["pid"].split("|")[1])}))
    todo = [c for c in cand if f"{c[0]}|{c[1]}" not in done]
    bl_idx = {pid_of(p): p for p in blitz if "coin" in p and "t" in p}
    n = 0
    for acct, pid, p in sorted(todo, key=lambda c: c[2]["t"]):
        if time.time() > deadline - 2: break
        try:
            rec = entry_record(acct, pid, p, bl_idx.get(pid) if acct == "real" else None, J, R, now, backfill=True)
            # what the saved trade list still knows, when the paper trade is gone from the lists, comes from the closed item itself
            archive.keep(K_ENTRY, [rec]); done.add(f"{acct}|{pid}"); fresh.append(f"{acct}|{pid}"); n += 1
            _pend_add(R, pid, p, acct, rec, bf=True)
        except Exception as e: st["errors"].append(f"backfill {acct}|{pid}: {type(e).__name__}: {str(e)[:80]}")
    st["backfill"] += n; R["tradesnapDone"] = (list(R.get("tradesnapDone") or []) + fresh)[-DONE_CAP:]
    left = [c for c in todo if f"{c[0]}|{c[1]}" not in done]
    bf["n"] = int(bf.get("n", 0)) + n
    if not left: bf["done"] = True; bf["at"] = _utc(now)

# ───────────────────────────── the one call from run.py ─────────────────────────────
def run(mem, J, log=print, now=None, budget=BUDGET_S):
    """record-only; never raises. Returns the small status dict (also kept in R['tradesnap'])"""
    t0 = time.time(); now = int(now or time.time()); deadline = t0 + budget
    st = {"at": _utc(now), "new": 0, "path": 0, "exit": 0, "backfill": 0, "errors": []}
    try:
        R = mem.setdefault("referee", {}); state = {"fetch": 0}
        for name, fn in (("entries", lambda: stage_entries(R, J, now, st, deadline)), ("backfill", lambda: stage_backfill(R, J, now, st, deadline)),
                         ("paths", lambda: stage_paths(R, mem, now, st, deadline, state)), ("exits", lambda: stage_exits(R, now, st, deadline, state))):
            try: fn()
            except Exception as e: st["errors"].append(f"{name}: {type(e).__name__}: {str(e)[:100]}")
        st["secs"] = round(time.time() - t0, 1); st["pending"] = len(R.get("tradesnapPend") or {}); st["errors"] = st["errors"][:6]; R["tradesnap"] = st
        if st["new"] or st["path"] or st["exit"] or st["backfill"] or st["errors"]: log(f"trade snapshots: {st['new']} new, {st['backfill']} backfilled, {st['path']} path, {st['exit']} exit, {len(st['errors'])} problem(s), {st['secs']} s")
    except Exception as e:
        st["errors"].append(f"{type(e).__name__}: {str(e)[:100]}")
    return st

# ───────────────────────────── C. health check ─────────────────────────────
def audit(R, now=None, hours=48):
    """what is missing: entries of the last `hours` h without a snapshot; trades closed > 2 h ago without their path or exit record"""
    now = int(now or time.time()); R = R or {}
    ent = set(); pth = set(); ext = set()
    for kind, s, f in ((K_ENTRY, ent, lambda r: f"{r['account']}|{r['id']}"), (K_PATH, pth, lambda r: r["id"]), (K_EXIT, ext, lambda r: r["id"])):
        try: s.update(f(r) for r in archive.read(kind))
        except Exception: pass
    miss_e, miss_p, miss_x = [], [], []
    for acct, pid, p, status in _scan(R, now, with_closed_age=hours * H):
        te = _entry_time(acct, p)
        if now - te > hours * H: continue
        if f"{acct}|{pid}" not in ent: miss_e.append(f"{acct}|{pid}")
    bl, rl = _closed_items(R)
    for pid, p in bl.items():
        ct = p.get("exitT"); te = _entry_time("blitz", p)
        if ct and now - ct > 2 * H and now - te <= hours * H:
            if pid not in pth: miss_p.append(pid)
            if pid not in ext: miss_x.append(pid)
    for pid, p in rl.items():
        ct = _real_exit(p, 0)["closeT"]; te = _entry_time("real", {**p, "t": int(pid.split("|")[1])})
        if ct and now - ct > 2 * H and now - te <= hours * H:
            if pid not in pth and pid not in miss_p: miss_p.append(pid)
            if pid not in ext and pid not in miss_x: miss_x.append(pid)
    return {"missingEntry": miss_e, "missingPath": miss_p, "missingExit": miss_x}

# ───────────────────────────── reading it back (Dec 21 session) ─────────────────────────────
def load(flat=True):
    """one table: a row per (trade id, account); entry fields, then path_* and exit_* columns. rm.tradesnap.load() -> DataFrame
    flat=True spreads the nested parts into columns: panel.<column>, ctx.<...>, arbiter.<...>"""
    E = pd.json_normalize(archive.read(K_ENTRY), sep=".") if flat else pd.DataFrame(archive.read(K_ENTRY))
    if not len(E): return E
    def part(kind, pre):
        rows = archive.read(kind)
        if not rows: return None
        D = pd.json_normalize(rows, sep=".") if flat else pd.DataFrame(rows)
        D = D.drop_duplicates("id", keep="last").set_index("id"); D.columns = [f"{pre}{c}" for c in D.columns]; return D
    for kind, pre in ((K_PATH, "path_"), (K_EXIT, "exit_")):
        D = part(kind, pre)
        if D is not None: E = E.join(D, on="id")
    return E
