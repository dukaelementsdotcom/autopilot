"""HEALTH REPORT: one downloadable file (docs/health.json) that says whether the machine is working properly, overnight included.
Every run adds a compact snapshot to a rolling history (last 96 runs = ~4 days), so a single download after a night away
shows: did every hourly run happen, how long each took, how much memory, how fresh the data was (archive and live, per coin),
whether the relay answered, whether the AI answered, what broke (if anything), and the state of every account.
Automatic checks turn all of that into OK / WARN / FAIL lines, so problems are obvious without reading logs."""
import os, json, time, resource, datetime as dt, numpy as np, pandas as pd
from . import config as C

H = 3600
CRITICAL = ("REAL account in control", "referee kill switch", "no live-data outages", "live data fresh", "live relay answers", "server guard",
            "fast lane runs", "run finishes in time")      # owner, Dec 10: only these can send an e-mail (money and trading); everything else is shown on the dashboard

def blitz_pulse(R, now=None):
    """Blitz's paper account over the last 30 days (its own record, also since the real copy began) and how long ago it last traded"""
    now = now or time.time(); a = ((R.get("chal") or {}).get("blitz") or {}).get("acct") or {}; cv = [x for x in a.get("curve") or [] if x and x[1]]; eq = a.get("equity") or a.get("cash")
    if not eq or not cv: return True, "no record yet"
    at = lambda t: ([x[1] for x in cv if x[0] <= t] or [cv[0][1]])[-1]; m30 = eq / at(now - 30 * 86400) - 1; top = max(x[1] for x in cv if x[0] > now - 30 * 86400) if any(x[0] > now - 30 * 86400 for x in cv) else eq; fall = 1 - eq / max(top, eq)
    ts = [x.get("ft") or x.get("t") or 0 for x in (a.get("closed") or []) + (a.get("open") or [])]; quiet = (now - max(ts)) / 86400 if ts else None
    bad = ([f"it is {100 * fall:.0f}% below its best of the last 30 days"] if fall > .4 else []) + ([f"no new trade for {quiet:.0f} days"] if quiet is not None and quiet > 3 else [])
    return not bad, ("; ".join(bad) + "; " if bad else "") + f"account ${eq:,.0f}, {100 * m30:+.0f}% in 30 days" + (f", last trade {quiet:.1f} days ago" if quiet is not None else "")

def _born_ts(at):
    from .calmtrend import _epoch
    return _epoch(at)

def _utc(t): return dt.datetime.utcfromtimestamp(int(t)).strftime("%Y-%m-%d %H:%M") if t else None

def _freshness(J):
    """newest archive hour and newest usable hour per coin, and how far behind 'now' each is"""
    import pyarrow.parquet as pq
    now = time.time(); out = {}
    newest = J.P.groupby("coin").t.max() if J is not None else {}
    for c in C.COINS:
        if c in C.DEAD: continue
        a = None; p = f"{C.DATA_DIR}/raw/{c}_k.parquet"
        try:
            if os.path.exists(p): a = int(pd.read_parquet(p, columns=["t"]).t.max())
        except Exception: a = None
        n = int(newest.get(c)) if c in getattr(newest, "index", []) else None
        out[c] = {"archive": _utc(a), "archiveLagH": round((now - a) / 3600, 1) if a else None,
                  "usable": _utc(n), "usableLagH": round((now - n) / 3600, 1) if n else None}
    return out

def planned_pause(X, age, ran):
    """the real copy did not run for `age` minutes: only because this hourly run (`ran` minutes long) was working, and is every open trade protected on Binance without us?"""
    return age <= 75 and age <= ran + 10 and all(p.get("stopRef") and p.get("tgtRef") and (not p.get("tEnd") or (p.get("timer") or {}).get("armed")) for p in (X.get("pos") or {}).values())

