"""SQUEEZE EARLY-WARNING STUDY (offline, Dec 15 2026). Importable; nothing runs on import (no network, no files) until main() is called.
Changes nothing live. Two fixes to the squeeze guard (rm/squeeze.py) are tested on past short calls:
  FIX 1 'see the wave building': block a NEW short when the wave measure of squeeze.py, computed on a rolling 180-minute window of 5-minute
        liquidations that ends at the decision minute, is >= 4x normal with >= 75% shorts (same thresholds, not tuned).
  FIX 2 'get out when a wave starts': while a short is open, at every 5-minute bar close the same measure is checked; if it is on, close the
        short at that bar's close (+ fee).
VARIANT (pre-registered, tested once, not tuned): 'building' = >= 2.5x and >= 60% shorts.

PASS RULE (written before looking at any result), per fix, on the decision set AND on the one-trade-at-a-time Blitz stream:
  per-day gain (after minus before, price terms after FEE) > 0 overall AND in both halves of the period AND the affected calls
  (blocked, or exited early) lose on average WITHOUT the fix (avg return < 0). Fewer than 10 affected calls = NOT ENOUGH CASES.
  A fix is PASS only if it passes in BOTH views. Day-block bootstrap 90% interval of the per-day gain is reported (2000 draws), not a gate.

Measure details: liqS = SHORT liquidations (forced buys), liqL = long liquidations, exactly as squeeze.py. Window sum S(T) = liqS over the 36 five-minute
bars that END at or before T; normal = median of S over the 7 days that ended at least 1 hour before (squeeze.py shifts one hour); min 48 h of history;
share = S / (S + same-window long liquidations). Only bars finished by the decision minute are used (no look-ahead).
Caveat: the 5-minute recorder covers 50 coins (the hourly one covers ~777), so multiples are against its own normal."""
import gzip, json, os, time
import numpy as np, pandas as pd
from . import config as C
from . import flash as F

FEE = C.FEE
BAR = 300
WIN = 36                      # 36 x 5 min = 180 min
NORM_BARS = 7 * 288
MIN_NORM = 48 * 12
LAG = 12                      # normal excludes the last hour of windows (squeeze.py: shift of one hour)
MAIN = (4.0, 0.75)
BUILD = (2.5, 0.60)
ENTRY_AFTER = 3600 + 600      # decision / entry minute after the signal hour start t
TGT = F.TGT
SEED = 20261215
WORK = "/tmp/sq"


# ------------------------------------------------------------------ wave measure
def wave5(liq5):
    """liq5: DataFrame coin,t,liqL,liqS (5-minute bar START t, sparse). Returns DataFrame indexed by bar start on a full 5-minute grid with
    x (multiple of normal), share, and the window sums. Row T uses only bars with start <= T (known at T + 5 min)."""
    g = liq5.groupby("t")[["liqL", "liqS"]].sum().sort_index()
    idx = np.arange(int(g.index.min()), int(g.index.max()) + BAR, BAR)
    g = g.reindex(idx).fillna(0.0)
    s = g.liqS.rolling(WIN).sum(); l = g.liqL.rolling(WIN).sum()
    norm = s.shift(LAG).rolling(NORM_BARS, min_periods=MIN_NORM).median()
    x = s / norm.replace(0, np.nan); share = s / (s + l).replace(0, np.nan)
    return pd.DataFrame({"x": x, "share": share}, index=idx)


def flags(W, xmin, smin):
    """boolean array aligned with W.index: wave on after the bar starting at that index closed"""
    return ((W.x >= xmin) & (W.share >= smin)).fillna(False).values


