"""WITNESS HISTORY BACK-FILL (owner, Dec 13 plan A; built Dec 20). Gives every data witness many more PAIRED days for the layered add-on test
(rm/layers.py), honestly out of sample, without touching any live odds, size or trade.

 1. HISTORIC witnesses (macro, onchain, sectors, global, mood, flows, book, liq, cvd, xoi, shock, evolved voters): their models are trained on the
    discovery years and combined on the validation year (windows fixed by the panel: holdout = the newest months), so every row from the holdout
    start on is unseen by them. They score (a) every scored ledger row that has no opinion of theirs yet, and (b) NEW historic candidate rows built
    for the holdout months BEFORE the ledger starts (archive 'ledger_hist': the brain's own odds on those rows are unseen too; same 6-hour grid,
    same bar fields, same outcome rule as the live ledger). Opinions are stored apart in archive 'ledger_wit' ({"p":..,"bf":1}), merged by layers.
 2. LIVE-RECORDED witnesses (recorder, bookfresh, whales, poly, news, auto-*): they learn from the ledger itself, so scoring the ledger with today's
    model would be in-sample. Their back-fill is a WALK-FORWARD refit: each time fold is scored by a model fitted only on earlier rows (48 h embargo),
    with the same strictness as the live fit (whales: the strict delta model with the Dec 13 fixed features). The oldest fold has no past: no opinion.
Nothing here is read by recal, calibration, the Arbiter's bar or any trade. Layers reads it ONLY for the add-on tests of families (never for the
live stack's fit or the without-X checks); a family still needs the day-aware bar + Holm + the owner's Approve + a Monday release."""
import time, numpy as np
from . import config as C

H = 3600; DAY = 86400
EMBARGO = 48 * H
CHUNK_DAYS = 10                 # historic candidate rows are built and scored in chunks of this many days (memory and time stay flat, resumable)
BUDGET = 240.0                  # seconds this step may take in one hourly run (it continues next run)
MIN_TRAIN = 200

def fam(name): return f"witness-{name}"

# ── reading what was stored ───────────────────────────────────────────────────────────────────�
_CACHE = {}
def _mtime(kind):
    from . import archive
    import os
    p = archive._path(kind); return (p, os.path.getmtime(p)) if os.path.exists(p) else None

def wit_cp():
    """{(coin, side, t): {family: {"p", "bf"}}} from archive ledger_wit (cached by file time)"""
    from . import archive
    key = _mtime("ledger_wit")
    if _CACHE.get("wit_key") != key or key is None:
        d = {}
        if key:
            try:
                for r in archive.read("ledger_wit"): d.setdefault((r["coin"], r["side"], r["t"]), {}).update(r.get("cp") or {})
            except Exception: d = {}                                   # a damaged side file never stops the layers
        _CACHE["wit_key"], _CACHE["wit"] = key, d
    return _CACHE["wit"]

def _reset():
    from . import layers as LY
    return LY.LAYER_RESET

def merge_cp(rows):
    """rows with the back-filled opinions added (a LIVE opinion already on the row always wins)"""
    w = wit_cp()
    if not w: return rows
    out = []
    for x in rows:
        k = (x.get("coin"), x.get("side"), x.get("t"))
        if k not in w: out.append(x); continue
        cp = {**w[k], **(x.get("cp") or {})}
        for n, r in _reset().items():                                  # a reset family's OLD live opinion (before the fix) is void: the walk-forward back-fill takes its place
            if x["t"] < r and n in w[k]: cp[n] = w[k][n]
        out.append(dict(x, cp=cp))
    return out

def hist_rows(R=None):
    """historic candidate rows (holdout months before the live ledger), with their back-filled witness opinions; for the add-on tests only.
    Empty until the historic rows are completely built (a half-built history would be extra looks for the sequential bar)."""
    from . import archive
    if R is not None and not (((R.get("layers") or {}).get("witBack") or {}).get("hist") or {}).get("done"): return []
    wit_cp(); key = _mtime("ledger_hist")
    if _CACHE.get("hist_key") != (key, _CACHE.get("wit_key")) or key is None:
        rows = []
        if key:
            try:
                seen = {}
                for x in archive.read("ledger_hist"): seen[(x["coin"], x["side"], x["t"])] = x        # a retried chunk is never counted twice
                rows = merge_cp(list(seen.values()))
            except Exception: rows = []
        _CACHE["hist_key"], _CACHE["hist"] = (key, _CACHE.get("wit_key")), rows
    return _CACHE["hist"]