def write(mem, J, timings, problems, live, t0, log=print):
    now = time.time(); rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6      # GB (Linux reports kB)
    fresh = {}
    try: fresh = _freshness(J)
    except Exception as e: problems = problems + [f"health: freshness failed {e}"]
    lags = [v["usableLagH"] for v in fresh.values() if v.get("usableLagH") is not None]
    alags = [v["archiveLagH"] for v in fresh.values() if v.get("archiveLagH") is not None]
    R = mem.get("referee") or {}; RA = __import__("rm.lanes", fromlist=["arbiter_acct"]).arbiter_acct(R) or {}; RM = R.get("model") or {}
    def acct(A):
        if not A: return None
        return {"cash": A.get("cash"), "equity": A.get("equity", A.get("cash")), "start": A.get("start"), "open": len(A.get("open", [])), "closed": len(A.get("closed", [])),
                "won": sum(1 for x in A.get("closed", []) if (x.get("usd") or 0) > 0), "openList": [{"coin": p.get("coin"), "side": p.get("side"), "entry": p.get("entry"), "mark": p.get("mark") or p.get("livePx"), "stop": p.get("stop") or p.get("sl"),
                                    "target": p.get("target") or p.get("tp"), "unreal": p.get("unreal"), "t": p.get("t")} for p in A.get("open", [])]}
    snap = {"at": dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M"), "secs": round(now - t0), "rssGB": round(rss, 2), "maxLagH": max(lags) if lags else None,
            "archLagH": max(alags) if alags else None, "relayCoins": (live or {}).get("coins"), "relayErr": len((live or {}).get("errors", {}) or {}),
            "problems": len(problems), "tested": (mem.get("runs") or [{}])[0].get("tested"), "referee": RA.get("equity", RA.get("cash")),
            "sha": (os.environ.get("GITHUB_SHA") or "")[:7], "runId": os.environ.get("GITHUB_RUN_ID")}
    hist = mem.setdefault("healthHist", []); hist.insert(0, snap); del hist[96:]
    # ── automatic checks ──
    checks = []
    def chk(name, ok, warn=None, detail=""):
        checks.append({"check": name, "status": "OK" if ok else ("WARN" if warn else "FAIL"), "detail": detail})
    gaps = []
    for a, b in zip(hist, hist[1:]):
        try:
            g = (dt.datetime.strptime(a["at"], "%Y-%m-%d %H:%M") - dt.datetime.strptime(b["at"], "%Y-%m-%d %H:%M")).total_seconds() / 3600
            recent = (dt.datetime.utcnow() - dt.datetime.strptime(a["at"], "%Y-%m-%d %H:%M")).total_seconds() < 48 * 3600   # a healed gap counts for 48h, then drops off
            if g > 1.6 and recent: gaps.append(f"{b['at']} → {a['at']} ({g:.1f}h)")
        except Exception: pass
    healed_runs = True                                      # Dec 9: the last 6 runs came hourly = the gap is history (the fast lane now restarts a missed hour)
    for a, b in zip(hist[:6], hist[1:6]):
        try:
            if (dt.datetime.strptime(a["at"], "%Y-%m-%d %H:%M") - dt.datetime.strptime(b["at"], "%Y-%m-%d %H:%M")).total_seconds() / 3600 > 1.6: healed_runs = False
        except Exception: pass
    healed_runs = healed_runs and len(hist) >= 6
    chk("hourly runs happen", not gaps or healed_runs, warn=len(gaps) <= 2,
        detail=(("missed hours (last 48h): " + "; ".join(gaps[:8])) + ("; healed: the last 6 runs came every hour" if healed_runs else "")) if gaps else f"{len(hist)} runs on record, no gaps in the last 48h")
    outs = [h["at"] for h in hist[:24] if (h.get("maxLagH") or 0) > 3]
    fresh_now = not any((h.get("maxLagH") or 0) > 3 for h in hist[:6])         # Dec 9: an outage that healed 6+ runs ago is history (warning), not a live failure
    chk("no live-data outages (last 24 runs)", not outs or fresh_now, warn=len(outs) <= 2,
        detail=(f"{len(outs)} runs without fresh live data: {', '.join(outs[-1:] + outs[:1])} … (no new trades are made on stale data)" + ("; healed: the last 6 runs all had fresh data" if fresh_now else "")) if outs else "live data arrived every run")
    chk("run finishes in time", snap["secs"] < 50 * 60, warn=snap["secs"] < 70 * 60, detail=f"this run {snap['secs']/60:.1f} min (limit 100)")
    chk("memory", rss < 10, warn=rss < 13, detail=f"peak {rss:.1f} GB of ~16 GB")
    chk("live data fresh", lags and max(lags) <= 2.5, warn=lags and max(lags) <= 6,
        detail=f"newest usable hour is {min(lags) if lags else '?'}–{max(lags) if lags else '?'} h old; stale coins: " + (", ".join(c for c, v in fresh.items() if (v.get('usableLagH') or 99) > 2.5) or "none"))
    chk("archive keeps arriving", alags and np.median(alags) <= 60, warn=alags and np.median(alags) <= 96, detail=f"median archive lag {np.median(alags) if alags else '?'} h (Binance publishes daily, ~1 day late is normal)")
    chk("live relay answers (own server, then Render, Vercel)", (live or {}).get("coins", 0) >= 40, warn=(live or {}).get("coins", 0) > 0,
        detail=f"{(live or {}).get('coins', 0)} coins, {snap['relayErr']} errors, via {(live or {}).get('via')}")
    # every measurement must exist NOW as often as it did in the past week (a silent gap would blind the referee)
    gaps_live = []
    if J is not None:
        try:
            P = J.P; tn = int(P.t.max()); wk = P[(P.t > tn - 7 * 86400) & (P.t < tn - 6 * H)]; nw = P[P.t == tn]
            for col in [c for c in P.columns if c.startswith("p_") or c.startswith("x_")]:
                past = float(wk[col].notna().mean()); now_ = float(nw[col].notna().mean())
                if past > 0.5 and now_ < past - 0.4: gaps_live.append(f"{col} {now_:.0%} now vs {past:.0%} last week")
        except Exception as e: gaps_live.append(f"check failed: {e}")
    chk("all measurements available live", not gaps_live, warn=len(gaps_live) <= 3, detail="; ".join(gaps_live[:10]) or "every measurement present at the newest hour")
    md = mem.get("moreData") or {}
    sl = (md.get("spotLive") or {}); hl = (md.get("hl") or {})
    chk("spot data (real money vs leverage)", sl.get("ok", 0) >= 35 and "error" not in (md.get("spot") or {}), warn=sl.get("ok", 0) > 0,
        detail=f"live spot {sl.get('ok', 0)} coins (not on spot: {', '.join(sl.get('missing', [])[:8]) or 'none'}); archive {json.dumps(md.get('spot'))[:120]}")
    chk("Hyperliquid data", "error" not in hl and hl.get("coins", 0) > 20, warn=True, detail=json.dumps(hl)[:160])
    co = mem.get("collect") or {}
    for nm in ("recorder", "macro", "onchain", "whales", "news", "compass"):
        x = co.get(nm) or {}
        if nm == "recorder":
            stt = x.get("status") or {}
            chk("own-server recorder (order book, funding, liquidations)", "error" not in x and stt.get("ws") == "connected" and (stt.get("writes") or {}).get("depth", 0) > 0,
                warn=True, detail=json.dumps({k: x.get(k) for k in ("depth", "funding", "liq", "error")} | {"ws": stt.get("ws"), "writes": stt.get("writes"), "lastError": stt.get("lastError")})[:300])
            sy = stt.get("sys") or {}
            if sy:
                chk("own server resources (disk, memory, CPU)", (sy.get("diskFreeGB") or 0) > 3 and (sy.get("memFreeMB") or 0) > 150 and (sy.get("load15") or 0) < 1.0,
                    warn=(sy.get("diskFreeGB") or 0) > 1 and (sy.get("memFreeMB") or 0) > 60,
                    detail=f"disk free {sy.get('diskFreeGB')} GB, recordings {sy.get('recMB')} MB (old days compressed, kept {sy.get('keepDays')} days, oldest auto-deleted if space runs low), "
                           f"memory free {sy.get('memFreeMB')}/{sy.get('memTotalMB')} MB, load {sy.get('load15')} on {sy.get('cpus')} CPUs")
        else:
            chk(f"collector: {nm}", "error" not in x, warn=True, detail=json.dumps(x)[:200])
    try:                                                    # owner, Dec 8: stablecoin supply (DefiLlama, keyless: FAIL if it stops) and mints / burns (keys optional: WARN only)
        sx = (co.get("stables") or {}); dpath = f"{C.STATE_DIR}/collect/stables_daily.parquet"; mpath = f"{C.STATE_DIR}/collect/stables_mints.parquet"
        dn = pd.read_parquet(dpath, columns=["t"]).t.max() if os.path.exists(dpath) else None; dage = (now - dn) / 86400 if dn else None
        chk("stablecoin supply table fresh (DefiLlama)", dage is not None and dage < 3, warn=False,
            detail=f"newest day {dage:.1f} days old; last run {json.dumps(sx.get('daily'))[:150]}" if dage is not None else f"stables_daily.parquet missing; {json.dumps(sx.get('daily'))[:150]}")
        tron_note = (((sx.get("mints") or {}).get("tron") or {}).get("note") or "")          # Dec 13: "Tron rate-limited, resumes next run; a Tronscan key (TRONSCAN_KEY secret) or a free TronGrid key (TRONGRID_KEY secret) removes the limit"
        if not os.environ.get("ETHERSCAN_KEY"): chk("stablecoin mints / burns (Etherscan, TronGrid)", False, warn=True, detail=(tron_note + ". " if tron_note else "") + "ETHERSCAN_KEY not set: Ethereum mints/burns not collected (optional; see docs_audit/STABLECOINS.md)")
        else:
            mt = pd.read_parquet(mpath, columns=["t"]).t.max() if os.path.exists(mpath) else None
            cov = [v.get("covered", 0) for v in (json.load(open(f"{C.STATE_DIR}/collect/stables_meta.json")).get("streams") or {}).values()] if os.path.exists(f"{C.STATE_DIR}/collect/stables_meta.json") else []
            lag = (now - min(cov)) / 3600 if cov else None
            chk("stablecoin mints / burns (Etherscan, TronGrid)", lag is not None and lag < 6, warn=True, detail=(tron_note + ". " if tron_note else "") + (f"covered up to {lag:.1f} h ago; last run {json.dumps(sx.get('mints'))[:200]}" if lag is not None else f"no coverage yet; {json.dumps(sx.get('mints'))[:200]}"))
    except Exception as e: chk("stablecoin supply table fresh (DefiLlama)", False, warn=True, detail=str(e)[:150])
    try:                                                    # the AI market brief must not silently go stale again
        from . import compass; b = compass.latest_brief() or {}; ag = (time.time() - b.get("t", 0)) / 3600
        chk("AI market brief is fresh", ag < 8, warn=True, detail=f"last written {ag:.1f}h ago (refreshed every 3h from the newest headlines)")
    except Exception: pass
    # saved memory must stay below GitHub's 100 MB per-file limit (a bigger file could not be saved at all); owner, Dec 8: warn at 80 MB, shown on the Overview
    try:
        sizes = {f: os.path.getsize(os.path.join(dp, f)) / 1e6 for dp, _, fs in os.walk(C.STATE_DIR) for f in fs}
        big = max(sizes.items(), key=lambda kv: kv[1]) if sizes else ("-", 0); tot = sum(sizes.values())
        from . import archive
        chk("saved memory size", big[1] < 80 and tot < 800, warn=big[1] < 95, detail=f"total {tot:.1f} MB, largest file {big[0]} {big[1]:.1f} MB (GitHub limit 100 MB per file); permanent archive {archive.sizes()}")
    except Exception as e: chk("saved memory size", False, warn=True, detail=str(e))
    cs = (mem.get("referee") or {}).get("costs") or {}           # owner, Dec 8: is the cost every exam assumes still realistic?
    if cs.get("assumed"):
        chk("trading cost assumption realistic", not cs.get("warn"), warn=True,
            detail=f"assumed {cs['assumed']:.2%} per round trip; measured {cs.get('measuredFills', 0)} demo fills (median entry slippage {cs.get('medianEntrySlipPct')}%), blended estimate {cs.get('estimate', 0):.2%}" + (" -- reality is clearly worse: raise config.FEE" if cs.get("warn") else ""))
    cal = (mem.get("referee") or {}).get("calibration") or {}
    chk("calibration ledger", cal.get("recorded", 0) > 0, warn=True, detail=f"{cal.get('recorded', 0)} candidates recorded, {cal.get('scored', 0)} scored")
    try:                                                   # the new evidence must keep arriving, or its challengers judge on stale data
        lagd = {}
        for nm, f, mx in (("macro", "macro.parquet", 5), ("on-chain", "onchain.parquet", 4)):
            t_ = pd.read_parquet(f"{C.DATA_DIR}/raw/{f}", columns=["t"]).t.max(); lagd[nm] = round((now - t_) / 86400, 1)
        wn = [c for c in (J.P.columns if J is not None else []) if c.startswith("w_")]
        wnow = float(J.P.loc[J.P.t == J.P.t.max(), wn].notna().mean().mean()) if wn else 0
        chk("new evidence keeps arriving (macro, on-chain, sectors, shocks)", lagd.get("macro", 99) <= 5 and lagd.get("on-chain", 99) <= 4 and wnow >= 0.7, warn=True,
            detail=f"newest macro day {lagd.get('macro')} days ago (weekends have no stock data), on-chain {lagd.get('on-chain')} days ago; {wnow:.0%} of witness measurements present at the newest hour")
    except Exception as e: chk("new evidence keeps arriving (macro, on-chain, sectors, shocks)", False, warn=True, detail=str(e)[:150])
    # the irreplaceable recordings (they cannot be downloaded again later): are they complete hour by hour, and still arriving?
    NM = "irreplaceable recordings complete (order book, funding, liquidations, whales)"
    try:
        import glob as _g
        nowt = time.time(); rep = []; bad = []
        for nm in ("rec_depth", "rec_funding", "rec_liq", "hl_whales"):
            fp = f"{C.STATE_DIR}/collect/{nm}.parquet"
            if not os.path.exists(fp): bad.append(f"{nm} missing"); continue
            t = pd.to_numeric(pd.read_parquet(fp, columns=["t"])["t"]); n = len(t); t = t / 1000 if t.max() > 1e11 else t
            hrs = set((t // H).astype(int)); last = max(hrs); lo = max(int(nowt // H) - 48, min(hrs))
            miss = [h for h in range(lo, last + 1) if h not in hrs]; age = (nowt - last * H) / H
            rep.append(f"{nm} {n:,} rows (newest {age:.1f} h old, {len(miss)} missing hours in the last 48 h)")
            if len(miss) > 2 or age > 3: bad.append(f"{nm}: {len(miss)} missing hours in the last 48 h, newest {age:.1f} h old")
        nf = len(_g.glob(f"{C.STATE_DIR}/collect/news/2*.jsonl.gz"))
        chk(NM, not bad, warn=True, detail=("; ".join(bad)) if bad else "; ".join(rep) + f"; {nf} daily news files kept")
    except Exception as e: chk(NM, False, warn=True, detail=str(e)[:150])
    try:                                                   # owner, Dec 9: the shock alarm (learning; changes nothing that trades)
        sh = mem.get("shocks") or {}; fr = sh.get("fresh") or {}; nowt = time.time()
        stale = [n for n in ("liq", "gap", "stable", "news") if not fr.get(n) or (nowt - fr[n]) / H > 4]
        chk("shock alarm records (learning only)", bool(sh.get("now")) and not stale, warn=True,
            detail=(f"{sh.get('episodes', 0)} alarm episodes on record; now {['quiet', 'watch', 'alarm', 'severe'][(sh.get('now') or {}).get('level', 0)]}"
                    + (f"; no fresh reading from: {', '.join(stale)} (stablecoin prices come from Kraken, news from the news collector)" if stale else "")) if sh.get("now") else (sh.get("status") or "not run yet"))
    except Exception as e: chk("shock alarm records (learning only)", False, warn=True, detail=str(e)[:150])
    gs = (mem.get("referee") or {}).get("guardSync") or {}
    chk("server guard (minute-by-minute watch)", "error" not in gs and "skipped" not in gs, warn=True, detail=f"watching {gs.get('watching')} open positions; last events: {json.dumps((mem.get('referee') or {}).get('guardApply'))[:120]}")
    chs = (mem.get("referee") or {}).get("chal") or {}; rj = (mem.get("referee") or {}).get("chalRejected") or {}; cst = (mem.get("referee") or {}).get("chalStats") or {}
    chk("challengers (upgrades under test)", len(chs) > 0, warn=True, detail=f"{len(chs)} being scored ({sum(1 for c in chs.values() if c.get('acct'))} with shadow accounts), "
        f"{cst.get('rows', 0)} scored candidates, not admitted: {', '.join(f'{k} ({v[:60]})' for k, v in rj.items()) or 'none'}; guard: {json.dumps((mem.get('referee') or {}).get('guardSync'))[:80]}")
    try:                                                   # owner, Dec 17: every Blitz / real entry is recorded with its context, price path and exit (rm/tradesnap.py)
        from . import tradesnap as TS
        au = TS.audit(R); n_ = {k: len(v) for k, v in au.items()}; ts_ = R.get("tradesnap") or {}
        chk("trade snapshots complete", not any(n_.values()), warn=True,
            detail=(f"missing: {n_['missingEntry']} entry snapshots, {n_['missingPath']} first-hour paths, {n_['missingExit']} exit records (last 48 h): " + ", ".join((au['missingEntry'] + au['missingPath'] + au['missingExit'])[:6])
                    if any(n_.values()) else "every Blitz / real entry of the last 48 h has its snapshot; every trade closed > 2 h ago has its path and exit record")
            + f"; last run: {ts_.get('new', 0)} new, {ts_.get('path', 0)} path, {ts_.get('exit', 0)} exit, {ts_.get('secs')} s, {len(R.get('tradesnapPend') or {})} waiting" + (f"; problems: {ts_['errors'][:2]}" if ts_.get('errors') else ""))
    except Exception as e: chk("trade snapshots complete", False, warn=True, detail=str(e)[:150])
    try:                                                                   # Dec 22: an approved change must not be forgotten
        from . import approved as AP
        w_ = [x for x in AP.waiting(mem.get("referee") or {}) if (x["days"] or 0) > 14]
        chk("approved changes are not forgotten", not w_, warn=True, detail="; ".join(f"{x['key']} approved {x['days']:.0f} days ago" for x in w_) or f"{len(AP.waiting(mem.get('referee') or {}))} waiting, none older than 14 days")
    except Exception as e: chk("approved changes are not forgotten", False, warn=True, detail=str(e)[:120])
    F_ = (mem.get("referee") or {}).get("fluid") or {}                      # the Arbiter's book must set its weights every day
    if F_.get("born"):
        late_ = (time.time() - (F_["day"] * 86400 if F_.get("day") else _born_ts(F_["born"]))) / 3600
        chk("the Arbiter's book is up to date", late_ < 36, warn=late_ < 60, detail=f"last weights {'day ' + time.strftime('%Y-%m-%d', time.gmtime(F_['day'] * 86400)) if F_.get('day') else 'not set yet, starts at the next 00:00 UTC'}")
    try:                                                   # Dec 23: the paper squeeze engine's own 5-minute lane
        from . import impulse_auto as IA
        ok_, d_ = IA.health(R); chk("squeeze engine (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("squeeze engine (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 24: the inventions' own 5-minute paper lane
        from . import inventions as IV
        ok_, d_ = IV.health(R); chk("inventions (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("inventions (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 25: "Surest First", its own 5-minute paper lane
        from . import sheriff as SF
        ok_, d_ = SF.health(R); chk("surest first (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("surest first (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 27: the draft, its own 5-minute paper lane
        from . import draft as DR
        ok_, d_ = DR.health(R); chk("the draft (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("the draft (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 29: the duels, their own 5-minute paper lane
        from . import pots as PT
        ok_, d_ = PT.health(R); chk("the duels (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("the duels (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 30: the minute order book, records only
        from . import bookmin as BM
        ok_, d_ = BM.health(R); chk("minute order book (records only)", ok_, warn=True, detail=d_)
    except Exception as e: chk("minute order book (records only)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 30: 8 frozen order-book rules, judged four times a day on finished new days
        from . import bookrules as BKR
        ok_, d_ = BKR.health(R); chk("book rules (paper, new minutes only)", ok_, warn=True, detail=d_)
    except Exception as e: chk("book rules (paper, new minutes only)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 30: the liquid twins of the draft and of the 5x run
        from . import liquid as LQ_, fivexl as FL_, netshield as NS_
        for nm_, md_ in (("the draft, liquid (5-minute paper lane)", LQ_), ("the 5x run, liquid (5-minute paper lane)", FL_), ("one shared shield (5-minute paper book)", NS_)): ok_, d_ = md_.health(R); chk(nm_, ok_, warn=True, detail=d_)
    except Exception as e: chk("the liquid lanes (5-minute paper lanes)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 28: the 5x run, its own 5-minute paper lane
        from . import fivex as FX
        ok_, d_ = FX.health(R); chk("the 5x run (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("the 5x run (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 27: the team, its own 5-minute paper lane
        from . import team as TM
        ok_, d_ = TM.health(R); chk("the team (5-minute paper lane)", ok_, warn=True, detail=d_)
    except Exception as e: chk("the team (5-minute paper lane)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 27: the learning record, its own 5-minute lane (record only)
        from . import situations as SR
        ok_, d_ = SR.health(R); chk("learning record (every signal's conditions)", ok_, warn=True, detail=d_)
    except Exception as e: chk("learning record (every signal's conditions)", False, warn=True, detail=str(e)[:150])
    try:                                                   # Dec 25 audit: every light was green while Blitz lost 75% in 16 days and stopped trading; this only reports, it changes nothing
        ok_, d_ = blitz_pulse(R); chk("Blitz is trading and not losing badly", ok_, warn=True, detail=d_)
    except Exception as e: chk("Blitz is trading and not losing badly", False, warn=True, detail=str(e)[:150])
    wx_ = (mem.get("referee") or {}).get("weather") or {}; w365 = ((wx_.get("score") or {}).get("24") or {}).get("365")           # Dec 23: the weather forecast must stay fresh and keep beating "the last week repeats"
    chk("weather forecast fresh and still useful", bool(wx_.get("at")) and time.time() - wx_["at"] < 6 * 3600 and (w365 or 0) > 5, warn=True, detail=f"made for {time.strftime('%Y-%m-%d %H:%M', time.gmtime(wx_['at']))} UTC; error {w365}% lower than 'last week repeats' over 12 months" if wx_.get("at") else "no forecast yet")
    chk("no broken parts", not problems, warn=len(problems) <= 2, detail="; ".join(problems[:6]) or "none")
    age = None
    try: age = (now - time.mktime(time.strptime(RM.get("trainedAt"), "%Y-%m-%d %H:%M"))) / 86400 if RM.get("trainedAt") else None
    except Exception: pass
    chk("referee brain trained and recent", age is not None and age < 9, warn=age is not None and age < 15, detail=f"trained {RM.get('trainedAt')} ({R.get('trainNote')})")
    chk("referee kill switch", not RA.get("paused"), detail=RA.get("paused") or "not triggered")
    X = R.get("real") or {}                                # owner, Dec 10: the real money is the first thing an alarm is for
    if X.get("mode"):
        bad, soft = [], []
        if X.get("error"): bad.append(f"problem ({X.get('errorAt')}): {X['error']}")
        if X.get("alarm"): bad.append(f"alarm: {X['alarm']}")
        if X.get("paused"): bad.append(f"paused: {X['paused']}")
        for s_, p_ in (X.get("pos") or {}).items():
            if p_.get("closing"): bad.append(f"{s_}: being closed because its stop could not be placed")
            elif not p_.get("opening") and not (p_.get("stopRef") and p_.get("tgtRef")): bad.append(f"{s_}: its stop or target is not on Binance")
            if p_.get("tEnd") and not (p_.get("timer") or {}).get("armed"): soft.append(f"{s_}: time limit closed by GitHub, not to the second ({(p_.get('timer') or {}).get('why') or 'not armed'})")
        if X.get("unknown"): bad.append(f"open on Binance but not managed by Volvox: {', '.join(X['unknown'])} (Dec 11: never again silent)")
        try: age_m = (dt.datetime.utcnow() - dt.datetime.strptime(X.get("at") or "", "%Y-%m-%d %H:%M")).total_seconds() / 60
        except Exception: age_m = None
        if age_m is not None and age_m > 20:                # Dec 28: the 5-minute lane leaves the real account alone while the hourly run works, so a long training run is a planned pause: a warning, but only while every open trade is fully protected without us
            if planned_pause(X, age_m, (time.time() - t0) / 60): soft.append(f"paused {age_m:.0f} min while this hourly run was training; every open trade kept its stop, target and time limit")
            else: bad.append(f"the real copy has not run for {age_m:.0f} minutes (it should run every 5)")
        chk("REAL account in control", not bad and not soft, warn=not bad, detail="; ".join(bad + soft) or f"${X.get('equity')}; {len(X.get('pos') or {})} open, all protected on Binance")
    try:                                                   # owner, Dec 13: every Approve / Decline must reach the code (rm/decisions.py)
      DD = (mem.get("referee") or {}).get("decisions")
      if isinstance(DD, dict):
        pr = DD.get("problems") or []
        stale = (time.time() - (__import__("calendar").timegm(time.strptime(DD.get("at") or "1970-01-01 00:00", "%Y-%m-%d %H:%M")))) > 2 * 3600
        chk("your decisions reach the code", not pr and not stale and str(DD.get("github")).startswith("checked"), warn=not pr, detail=("the watchdog has not run for 2 hours; " if stale else "") + "; ".join(p_["text"][:110] for p_ in pr[:3]) or f"{len(DD.get('list') or [])} decisions on record, all with a receipt or a waiting reason (GitHub: {DD.get('github')})")
    except Exception as e: chk("your decisions reach the code", False, warn=True, detail=f"check failed: {str(e)[:80]}")
    try:                                                   # owner, Dec 13: the page's claims vs what executed, once a day (rm/truth.py); WARN at most
      tc = mem.get("truthCheck")
      if isinstance(tc, dict):
        stale = (now - float(tc.get("t") or 0)) > 30 * 3600
        chk("dashboard tells the truth (daily check)", tc.get("status") == "OK" and not stale, warn=True,
            detail=(f"checked {tc.get('at')} UTC: " + ("; ".join(tc.get("mismatches") or []) or f"all {len(tc.get('checked') or [])} claims match what executed"))[:400]
                   + (" (older than 30 h: the daily check has not run)" if stale else ""))
    except Exception as e: chk("dashboard tells the truth (daily check)", False, warn=True, detail=f"could not read the last truth check: {str(e)[:120]}")
    ai = mem.get("aiStatus") or {}
    last_ok = bool(ai.get("last")) and ai["last"][-1].get("ok")          # one model failing is fine when the fallback model answered
    chk("AI (Groq) answers", not ai or ai.get("ok", True) or last_ok, warn=True, detail=json.dumps(ai)[:200] if ai else "no AI calls recorded this run")
    try:                                                   # the overseer: data promises, automatic parts, safe repairs
        from . import overseer; checks.extend(overseer.checks(mem, J, now))
    except Exception as e: chk("overseer", False, warn=True, detail=f"overseer failed: {str(e)[:150]}")
    worst = "FAIL" if any(c["status"] == "FAIL" for c in checks) else "WARN" if any(c["status"] == "WARN" for c in checks) else "OK"
    rep = {"what": "Research Machine health report. Download and send it to Claude to diagnose problems.", "generated": snap["at"] + " UTC", "overall": worst,
           "checks": checks, "thisRun": {**snap, "timings": timings, "problems": problems, "panelRows": int(len(J.P)) if J is not None else None,
                                         "coins": int(J.P.coin.nunique()) if J is not None else None, "valBar": C.VAL_T},
           "freshness": fresh, "live": live and {k: v for k, v in live.items() if k != "errors"}, "liveErrors": (live or {}).get("errors"),
           "referee": {"model": RM, "account": acct(RA), "paused": RA.get("paused"), "look": R.get("look"),
                       "calibration": R.get("calibration"), "collect": mem.get("collect"),
                       "scorecard": {"calls": len(R.get("shadow") or []), "scored": sum(1 for x in (R.get("shadow") or []) if x.get("y") is not None),
                                     "stats": R.get("shadowStats"), "callRate": R.get("callRateBySide"), "override": R.get("override"),
                                     "regimeOverride": R.get("regimeOverride"), "adapt": R.get("adapt"), "regimeNow": R.get("regimeNow")}, "trainings": R.get("trainings"), "lastDecisions": (RA.get("decisions") or [])[-10:]},
           "accounts": {"best": acct(mem.get("account"))},
           "challengers": {"champion": (R.get("champ") or {}).get("cfg"), "promotions": ((R.get("champ") or {}).get("history") or [])[-5:], "scores": R.get("chalScores"),
                           "stats": R.get("chalStats"), "rejected": R.get("chalRejected"), "witnesses": R.get("witnesses"), "shapeExam": R.get("shapeExam"),
                           "accounts": {n: {k: (c.get("acct") or {}).get(k) for k in ("equity", "cash")} | {"open": len((c.get("acct") or {}).get("open", [])), "closed": len((c.get("acct") or {}).get("closed", []))} for n, c in (R.get("chal") or {}).items() if c.get("acct")}},
           "review": R.get("review"), "auditLog": R.get("auditLog"), "integrity": {k: (R.get("obs") or {}).get(k) for k in ("judge", "risk", "learning", "regime", "arbiter", "bestRule", "haircut")},
           "research": {"totalTests": mem.get("total_tests"), "champions": sum(1 for t in mem.get("tests", {}).values() if t.get("status") == "champion"),
                        "lastRuns": [{k: r.get(k) for k in ("at", "secs", "tested", "counts", "problems", "dataEnd")} for r in (mem.get("runs") or [])[:24]]},
           "history": hist}
    os.makedirs(C.DOCS_DIR, exist_ok=True)
    json.dump(rep, open(f"{C.DOCS_DIR}/health.json.tmp", "w"), default=lambda o: o.item() if hasattr(o, "item") else str(o), indent=1)
    os.replace(f"{C.DOCS_DIR}/health.json.tmp", f"{C.DOCS_DIR}/health.json")
    hist[0]["overall"] = worst
    # for alerts, a past gap in the run history is not "something broken now" (it stays in that check's 24h window long after it healed)
    now_bad = [c for c in checks if c["status"] != "OK" and c["check"] != "hourly runs happen"]
    hist[0]["alertLevel"] = "FAIL" if any(c["status"] == "FAIL" for c in now_bad) else "WARN" if now_bad else "OK"
    from .overseer import API_CHECKS
    hist[0]["apiBad"] = sorted(c["check"] for c in checks if c["status"] != "OK" and c["check"].startswith(API_CHECKS))
    # owner, Dec 10: e-mails ONLY for what can cost money or stop trading (CRITICAL); research data checks stay on the dashboard
    hist[0]["critLevel"] = "FAIL" if any(c["status"] == "FAIL" and c["check"].startswith(CRITICAL) for c in now_bad) else "OK"
    real_bad = next((c for c in checks if c["check"] == "REAL account in control" and c["status"] == "FAIL"), None)
    try:      # an e-mail: the real account out of control (at once), a trading-critical check red 3 runs in a row, a trading-critical outside service failing for 6 runs, or the kill switch
        last = [h.get("critLevel", "OK") for h in hist[:12]]; why = None
        if real_bad: why = "the REAL account needs you: " + real_bad["detail"][:160]
        elif len(last) >= 3 and all(x == "FAIL" for x in last[:3]): why = "a trading-critical check has been red for 3 runs"
        else:
            stuck = {a_ for a_ in hist[0]["apiBad"] if a_.startswith(CRITICAL)}
            for h in hist[1:6]: stuck &= set(h.get("apiBad") or [])
            if len(hist) >= 6 and stuck: why = "a trading-critical outside service has been failing for 6 runs: " + ", ".join(sorted(stuck))
        if RA.get("killed") and not mem.get("killAlerted"): why = "the kill switch tripped: " + str(RA["killed"].get("reason")); mem["killAlerted"] = RA["killed"].get("at")
        if not RA.get("killed"): mem.pop("killAlerted", None)
        if why and mem.get("alertedFor") != why + snap["at"][:10]:          # at most one alert per reason per day
            mem["alertedFor"] = why + snap["at"][:10]
            msg = f"Volvox needs a look: {why}.\n" + "\n".join(f"{c['check']}: {c['status']} - {c['detail']}" for c in checks if c["status"] != "OK" and c["check"].startswith(CRITICAL))
            if os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"):
                import html as _h; from .report import _send; _send("⚠️ " + _h.escape(msg)[:3900], log)    # Telegram instead of a failed-run e-mail
            else: open("alert.txt", "w").write(msg)
    except Exception as e: log(f"alert check failed: {e}")
    try:
        from . import overseer; overseer.daily(mem, rep, log)
    except Exception as e: log(f"overseer daily report failed: {e}")
    mem["healthSummary"] = {"overall": worst, "checks": [[c["check"], c["status"], c["detail"]] for c in checks], "at": snap["at"]}
    log(f"health: {worst} ({sum(c['status']=='OK' for c in checks)}/{len(checks)} OK)")
    return rep
