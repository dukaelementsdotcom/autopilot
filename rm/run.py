"""One research day. Run by GitHub Actions every day (or by hand):  python -m rm.run"""
import os, json, time, random, datetime as dt
import numpy as np, pandas as pd
from . import witnesses, fulldata, config as C, collect, fetch, fetch_more, fetch_ext, features, ideas, report, account, referee, health
from .judge import Judge, hid, valid, family, describe
from .features import DESC

def load_env(path="secrets.env"):
    """local keys file (used when running on your own computer instead of GitHub)"""
    if not os.path.exists(path): return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip(): os.environ.setdefault(k.strip(), v.strip())

def due(mem, name, hours):
    """ration the free AI: each job runs at most every `hours` hours (Groq's free daily limits)"""
    clk = mem.setdefault("aiClock", {}); last = clk.get(name)
    if last and (time.time() - last) < hours * 3600 - 300: return False
    clk[name] = time.time(); return True

def now_iso(): return dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M")

SEEN_MAX = 1_000_000
FAM_MAX = 400_000                                        # research families remembered (~4 MB compressed)
def load_memory():
    p = f"{C.STATE_DIR}/memory.json"
    if os.path.exists(p):
        with open(p) as f: mem = json.load(f)
        sp = f"{C.STATE_DIR}/seen.txt.gz"
        if os.path.exists(sp):
            import gzip
            with gzip.open(sp, "rt") as f: mem["seen"] = f.read().split()
        mem.setdefault("seen", [])
        fp = f"{C.STATE_DIR}/families.json.gz"
        if "families" not in mem and os.path.exists(fp):
            import gzip
            with gzip.open(fp, "rt") as f: mem["families"] = json.load(f)
        mem.setdefault("families", {})
        return mem
    return {"version": 1, "born": now_iso(), "tests": {}, "seen": [], "families": {}, "cursor": 0, "runs": [], "lessons": [], "events": [], "ai": {}, "total_tests": 0}

def _plain(o):
    """Dec 11: a numpy number (float32 from a lab table) once made json.dump fail, so the whole hour's memory was NOT saved, including a
    real-money entry. Any number-like value is written as a plain number; anything else as text. Saving must never fail on one value."""
    try:
        import numpy as np
        if isinstance(o, np.generic): return o.item()
        if isinstance(o, np.ndarray): return o.tolist()
    except Exception: pass
    if isinstance(o, (set, tuple)): return list(o)
    return str(o)

def save_memory(mem):
    os.makedirs(C.STATE_DIR, exist_ok=True)
    import gzip
    seen = mem.pop("seen", [])[-SEEN_MAX:]
    fam = mem.pop("families", {})
    if len(fam) > FAM_MAX:                                   # bounded: the least-tried families that never worked are forgotten first
        keep = sorted(fam, key=lambda k: (fam[k]["ok"] > 0, fam[k]["n"], fam[k]["best"]), reverse=True)[:FAM_MAX]
        fam = {k: fam[k] for k in keep}
    try:
        with gzip.open(f"{C.STATE_DIR}/seen.txt.gz.tmp", "wt") as f: f.write("\n".join(seen))
        os.replace(f"{C.STATE_DIR}/seen.txt.gz.tmp", f"{C.STATE_DIR}/seen.txt.gz")
        with gzip.open(f"{C.STATE_DIR}/families.json.gz.tmp", "wt") as f: json.dump(fam, f, separators=(",", ":"))
        os.replace(f"{C.STATE_DIR}/families.json.gz.tmp", f"{C.STATE_DIR}/families.json.gz")
        tmp = f"{C.STATE_DIR}/memory.json.tmp"
        with open(tmp, "w") as f: json.dump(mem, f, separators=(",", ":"), default=_plain)
        os.replace(tmp, f"{C.STATE_DIR}/memory.json")
    finally: mem["seen"] = seen; mem["families"] = fam

def compact(mem):
    """keep knowledge, drop detail: old dead tests are folded into their family's counters (already counted) and removed"""
    T = mem["tests"]
    if len(T) <= C.KEEP_DETAILED_TESTS: return 0
    dead = sorted((k for k, v in T.items() if v["status"].startswith("dead")), key=lambda k: T[k]["at"])
    drop = dead[: len(T) - C.KEEP_DETAILED_TESTS]
    near = sorted((k for k, v in T.items() if v["status"] == "near"), key=lambda k: T[k]["at"])
    drop += near[: max(0, len(near) - 1500)]                 # old near-misses go too (their family keeps the count)
    for k in drop: T.pop(k, None)
    tw = sorted((k for k, v in T.items() if v["status"] == "twin"), key=lambda k: T[k]["at"])
    for k in tw[: max(0, len(tw) - 300)]: T.pop(k, None); drop.append(k)     # keep the newest 300 twins
    mem["seen"] = mem["seen"][-SEEN_MAX:]                     # fingerprints of every tested idea (never retested)
    return len(drop)