class Wave:
    def __init__(self, W, xmin, smin):
        self.W, self.g0, self.f = W, int(W.index[0]), flags(W, xmin, smin)
        self.ok = (~W.x.isna()).values

    def at_bar(self, T_start):
        """wave state after the bar that STARTS at T_start has closed (False if outside the data)"""
        i = (int(T_start) - self.g0) // BAR
        return bool(self.f[i]) if 0 <= i < len(self.f) else False

    def known(self, T_start):
        i = (int(T_start) - self.g0) // BAR
        return 0 <= i < len(self.f) and bool(self.ok[i])

    def at_minute(self, T):
        """state known at minute T (only bars finished by T)"""
        return self.at_bar(int(T) - BAR)


# ------------------------------------------------------------------ calls and labels
def decision_set(rows):
    """rows = ledger rows (archive + live); shorts the Arbiter graded A or B at the time (cp.champion.g, as rm/dissent_study.py), deduped on (t, coin, side)"""
    seen, out = set(), []
    for r in rows:
        k = (r["t"], r["coin"], r["side"])
        if k in seen: continue
        seen.add(k)
        g = ((r.get("cp") or {}).get("champion") or {}).get("g")
        if r["side"] == "short" and g in ("A", "B"):
            out.append({"t": int(r["t"]), "coin": r["coin"], "prob": float(r.get("prob") or 0), "stop": float(r["stop"]), "grade": g})
    return pd.DataFrame(out).sort_values(["t", "coin"]).reset_index(drop=True)


def path_exit(o, h, l, c, stop, wave_flags=None, tgt=TGT, fee=FEE):
    """walk a short over bars that start at the entry bar. A bar that touches the stop is a loss (even if it also touches the target), as in rm/flash.py.
    If wave_flags[i] (wave on once bar i has closed) and neither level was touched in bar i: close at c[i]. Returns (how, net return, bar index)."""
    e = o[0]; tp = e * (1 - tgt); sp = e * (1 + stop)
    for i in range(len(o)):
        if h[i] >= sp: return "stop", -stop - fee, i
        if l[i] <= tp: return "target", tgt - fee, i
        if wave_flags is not None and wave_flags[i]: return "wave", (e - c[i]) / e - fee, i
    n = len(o) - 1
    return "time", (e - c[n]) / e - fee, n


def bars_for(kl, t, cap_h=None, start=None):
    """bars from the entry bar (open at start, default t + 1h + 10 min) to the hold limit t + cap h. None if missing."""
    t0 = t + ENTRY_AFTER if start is None else start; t1 = t + (cap_h or F.session_cap(t)) * 3600
    T = kl.t.values; i0 = int(np.searchsorted(T, t0)); i1 = int(np.searchsorted(T, t1))
    if i0 >= len(T) or T[i0] != t0 or i1 - i0 < 3 or T[min(i1, len(T) - 1)] < t1 - BAR: return None
    return T[i0:i1], kl.o.values[i0:i1], kl.h.values[i0:i1], kl.l.values[i0:i1], kl.c.values[i0:i1]


def run_call(B, stop, waves=None, exit_on=False):
    """B from bars_for. waves = Wave object for exits when exit_on. Returns dict(how, ret, exit_t)"""
    T, o, h, l, c = B
    wf = np.array([waves.at_bar(int(x)) for x in T]) if (exit_on and waves is not None) else None
    how, ret, j = path_exit(o, h, l, c, stop, wf)
    return {"how": how, "ret": float(ret), "exit_t": int(T[j] + BAR)}