# ── pure walk-forward scorer for the live-recorded witnesses (tested without any panel) ──────────────────────────────────────
def wf_scores(t, y, base, X, mk, capped, folds=5):
    """expanding walk-forward: fold k is scored by a model fitted on rows earlier than it by the embargo. Returns an array of odds (nan = no opinion).
    t, y, base: arrays over rows (base = the Arbiter's raw odds); X: measurements (rows x cols); mk(): a fresh model; capped(model, base, Xc): odds."""
    from . import livew as LW
    t = np.asarray(t, "int64"); y = np.asarray(y, float); base = np.asarray(base, float); X = np.asarray(X, float)
    out = np.full(len(t), np.nan)
    days = np.unique(t // DAY)
    if len(days) < folds + 1: return out
    cut = [days[int(len(days) * k / folds)] * DAY for k in range(folds)] + [(days[-1] + 1) * DAY]
    for k in range(1, folds):
        tr = t + EMBARGO <= cut[k]; te = (t >= cut[k]) & (t < cut[k + 1])
        if tr.sum() < MIN_TRAIN or not te.any(): continue
        mu = np.nan_to_num(np.nanmean(X[tr], 0)); sd = LW._sd(X[tr])
        Z = lambda M: np.clip(np.nan_to_num((M - mu) / sd), -4, 4)
        Xc = lambda M, b: np.column_stack([LW._lg(b), Z(M)])
        if len(np.unique(y[tr])) < 2: continue
        m = mk().fit(Xc(X[tr], base[tr]), y[tr])
        out[te] = capped(m, base[te], Xc(X[te], base[te]))
    return out

# ── the steps that need the live panel ───────────────────────────────────────────────────────�
def _ledger(R):
    from . import archive
    return [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None and x.get("prob") is not None]

def _index(J, rows):
    import pandas as pd
    return pd.MultiIndex.from_arrays([J.coin, J.t]).get_indexer(pd.MultiIndex.from_arrays([[x["coin"] for x in rows], [x["t"] for x in rows]]))

def _historic_names(B):
    from . import witnesses as W
    out = []
    for n in W.WITNESSES:
        if W.WITNESSES[n].get("live"): continue
        m = W.model(n, B)
        if m and m.get("sides"): out.append(n)
    return out

def _live_names(B):
    from . import witnesses as W
    out = []
    for n in W.WITNESSES:
        if not W.WITNESSES[n].get("live"): continue
        m = W.model(n, B)
        if m and m.get("live") and m.get("sides"): out.append(n)
    return out

def _score_hist_witnesses(J, B, names, side, rows_idx, fams, base):
    """{name: odds array or None} for candidate rows (panel row indexes), the way the live door does it"""
    from . import witnesses as W
    res = {}
    for n in names:
        try:
            p = W.prob_rows(n, side, J, rows_idx, fams, B, base=base)
            res[n] = None if p is None else np.asarray(p, float)
        except Exception: res[n] = None
    return res

def backfill(R, J, B, log=print, budget=BUDGET):
    """one resumable step per hourly run; each part has its own guard so one failing part never blocks the others; returns opinions stored"""
    from . import layers as LY
    t0 = time.time(); S = LY.state(R); wb = S.setdefault("witBack", {}); [wb.setdefault(k, {}) for k in ("hist", "wit", "live", "fail")]
    if J is None or B is None: return 0
    stored = 0
    for name, part in (("ledger", _part_ledger), ("history", _part_hist), ("live-recorded", _part_live)):
        if time.time() - t0 > budget: break
        try: stored += part(R, J, B, wb, t0, budget, log)
        except Exception as e:
            wb["fail"][name] = {"err": str(e)[:120], "n": int((wb["fail"].get(name) or {}).get("n", 0)) + 1}; log(f"witness back-fill ({name}) failed: {e}")
    if stored: log(f"witness back-fill: stored {stored} opinions this run")
    return stored

def _now(): return time.strftime("%Y-%m-%d %H:%M", time.gmtime())

def _part_ledger(R, J, B, wb, t0, budget, log):
    """(1) historic witnesses on the scored ledger rows that lack their opinion (only rows the witness has never seen: from the holdout start on)"""
    from . import archive
    hn = _historic_names(B); todo = [n for n in hn if n not in wb["wit"]]
    led = [x for x in _ledger(R) if x["t"] >= int(B["split"][1])]
    if not todo or not led: return 0
    out = {}; scored_n = set(); idx = _index(J, led); ok = idx >= 0
    for side in ("long", "short"):
        sel = [i for i, x in enumerate(led) if ok[i] and x["side"] == side and x.get("fams")]
        if not sel: continue
        rows = idx[sel]; base = np.array([led[i]["prob"] for i in sel], float)
        names_f = sorted({f for i in sel for f in led[i]["fams"]})
        fams = {f: np.array([float(led[i]["fams"].get(f, led[i]["base"])) for i in sel], float) for f in names_f}
        for n, p in _score_hist_witnesses(J, B, todo, side, rows, fams, base).items():
            if p is None: continue
            scored_n.add(n)
            for j, i in enumerate(sel):
                x = led[i]; live = (x.get("cp") or {}).get(fam(n))
                if live is not None and not (x["t"] < _reset().get(fam(n), 0)) or not np.isfinite(p[j]): continue
                out.setdefault((x["coin"], x["side"], x["t"]), {})[fam(n)] = {"p": round(float(p[j]), 4), "bf": 1}
    if out: archive.keep("ledger_wit", [{"coin": k[0], "side": k[1], "t": k[2], "cp": v} for k, v in out.items()])
    for n in scored_n: wb["wit"][n] = {"rows": sum(1 for v in out.values() if fam(n) in v), "at": _now()}     # a witness with no opinion this run (inputs missing) is tried again next run
    log(f"witness back-fill: {len(out)} ledger rows scored for {', '.join(sorted(scored_n)) or 'nobody'}")
    return len(out)

def _part_hist(R, J, B, wb, t0, budget, log):
    """(2) historic candidate rows for the holdout months before the ledger: base rows once (cursor upTo), each witness's opinion with its own cursor"""
    from . import archive, referee as RF
    hn = _historic_names(B); led = _ledger(R); h = wb["hist"]
    if not hn: return 0
    tmin_led = min([x["t"] for x in led] or [int(J.t_end)]); lo = max(int(J.hold0), int(B["split"][1])); hi = min(int(tmin_led), int(J.t_end) - RF.HORIZON * H)
    if hi <= lo: h["done"] = h.get("done") or _now(); return 0
    wc = h.setdefault("wcur", {}); up = int(h.get("upTo", lo)); stored = 0; a = lo
    if h.get("done") and any(int(wc.get(n, lo)) < hi for n in hn): h.pop("done", None); log("witness back-fill: a new family joined, historic rows re-opened until it is back-filled")   # review Dec 23: never judge on a half-built history
    liquid = set(RF.liquid_coins(J))                               # the live ledger scans only the liquid coins
    while a < hi and time.time() - t0 < budget:
        b = min(hi, a + CHUNK_DAYS * DAY); need_base = a >= up; need_w = [n for n in hn if int(wc.get(n, lo)) <= a]
        if need_base or need_w:
            if int(h.get("fails", {}).get(str(a), 0)) >= 3: a = b; continue                    # a chunk that keeps failing is skipped (logged), never blocks the rest
            try:
                rows = RF._rows(J, a, b, every=6); rows = rows[np.isin(J.coin[rows], list(liquid))]
                if len(rows):
                    Sx = RF.score(J, B, rows); REG = RF.regimes(J, np.unique(J.t[rows])); hist = []; wits = []
                    for side_name, sd in B["sides"].items():
                        sgn = 1 if side_name == "long" else -1; stp = RF.stop_pct(J.dvol[rows]); y, ret = RF.barrier(J, rows, sgn, RF.TARGET, stp, RF.HORIZON)
                        be = RF.breakeven(stp); prob = np.asarray(Sx[side_name]["prob"], float); fp = {f: np.asarray(v, float) for f, v in Sx[side_name]["fams"].items()}
                        nfor = sum((v >= sd["base"] + 0.03).astype(int) for v in fp.values()); nag = sum((v <= sd["base"] - 0.03).astype(int) for v in fp.values())
                        P = _score_hist_witnesses(J, B, need_w, side_name, rows, fp, prob) if need_w else {}
                        for j, i in enumerate(rows):
                            if not np.isfinite(ret[j]) or not np.isfinite(be[j]): continue
                            k = (str(J.coin[i]), side_name, int(J.t[i]))
                            if need_base: hist.append({"t": k[2], "coin": k[0], "side": side_name, "prob": round(float(prob[j]), 3), "be": round(float(be[j]), 3), "stop": round(float(stp[j]), 4),
                                         "need": round(float(be[j]) + float(sd["margin"]), 3), "nfor": int(nfor[j]), "nag": int(nag[j]), "reg": REG.get(k[2]), "unf": bool(Sx[side_name]["unfamiliar"][j]),
                                         "base": round(float(sd["base"]), 3), "y": int(y[j]), "ret": round(float(ret[j]), 4), "hist": 1, "fams": {f: round(float(v[j]), 3) for f, v in fp.items()}})
                            cp = {fam(n): {"p": round(float(p[j]), 4), "bf": 1} for n, p in P.items() if p is not None and np.isfinite(p[j])}
                            if cp: wits.append({"coin": k[0], "side": side_name, "t": k[2], "cp": cp})
                    if hist: archive.keep("ledger_hist", hist); h["rows"] = int(h.get("rows", 0)) + len(hist)
                    if wits: archive.keep("ledger_wit", wits); stored += len(wits)
                if need_base: h["upTo"] = up = b
                for n in need_w: wc[n] = b
            except Exception as e:
                h.setdefault("fails", {})[str(a)] = int(h.get("fails", {}).get(str(a), 0)) + 1; log(f"witness back-fill: history chunk failed: {e}"); break
        a = b
    if up >= hi and not h.get("done") and all(int(wc.get(n, lo)) >= hi for n in hn): h["done"] = _now(); log(f"witness back-fill: historic candidate rows done ({h.get('rows', 0)} rows)")
    return stored

def _part_live(R, J, B, wb, t0, budget, log):
    """(3) live-recorded witnesses: walk-forward on the ledger (a failed one is retried, up to 5 times)"""
    from . import archive
    led = _ledger(R); n_ok = 0
    for n in _live_names(B):
        e = wb["live"].get(n)
        if (e and "error" not in e) or (e and int(e.get("tries", 0)) >= 5) or time.time() - t0 > budget: continue
        try: k = _walk_live(R, J, B, n, led, archive); wb["live"][n] = {"rows": k, "at": _now()}; n_ok += k
        except Exception as ex: wb["live"][n] = {"error": str(ex)[:100], "tries": int((e or {}).get("tries", 0)) + 1, "at": _now()}; log(f"witness back-fill: {n} failed: {ex}")
    return n_ok

def _walk_live(R, J, B, name, led, archive):
    from . import witnesses as W, livew as LW
    m = W.model(name, B); cols = [c for c in (m.get("cols") or []) if c in J.P.columns]
    if len(cols) < 2: return 0
    mk = (lambda: LW._DeltaLR()) if LW.LIVE[name].get("strict") else (lambda: __import__("sklearn.linear_model", fromlist=["x"]).LogisticRegression(C=0.3, max_iter=500))
    t0 = (LW.first_t(name) or 0) + 2 * DAY; out = []
    for side in m["sides"]:
        d = sorted([x for x in led if x["side"] == side and x["t"] >= t0], key=lambda x: x["t"])
        if len(d) < 3 * MIN_TRAIN: continue
        idx = _index(J, d); ok = idx >= 0; d = [x for x, o in zip(d, ok) if o]; idx = idx[ok]
        X = np.column_stack([J.P[c].values[idx] for c in cols]).astype(float)
        keep = np.isfinite(X).mean(1) >= 0.5; d = [x for x, k in zip(d, keep) if k]; X = X[keep]
        if len(d) < 3 * MIN_TRAIN: continue
        p = wf_scores([x["t"] for x in d], [x["y"] for x in d], [x["prob"] for x in d], X, mk, LW._capped)
        for x, q in zip(d, p):
            live = (x.get("cp") or {}).get(fam(name))
            if np.isfinite(q) and (live is None or x["t"] < _reset().get(fam(name), 0)): out.append({"coin": x["coin"], "side": side, "t": x["t"], "cp": {fam(name): {"p": round(float(q), 4), "bf": 1}}})
    archive.keep("ledger_wit", out); return len(out)