def dedupe(mem, J, log=print, limit=0.6):
    """near-copies of the same idea are merged: the best one stays champion, the others become its 'twin'"""
    from .account import _score
    champs = sorted(((_score(J, t)[0], k) for k, t in mem["tests"].items() if t["status"] == "champion"), reverse=True)
    kept = []; n = 0
    for sc, k in champs:
        t = mem["tests"][k]; fp = J.fingerprint(t["h"])
        twin = next((kk for kk, f in kept if len(fp & f) / max(1, min(len(fp), len(f))) > limit), None)
        if twin: t["status"] = "twin"; t["twinOf"] = mem["tests"][twin].get("no"); n += 1
        else: kept.append((k, fp))
    if n: log(f"   merged {n} near-duplicate champions into their best twin")
    return n

def record(mem, h, res, src, gen, why=""):
    k = hid(h); fam = family(h)
    rec = {"h": h, "text": describe(h, DESC), "src": src, "gen": gen, "at": now_iso(), **res}
    if why: rec["why"] = why
    mem["tests"][k] = rec; mem["seen"].append(k); mem["total_tests"] += 1
    F = mem["families"].setdefault(fam, {"n": 0, "best": 0, "ok": 0})
    F["n"] += 1; F["best"] = max(F["best"], res["disc"].get("t", 0) or 0)
    if res["status"] in ("validated",): F["ok"] += 1
    return k, rec

def _utc(ts): return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(ts))

CHECKPOINTED = []      # set once the trading pass has been saved: a later crash no longer loses it (the crash note below says so)