# ------------------------------------------------------------------ simulations
def stream(D, retcol, exitcol, blockcol=None):
    """Blitz one trade at a time: at each scan time t (the ledger's looks) the best-prob call, when flat (entry minute t+1h10m >= the previous exit);
    a blocked hour is skipped (the wave is market-wide, so the whole hour). Returns DataFrame of trades with day and ret."""
    free, tr = 0, []
    for t, g in D.groupby("t"):
        if t + ENTRY_AFTER < free: continue
        if blockcol is not None:
            g = g[~g[blockcol]]
            if not len(g): continue
        b = g.sort_values("prob", ascending=False).iloc[0]
        tr.append({"t": t, "coin": b.coin, "day": int(t // 86400), "ret": float(b[retcol]), "exit_t": int(b[exitcol])}); free = int(b[exitcol])
    return pd.DataFrame(tr, columns=["t", "coin", "day", "ret", "exit_t"])


def per_day(df, days, col="ret", daycol="day"):
    s = df.groupby(daycol)[col].sum() if len(df) else pd.Series(dtype=float)
    return np.array([float(s.get(d, 0.0)) for d in days])


def boot(gain, draws=2000, seed=SEED):
    """day-block bootstrap of the mean per-day gain: 90% interval"""
    rng = np.random.default_rng(seed); n = len(gain)
    m = np.array([gain[rng.integers(0, n, n)].mean() for _ in range(draws)])
    return float(np.percentile(m, 5)), float(np.percentile(m, 95))


def judge(before, after, days, affected_ret, min_cases=10, episodes=None):
    """before/after: per-day return arrays aligned with days. affected_ret: returns WITHOUT the fix of the affected calls."""
    gain = after - before; half = len(days) // 2
    g1, g2 = gain[:half].mean(), gain[half:].mean(); lo, hi = boot(gain)
    na = len(affected_ret); avg = float(np.mean(affected_ret)) if na else None
    if na < min_cases: v = "NOT ENOUGH CASES"
    else: v = "PASS" if (gain.mean() > 0 and g1 > 0 and g2 > 0 and avg < 0) else "FAIL"
    return {"verdict": v, "affected": int(na), "episodes": episodes, "affected_avg_without_fix": avg, "affected_wins": int(sum(1 for r in affected_ret if r > 0)),
            "gain_per_day": float(gain.mean()), "gain_first_half": float(g1), "gain_second_half": float(g2), "boot90": [lo, hi],
            "total_before": float(before.sum()), "total_after": float(after.sum()), "days": int(len(days))}


# ------------------------------------------------------------------ prices (with 1000X aliases)
def sym(coin):
    return coin[4:] if coin.startswith("1000") else coin


def fetch_coin(coin, start, end, cache=F.WORK + "/kl"):
    """5m spot klines, cached per coin; '1000SHIB' uses SHIBUSDT (returns are scale free). Extends a cache that ends too early."""
    import urllib.request
    os.makedirs(cache, exist_ok=True); fn = f"{cache}/{coin}.parquet"; old = pd.read_parquet(fn) if os.path.exists(fn) else None
    cur = start * 1000
    if old is not None and len(old):
        if old.t.min() <= start + 3600 and old.t.max() >= end - 3600: return old
        if old.t.min() <= start + 3600: cur = int(old.t.max() + BAR) * 1000
    rows = []
    while cur < end * 1000:
        url = f"{F.BASE}?symbol={sym(coin)}USDT&interval=5m&startTime={cur}&limit=1000"; data = None
        for _ in range(3):
            try: data = json.load(urllib.request.urlopen(url, timeout=30)); break
            except Exception: time.sleep(1.0)
        time.sleep(0.1)
        if data is None: return old
        if not data: break
        rows += data; cur = data[-1][0] + 300000
        if len(data) < 1000: break
    d = pd.DataFrame([[r[0] // 1000, float(r[1]), float(r[2]), float(r[3]), float(r[4])] for r in rows], columns=["t", "o", "h", "l", "c"])
    if old is not None and len(old) and cur > start * 1000 and old.t.min() <= start + 3600: d = pd.concat([old, d])
    d = d.drop_duplicates("t").sort_values("t").reset_index(drop=True); d.to_parquet(fn); return d


# ------------------------------------------------------------------ driver
def load_rows(ledger_gz=WORK + "/ledger.jsonl.gz", mem="/tmp/m9.json"):
    rows = [json.loads(l) for l in gzip.open(ledger_gz, "rt")]
    j = json.load(open(mem)); return rows + j["referee"]["ledger"], j


def summarize_cases(D, cols):
    return [{k: (v if not isinstance(v, (np.floating, np.integer)) else float(v)) for k, v in r.items()} for r in D[cols].to_dict("records")]


def main(md_path="/home/claude/autopilot/docs_audit/studies/squeeze_early_2026-12-15.md", out="/tmp/sq/result.json"):
    liq5 = pd.read_parquet(WORK + "/rec5m.parquet"); W = wave5(liq5)
    rows, j = load_rows(); D = decision_set(rows)
    now = int(time.time()); t0 = int(D.t.min()) - 3600
    kls = {c: fetch_coin(c, t0, now) for c in sorted(set(D.coin))}
    waves = {"main": Wave(W, *MAIN), "build": Wave(W, *BUILD)}
    recs = []
    for r in D.itertuples():
        kl = kls.get(r.coin); B = bars_for(kl, r.t) if kl is not None else None
        rec = {"t": r.t, "coin": r.coin, "prob": r.prob, "stop": r.stop, "ok": B is not None}
        if B is not None:
            rec["known"] = waves["main"].known(r.t + ENTRY_AFTER - BAR)
            base = run_call(B, r.stop); rec.update({"base_how": base["how"], "base_ret": base["ret"], "base_exit": base["exit_t"]})
            for nm, w in waves.items():
                rec[f"blk_{nm}"] = w.at_minute(r.t + ENTRY_AFTER)
                e = run_call(B, r.stop, w, True); rec.update({f"exit_{nm}_how": e["how"], f"exit_{nm}_ret": e["ret"], f"exit_{nm}_exit": e["exit_t"]})
        recs.append(rec)
    R = pd.DataFrame(recs)
    for c in ("blk_main", "blk_build", "known"):
        if c in R: R[c] = R[c].fillna(False).astype(bool)
    nolabel = int((~R.ok).sum()); R = R[R.ok & R.known].reset_index(drop=True)
    res = {"n_decision_set": int(len(D)), "n_unlabelled_or_no_normal": nolabel, "n_used": int(len(R)), "scan_hours": int(R.t.nunique())}
    days = list(range(int(R.t.min() // 86400), int(R.t.max() // 86400) + 1)); res["days"] = len(days)
    res["day_first"], res["day_last"] = time.strftime("%b %d", time.gmtime(days[0] * 86400)), time.strftime("%b %d", time.gmtime(days[-1] * 86400))
    R["day"] = R.t // 86400
    for nm in ("main", "build"):
        R[f"comb_{nm}_ret"] = np.where(R[f"blk_{nm}"], 0.0, R[f"exit_{nm}_ret"]); R[f"comb_{nm}_exit"] = R[f"exit_{nm}_exit"]
        R[f"gate_{nm}_ret"] = np.where(R[f"blk_{nm}"], 0.0, R.base_ret)
    variants = {}
    for nm in ("main", "build"):
        variants[f"fix1_{nm}"] = ("blk", nm, f"gate_{nm}_ret", "base_exit", f"blk_{nm}")
        variants[f"fix2_{nm}"] = ("exit", nm, f"exit_{nm}_ret", f"exit_{nm}_exit", None)
        variants[f"both_{nm}"] = ("both", nm, f"comb_{nm}_ret", f"comb_{nm}_exit", f"blk_{nm}")
    # decision set (every call counted separately)
    before = per_day(R.assign(r=R.base_ret), days, "r"); res["decision_set"] = {"calls": int(len(R)), "calls_per_day": len(R) / len(days), "base_avg_ret": float(R.base_ret.mean()),
                                                                                  "base_win": float((R.base_how == "target").mean()), "base_per_day": float(before.mean())}
    res["fixes"] = {}
    for key, (kind, nm, rc, ec, bc) in variants.items():
        aft = per_day(R.assign(r=R[rc]), days, "r")
        if kind == "blk": aff = R[R[bc]]
        elif kind == "exit": aff = R[R[f"exit_{nm}_how"] == "wave"]
        else: aff = R[R[f"blk_{nm}"] | (R[f"exit_{nm}_how"] == "wave")]
        ds = judge(before, aft, days, list(aff.base_ret), episodes=int(aff.t.nunique()))
        kept = len(R) - (int(R[bc].sum()) if bc else 0)
        ds.update({"trades_per_day_before": len(R) / len(days), "trades_per_day_after": kept / len(days)})
        # stream
        Sb = stream(R, "base_ret", "base_exit")
        if kind == "blk": Sa = stream(R, "base_ret", "base_exit", blockcol=bc)
        elif kind == "exit": Sa = stream(R, rc, ec)
        else: Sa = stream(R.assign(_b=R[f"blk_{nm}"]), rc, ec, blockcol="_b")
        # stream-affected: trades the stream took before the fix that the fix blocked / exited early
        sb = Sb.merge(R[["t", "coin", f"blk_{nm}", f"exit_{nm}_how", "base_ret"]], on=["t", "coin"])
        saff = sb[sb[f"blk_{nm}"]] if kind == "blk" else (sb[sb[f"exit_{nm}_how"] == "wave"] if kind == "exit" else sb[sb[f"blk_{nm}"] | (sb[f"exit_{nm}_how"] == "wave")])
        sj = judge(per_day(Sb, days), per_day(Sa, days), days, list(saff.base_ret), episodes=int(saff.t.nunique()))
        sj.update({"trades_per_day_before": len(Sb) / len(days), "trades_per_day_after": len(Sa) / len(days), "trades_before": len(Sb), "trades_after": len(Sa)})
        res["fixes"][key] = {"decision_set": ds, "stream": sj, "VERDICT": ("PASS" if ds["verdict"] == "PASS" and sj["verdict"] == "PASS" else
                             ("NOT ENOUGH CASES" if ds["verdict"] == "NOT ENOUGH CASES" else "FAIL"))}
    res["affected_cases_main"] = {
        "fix1_blocked": summarize_cases(R[R.blk_main], ["t", "coin", "base_how", "base_ret"]),
        "fix2_exited": summarize_cases(R[R.exit_main_how == "wave"], ["t", "coin", "base_how", "base_ret", "exit_main_ret"])}
    res["real"] = real_check(j, W, waves, kls, t0, now)
    res["dec15"] = dec15(j, W, waves, kls, now)
    res["wave_hours_main"] = wave_windows(W, waves["main"])
    json.dump(res, open(out, "w"), indent=1, default=float)
    return res, R


def real_check(j, W, waves, kls, t0, now):
    """Blitz's own closed trades, entered at the real fill minute; same two fixes on klines from the first 5m bar at/after the fill"""
    out = []
    for x in j["referee"]["chal"]["blitz"]["acct"]["closed"]:
        if str(x["side"]).upper() != "SHORT" or not x.get("ft"): continue
        ft = int(x["ft"]); st = -(-ft // BAR) * BAR; t = int(x["t"]); cap = int(x.get("maxHold") or F.session_cap(t))
        kl = kls.get(x["coin"])
        if kl is None: kl = fetch_coin(x["coin"], t0, now)
        if kl is None: continue
        kls[x["coin"]] = kl
        B = bars_for(kl, t, cap, start=st)
        if B is None or not waves["main"].known(st - BAR): continue
        stop = float(x.get("stopPct") or abs(x["stop"] / x["entry"] - 1))
        base = run_call(B, stop); rec = {"coin": x["coin"], "t": t, "fill": ft, "day": t // 86400, "stop": stop, "actual_pct": float(x["pct"]), "actual_usd": float(x["usd"]),
                                          "base_how": base["how"], "base_ret": base["ret"], "base_exit": base["exit_t"]}
        for nm, w in waves.items():
            rec[f"blk_{nm}"] = w.at_minute(st); e = run_call(B, stop, w, True); rec[f"exit_{nm}_how"] = e["how"]; rec[f"exit_{nm}_ret"] = e["ret"]; rec[f"exit_{nm}_exit"] = e["exit_t"]
        out.append(rec)
    R = pd.DataFrame(out)
    if not len(R): return {"n": 0}
    days = list(range(int(R.t.min() // 86400), int(R.t.max() // 86400) + 1)); res = {"n": int(len(R)), "days": len(days), "base_total": float(R.base_ret.sum()), "actual_pct_sum": float(R.actual_pct.sum() / 100)}
    for nm in ("main", "build"):
        g = R.assign(a=np.where(R[f"blk_{nm}"], 0.0, R.base_ret)); e = R[f"exit_{nm}_ret"]; c = np.where(R[f"blk_{nm}"], 0.0, e)
        res[nm] = {"fix1_blocked": int(R[f"blk_{nm}"].sum()), "fix1_blocked_avg_ret": float(R.base_ret[R[f"blk_{nm}"]].mean()) if R[f"blk_{nm}"].any() else None, "fix1_total": float(g.a.sum()),
                   "fix2_exited": int((R[f"exit_{nm}_how"] == "wave").sum()), "fix2_exited_avg_without": float(R.base_ret[R[f"exit_{nm}_how"] == "wave"].mean()) if (R[f"exit_{nm}_how"] == "wave").any() else None,
                   "fix2_total": float(e.sum()), "both_total": float(c.sum())}
    res["rows"] = [{k: (float(v) if isinstance(v, (np.floating,)) else (bool(v) if isinstance(v, np.bool_) else v)) for k, v in r.items()} for r in R.to_dict("records")]
    return res


def dec15(j, W, waves, kls, now):
    """replay of the two real trades of Dec 15"""
    out = []
    for x in j["referee"]["chal"]["blitz"]["acct"]["closed"]:
        if str(x["side"]).upper() != "SHORT" or x["coin"] not in ("1000SHIB", "SUI") or not x.get("ft") or x["t"] < 1797292800: continue
        ft = int(x["ft"]); st = -(-ft // BAR) * BAR; t = int(x["t"]); cap = int(x.get("maxHold") or 4)
        kl = kls.get(x["coin"])
        if kl is None: kl = kls[x["coin"]] = fetch_coin(x["coin"], t - 7200, now)
        B = bars_for(kl, t, cap, start=st); stop = float(x["stopPct"]); rec = {"coin": x["coin"], "fill": time.strftime("%H:%M", time.gmtime(ft)), "actual_pct": float(x["pct"]), "actual_usd": float(x["usd"])}
        if B is not None:
            b = run_call(B, stop); rec.update({"sim_hold_ret": b["ret"], "sim_hold_how": b["how"]})
            for nm, w in waves.items():
                e = run_call(B, stop, w, True); ex = [int(T) for T in B[0] if w.at_bar(int(T))]
                rec[nm] = {"gate_blocks": w.at_minute(st), "x_at_entry": float(W.x.get(st - BAR, np.nan)), "share_at_entry": float(W.share.get(st - BAR, np.nan)),
                           "exit_how": e["how"], "exit_ret": e["ret"], "exit_time": time.strftime("%H:%M", time.gmtime(e["exit_t"])), "first_wave_bar_close": time.strftime("%H:%M", time.gmtime(ex[0] + BAR)) if ex else None}
        out.append(rec)
    return out


def wave_windows(W, w):
    """times the main wave measure is on (merged runs), to show how often it fires"""
    f = w.f; idx = W.index.values; runs, i = [], 0
    while i < len(f):
        if f[i]:
            k = i
            while k + 1 < len(f) and f[k + 1]: k += 1
            runs.append((int(idx[i] + BAR), int(idx[k] + BAR))); i = k + 1
        else: i += 1
    return [{"from": time.strftime("%m-%d %H:%M", time.gmtime(a)), "to": time.strftime("%m-%d %H:%M", time.gmtime(b)), "minutes": int((b - a) / 60)} for a, b in runs]


if __name__ == "__main__":
    main()