def run(budget=None, log=print):
    load_env(); t0 = time.time(); budget = budget or C.TESTS_PER_RUN
    if os.environ.get("GITHUB_EVENT_NAME") == "schedule" and os.path.exists(f"{C.STATE_DIR}/memory.json"):    # two timers may fire: skip a duplicate
        last = (load_memory().get("runs") or [{}])[0].get("at")
        if last and (dt.datetime.utcnow() - dt.datetime.strptime(last, "%Y-%m-%d %H:%M")).total_seconds() < 25 * 60:
            log("another run finished less than 25 minutes ago: skipping this one"); return None
    mem = load_memory(); seen = set(mem["seen"]); events = []; certified_now = []; problems = []
    timings = {}
    def safe(name, fn, *a, **k):
        """one broken part must never stop the whole run: log it, show it on the dashboard, carry on"""
        ts = time.time()
        try: return fn(*a, **k)
        except Exception as e:
            import traceback; msg = f"{name}: {type(e).__name__}: {str(e)[:160]}"; problems.append(msg); log("   ! " + msg); log(traceback.format_exc()[-600:])
        finally: timings[name] = timings.get(name, 0) + round(time.time() - ts, 1)
    # the more ideas ever tested, the more luck can hide: the validation bar rises slowly with the total (2.0 at 10k tests, 2.5 at 1M)
    C.VAL_T = round(max(2.0, 2.0 + 0.25 * np.log10(max(mem["total_tests"], 1) / 10000)), 2)
    from . import climate, shocks, squeeze, realcopy
    mem["runTiming"] = {"start": _utc(t0), "tradingDone": None, "end": None}
    # Dec 14 (owner: "entries as soon as possible after the hour closes"): TRADING PASS FIRST, but only research moves behind it. The WHOLE data step below runs
    # before the panel is built, exactly as in the old order (GitHub's fresh runner has no data/ext, no spot live files and no fresh collector output on disk, so
    # building the panel earlier would change the calls: mood family, spot and Hyperliquid inputs would be NaN). Pure research (reviews, promotions, ideas,
    # evolution, AI, lessons, risk search, model fits, flow-lab tests, Blitz lab, wide, demo, report) runs AFTER referee.step + realcopy
    # (docs_audit/RUN_ORDER_2026-12-14.md). A model retrained in this run trades from the next hour.
    log("── 1/6 data")
    safe("archive download", fetch.update, coins=list(C.COINS) + list(C.WIDE), log=log); safe("market extras", fetch_ext.update, log=log)
    more = safe("spot + Hyperliquid data", fetch_more.update, log=log) or {}; mem["moreData"] = more
    # relays are tried in the fixed order (Render first, so Vercel's metered free tier is only the backup); a rate-limited
    # Render answers instantly with "cooling down", so trying it first costs nothing when it is out. bust: the Vercel relay caches answers for 5 minutes
    live = safe("live data (relay)", fetch.update_live, log=log, bust=True) or {}
    mem["collect"] = safe("collectors (recorder, macro, on-chain, whales, news)", collect.run, log=log) or {}
    from . import flowlab                                    # owner, Dec 10: short-horizon lab that starts testing by itself once its data is long enough
    safe("flow lab (collect 5-minute data)", flowlab.collect, mem.setdefault("referee", {}), log=log)
    from . import stables
    mem["collect"]["stables"] = safe("stablecoin supply + mints (DefiLlama, Etherscan, TronGrid)", stables.update, log=log) or {"error": "stablecoin collector failed"}     # owner, Dec 8: <= 25 s budget
    from . import events as _ev
    mem["collect"]["events"] = safe("scheduled events (Fed, US data, big-tech earnings, big IPOs)", _ev.collect, log=log) or {"error": "event collector failed"}     # owner, Dec 9
    # the hour that closed at :00 may not be on the relay yet (a run at :03; the data step above takes minutes, so usually it is): wait 60 s, fetch again, at most twice, then trade on what exists
    ready = safe("live data readiness", fetch.live_ready) or {}; waits = 0
    while ready and not ready.get("ok") and waits < 2:
        waits += 1
        log(f"   the hour that just closed is not complete in the live data yet (BTC {ready.get('btc')}, want {ready.get('expected')}; {ready.get('have')}/{ready.get('of')} coins): waiting 60 s, then fetching again ({waits}/2)")
        time.sleep(60); live = safe("live data (relay)", fetch.update_live, log=log, bust=True) or live; ready = safe("live data readiness", fetch.live_ready) or {}
    if ready: log(f"   live data readiness: {'complete' if ready.get('ok') else 'STILL INCOMPLETE, trading on what exists'} (BTC {ready.get('btc')}, want {ready.get('expected')}; {ready.get('have')}/{ready.get('of')} coins; {waits} wait(s))")
    mem["runTiming"]["liveWaits"] = waits
    mem["live"] = {"at": now_iso(), **{k: v for k, v in live.items() if k != "errors"}, "errors": len(live.get("errors", {}))}
    blocks = mem.setdefault("blocks", [])
    for b in blocks: DESC[b["id"]] = f"invented measurement '{b.get('name') or b['id']}' = {b['expr']}"
    ts = time.time(); P = features.build(log=log, blocks=blocks); J = Judge(P); cols = J.cols; timings["panel"] = round(time.time() - ts, 1)
    log(f"windows: discovery < {dt.datetime.utcfromtimestamp(J.val0).date()} ≤ validation < {dt.datetime.utcfromtimestamp(J.hold0).date()} ≤ holdout ≤ {dt.datetime.utcfromtimestamp(J.t_end).date()}")

    # the columns the odds read when a data family (full-data Arbiter, witnesses) is stacked or promoted: cheap, computed from the files the data step above just wrote
    safe("timing voice", fulldata.add_timing, J.P)
    ev_cols = safe("scheduled events for the models", _ev.add_features, J.P) or []
    if ev_cols: log(f"   events: {len(ev_cols)} calendar columns (hours to / since the Fed, CPI, jobs, big-tech earnings ...)")
    sh_cols = safe("shock alarm (records and learns only; changes no exits)", shocks.run, J, mem, log=log) or []     # owner, Dec 9: step 2
    if sh_cols: log(f"   shocks: {len(sh_cols)} alarm columns for the full-data Arbiter (shadow only)")
    from . import weather; safe("weather forecast", weather.publish, mem.setdefault("referee", {}), log=log)      # owner, Dec 23: how much prices will move; a data family, never a trade by itself
    clim_cols = safe("climate voice for the full-data Arbiter", climate.inject, J, mem.get("referee")) or []     # only proven horizons, only unseen-day forecasts
    if clim_cols: log(f"   climate: {len(clim_cols)} forecast columns join the full-data Arbiter")
    from . import approved
    safe("approvals with a builder", approved.hourly, mem.setdefault("referee", {}), now_iso(), log=log)       # owner, Dec 22: a pressed Approve is live before this run's trades
    safe("squeeze guard", squeeze.update, mem.setdefault("referee", {}), log=log)       # owner, Dec 9: squeeze guard + Fed window, read before any new entry
    log("── TRADING PASS")
    real_ran = []
    def _real():                                            # owner, Dec 9: REAL money, Blitz copied on the owner's Binance account (Dec 10: right after Blitz decides; Dec 14: as soon as every account has decided, before the referee's bookkeeping)
        real_ran.append(1)
        if safe("REAL account (Blitz copy)", realcopy.run, mem.get("referee") or {}, log=log) is None and mem.get("referee"):
            x_ = mem["referee"].setdefault("real", {}); x_["error"] = (problems[-1] if problems else "the real-account step failed")[:200]; x_["errorAt"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
        mem["runTiming"]["tradingDone"] = _utc(time.time()); mem["runTiming"]["tradingSecs"] = round(time.time() - t0, 1)
        log(f"TRADING PASS done at {time.strftime('%H:%M:%S', time.gmtime())} UTC ({round(time.time() - t0)} s after run start)")
    safe("referee account", referee.step, mem, J, now_iso(), log=log, problems=problems, after_entries=_real)     # review (E f): inner problems are no longer dropped
    if not real_ran: _real()                                # step failed before it reached the hook: the real account is still looked after (as always)
    def _hyg(): from . import hygiene; hygiene.clean(mem, now_iso(), log=log)
    safe("hygiene (unused saved data)", _hyg)
    def _ckpt(): save_memory(mem); CHECKPOINTED.append(1)
    safe("checkpoint memory after trading", _ckpt)       # a later crash or timeout must never lose what the trading pass just did (final save follows at the end)
    if mem.get("referee"):                                 # owner, Dec 22: two records that never touch a decision, after the trading pass and its checkpoint
        def _calm(): from . import calmtrend; calmtrend.step(mem["referee"], J, now_iso(), log=log)
        def _vmap(): from . import votermap; votermap.update(mem["referee"], log=log)
        def _fluid(): from . import fluid; fluid.step(mem["referee"], J, now_iso(), log=log)
        safe("calm trend (paper contestant)", _calm); safe("fluid (paper contestant)", _fluid); safe("voter map", _vmap)
        def _chairs():                                     # owner, Dec 23: shadow chair gate + regime mask (records only); its unlocked calls go to the 5-minute paper lane
            from . import chairs, impulse_auto; R_ = mem["referee"]; chairs.update(R_, log=log)
            led = R_.get("ledger") or []; impulse_auto.hand_over(R_, chairs.calls_now(R_, max(int(x["t"]) for x in led)) if led else [])
        def _impulse(): from . import impulse_auto; impulse_auto.hourly(mem["referee"], now_iso(), log=log)
        def _inventions(): from . import inventions; inventions.hourly(mem["referee"], log=log)
        def _door(): from . import door; door.publish(log=log)
        safe("jammed door reading (record only)", _door)                                      # Dec 24: writes docs/door.json for the paper lane, nothing that trades reads it
        safe("inventions (paper, reads only)", _inventions)                                   # Dec 24: five own ideas, traded on paper every 5 minutes on their own branch
        def _sheriff(): from . import sheriff; sheriff.hourly(mem["referee"], log=log)
        safe("surest first (paper, reads only)", _sheriff)                                    # Dec 25: the Sheriff, births and Seoul's door in one paper account on their own branch
        def _draft(): from . import draft; draft.hourly(mem["referee"], log=log)
        safe("the draft (paper, reads only)", _draft)                                         # Dec 27: twice a day the whole market, on its own branch
        def _pots(): from . import pots; pots.hourly(mem["referee"], log=log)
        safe("the duels (paper, reads only)", _pots)                                          # Dec 29: one coin against another, six pots, on its own branch
        def _book(): from . import bookmin; bookmin.hourly(mem["referee"], log=log)
        safe("minute order book (reads only)", _book)                                         # Dec 30: every minute of 12 books, kept on the branch "book"
        def _liquid(): from . import liquid; liquid.hourly(mem["referee"], log=log)
        safe("the draft, liquid (paper, reads only)", _liquid)                                # Dec 30: the same drafts with a spread floor, filled at the full hour
        def _fivexl(): from . import fivexl; fivexl.hourly(mem["referee"], log=log)
        safe("the 5x run, liquid (paper, reads only)", _fivexl)                               # Dec 30: the 5x goal with the Vault
        def _netshield(): from . import netshield; netshield.hourly(mem["referee"], log=log)
        safe("one shared shield (paper, reads only)", _netshield)                             # Dec 31: beside both 5x pots
        def _brules(): from . import bookrules; bookrules.hourly(mem["referee"], log=log)
        safe("book rules (paper, reads only)", _brules)                                       # Dec 30: 8 frozen order-book rules, judged on new minutes only, own workflow and branch
        def _fivex(): from . import fivex; fivex.hourly(mem["referee"], log=log)
        safe("the 5x run (paper, reads only)", _fivex)                                        # Dec 28: one pot, 5x in 30 days, on its own branch
        def _team(): from . import team; team.hourly(mem["referee"], log=log)
        safe("the team (paper, reads only)", _team)                                           # Dec 27: six paper strategies in one account, on its own branch
        def _situations(): from . import situations; situations.hourly(mem["referee"], log=log)
        safe("learning record (reads only)", _situations)                                     # Dec 27: every signal's whole situation, written every 5 minutes on its own branch
        safe("chairs (shadow gate)", _chairs); safe("impulse referee (paper)", _impulse)     # Dec 23: the trades themselves run every 5 minutes in rm/impulse_live.py on their own branch; this only reads them
    from . import tradesnap                                # owner, Dec 17: RECORD ONLY (entry snapshot, first-hour price path, exit); after the trading pass and its checkpoint, <= 20 s, never touches a decision
    safe("trade snapshots (record only)", tradesnap.run, mem, J, log=log)

    log("── 2/6 live review of champions")
    def review(k, t):
        re = J.evaluate(t["h"])                       # re-exam every run: newest data, all coins (incl. collapsed ones), today's bar
        t["disc"], t["val"] = re["disc"], re["val"]
        if re["status"] not in ("validated", "near") or (re["status"] == "near" and re["val"].get("t", 0) < 1.0):
            if now_iso()[:10] < (dt.date.fromisoformat(C.COST_CHANGE_DAY) + dt.timedelta(days=7)).isoformat():     # owner, Dec 8: the week after the cost change
                if t["status"] != "paused_cost": t["status"] = "paused_cost"; t["pausedAt"] = now_iso(); events.append(("paused: fails at the new realistic costs", k))
                return
            t["status"] = "dead_reexam"; t["diedAt"] = now_iso(); events.append(("failed re-exam", k)); return
        if t["status"] == "paused_cost": t["status"] = "champion"; t.pop("pausedAt", None); events.append(("back: passes at the new costs", k))
        L = J.live(t["h"], t["promotedAt"]); t["live"] = L
        from .judge import lev_returns, trade_lev
        tt_, rr_ = J.series(t["h"])
        if len(rr_):
            yy = pd.to_datetime(tt_, unit="s").year; LL = lev_returns(rr_, trade_lev(t["h"]))
            t["evidence"] = {int(y): [int((yy == y).sum()), round(float(LL[yy == y].mean() * 100), 1)] for y in sorted(set(yy))}
        t["signals"] = J.signals_now(t["h"])
        if L["n"] >= C.LIVE_REVIEW_TRADES:
            if L["mean"] < 0: t["status"] = "dead_live"; t["diedAt"] = now_iso(); events.append(("demoted", k))
            elif L["t"] >= 2 and L.get("days", 0) >= C.MIN_EVIDENCE_DAYS and not t.get("proven"): t["proven"] = now_iso(); events.append(("proven", k))
        if t["status"] == "champion" and not t.get("certified"):     # the undeniable bar (checked weekly per champion)
            last = t.get("certCheckedAt", 0) if any("fading" in k for k in (t.get("certChecks") or {})) else 0   # re-check now if the checklist gained new items
            if J.t_end - last >= 7 * 86400:
                ok, checks = J.certify(t["h"], t["promotedAt"], mem["total_tests"], cols, ideas.mutate)
                t["certChecks"] = checks; t["certCheckedAt"] = J.t_end
                if ok: t["certified"] = now_iso(); events.append(("certified", k)); certified_now.append(t)
    for k, t in list(mem["tests"].items()):
        if t["status"] in ("champion", "paused_cost"): safe(f"review of rule #{t.get('no')}", review, k, t)

    def promote():
        champs = sum(1 for t in mem["tests"].values() if t["status"] in ("champion", "paused_cost"))      # owner, Dec 8: paused champions keep their seat
        # near-copies of an existing champion (same building blocks) are not promoted again: they become its twin
        seen = [(J.fingerprint(t["h"]), t.get("no")) for t in mem["tests"].values() if t["status"] in ("champion", "paused_cost")]
        for k, t in sorted(((k, t) for k, t in mem["tests"].items() if t["status"] == "validated"), key=lambda kt: -((kt[1].get("disc") or {}).get("t", 0) or 0)):
            fp = J.fingerprint(t["h"])
            twin = next((no for f, no in seen if len(fp & f) / max(1, min(len(fp), len(f))) > 0.6), None)
            if twin is not None: t["status"] = "twin"; t["twinOf"] = twin; continue
            if t["status"] != "validated" or t.get("provedAt"): continue          # proved rules (invent-only mode) are done
            if t.get("waitHold") and t.get("hold") and time.time() - (t.get("holdChk") or 0) < 20 * 3600: continue   # Dec 9: a rule waiting for more final-exam trades is re-examined once a day, not every hour (this step took 9 of the run's 21 minutes)
            hs = J.holdout(t["h"]); t["hold"] = hs; t["holdChk"] = time.time()
            min_h = {"event": C.MIN_HOLD_TRADES, "pair": 5, "carry": 20}.get(t["h"]["kind"], 12)
            enough_days = hs.get("days", 0) >= C.MIN_EVIDENCE_DAYS and hs.get("t", 0) >= C.MIN_EVIDENCE_T       # separate days, not one move
            ready = hs["n"] >= min_h and hs["mean"] > 0 and enough_days
            weakest = None                                                  # owner, Nov 30: the 30-champion cap blocked every promotion; now a stronger rule replaces the weakest champion
            if ready and champs >= 30:
                cands_ = [(kk, tt) for kk, tt in mem["tests"].items() if tt["status"] == "champion" and tt.get("hold")]
                if cands_:
                    weakest = min(cands_, key=lambda kt: (kt[1]["hold"].get("t") or 0))
                    if (hs.get("t") or 0) <= (weakest[1]["hold"].get("t") or 0): ready = False
                else: ready = False
            if ready and C.RULES_INVENT_ONLY:          # owner's call delegated, Dec 9: no new champion rules; a passing rule only proves its invented measurements
                t["status"] = "validated"; t["provedAt"] = now_iso(); t.pop("waitHold", None); continue
            if ready:
                if weakest is not None:
                    weakest[1]["status"] = "validated"; weakest[1]["demotedAt"] = now_iso(); weakest[1]["demotedBy"] = k; weakest[1].pop("no", None); events.append(("demoted", weakest[0])); champs -= 1
                t["status"] = "champion"; t["promotedAt"] = J.t_end; t["promotedOn"] = now_iso(); champs += 1; events.append(("promoted", k))
                mem["nextNo"] = mem.get("nextNo", 1); t["no"] = mem["nextNo"]; mem["nextNo"] += 1
                seen.append((fp, t["no"]))
            elif hs["n"] < min_h or not enough_days: t["status"] = "validated"; t["waitHold"] = True       # not enough trades or separate days yet — wait for more data
            else: t["status"] = "dead_hold"
    # the referee's brain: retrained weekly, early in the run so the idea search (which stops at 35 min) cannot starve it
    if time.time() - t0 < 25 * 60: safe("referee training", referee.maybe_train, J, mem, log=log, time_left=50 * 60 - (time.time() - t0))
    from . import risklab
    if time.time() - t0 < 26 * 60: safe("risk search (sizing and exits)", risklab.maybe_run, J, mem, log=log, time_left=40 * 60 - (time.time() - t0))     # owner, Dec 9: weekly, after the brain's retrain
    if time.time() - t0 < 27 * 60:                          # owner, Dec 9: payoff shape + agreement rules tests (weekly, after the risk search)
        from . import arbiter_tests
        safe("arbiter tests (payoff shape, agreement rules)", arbiter_tests.maybe_run, J, mem, log=log, time_left=40 * 60 - (time.time() - t0))
    if time.time() - t0 < 30 * 60: safe("shape models", referee.maybe_fit_heads, J, mem, log=log, time_left=50 * 60 - (time.time() - t0))
    if time.time() - t0 < 30 * 60: safe("new witnesses", witnesses.maybe_fit, J, mem, log=log, time_left=45 * 60 - (time.time() - t0))
    safe("event weights (learned)", _ev.maybe_study, J, mem, log=log)       # Dec 9: never `import events` inside run(): it would replace this run's own `events` list and crash the run record
    if time.time() - t0 < 32 * 60: safe("market climate model", climate.maybe_fit, J, mem, log=log, time_left=45 * 60 - (time.time() - t0))     # owner, Dec 9: next 1-7 days, up/sideways/down and calm/wild
    clim_cols = safe("climate voice for the full-data Arbiter (after the refit)", climate.inject, J, mem.get("referee")) or clim_cols     # a refit above is picked up here for the full-data fit
    if time.time() - t0 < 32 * 60: safe("full-data Arbiter", fulldata.maybe_fit, J, mem, log=log, time_left=45 * 60 - (time.time() - t0))
    if time.time() - t0 < 34 * 60: safe("flow lab (tests when data is ready)", flowlab.maybe_test, mem.setdefault("referee", {}), log=log, time_left=45 * 60 - (time.time() - t0))     # owner, Dec 8: one shadow contestant on every collected source
    log("── 3/6 promotions"); safe("promotions", promote); safe("twin check", dedupe, mem, J, log)

    log("── 4/6 new ideas"); rng = random.Random(int(time.time())); queue = []
    def add(h, src, gen=0, why=""):
        if h and valid(h, cols) and hid(h) not in seen and all(hid(h) != hid(q[0]) for q in queue): queue.append((h, src, gen, why))
    def src_blocks():
        for b in blocks:                               # first tests for invented measurements that are now computed
            if not b.get("scanned") and ("p_" + b["id"]) in cols:
                for h in ideas.block_space(b["id"]): add(h, "invented", 0, f"first test of invented measurement {b['id']}")
                b["scanned"] = now_iso()
    def src_ai():
        got, model = ideas.ai_ideas(mem, cols); mem["ai"] = {"at": now_iso(), "model": model, "ideas": len(got)}
        for h, why in got: add(h, "ai", 0, why)
    def src_analyst():
        got, notes = ideas.ai_analyst(mem, cols)
        if notes is not None: mem["analyst"] = {"at": now_iso(), **notes}
        for h, why in got: add(h, "analyst", 1, why)
    def src_evolve():
        good = [t for t in mem["tests"].values() if t["status"] in ("champion", "validated")]
        ev = [t for t in good if t["h"]["kind"] == "event"]
        for i, a in enumerate(ev[:12]):                               # "X OR Y": two winners that trade different situations
            for b in ev[i + 1:12]:
                if a["h"]["exit"] == b["h"]["exit"]: add({"kind": "union", "parts": [a["h"], b["h"]], "cool": 24}, "merge", 2, "two winners that fire in different situations, traded together")
        near = [t for t in mem["tests"].values() if t["status"] == "near"]
        for a, b in list(zip(good, good[1:] + good[:1]))[:40]: add(ideas.combine(a["h"], b["h"]), "combine", max(a["gen"], b["gen"]) + 1)
        parents = [p for p in good + near if p["gen"] < C.MAX_GENERATION]; kids = {}
        for _ in range(int(budget * 0.4)):                    # evolve: at most 6 children per parent per run, ≤ 20% of the budget
            if not parents or sum(kids.values()) >= budget * 0.2: break
            p = rng.choice(parents); pk = hid(p["h"])
            if kids.get(pk, 0) >= 6: continue
            n0 = len(queue); add(ideas.mutate(p["h"], cols, rng), "evolve", p["gen"] + 1)
            if len(queue) > n0: kids[pk] = kids.get(pk, 0) + 1
    def src_lists():
        for name, sp, cap, src_ in (("bcur", ideas.bigmove_space(cols), 0.15, "big-move"), ("rcur", ideas.rotation_space(cols), 0.08, "rotation"),
                                    ("ccur", ideas.classic_space(cols), 0.12, "classic")):          # pairs/carry retired: they cannot reach the goal
            n0 = len(queue); mem.setdefault(name, 0)
            while len(queue) - n0 < budget * cap and mem[name] < len(sp):
                h, why = sp[mem[name]]; add(h, src_, 0, why); mem[name] += 1
        space = ideas.scan_space(cols); mem["spaceN"] = len(space)
        while len(queue) < budget * 0.9 and mem["cursor"] < len(space):
            add(space[mem["cursor"]], "scan"); mem["cursor"] += 1
    safe("invented-measurement tests", src_blocks)
    if os.environ.get("GROQ_API_KEY") and due(mem, "ideas", 2): safe("AI researcher", src_ai)
    if os.environ.get("GROQ_API_KEY") and due(mem, "analyst", 6): safe("AI analyst", src_analyst)
    safe("evolution", src_evolve); safe("idea lists", src_lists)
    tries = 0
    while len(queue) < budget and tries < budget * 20: tries += 1; safe("exploration", lambda: add(ideas.explore(cols, rng), "explore"))
    counts = {}; new_valid = 0
    for h, src, gen, why in queue[:budget]:
        if time.time() - t0 > 35 * 60: log("   time limit: stopping tests early so the next hourly run is not delayed"); break
        try: res = J.evaluate(h)
        except Exception as e: log(f"   ! {e}"); continue
        k, rec = record(mem, h, res, src, gen, why); seen.add(k)
        counts[res["status"]] = counts.get(res["status"], 0) + 1
        if res["status"] == "validated": new_valid += 1
    log(f"   tested {sum(counts.values())}: {counts}")
    # invented measurements: keep the useful ones, retire the useless, invent new ones (computed from the next run on)
    def lifecycle():
        rank_ = {"champion": 4, "validated": 3, "twin": 3, "near": 2, "dead_val": 1, "dead_disc": 0}
        used = {}
        for t in mem["tests"].values():
            hs = t["h"]["parts"] if t["h"]["kind"] == "union" else [t["h"]]
            for q in hs:
                for c in q.get("when", []):
                    bid = c["f"].removeprefix("p_")
                    if bid.startswith("u_"): u = used.setdefault(bid, [0, -1]); u[0] += 1; u[1] = max(u[1], rank_.get(t["status"], 0))
        keep = []
        for b in blocks:
            n_, best = used.get(b["id"], [0, -1]); b["tests"] = max(b.get("tests", 0), n_); b["best"] = {4: "champion", 3: "validated", 2: "near", 1: "failed validation", 0: "failed", -1: "-"}[best]
            from .signals import PINNED_BLOCKS                         # Dec 21 review: a data family (sig-rule232) reads this block; never retire it
            if b.get("scanned") and b["tests"] >= 60 and best < 2 and b["id"] not in PINNED_BLOCKS: mem.setdefault("blocks_retired", []).append({k: b[k] for k in ("id", "expr", "why", "tests", "best")}); log(f"   retired invented measurement {b['id']}")
            else: keep.append(b)
        mem["blocks"] = keep; blocks[:] = keep; mem["blocks_retired"] = mem.get("blocks_retired", [])[-200:]
        if os.environ.get("GROQ_API_KEY") and len(keep) < 16 and due(mem, "blocks", 4):
            for b in ideas.ai_blocks(mem):
                if all(b["id"] != x["id"] for x in keep): b["at"] = now_iso(); keep.append(b); log(f"   invented measurement {b['id']} = {b['expr']}")
    safe("invented measurements", lifecycle)
    safe("promotions", promote); safe("twin check", dedupe, mem, J, log)

    for t in sorted((t for t in mem["tests"].values() if t["status"] == "champion" and not t.get("no")), key=lambda t: t.get("promotedOn", "")):
        mem["nextNo"] = mem.get("nextNo", 1); t["no"] = mem["nextNo"]; mem["nextNo"] += 1
    def plain():
        todo = [t for t in mem["tests"].values() if t["status"] in ("champion", "validated") and not t.get("plain")][:5]
        for t in todo:
            p = ideas.ai_plain(t["text"])
            if p: t["plain"] = p
    if os.environ.get("GROQ_API_KEY"): safe("plain-English explanations", plain)
    log("── 5/6 lessons, accounts, records")
    def lessons():
        L = ideas.ai_lessons(mem)
        if L: mem["lessons"] = L; mem["lessonsAt"] = now_iso()
    if os.environ.get("GROQ_API_KEY") and (not mem.get("lessonsAt") or (dt.datetime.utcnow() - dt.datetime.strptime(mem["lessonsAt"], "%Y-%m-%d %H:%M")).days >= 7): safe("weekly lessons", lessons)
    def retire_accounts():                                   # retired accounts: their whole history goes to the permanent archive (nothing deleted)
        from . import archive
        for k in ("team", "allin", "account"):               # 'account' = the best-rule testing ground, retired Nov 13 (it fed no decision)
            if k in mem: archive.keep(f"retired_{k}", [mem.pop(k)])
    safe("retire old accounts", retire_accounts)
    from . import blitz, wide, demo
    def _sq_retest():
        sq = mem["referee"].get("squeeze") or {}; rec = sq.get("record") or {}
        if not rec.get("at") or (dt.datetime.utcnow() - dt.datetime.strptime(rec["at"], "%Y-%m-%d %H:%M")).days >= 30:
            squeeze.retest(mem["referee"], [x for x in mem["referee"].get("ledger") or [] if x.get("y") is not None], log=log)
    safe("squeeze guard monthly re-test", _sq_retest)
    safe("blitz lab", blitz.step, mem, J, now_iso(), log=log)
    safe("blitz lab graduation", risklab.graduation, mem, mem.setdefault("referee", {}), log=log)
    safe("wider-universe contestant", wide.step, mem, J, now_iso(), blocks, log=log)
    if safe("binance demo account", demo.mirror, mem.get("referee") or {}, log=log) is None and mem.get("referee"):     # Dec 9: record the failure like the fast lane does (the next good copy clears it)
        d_ = mem["referee"].setdefault("demo", {}); d_["error"] = (problems[-1] if problems else "the copy step failed")[:200]; d_["errorAt"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    from . import costs; safe("trading costs (measured vs assumed)", costs.measure, mem.get("referee") or {})     # owner, Dec 8
    dropped = safe("memory clean-up", compact, mem) or 0

    run_rec = {"at": now_iso(), "tested": sum(counts.values()), "counts": counts, "validated": new_valid, "events": [[e, mem["tests"][k]["text"]] for e, k in events if k in mem["tests"]],
               "dataEnd": dt.datetime.utcfromtimestamp(int(P.t.max())).strftime("%Y-%m-%d %H:%M"), "secs": round(time.time() - t0), "scanDone": f"{mem['cursor']}/{mem.get('spaceN', 0)}", "classicDone": mem["ccur"], "structuralDone": mem["scur"], "valBar": C.VAL_T, "compacted": dropped}
    run_rec["problems"] = problems
    mem["runs"] = [run_rec] + mem["runs"][:60]
    mem["events"] = (run_rec["events"] + mem["events"])[:60]
    log("── 6/6 report")
    mem["runTiming"]["end"] = _utc(time.time()); mem["runTiming"]["totalSecs"] = round(time.time() - t0)
    ai = ideas.AI_LOG; mem["aiStatus"] = {"calls": len(ai), "ok": (all(x["ok"] for x in ai) if ai else True), "last": ai[-3:]} if ai else mem.get("aiStatus")
    from . import integrity
    safe("rule haircut", integrity.haircut, mem); safe("observability", integrity.observe, mem, J, log=log)
    from . import decisions as DC                           # owner, Dec 13: the decision watchdog, after every reader has run (every Approve / Decline must reach the code)
    safe("decision watchdog", DC.update, mem.setdefault("referee", {}), log=log)
    safe("health report", health.write, mem, J, timings, problems, live, t0, log=log)
    save_memory(mem)
    if safe("dashboard", report.write, mem, J, log=log) is None and problems and problems[-1].startswith("dashboard"):
        safe("simple dashboard", report.write_minimal, mem, problems)
    def _truth():                                           # owner, Dec 13: once a day, the page's claims vs what executed (Health tab); never fails the run
        from . import truth as truth_
        return truth_.daily(mem, log=log)
    if safe("dashboard truth check", _truth): save_memory(mem)
    safe("alert", report.alert, certified_now, log=log)
    log(f"done in {run_rec['secs']} s")
    return run_rec

if __name__ == "__main__":
    try: run()
    except Exception as e:          # last line of defence: the page says what broke, memory stays as it was, the next run tries again
        import traceback; traceback.print_exc()
        try: report.write_minimal(load_memory(), [f"the whole run stopped: {type(e).__name__}: {str(e)[:200]} (memory kept; next hourly run retries)"])
        except Exception: traceback.print_exc()
        try:                                # Dec 11: a run that crashed did NOT save its work (once: a real-money entry): red run + e-mail
            with open("alert.txt", "w") as f: f.write(f"VOLVOX: the hourly run crashed and its work was NOT saved ({type(e).__name__}: {str(e)[:200]}). "
                                                      "Real-account entries made in that run are re-adopted from Binance by the next run." + (" (The trading pass of this run WAS saved before the crash.)" if CHECKPOINTED else "") + "\n")
        except Exception: traceback.print_exc()
