"""THE REFEREE: one brain that weighs every kind of evidence, picks at most ONE trade a day, and manages it by evidence.

Question it answers for every coin, long AND short:  "will this reach +2% before its stop (within 48h)?"
  - the stop sits outside the coin's normal noise: 1.25x its usual daily move, kept between 1.5% and 4% (far inside liquidation)
How it decides (all learned from the past only, never from the future):
  1. FAMILIES of independent evidence each give a probability: positioning, flow, trend/structure, volatility, market mood,
     invented measurements, and "similar moments" (the 50 most similar past situations).        -> trained on the DISCOVERY years
  2. A small combiner learns how much to trust each family (and when).                         -> trained on the VALIDATION year
  3. FINAL EXAM: the whole policy is replayed on the newest months it has never seen.            -> its honest record
  4. Live: A-grade = clearly above break-even AND >=2 families agree AND <=1 against; B-grade = smaller edge (after 18:00 UTC only).
     Unfamiliar situations (unlike anything in history) are skipped.
Champion rules' votes are SHOWN on the evidence card but NOT learned from: those rules were chosen on the same years (leakage).
Trade management: hard stop; at +2% half is taken and the stop goes to break-even; the rest is held or closed by an EXIT model
("from here, +1% more before -1%?"); one add-on to a confirmed winner; max 72h. Sizing by risk: a full loss costs ~4% (A) / 2% (B)
of the account, margin capped at 20%, 10x isolated. A kill switch pauses it if live results fall far below what the exam predicted."""
import os, math, time, json, numpy as np, pandas as pd
from . import config as C

H = 3600; TARGET = 0.02; HORIZON = 48; STOP_K, STOP_LO, STOP_HI = 1.25, 0.015, 0.04; LEV = 10; MAX_MARGIN = 0.20
RISK = {"A": 0.04, "B": 0.02}; FLAT_RISK = 0.02; MAX_HOLD = 72; START = 500.0; TOP_LIQUID = 40
MODEL_PATH = lambda: f"{C.DATA_DIR}/models/referee.joblib"

FAMILIES = {
    "positioning": ["p_glob", "p_glob24", "p_topPos", "p_topPos24", "p_topAcc", "p_oi1", "p_oi4", "p_oi24", "p_oiz", "x_glob", "x_topPos", "x_oi24"],
    "flow": ["p_timb1", "p_timb4", "p_timb24", "p_tk1", "p_tk4", "p_vr", "x_timb24"],
    "trend": ["p_r1", "p_r4", "p_r24", "p_r72", "p_r168", "p_pos24", "don20", "p_tr50", "emat", "emax", "rsi14", "bbz", "adx14", "streak", "x_r24", "x_r168"],
    "volatility": ["p_vol24", "p_volr", "x_vol24", "p_adx14", "p_bbz"],
    "leverage": ["p_basis", "p_basis24", "p_hlprem", "p_hlprem24", "p_hlfund24"],
    "realmoney": ["p_sshare", "p_sshare7", "p_stimb24", "p_basis"],
    "mood": ["p_btc_r1", "p_btc_r24", "p_fg", "p_fg7", "p_cbp", "p_cbp24", "p_dvol", "p_dvol24", "p_dvole", "p_stab7", "hour", "dow"],
}
KNN_FEATS = ["p_r4", "p_r24", "p_r72", "p_vol24", "p_oi24", "p_glob", "p_topPos", "p_timb4", "p_pos24", "p_btc_r24", "p_basis"]

def fam_cols(P, changes=None):
    """the brain's groups of measurements; changes = the owner's approved re-homes / removals of invented formulas (rm/approved.py)"""
    out = {f: [c for c in cols if c in P.columns] for f, cols in FAMILIES.items()}
    inv = sorted(c for c in P.columns if c.startswith("p_u_"))
    if inv: out["invented"] = inv
    if changes:
        from .approved import fams_with
        return fams_with(out, changes)
    return {f: c for f, c in out.items() if len(c) >= 2}

def stop_pct(dvol): return np.clip(STOP_K * dvol, STOP_LO, STOP_HI)
def breakeven(stop): return (stop + C.FEE) / (TARGET + stop)        # win rate needed at +2% target vs this stop, after costs

def barrier(J, rows, side, target, stop, horizon):
    """first touch: 1 = target first, 0 = stop first or time-out; also the realised return (after costs). Stops checked first."""
    rows = np.asarray(rows); e = J.O[rows]; n = len(rows)
    y = np.zeros(n, np.int8); ret = np.full(n, np.nan); open_ = np.ones(n, bool); last = J.last[rows]
    tg = e * (1 + side * target); st = e * (1 - side * stop)
    for j in range(horizon):
        k = rows + j; ok = open_ & (k <= last)
        if not ok.any(): break
        kk = np.where(ok, k, rows)
        hi, lo = J.H[kk], J.L[kk]
        s_hit = ok & ((lo <= st) if side > 0 else (hi >= st)); t_hit = ok & ~s_hit & ((hi >= tg) if side > 0 else (lo <= tg))
        ret[s_hit] = -stop[s_hit] - C.FEE; y[t_hit] = 1; ret[t_hit] = target - C.FEE
        open_ &= ~(s_hit | t_hit)
        ended = open_ & (k == last)                    # the coin's data ends (delisting / newest hour): close at that bar
        if ended.any(): ret[ended] = side * (J.Cl[k[ended]] / e[ended] - 1) - C.FEE; open_ &= ~ended
    k = np.minimum(rows + horizon - 1, last); rem = open_
    ret[rem] = side * (J.Cl[k[rem]] / e[rem] - 1) - C.FEE
    return y, ret

def _rows(J, t_lo, t_hi, every=3):
    P = J.P; m = (J.t >= t_lo) & (J.t < t_hi) & np.isfinite(J.dvol) & np.isfinite(J.O) & (J.t % (every * H) == 0)
    m &= ~P.coin.isin(C.DEAD).values
    return np.flatnonzero(m)

def _X(P, rows, cols):
    """only the needed rows, column by column (never materialise the whole table: memory stays flat)"""
    rows = np.asarray(rows)
    return np.column_stack([P[c].values[rows].astype(np.float32, copy=False) for c in cols]) if len(cols) else np.empty((len(rows), 0), np.float32)

REGIME_OF = {}      # study hook: hour -> regime label, filled by the study before diag training (empty = all "?")

def _sub_importance(P, models, fams, kcols, nn, Dy, Vr, Vy, n=1000, ref_max=50000, deadline=None):
    """HOW MUCH EACH MEASUREMENT MATTERS inside its group (owner, Dec 13: voters board). Diagnostic only, saved next to the weights: it never
    touches a fitted model. On a fixed sample of the VALIDATION rows, shuffle one measurement at a time and see how much the group's log-loss
    gets worse (permutation importance, never below 0). The 'similar moments' group does the same on its nearest-neighbour inputs.
    Bounded: at most n validation rows, at most ref_max reference rows for the neighbour part, and after `deadline` (a time.time() value) it stops and keeps what it has."""
    late = lambda: deadline is not None and time.time() > deadline
    rng = np.random.default_rng(1); sel = rng.choice(len(Vr), min(n, len(Vr)), replace=False); rows = np.asarray(Vr)[sel]; y = np.asarray(Vy)[sel].astype(float)
    ll = lambda p: float(-np.mean(y * np.log(np.clip(p, 1e-3, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-3, 1))))
    out = {}
    for f, cols in fams.items():
        X0 = _X(P, rows, cols); b0 = ll(models[f].predict_proba(X0)[:, 1]); imp = {}
        for k, c in enumerate(cols):
            if late(): break
            Xs = X0.copy(); Xs[:, k] = rng.permutation(Xs[:, k]); imp[c] = round(max(0.0, ll(models[f].predict_proba(Xs)[:, 1]) - b0), 6)
        out[f] = imp
    if len(kcols) and not late():
        if getattr(nn, "n_samples_fit_", 0) > ref_max:                 # a smaller, throw-away neighbour index: the fitted one is never touched
            from sklearn.neighbors import NearestNeighbors
            ix = np.sort(rng.choice(nn.n_samples_fit_, ref_max, replace=False)); nn = NearestNeighbors(n_neighbors=nn.n_neighbors).fit(nn._fit_X[ix]); Dy = np.asarray(Dy)[ix]
        Q0 = np.nan_to_num(_X(P, rows, kcols), nan=0.5); b0 = ll(Dy[nn.kneighbors(Q0)[1]].mean(1)); imp = {}
        for k, c in enumerate(kcols):
            if late(): break
            Qs = Q0.copy(); Qs[:, k] = rng.permutation(Qs[:, k]); imp[c] = round(max(0.0, ll(Dy[nn.kneighbors(Qs)[1]].mean(1)) - b0), 6)
        out["similar"] = imp
    return out

def train(J, log=print, drop=None, only=None, diag=False, importance=False, changes=None):
    """fit families (discovery) -> combiner (validation) -> final exam (newest months). Returns a model bundle.
    Study options (defaults change nothing live): drop = one family or "similar" left out; only = a function(J, rows) -> mask
    that keeps only some rows (e.g. one regime); diag = add the final exam split by regime. importance = also compute the voters-board
    permutation importance (opt-in: only the weekly live retrain asks; capped at 90 s in all; never changes a fitted model)."""
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    from sklearn.linear_model import LogisticRegression
    from sklearn.neighbors import NearestNeighbors
    t0 = time.time(); P = J.P; fams = fam_cols(P, changes); tmin = int(J.t.min())
    if drop in fams: fams = {f: c for f, c in fams.items() if f != drop}
    D, V, X_ = _rows(J, tmin, J.val0), _rows(J, J.val0, J.hold0), _rows(J, J.hold0, J.t_end - HORIZON * H)
    if only is not None: D, V, X_ = (r[only(J, r)] for r in (D, V, X_))
    bundle = {"fams": fams, "sides": {}, "trainedAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "split": [int(J.val0), int(J.hold0), int(J.t_end)]}
    kcols = [c for c in KNN_FEATS if c in P.columns]
    for side, name in ((1, "long"), (-1, "short")):
        sd = {}
        lab = {}
        for nm, rows in (("D", D), ("V", V), ("X", X_)):
            stp = stop_pct(J.dvol[rows]); y, r = barrier(J, rows, side, TARGET, stp, HORIZON); lab[nm] = (rows, y, r, stp)
        Dr, Dy = lab["D"][0], lab["D"][1]; base = float(Dy.mean())
        models = {}
        for f, cols in fams.items():
            m = HGB(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=300, l2_regularization=1.0, early_stopping=False, random_state=0)
            models[f] = m.fit(_X(P, Dr, cols), Dy)
        # similar moments: 50 nearest past situations (discovery years)
        KX = np.nan_to_num(_X(P, Dr, kcols), nan=0.5); nn = NearestNeighbors(n_neighbors=50).fit(KX)
        dist, _ = nn.kneighbors(KX[np.random.default_rng(0).choice(len(KX), min(20000, len(KX)), replace=False)])
        sd.update({"models": models, "knn": nn, "knnY": Dy.astype(np.float32), "knnCols": kcols, "unfamiliar": float(np.percentile(dist.mean(1), 97)), "base": base})
        def fam_probs(rows):
            out = {f: models[f].predict_proba(_X(P, rows, cols))[:, 1] for f, cols in fams.items()}
            Q = np.nan_to_num(_X(P, rows, kcols), nan=0.5); d, ix = nn.kneighbors(Q)
            if drop != "similar": out["similar"] = Dy[ix].mean(1)
            return out, d.mean(1)
        lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))
        Vr, Vy = lab["V"][0], lab["V"][1]; Vp, _ = fam_probs(Vr); order = list(Vp)
        comb = LogisticRegression(C=0.5, max_iter=500).fit(np.column_stack([lg(Vp[f]) for f in order]), Vy)
        sd.update({"comb": comb, "order": order, "weights": {f: round(float(w), 3) for f, w in zip(order, comb.coef_[0])}})
        try:
            if importance: sd["importance"] = _sub_importance(P, models, fams, kcols, nn, Dy, Vr, Vy, deadline=time.time() + 45)         # Dec 17 fix: the 45 s clock starts HERE (it started when train() began, so it had always run out and every group came back empty); diagnostic, saved with the weights (shown on the voters board)
        except Exception as e: log(f"   sub-voter importance skipped: {e}")
        # choose the safety margin above break-even on the VALIDATION year (learned, not hand-set)
        Vprob = comb.predict_proba(np.column_stack([lg(Vp[f]) for f in order]))[:, 1]; Vbe = breakeven(lab["V"][3])
        best_m, best_g = 0.1, -1e9
        for mg in (0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15):
            pick = Vprob >= Vbe + mg
            if pick.sum() >= 30:
                g = _policy(J, Vr[pick], lab["V"][2][pick], Vprob[pick], lab["V"][3][pick])["monthly"]
                if g is not None and g > best_g: best_g, best_m = g, mg
        sd["margin"] = best_m; sd["valMonthly"] = round(best_g, 2) if best_g > -1e9 else None
        sd["off"] = not (best_g > 0)                  # no edge on the validation year -> this side abstains entirely
        # FINAL EXAM on the newest months: everything frozen
        Xr, Xy, Xret, Xstp = lab["X"]; Xp, Xd = fam_probs(Xr); Xprob = comb.predict_proba(np.column_stack([lg(Xp[f]) for f in order]))[:, 1]
        cal = pd.DataFrame({"p": Xprob, "y": Xy}); cal["bin"] = pd.cut(cal.p, [0, .4, .5, .55, .6, .65, .7, 1])
        sd["calibration"] = [[str(b), int(len(g)), round(float(g.p.mean()), 3) if len(g) else None, round(float(g.y.mean()), 3) if len(g) else None] for b, g in cal.groupby("bin", observed=False)]
        pick = (Xprob >= breakeven(Xstp) + best_m) & (Xd <= sd["unfamiliar"])
        sd["exam"] = _policy(J, Xr[pick], Xret[pick], Xprob[pick], Xstp[pick])
        sd["exam"]["base"] = round(float(Xy.mean()), 3); sd["exam"]["n_candidates"] = int(len(Xr))
        if diag and len(Xr):
            rg = np.array([REGIME_OF.get(int(t), "?") for t in J.t[Xr]]); byr = {}
            for g in sorted(set(rg)):
                m = pick & (rg == g)
                e = _policy(J, Xr[m], Xret[m], Xprob[m], Xstp[m]) if m.sum() else {"trades": 0, "monthly": None}
                cb = pd.cut(pd.Series(Xprob[rg == g]), [0, .5, .55, .6, .65, 1.0])
                cal = pd.DataFrame({"p": Xprob[rg == g], "y": Xy[rg == g], "b": cb.values})
                byr[g] = {"n": int((rg == g).sum()), "exam": e, "bins": [[str(b), int(len(x)), round(float(x.p.mean()), 3) if len(x) else None, round(float(x.y.mean()), 3) if len(x) else None] for b, x in cal.groupby("b", observed=False)]}
            sd["byRegime"] = byr
        # go / no-go: a side trades with paper money only if it ALSO made money on the final exam with enough trades.
        # Otherwise it only "shadows" (decisions are logged, not traded) until a weekly retrain passes.
        ex = sd["exam"]; sd["live"] = (not sd["off"]) and (ex.get("trades") or 0) >= 15 and (ex.get("monthly") or -1) > 0
        sd["why"] = ("trades" if sd["live"] else "no edge on the validation year" if sd["off"] else
                     f"failed its final exam ({ex.get('trades')} trades, {ex.get('monthly')}%/month)" if (ex.get("trades") or 0) >= 15 else f"too few exam trades ({ex.get('trades')})")
        # EXIT model: from any hour, +1% more before -1% within 24h
        ey, _ = barrier(J, Dr, side, 0.01, np.full(len(Dr), 0.01), 24)
        allc = sorted({c for f, cols in fams.items() if f != "invented" for c in cols})      # invented measurements can retire: not in the exit model
        sd["exit"] = HGB(max_iter=120, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=300, early_stopping=False, random_state=0).fit(_X(P, Dr, allc), ey)
        sd["exitCols"] = allc
        bundle["sides"][name] = sd
        log(f"   referee {name}: base rate {base:.3f}, margin {best_m}, exam {sd['exam']}, weights {sd['weights']}")
    bundle["secs"] = round(time.time() - t0); bundle["coins"] = int(P.coin.nunique())
    return bundle

def _policy(J, rows, rets, probs, stops):
    """the daily policy, exactly as live: the FIRST qualifying trade of each UTC day, sized by risk (full loss ~4% of the account),
    position at most 2x the account (20% margin x 10x). Simple version: no partial exits (those only add on top)."""
    if len(rows) == 0: return {"trades": 0, "win": None, "monthly": None}
    df = pd.DataFrame({"t": J.t[rows], "day": J.t[rows] // 86400, "r": rets, "p": probs, "s": stops}).sort_values(["t", "p"], ascending=[True, False]).groupby("day").head(1)
    r = df.r.values; expo = np.minimum(RISK["A"] / df.s.values, MAX_MARGIN * LEV)
    acct = np.maximum(r * expo, -MAX_MARGIN)                    # isolated margin: never more than the margin is lost
    days = max(1, (df.day.max() - df.day.min() + 1)); per_month = len(df) / days * 30.4
    g = float(np.mean(np.log1p(acct))); monthly = math.expm1(g * per_month)
    return {"trades": int(len(df)), "win": round(float((r > 0).mean()) * 100, 1), "avg": round(float(r.mean()) * 100, 3), "perMonth": round(float(per_month), 1), "monthly": round(float(monthly) * 100, 2)}

def save(bundle):
    import joblib
    os.makedirs(os.path.dirname(MODEL_PATH()), exist_ok=True); joblib.dump(bundle, MODEL_PATH() + ".tmp", compress=3); os.replace(MODEL_PATH() + ".tmp", MODEL_PATH())

def load():
    import joblib
    try: return joblib.load(MODEL_PATH()) if os.path.exists(MODEL_PATH()) else None
    except Exception: return None

def score(J, B, rows, damp=None):
    """probabilities, family opinions and familiarity for candidate rows, both sides. `damp` (live trading only, never in exams):
    {side: {family: d}} shrinks a drifting family's vote toward 'no opinion' by d (0..0.5); its raw opinion is still reported."""
    P = J.P; out = {}
    lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))
    for name, sd in B["sides"].items():
        fp = {}
        for f, cols in B["fams"].items():
            if all(c in P.columns for c in cols): fp[f] = sd["models"][f].predict_proba(_X(P, rows, cols))[:, 1]
            else: fp[f] = np.full(len(rows), sd["base"])
        Q = np.nan_to_num(_X(P, rows, sd["knnCols"]), nan=0.5); d, ix = sd["knn"].kneighbors(Q); fp["similar"] = sd["knnY"][ix].mean(1)
        dm = (damp or {}).get(name) or {}; lb = float(lg(np.array([sd["base"]]))[0])
        prob = sd["comb"].predict_proba(np.column_stack([lb + (lg(fp[f]) - lb) * (1 - dm.get(f, 0.0)) for f in sd["order"]]))[:, 1]
        out[name] = {"prob": prob, "fams": fp, "dist": d.mean(1), "unfamiliar": d.mean(1) > sd["unfamiliar"]}
    return out

def grade(prob, fams, base, margin, be, unfamiliar):
    if unfamiliar: return None
    sup = sum(1 for f, p in fams.items() if p >= base + 0.03); against = sum(1 for f, p in fams.items() if p <= base - 0.03)
    if prob >= be + margin and sup >= 2 and against <= 1: return "A"
    if prob >= be + margin / 2 and sup >= 2 and against <= 2: return "B"
    return None

def liquid_coins(J, n=TOP_LIQUID):
    P = J.P
    if "_qv24" not in P.columns: return set(P.coin.unique()) - set(C.DEAD)
    recent = P[P.t >= J.t.max() - 30 * 86400]
    s = recent.groupby("coin")["_qv24"].median().drop(labels=list(C.DEAD), errors="ignore").sort_values(ascending=False)
    return set(s.index[:n])

def votes(mem, J, rows):
    """which champion rules fire on these rows (shown, not learned from)"""
    out = {int(i): [] for i in rows}; rs = set(int(i) for i in rows)
    for k, t in mem["tests"].items():
        if t["status"] != "champion" or t["h"]["kind"] not in ("event", "union"): continue
        for i, sd, _ in J.raw_entries(t["h"], t_lo=int(J.t[rows].min()) - 1 if len(rows) else None):
            if i in rs: out[i].append(("L" if sd > 0 else "S") + str(t.get("no")))
    return out

# ── the account ─────────────────────────────────────────────────────────────────────────────────
def _restore_of(R, n):
    """one-time restore of shadow accounts wiped on Nov 16 (rm/restore_1328.json), applied once per contestant"""
    import os
    done = R.setdefault("restored1328", [])
    if n in done: return None
    try: rs = json.load(open(os.path.join(os.path.dirname(__file__), "restore_1328.json"))).get(n)
    except Exception: return None
    if rs: done.append(n)
    return rs

def new_acct(J, now_iso, start=START):
    return {"born": now_iso, "start": start, "cash": start, "lastT": int(J.t.max()) - H, "open": [], "closed": [], "curve": [[int(J.t.max()), start]],
            "decisions": [], "paused": None}

def step(mem, J, now_iso, log=print, problems=None, after_entries=None):
    from . import challengers as CH
    R = mem.setdefault("referee", {}); B = load(); Hd = CH.load_heads(B) if B is not None else None
    from . import lanes as LN
    D1 = R.get("acct")             # owner, Dec 11/12: the one-trade-a-day account is REMOVED: no new entries; its open trades finish, then it is archived whole
    newest = int(J.t.max())
    chal = CH.sync(R, B, Hd=Hd) if B is not None else {}
    champ_cfg = CH.cfg_of(R, "champion")
    for n, tag in RESET_ONCE:                                           # owner, Nov 25 / Nov 28: the old records are parked (kept in R['parked']) and the account restarts clean
        c = chal.get(n); done = R.setdefault("resetDone", [])
        if c and c.get("acct") and f"{n}@{tag}" not in done:
            a = c["acct"]; R.setdefault("parked", {})[f"{n}-{tag}"] = {"parkedAt": now_iso, "start": a.get("start"), "equity": a.get("equity", a.get("cash")), "closed": a.get("closed", [])[-60:], "rotations": a.get("rotations", [])[-30:]}
            c.pop("acct"); done.append(f"{n}@{tag}"); log(f"challengers: {n} parked and reset ({tag})")
    for n, why in CH.PARKED.items():                                   # owner, Nov 30: duplicates park (history kept in R['parked'], no new trades)
        c = chal.get(n)
        if c is None: continue
        if c.get("acct"):
            a = c.pop("acct"); R.setdefault("parked", {})[f"{n}-duplicate-Nov30"] = {"parkedAt": now_iso, "why": why, "start": a.get("start"), "equity": a.get("equity", a.get("cash")), "closed": a.get("closed", [])[-60:]}
            log(f"challengers: {n} parked as a duplicate")
        c["parked"] = why
    for n in CH.restore_list(R, chal):                                  # Nov 30: the first duplicate rule was too loose; these go back in, with their record
        rec_key = sorted(k for k in R["parked"] if k.startswith(f"{n}-auto-"))[-1]; rec = R["parked"][rec_key]
        try:
            c = chal[n]; c.pop("parked", None); a = new_acct(J, now_iso); eq = float(rec.get("equity") or a.get("cash") or 500.0)
            a["equity"] = eq; a["cash"] = eq; a["closed"] = list(rec.get("closed") or []); a["open"] = list(rec.get("open") or []); a["restoredFrom"] = rec_key
            c["acct"] = a; log(f"review: {n} restored (its duplicate park came from the old rule); record kept in {rec_key}")
        except Exception as e: log(f"review: could not restore {n}: {str(e)[:120]}")
    CH.review(R, chal, newest, now_iso, log)                            # owner, Nov 30: automatic duplicate / stalled / losing review
    try: LN.flat_restart_once(R, log)
    except Exception as e: (problems.append(f"flat restart: {str(e)[:80]}") if problems is not None else None)
    for n, c in chal.items():
        if c["kind"] in ("policy", "record") and "acct" not in c and not c.get("parked"):
            _ar = LN.arbiter_acct(R) or {}
            c["acct"] = new_acct(J, now_iso); c["acct"].update(champAtBirth=_ar.get("equity", _ar.get("cash", START)), bornT=newest)
    A = LN.arbiter_acct(R)                                              # THE Arbiter's paper record (Active Arbiter v2): kill switch, journal, post-mortems
    if A is None: A = chal.setdefault("active", {"kind": "record", "change": {"active": True}})["acct"] = new_acct(J, now_iso)
    LN.rebase_once(R, log)
    try: LN.trim_parked(R)
    except Exception as e: (problems.append(f"parked trim: {str(e)[:80]}") if problems is not None else None)
    for n, c in chal.items():                                          # owner, Nov 17: give back the progress wiped on Nov 16 (13:28 UTC dashboard)
        rs = _restore_of(R, n) if c.get("acct") else None
        if rs:
            a = c["acct"]; f = 1 + rs["growth"] / 100
            a["cash"] *= f; a["equity"] = a.get("equity", a["cash"] / f) * f; a["curve"] = [[t, v * f] for t, v in a.get("curve", [])]
            a["champAtBirth"] = a.get("champAtBirth", A.get("equity", A["cash"])) / (1 + rs["champGrowth"] / 100)
            a["carried"] = {k: rs[k] for k in ("trades", "maxDD", "champDD", "growth", "champGrowth")}; a["carried"]["from"] = "2026-11-16 13:28 UTC dashboard"
            if rs.get("born"): c["born"] = rs["born"]
            log(f"referee: {n} restored to its Nov 16 progress ({rs['growth']:+.2f}%, {rs['trades']} trades)")
    accts = ([("champion", D1, champ_cfg)] if D1 else []) + [(n, c["acct"], CH.cfg_of(R, n)) for n, c in chal.items() if c.get("acct")]
    scan_from = int(R.get("scanT") or (D1 or A)["lastT"])              # the hours not yet scanned (was the one-a-day account's own cursor)
    try:
        from . import guard; R["guardApply"] = guard.apply(R, log)
    except Exception as e: R["guardApply"] = {"error": str(e)[:120]}
    # 1) manage open trades hour by hour on the new bars (every account)
    for _, AA, _cfg in accts:
        for p in list(AA["open"]): _manage(J, B, p, AA, newest)
        if AA.get("pairs"):
            from . import specialists; specialists.manage_pairs(J, AA, newest)
        if AA.get("runs"):
            from . import specialists; specialists.manage_runs(J, AA, newest)
    try:                                                               # owner, Dec 10: re-grade exits booked before the fill (once, resumes each run)
        from . import regrade; rg = regrade.run(R, log)
        if not rg.get("finished"): log(f"referee: re-grade in progress, {rg.get('pending')} trades left")
    except Exception as e: log(f"referee: re-grade failed: {e}")
    # 2) look for trades in the hours that arrived since the last run
    if B is not None and newest > scan_from:
        live = liquid_coins(J)
        rows = np.flatnonzero((J.t > scan_from) & (J.t <= newest) & np.isin(J.coin, list(live)) & np.isfinite(J.dvol) & np.isfinite(J.O))
        if len(rows):
            S = score(J, B, rows, damp={s: {f: v["d"] for f, v in d.items()} for s, d in (R.get("damp") or {}).items() if d and not s.startswith("_")}); V = votes(mem, J, rows); REG = regimes(J, np.unique(J.t[rows])); R["regimeNow"] = REG.get(int(J.t[rows].max()))
            R["_votes"] = {int(k): v for k, v in V.items() if v}
            look = []; newest_rows = np.flatnonzero(J.t[rows] == J.t[rows].max())
            LAY = {name: layered_raw(R, B, Hd, name, J, rows, S, np.asarray(S[name]["prob"], float), REG) for name in B["sides"]}   # phase E: the stack's odds
            for pos in newest_rows:
                i = int(rows[pos]); stp = float(stop_pct(J.dvol[i])); be = breakeven(stp)
                for name, sd in B["sides"].items():
                    fp = {f: float(v[pos]) for f, v in S[name]["fams"].items()}
                    pr = float(np.clip(float(LAY[name][pos]) + _online_interact_adj(R, name, fp, sd["base"]), 0.01, 0.99))
                    sup = [f for f, p in fp.items() if p >= sd["base"] + 0.03]; ag = [f for f, p in fp.items() if p <= sd["base"] - 0.03]
                    row = {"coin": str(J.coin[i]), "side": name.upper(), "prob": round(pr, 3), "for": sup, "against": ag,
                           "unfamiliar": bool(S[name]["unfamiliar"][pos]), "off": not side_live(R, name, sd, REG.get(int(J.t[i]))),
                           "regime": REG.get(int(J.t[i])), "need": round(be + margin_of(R, name, sd), 3), "px": float(J.O[i]), "stopPct": round(stp, 4),
                           "grade": grade(pr, fp, sd["base"], margin_of(R, name, sd), be, S[name]["unfamiliar"][pos]),
                           "fams": {f: round(p, 3) for f, p in fp.items()}, "base": round(float(sd["base"]), 3), "unf": bool(S[name]["unfamiliar"][pos])}
                    bs = CH.best_shape(Hd, name, {f: [v] for f, v in fp.items()}, sd["order"], [stp]) if Hd else None
                    if bs:                                                     # what the shape challenger would do with the same evidence
                        T_, Hz_, pt_, ev_ = bs[0]; h = Hd["sides"][name]
                        row["shape"] = {"target": round(T_, 4), "hours": Hz_, "prob": round(pt_, 3), "need": round((stp + C.FEE) / (T_ + stp) + h["margin"], 3)}
                    look.append(row)
            look.sort(key=lambda x: (x["off"], -(x["prob"] - x["need"])))
            keep = [x for x in look if not x["off"]][:6] + [x for x in look if x["off"]][:3]
            R["look"] = {"t": int(J.t[rows].max()), "at": now_iso, "rows": keep, "scanned": int(len(newest_rows))}
            _shadow_add(J, B, R, rows, S, REG)
            _ledger_add(J, B, R, rows, S, REG, Hd, V)
            ctx = {"corr": _corr(J, newest), "live": None}
            try:
                from . import bocpd; bocpd.update(R, J)
            except Exception as e:
                if problems is not None: problems.append(f"changepoint watch: {str(e)[:100]}")
            REG2 = None
            try:
                from . import compass
                REG2 = compass.regimes2(J, np.unique(J.t[rows])); R["trend2Now"] = REG2.get(int(J.t[rows].max()))
            except Exception as e: R["trend2Now"] = f"unavailable: {e}"
            try:                                                           # market-type readers race on what the market actually does next (records only)
                from . import tide as TD; TD.contest(J, R, REG, REG2, int(J.t[rows].max()))
            except Exception as e:
                if problems is not None: problems.append(f"tide reader: {str(e)[:100]}")
            for n, AA, cfg in accts:
                if AA.get("paused") or n == "champion": continue          # the removed one-a-day account opens nothing new
                RG = REG2 if (cfg.get("trend") == "v2" and REG2) else REG             # the trend-reader challenger sees the market through the new reader
                if cfg.get("spec"):
                    from . import specialists; specialists.trade(J, B, R, AA, cfg, rows, S, RG, V, now_iso, newest, ctx)
                else: _trade(J, B, R, Hd, AA, cfg, rows, S, RG, V, now_iso, newest, ctx, log)
    if after_entries is not None:                                      # Dec 14 (speed only): every account has decided; the caller (run.py) places the REAL order NOW, before the bookkeeping below
        try: after_entries()                                           # (layers refit, challenger review, voters board ... change no entry that was just decided). Never raises into step.
        except Exception as e: (problems.append(f"after-entries hook: {str(e)[:100]}") if problems is not None else None)
    for _, AA, _cfg in accts: AA["lastT"] = max(AA["lastT"], newest)
    R["scanT"] = max(scan_from, newest)
    newly = _ledger_resolve(J, R, newest, Hd)
    try: _early_marks(J, R, newest)                               # owner, Dec 9: calls decided before their 48 h (warning + dashboard only)
    except Exception as e: (problems.append(f"early marks: {e}") if problems is not None else None)
    _shadow_resolve(J, R, newest); adapt(R)
    try: adapt2(R)                                                # Active Arbiter v2's own two-way adjustment (owner, Dec 9)
    except Exception as e: (problems.append(f"adapt2: {e}") if problems is not None else None)
    try: drift_damp(R, B)
    except Exception as e: (problems.append(f"drift damper: {e}") if problems is not None else None)
    try:
        from . import integrity as IG
        from . import layers as LY
        try:
            from . import releases as RL; RL.tick(R)                       # phase E (f): opens the weekly release window when it is due
        except Exception as e: (problems.append(f"weekly release: {str(e)[:100]}") if problems is not None else None)
        try:
            from . import signals; signals.backfill(R, J, log)          # phase E d: once per new signal family
        except Exception as e: (problems.append(f"signal back-fill: {str(e)[:100]}") if problems is not None else None)
        try:
            from . import witback; witback.backfill(R, J, B, log)         # Dec 20: honest history for the data witnesses (add-on tests only; resumable, time-boxed)
        except Exception as e: (problems.append(f"witness back-fill: {str(e)[:100]}") if problems is not None else None)
        st0 = (LY.members(R), (R.get("layers") or {}).get("fit"))
        try: LY.update(R, log)                                    # phase E: refit the stack, race 3-4 families, decay checks, layer approvals
        except Exception as e: (problems.append(f"layers: {str(e)[:100]}") if problems is not None else None)
        if newly or "recal" not in R or st0 != (LY.members(R), (R.get("layers") or {}).get("fit")): IG.fit_recal(R, log)   # recal = the top layer, refit on the stack's output
        try:
            from . import voters as VT; VT.build(R, mem, J=J)                 # owner, Dec 13: the voters, their weights, history and influence (dashboard)
        except Exception as e: (problems.append(f"voters board: {str(e)[:100]}") if problems is not None else None)
        try:
            from . import gatekeeper as GK; GK.conflict_check(R)        # phase E (e): weekly harmony check (once every 7 days)
        except Exception as e: (problems.append(f"gate conflict check: {str(e)[:100]}") if problems is not None else None)
        if R.get("layers") is not None: R["layers"]["doorErrors"] = dict(DOOR_ERRORS)      # this hour's only (cleared once a door recovers)
        if DOOR_ERRORS:
            if problems is not None: problems.append(f"data family door shut: {'; '.join(f'{k} {v}' for k, v in DOOR_ERRORS.items())[:200]}")
            DOOR_ERRORS.clear()
        CH.online_update(R, B, newly); trust_tables(R); CH.evaluate(R, log); CH.promote(R, log)

        if newly: measure_drift(J, R, Hd)
    except Exception as e:
        if problems is not None: problems.append(f"challengers: {e}")
    try:
        from . import releases as RL; RL.finish(R)                       # phase E (f): ALWAYS close this run's release window; fill before/after records
    except Exception as e: (problems.append(f"weekly release: {str(e)[:100]}") if problems is not None else None)
    for x in A["closed"][-10:]:
        if "pm" not in x:
            try: x["pm"] = postmortem(J, x)
            except Exception as e: x["pm"] = f"(post-mortem unavailable: {e})"
    # 3) live marks + kill switch
    for _, AA, _cfg in accts: _mark(AA)
    from . import killswitch as KS; KS.apply_resume(R, A, now_iso, log)                  # owner, Dec 21: ONE kill switch, one Resume button for all stops
    done = [x for x in A["closed"] if x.get("grade") and float(x.get("t") or 0) >= float(A.get("killFrom") or 0)]   # Dec 21: after a retrain cleared a pause, only trades entered since then count (the old brain's 20 trades would re-pause the new one at once)
    if len(done) >= 20 and not A.get("paused"):
        exp = np.mean([x["prob"] for x in done[-20:]]); act = np.mean([1.0 if x.get("hit2", x["hitTarget"]) else 0.0 for x in done[-20:]])      # the odds promise "+2% before the stop", whatever target the trade itself used (Dec 22)
        if act < exp - 0.20: A["paused"] = f"{now_iso}: live hit rate {act:.0%} far below the predicted {exp:.0%} over 20 trades; paused until retrained or you press Resume"; A["pausedAt"] = now_iso
    try:
        from . import integrity as IG; IG.kill_check(R, A, newest, now_iso, _close, _moves, log)
    except Exception as e:
        if problems is not None: problems.append(f"kill switch: {e}")
    from . import archive                                     # trimmed history goes to the permanent archive, never lost
    archive.trim(A["closed"], 300, "arbiter_trades"); archive.trim(A["curve"], 1000, "arbiter_curve"); archive.trim(A["decisions"], 60, "arbiter_decisions")
    if D1 is not None:
        archive.trim(D1["closed"], 300, "referee_trades"); archive.trim(D1["curve"], 1000, "referee_curve"); archive.trim(D1["decisions"], 60, "referee_decisions")
        if not D1.get("open"):                                # flat: the whole account goes to the archive and the key is removed (owner, Dec 11: remove, keep all its data)
            archive.keep("retired_account", [{"kind": "one-trade-a-day Arbiter (removed by the owner, Dec 11-12)", "archivedAt": now_iso, **D1}])
            R["acctRetired"] = {"at": now_iso, "equity": round(float(D1.get("equity", D1.get("cash", 0))), 2), "start": D1.get("start"), "born": D1.get("born"),
                                "closedKept": len(D1.get("closed") or []), "archive": "archive/retired_account.jsonl.gz (+ referee_trades / referee_curve / referee_decisions)"}
            R.pop("acct", None); log(f"referee: the one-trade-a-day account is flat and archived (equity ${R['acctRetired']['equity']})")
    for n, AA, _cfg in accts:
        if AA is A or AA is D1: continue
        AA["closed"] = AA["closed"][-200:]; AA["curve"] = AA["curve"][-500:]; AA["decisions"] = AA["decisions"][-30:]
    R["model"] = None if B is None else {"trainedAt": B["trainedAt"], "secs": B.get("secs"), "coins": B.get("coins"),
                                          **{n: {k: sd.get(k) for k in ("base", "margin", "weights", "exam", "calibration", "valMonthly", "off", "live", "why", "importance")} for n, sd in B["sides"].items()}}
    if Hd: R["shapeExam"] = {n: {"exam": v["exam"], "k": v.get("k"), "margin": v.get("margin"), "fixedExam": v.get("champExam")} for n, v in Hd["sides"].items()}
    R["champCfg"] = champ_cfg; R.pop("_votes", None)
    try:
        from . import compass; R["upcoming"] = compass.upcoming(); R["brief"] = compass.latest_brief()
    except Exception: pass
    _journal(R, A)
    try:
        from . import guard; R["guardSync"] = guard.sync(R, log)
    except Exception as e: R["guardSync"] = {"error": str(e)[:120]}
    try:
        from . import witnesses; R["witnesses"] = witnesses.status(B)
    except Exception: pass
    log(f"referee: ${A.get('equity', A['cash'])} ({len(A['open'])} open, {len(A['closed'])} closed){' PAUSED' if A.get('paused') else ''}{' (no model yet)' if B is None else ''}; "
        f"{len(chal)} challengers ({sum(1 for c in chal.values() if c.get('acct'))} with shadow accounts)")

def _journal(R, A):
    """one line a day: how the Arbiter is doing and learning (equity, honest odds, live hit rate, who leads the challengers)"""
    day = time.strftime("%Y-%m-%d", time.gmtime()); Jl = R.setdefault("journal", [])
    sc = R.get("chalScores") or {}; st = (R.get("shadowStats") or {}).get("short") or {}
    lead = sorted([(n, s) for n, s in sc.items() if n != "champion" and s.get("me", {}).get("ll") is not None],
                  key=lambda kv: kv[1]["me"]["ll"] - kv[1]["champion"]["ll"])[:1]
    bands = (R.get("calibration") or {}).get("bands") or []; n = sum(b["n"] for b in bands)
    calerr = round(sum(abs(b["hit"] - b["pred"]) * b["n"] for b in bands) / n, 3) if n else None
    row = {"day": day, "equity": A.get("equity", A["cash"]), "trades": len(A["closed"]), "regime": R.get("regimeNow"),
           "hit": st.get("hit"), "pred": st.get("pred"), "calls": st.get("n"), "calErr": calerr, "scored": (R.get("calibration") or {}).get("scored"),
           "challengers": len(R.get("chal") or {}), "leader": lead[0][0] if lead else None,
           "leaderGap": round(lead[0][1]["champion"]["ll"] - lead[0][1]["me"]["ll"], 4) if lead else None,
           "champion": {k: v for k, v in (R.get("champCfg") or {}).items() if v != CHAMP_DEFAULT.get(k)}}
    if Jl and Jl[-1]["day"] == day: Jl[-1] = row
    else: Jl.append(row)
    del Jl[:-400]

def _corr(J, newest, days=14):
    """hourly-return correlations between coins over the last two weeks, shrunk halfway toward the average (stable with little data)"""
    try:
        m = J.t > newest - days * 86400
        import pandas as pd
        piv = pd.DataFrame({"t": J.t[m], "c": J.coin[m], "r": J.r1[m]}).pivot_table(index="t", columns="c", values="r")
        cm = piv.corr(min_periods=100); avg = float(np.nanmean(cm.values[np.triu_indices(len(cm), 1)]))
        return (0.5 * cm + 0.5 * avg).to_dict()
    except Exception: return {}

def odds_door(o_, name, J, rows, fams, B, raw):
    """THE ONE DOOR of a data family (phase E): its odds for candidate rows, from the brain's raw odds. o_ = the family's odds setting
    ('witness:<w>', 'fulldata', 'sig:<s>'). None = its door is shut right now (no model): the caller treats it as no opinion."""
    try:
        if o_.startswith("witness:"):
            from . import witnesses; p = witnesses.prob_rows(o_[8:], name, J, rows, fams, B, base=raw)
        elif o_ == "fulldata":
            from . import fulldata; p = fulldata.prob_rows(name, J, rows, fams, B, base=raw)
        elif o_.startswith("sig:"):
            from . import signals; p = signals.prob_rows(o_[4:], name, J, rows, raw)
        else: p = None
    except Exception as e:                                        # review: a shut door is visible (health problems), never silent
        DOOR_ERRORS[o_] = f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime())}: {str(e)[:120]}"; p = None
    return None if p is None else np.asarray(p, float)

DOOR_ERRORS = {}

def layered_raw(R, B, Hd, name, J, rows, S, raw, REG=None):
    """raw odds -> the stack of approved data families (rm/layers.py). Nothing stacked = the raw odds unchanged."""
    from . import layers as LY
    if not LY.active(R): return raw
    from . import challengers as CH
    st = LY.stack_of(R)
    doors = {f: odds_door(CH.cfg_of(R, f).get("odds", ""), name, J, rows, S[name]["fams"], B, raw) for f in st}
    for f, p_ in doors.items():                                     # audit: a STACKED family whose door is shut is visible, never silent
        if p_ is None: DOOR_ERRORS.setdefault(f, f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime())}: stacked but its door is shut (no model): counted as no opinion")
    regs = [(REG or {}).get(int(t)) for t in J.t[rows]]                 # per-state weights (phase E c): each call's market state
    return LY.live_prob(R, name, raw, doors, brain={f: np.asarray(v, float) for f, v in S[name]["fams"].items()}, base=float(B["sides"][name]["base"]), regs=regs)

def _b_bar_add(R, v2, mg):
    """the add-on above break-even that the LADDER's grade B needs: half the margin. Owner-approved fix 'bbar:raise' (rm/bbar.py, live from the owner's Approve): on a
    side where the live adjustment is bigger than half the margin, B needs break-even + the adjustment (the relaxed bar already is break-even + adjustment). The flag
    (R['bbarChange'] state 'live since ...') is read HERE ONLY; missing / old / any error = OFF = exactly half the margin, as before. Never lowers a bar."""
    half = mg / 2
    try:
        from . import bbar as BB
        if not BB.raise_on(R): return half
        adj = float(v2["adj"])
        return np.where(adj > half + 1e-9, np.maximum(half, adj), half)
    except Exception: return half

def _cands(J, B, R, Hd, cfg, rows, S, REG):
    """for every candidate row and side, under this configuration: probability, grade (S/A/B), trade shape and expected value"""
    from . import challengers as CH
    out = {}
    for name, sd in B["sides"].items():
        fams = S[name]["fams"]; n = len(rows); stp = stop_pct(J.dvol[rows]); be = breakeven(stp); mg = margin_of(R, name, sd)
        raw = np.array(S[name]["prob"], float); prob = raw
        lay = layered_raw(R, B, Hd, name, J, rows, S, raw, REG)   # phase E: raw odds + stacked data families (= raw while nothing is stacked)
        o_ = cfg.get("odds", "weekly")
        if o_.startswith(("witness:", "sig:")) or o_ == "fulldata":   # a data family's own odds: its ONE door (odds_door), also used by the stack
            pw = odds_door(o_, name, J, rows, fams, B, raw)
            if pw is not None:
                prob = np.asarray(pw, float)
                if o_ == "fulldata":
                    from . import fulldata
                    if fulldata.LIVE_GRADE_AT_MEASURED_COST: be = fulldata.breakeven(stp, fulldata.fee_of(R))
        elif o_ != "weekly":
            prob = np.array([CH.odds(R, B, None if not Hd else Hd, cfg, name, {f: float(v[k]) for f, v in fams.items()}, REG.get(int(J.t[rows[k]])), lay[k]) for k in range(n)])
        v2 = None
        if cfg.get("v2"):                                          # owner, Dec 9: ACTIVE ARBITER v2 (and Blitz's entries); see V2_NOTE
            v2 = _v2_side(R, J, rows, name, sd, REG)
            prob = np.array([IG_recal(R, name, float(v), fast=True) for v in lay])
            be = (stp + v2["fee"]) / (TARGET + stp)
            mg = np.where(v2["proven"], np.maximum(V2_MIN_MARGIN, v2["mg"] * V2_PROVEN_FACTOR), np.maximum(V2_MIN_MARGIN, v2["mg"]))
        sup, ag = CH._support(fams, sd["base"]); unf = np.asarray(S[name]["unfamiliar"])
        if cfg.get("nogates"): sup, ag = np.full(n, 9), np.zeros(n, int)      # study only (rm/arbiter_tests.py): the agreement rules switched off
        if cfg.get("curious"):                                     # an unfamiliar situation is allowed once its GROUP has a good live record
            UT = R.get("unfTrust") or {}
            ok = np.array([(UT.get(unf_key(name, {f: float(v[k]) for f, v in fams.items()}, sd["base"], REG.get(int(J.t[rows[k]])))) or {}).get("state") == "proven" for k in range(len(rows))])
            unf = unf & ~ok
        if cfg.get("curiousSide"):                                 # coarse: an unfamiliar call is allowed once its side in this market state has a proven live record
            US = R.get("unfSide") or {}
            ok = np.array([(US.get(f"{name}|{REG.get(int(J.t[rows[k]]))}") or {}).get("state") == "proven" for k in range(len(rows))])
            unf = unf & ~ok
        if cfg.get("cointrust"):                                   # demand more where its own live record on this group of coins is weak
            from .witnesses import SECTOR_OF
            ct = R.get("coinTrust") or {}; mg = mg + np.array([ct.get(SECTOR_OF.get(str(c), "other"), 0.0) for c in J.coin[rows]])
        if cfg.get("rules") and R.get("ruleTrust"):                # research rules as fair witnesses: only their LIVE record, per market state
            V_ = ctx_votes(R, J, rows, name)
            if V_ is not None: prob = 1 / (1 + np.exp(-(np.log(np.clip(prob, 1e-3, 1 - 1e-3) / (1 - np.clip(prob, 1e-3, 1 - 1e-3))) + V_)))
        if cfg.get("bestofday"): mg = mg * (1 - 0.5 * ((J.t[rows] % 86400) // H) / 23.0)   # the bar eases through the day if nothing better has come
        if cfg.get("lowbar"): mg = mg * 0.5                        # the "less cautious" challenger: half the safety margin
        if cfg.get("doubt"):                                       # split jury: when the witnesses disagree, demand more
            F = np.column_stack([np.asarray(v) for v in fams.values()]); mg = mg + np.std(F, 1)
        T = np.full(n, TARGET); Hz = np.full(n, HORIZON); ev = prob * TARGET - (1 - prob) * stp - (v2["fee"] if v2 else C.FEE); ptarget = prob
        if cfg.get("shape") == "vol" and Hd and Hd["sides"].get(name, {}).get("k"):
            bs = CH.best_shape(Hd, name, fams, sd["order"], stp); h = Hd["sides"][name]
            T = np.array([b[0] for b in bs]); Hz = np.array([b[1] for b in bs]); ptarget = np.array([b[2] for b in bs]); ev = np.array([b[3] for b in bs])
            beT = (stp + C.FEE) / (T + stp); mgT = h["margin"] + ((R.get("adapt") or {}).get(name, {}).get("marginAdj", 0.0))
            g = np.where(unf, None, np.where((ptarget >= beT + 2 * mgT) & (sup >= 3) & (ag == 0), "S", np.where((ptarget >= beT + mgT) & (sup >= 2) & (ag <= 1), "A",
                         np.where((ptarget >= beT + mgT / 2) & (sup >= 2) & (ag <= 2), "B", None))))
            be = beT
        else:
            badd = mg / 2 if v2 is None else _b_bar_add(R, v2, mg)         # the ladder's B add-on (bbar:raise; OFF = mg / 2)
            g = np.where(unf, None, np.where((prob >= be + 2 * mg) & (sup >= 3) & (ag == 0), "S", np.where((prob >= be + mg) & (sup >= 2) & (ag <= 1), "A",
                         np.where((prob >= be + badd) & (sup >= 2) & (ag <= 2), "B", None))))
        if cfg.get("statebar") and Hd and (Hd.get("statebar") or {}).get("plan"):        # the bar depends on the trend state; a side trades only in its planned states
            from . import compass
            plan = Hd["statebar"]["plan"]; st = compass.states_for(J, J.t[rows]); mgs = np.array([plan.get(f"{name}|{x}", np.nan) for x in st])
            okp = np.isfinite(mgs) & ~unf & (sup >= 2) & (ag <= 1); mg0 = np.nan_to_num(mgs, nan=9.0)
            g = np.where(okp & (prob >= be + mg0 + 0.08) & (sup >= 3) & (ag == 0), "S", np.where(okp & (prob >= be + mg0), "A", None))
        if cfg.get("gate") and name == "short":                    # trend gate: no shorts while the Compass trend reader says the market is rising
            from . import compass
            g = np.where(np.isin(compass.states_for(J, J.t[rows]), ("up", "strong up")), None, g)
        if cfg.get("relaxedBar"):                                  # owner, Nov 30: no safety margin; prob above break-even, 2+ families for, at most 1 against = grade B
            bb = be + (max(0.0, v2["adj"]) if v2 else 0.0)              # v2: when live calls hit less often than predicted, the B bar (Blitz's entries) rises too
            rel = np.where(~unf & (prob >= bb) & (sup >= 2) & (ag <= 1), "B", None)
            g = np.where(np.array([x is None for x in g]), rel, g)
        gates = None
        if v2 is not None:                                         # phase E (e): each gate's verdict IS the array that decides (rm/gatekeeper.py)
            gates = {"unfamiliar": ~np.asarray(unf, bool), "ladder": np.array([x is not None for x in g], bool),
                     "sideSwitch": ~v2["switch"], "squeeze": ~v2["squeeze"]}
        if v2 is not None: g = np.where(v2["blocked"], None, g)     # side-first: a side switched off (live record / market state) gives no calls
        if cfg.get("flowconfirm"):                                 # owner, Dec 10: the flow lab's bridge; skip calls the short-term flow points clearly against (rm/flowlab.py); LAST, so nothing re-adds them
            try:
                from . import flowlab
                fs_ = np.asarray(flowlab.confirm_skip(R, J.coin[rows], J.t[rows], name), bool); g = np.where(fs_, None, g)
                if gates is not None: gates["flowConfirm"] = ~fs_
            except Exception: pass                                 # a lab failure skips nothing (the calls stand as the Arbiter graded them)
        out[name] = {"prob": prob, "pt": ptarget, "T": T, "Hz": Hz, "ev": ev, "grade": g, "stop": stp, "be": be, **({"gates": gates} if gates is not None else {})}
    return out

# ── ACTIVE ARBITER v2 (owner, Dec 9: "build all 6") ───────────────────────────────────────────────────────────────────────────
V2_NOTE = ("Active Arbiter v2 (owner, Dec 9): (1) fresher odds: the calibration map of the last 30 days, trusted sooner; (2) side first: a side "
           "switched off by its live record or the market state gives no calls, and a side with a proven live record needs only half the "
           "safety margin; (3) two-way live adjustment fed by every familiar candidate near break-even, judged against the odds it really "
           "trades on (bounded +/-8 points, judged on the last 30 market moves, at least 10); when calls hit less often than predicted the relaxed B bar rises too (owner's standing Approve 'bbar:raise', Dec 13: on a side where the adjustment is bigger than half the margin, grade B also needs break-even + the adjustment, so the rise binds); "
           "(4) break-even at the measured trading cost, but never below the assumed 0.25% until exit slippage and funding are measured; "
           "plus the relaxed bar (grade B at break-even) the cautious Arbiter and Blitz already use. New shorts stop during a short-squeeze wave "
           "(short liquidations 4x normal, 75%+ shorts) and in the 8 hours before a Fed decision. A warning (not a block) shows when a side's "
           "last 8 market moves hit 5+ points below break-even. The A bar never drops below break-even + 2 points.")
V2_MIN_MARGIN = 0.02          # grade A always needs at least 2 points above break-even
V2_PROVEN_FACTOR = 0.5        # a side with a proven live record needs half the margin
V2_ADAPT_MAX = 0.08           # the two-way live adjustment moves the margin by at most 8 points either way
V2_FEE_HI = 0.006             # cost used: the assumed 0.25% or the measured one if higher (never lower: exit slippage and funding not yet measured)
V2_BRAKE_MOVES, V2_BRAKE_GAP = 8, 0.05   # quick-brake WARNING (dashboard only): the last 8 market moves of the calls v2 would take hit 5+ points below break-even and lost money
V2_CFG = {"v2": True, "relaxedBar": True}

def IG_recal(R, side, p, fast=False):
    from . import integrity as IG
    return IG.recal_prob(R, side, p, fast=fast)

def v2_fee(R):
    """the trading cost v2 grades at. Review (Dec 9): the measured figure covers ENTRY slippage on the demo only (no exit / stop
    slippage, no funding over a 48-72 h hold), so it may only RAISE the cost: max(measured, config.FEE), at most 0.6%."""
    c = R.get("costs") or {}
    try: f = float(c.get("estimate")) if (c.get("measuredFills") or 0) >= 10 else float(C.FEE)
    except Exception: f = float(C.FEE)
    return float(np.clip(max(f, C.FEE), C.FEE, V2_FEE_HI))

def _v2_side(R, J, rows, name, sd, REG):
    """per candidate row: is this side blocked (its live record or the market state switched it off), is it proven (live record on),
    and the margin after the two-way live adjustment"""
    regs = [REG.get(int(t)) for t in J.t[rows]]
    blocked = np.array([not side_live(R, name, sd, rg) for rg in regs], bool)
    ov = ((R.get("override") or {}).get(name) or {}).get("live") is True
    proven = np.array([bool(((((R.get("regimeOverride") or {}).get(name) or {}).get(rg) or {}).get("live")) or ov) for rg in regs], bool)
    adj = float(((R.get("adapt2") or {}).get(name) or {}).get("marginAdj", 0.0))
    switch = blocked.copy(); sq = np.zeros(len(regs), bool)
    if name == "short":                                          # owner, Dec 9: squeeze guard + Fed window (rm/squeeze.py) stop NEW shorts
        from . import squeeze as SQ
        sq = np.asarray(SQ.blocked_shorts(R, J.t[rows]), bool); blocked = blocked | sq
    # the quick brake (Dec 9) is a WARNING only: tested on 30 days, the calls it would have skipped earned as much as the ones it let through
    return {"blocked": blocked, "switch": switch, "squeeze": sq, "proven": proven & ~blocked, "mg": max(0.0, float(sd["margin"]) + adj), "adj": adj, "fee": v2_fee(R)}

def _lprob(R, x):
    """a ledger row's odds before recal: the raw odds, or the stack's when data families are stacked (rm/layers.py)"""
    from . import layers as LY
    return LY.ledger_prob(R, x)

def adapt2(R):
    """two-way live adjustment for v2: every familiar scored candidate within 5 points below break-even or above (one per coin, side
    and 6 hours), compared with the odds v2 really trades on (the 30-day calibration). Calls hitting more often than predicted lower
    the margin, less often raise it; bounded +/-8 points; needs 10 separate market moves. Judged on the last 30 separate market moves
    (Dec 23; it was the last 300 calls: at 100 short candidates a day that is 3 days, so shorts often had 9 moves and no adjustment at all)."""
    seen = set(); d = {"long": [], "short": []}
    for x in R.get("ledger") or []:
        if x.get("y") is None or x.get("unf") or x["side"] not in d: continue
        p = IG_recal(R, x["side"], _lprob(R, x), fast=True)
        if p < x["be"] - 0.05: continue
        k = (x["coin"], x["side"], x["t"] // (6 * H))
        if k in seen: continue
        seen.add(k); d[x["side"]].append({"t": x["t"], "y": x["y"], "prob": p, "ret": x["ret"], "be": x["be"]})
    out = {}
    for name, rows_ in d.items():
        mv = _moves(_last_moves(sorted(rows_, key=lambda x: x["t"])))
        if len(mv) < 10: out[name] = {"marginAdj": 0.0, "n": len(mv), "why": f"needs 10 separate market moves ({len(mv)} so far)"}; continue
        hit = float(np.mean([m["y"] for m in mv])); pred = float(np.mean([m["prob"] for m in mv]))
        adj = float(np.clip(pred - hit, -V2_ADAPT_MAX, V2_ADAPT_MAX))
        out[name] = {"marginAdj": round(adj, 3), "n": len(mv), "hit": round(hit, 3), "pred": round(pred, 3),
                     "why": f"{len(mv)} market moves: hit {hit:.0%} vs predicted {pred:.0%} -> margin {adj * 100:+.1f} pts"}
    for name in ("long", "short"):                               # quick-brake WARNING: complete results plus calls already decided early (target or stop touched)
        seen2 = set(); ww = []
        for x in (R.get("ledger") or [])[-3000:]:
            if x["side"] != name or x.get("unf"): continue
            y_, r_ = (x.get("y"), x.get("ret")) if x.get("y") is not None else (x.get("yE"), x.get("retE"))
            if y_ is None or r_ is None: continue
            p = IG_recal(R, name, _lprob(R, x), fast=True)
            if p < x["be"]: continue
            k = (x["coin"], x["t"] // (6 * H))
            if k in seen2: continue
            seen2.add(k); ww.append({"t": x["t"], "y": y_, "prob": p, "ret": r_, "be": x["be"]})
        rec_ = _moves(_last_moves(sorted(ww, key=lambda x: x["t"]), V2_BRAKE_MOVES))
        if len(rec_) >= V2_BRAKE_MOVES and name in out:
            h8 = float(np.mean([m["y"] for m in rec_])); b8 = float(np.mean([m["be"] for m in rec_])); a8 = float(np.mean([m["ret"] for m in rec_]))
            if h8 < b8 - V2_BRAKE_GAP and a8 < 0:
                out[name]["warning"] = f"last {V2_BRAKE_MOVES} market moves of the calls it would take hit {h8:.0%} vs break-even {b8:.0%}, avg {a8 * 100:+.2f}% (warning only; trading continues)"
    R["adapt2"] = out
    return out

def _allocate(J, B, R, Hd, A, cfg, rows, S, REG, V, now_iso, newest, ctx, K):
    """DAILY-GOAL ALLOCATOR: one budget per opportunity window. One very strong setup takes the whole budget (and runs);
    several good setups share it, but only if they are NOT the same bet (same side and moving together = one trade).
    Budget: up to 30% margin and 6% risk of the account per window, split by edge; nothing qualifies -> nothing spent."""
    newest_pos = np.flatnonzero(J.t[rows] == newest)
    if not len(newest_pos) or newest < time.time() - 4 * H or len(A["open"]) >= 4: return
    c = []
    for pos in newest_pos:
        i = int(rows[pos])
        if any(x["coin"] == str(J.coin[i]) for x in A["open"]): continue
        for name, sd in B["sides"].items():
            if not side_live(R, name, sd, REG.get(int(J.t[i]))): continue
            g = K[name]["grade"][pos]
            if not g or (g == "B" and int(J.t[i] % 86400 // H) < 18): continue
            edge = float(K[name]["pt"][pos] - K[name]["be"][pos])
            if edge > 0: c.append((edge * (2 if g == "S" else 1), name, g, pos, i))
    if not c: return
    c.sort(reverse=True); pick = []
    corr = ctx.get("corr") or {}
    for e_, name, g, pos, i in c:
        coin = str(J.coin[i])
        same = [q for q in pick if q[1] == name and corr.get(coin, {}).get(str(J.coin[q[4]]), 0) >= 0.6]
        same += [p for p in A["open"] if p["side"] == name.upper() and corr.get(coin, {}).get(p["coin"], 0) >= 0.6]
        if same: continue
        pick.append((e_, name, g, pos, i))
        if len(pick) + len(A["open"]) >= 4 or g == "S": break
    tot = sum(p[0] for p in pick); risk_budget, margin_budget = 0.06, 0.30
    for e_, name, g, pos, i in pick:
        share = e_ / tot
        c2 = {**cfg, "_risk": max(0.01, risk_budget * share), "_budget": margin_budget * share}
        _open(J, B, A, i, (name, g, float(K[name]["pt"][pos]), float(K[name]["ev"][pos])), float(K[name]["stop"][pos]), float(K[name]["be"][pos]), S, pos,
              V.get(i, []), now_iso, R, c2, T=float(K[name]["T"][pos]), Hz=int(K[name]["Hz"][pos]), ctx=ctx)
        if A["open"] and A["open"][-1]["t"] == int(J.t[i]) and A["open"][-1]["coin"] == str(J.coin[i]): A["open"][-1]["regime"] = REG.get(int(J.t[i])); A["open"][-1]["alloc"] = round(share, 2)

def _trade(J, B, R, Hd, A, cfg, rows, S, REG, V, now_iso, newest, ctx, log=print):
    K = _cands(J, B, R, Hd, cfg, rows, S, REG)
    if cfg.get("alloc"): return _allocate(J, B, R, Hd, A, cfg, rows, S, REG, V, now_iso, newest, ctx, K)
    fluid = cfg.get("pace") == "fluid"; guard = cfg.get("risk") == "guard"
    rate = sum(((R.get("callRateBySide") or {}).get(n) or {}).get("A", 0) for n in B["sides"] if side_live(R, n, B["sides"][n], R.get("regimeNow")))
    cap_day = max(1, int(round(2 * rate))) if fluid else 1
    if cfg.get("weekpace"):                                    # weekly goal with carry-over: a quiet day's unused trade can be used later in the same week (up to 3 in a day)
        wk0 = (newest // 86400 - ((newest // 86400 + 3) % 7)) * 86400; done_w = sum(1 for x in A["open"] + A["closed"][-40:] if x["t"] >= wk0)
        cap_day = int(max(1, min(3, (newest - wk0) // 86400 + 1 - done_w)))
    active = bool(cfg.get("active"))
    if active: cap_day = 99
    for pos in np.argsort(J.t[rows], kind="stable"):
        i = int(rows[pos]); day = int(J.t[i] // 86400)
        if int(J.t[i]) < newest - H or newest < time.time() - 4 * H: continue   # never enter at a stale price (after a data outage, only the newest hour counts)
        if any(x["coin"] == str(J.coin[i]) for x in A["open"]): continue
        today = [x for x in A["open"] + A["closed"][-20:] if int(x["t"] // 86400) == day]
        room = 0.0
        if active:                                            # margin budget instead of a trade count: total margin in use stays within 30% of the account
            room = ACTIVE_MARGIN - sum(x.get("margin", 0) for x in A["open"]) / max(1e-9, A.get("equity", A["cash"]))
            if room < 0.04: break
        best = None
        for name, sd in B["sides"].items():
            if cfg.get("onlySide") and name != cfg["onlySide"]: continue            # side specialist (shorts-only)
            fast = cfg.get("gate2") == "bocpd" and name == "long" and (R.get("bocpd") or {}).get("unlocked")      # changepoint fast-track (contestant only)
            if cfg.get("tide"):                                   # the tide contestant: a side trades only when the market-type reader says so (longs too)
                try:
                    from . import tide as TD
                    x_ = TD.at(J, int(J.t[i]))
                    if cfg.get("tide") == "mix":                  # tide-mix: shorts while the weekly view is not rising; longs only when weekly AND daily say rising
                        if (name == "short" and x_["macro"] == 1) or (name == "long" and x_["tide"] != 1): continue
                    elif x_["tide"] != (1 if name == "long" else -1): continue
                except Exception: continue                     # a reader failure only stops the contestant, never the Arbiter
            elif cfg.get("climate") and _climate_side(R, name, int(J.t[i])) is False: continue      # the proven climate forecast may only BLOCK a side of this paper record, never open one (owner, Dec 23)
            elif not (cfg.get("statebar") or cfg.get("active") or fast or side_live(({**R, "regimeOverride": {}} if cfg.get("noregime") else R), name, sd, None if cfg.get("noregime") else REG.get(int(J.t[i])))): continue      # the state plan decides which side trades where
            g = K[name]["grade"][pos]
            if g == "B" and int(J.t[i] % 86400 // H) < 18 and not active and not cfg.get("relaxedBar"): g = None
            if not g: continue
            if len(today) >= cap_day and not (fluid and g == "S"): continue   # the champion keeps one trade a day; only the fluid-pace challenger lets Grade S through
            if fluid and len(A["open"]) >= 3 and g != "S": continue
            score_ = K[name]["ev"][pos]
            if best is None or score_ > best[3]: best = (name, g, float(K[name]["pt"][pos]), float(score_))
        if not best: continue
        if guard and not _guard_ok(A, best[0], str(J.coin[i]), K[best[0]]["stop"][pos], ctx): continue
        from . import approved as AP
        shp = AP.shape_of(R, cfg, A); n_open = len(A["open"])                                                # owner's Approve 'arbiter:shape': target, stop width and time limit of this record's trades
        _open(J, B, A, i, best, float(K[best[0]]["stop"][pos]) * float(shp.get("stopx", 1.0)), float(K[best[0]]["be"][pos]), S, pos, V.get(i, []), now_iso, R, ({**cfg, "_budget": min(ACTIVE_TRADE, room)} if active else cfg),
              T=(shp["target"] if shp else float(np.clip(cfg["volTarget"] * J.dvol[i], 0.004, 0.08)) if cfg.get("volTarget") and np.isfinite(J.dvol[i]) else float(K[best[0]]["T"][pos])),
              Hz=int(K[best[0]]["Hz"][pos]), ctx=ctx)
        if shp and len(A["open"]) > n_open: A["open"][-1].update(fullExit=True, maxHold=int(shp["hold"]), noadd=True, shape=f"+{shp['target'] * 100:g}% / x{shp['stopx']:g} / {shp['hold']} h")      # exactly what the test measured
        if A["open"] and A["open"][-1]["t"] == int(J.t[i]) and A["open"][-1]["coin"] == str(J.coin[i]): A["open"][-1]["regime"] = REG.get(int(J.t[i]))

def _guard_ok(A, side, coin, stp, ctx):
    """risk guard: no second bet on the same move, total tail risk capped, daily and weekly brakes"""
    eq = A.get("equity", A["cash"]); S_ = side.upper()
    for p in A["open"]:
        if p["side"] == S_ and (ctx.get("corr") or {}).get(coin, {}).get(p["coin"], 0) >= 0.6: return False
    tail = sum(p.get("notional", 0) * p.get("stopPct", 0.02) * 1.5 for p in A["open"])           # stops can gap: 1.5x as tail allowance
    if tail / max(1e-9, eq) > 0.10: return False
    now = time.time(); dayP = sum(x.get("usd", 0) for x in A["closed"] if x.get("exitT", 0) > now - 86400); wkP = sum(x.get("usd", 0) for x in A["closed"] if x.get("exitT", 0) > now - 7 * 86400)
    return dayP > -0.05 * eq and wkP > -0.10 * eq

RESET_ONCE = (("blitz", "v2 restart, Nov 28"), ("blitz-rotate", "v2 restart, Nov 28"))   # v1 resets of Nov 25 are already in resetDone
ACTIVE_MARGIN, ACTIVE_TRADE = 0.30, 0.10      # the 'active' Arbiter (owner, Nov 25): at most 30% of the account as margin at any time, split over trades of at most 10% each; no trade-a-day cap
MAX_LEV = 20
def lev_for(stp):
    """leverage per trade: as high as 20x, but the liquidation price always stays at least 2.5x the stop distance away"""
    return int(max(2, min(MAX_LEV, math.floor(1 / (2.5 * stp + 0.005)))))

def margin_cap(A):
    """your plan: 20% of the account as margin while it is small, easing to 10% as it grows (2x start -> 4x start)"""
    g = A["cash"] / A["start"]
    return MAX_MARGIN if g <= 2 else max(0.10, MAX_MARGIN - 0.10 * (g - 2) / 2)

def _session_name(t):
    """the market session a trade opened in (UTC): Asia 00-07, London 07-13, New York 13-21, late 21-24"""
    hr = (int(t) // 3600) % 24
    return "Asia" if hr < 7 else "London" if hr < 13 else "New York" if hr < 21 else "Late"

def _entry_feat(J, i, R, p, card, prob, be, stp, lev, margin, notional, via):
    """per-trade learning record, written at entry: the market snapshot at that hour (every causal feature column; the L_/S_ outcome labels are never included), regime, grade, rules and fills"""
    snap = {}
    try:
        cols = getattr(J, "_featcols", None)
        if cols is None:
            cols = J._featcols = [c for c in J.P.columns if not str(c).startswith(("L_", "S_")) and c not in ("coin", "t")]
        for c, v in zip(cols, J.P.iloc[i][cols].tolist()):
            if isinstance(v, (int, float, np.floating, np.integer)) and np.isfinite(v): snap[c] = round(float(v), 5)
    except Exception: pass
    return {"coin": p["coin"], "side": p["side"], "t": p["t"], "grade": p["grade"], "prob": round(prob, 3), "be": round(be, 3), "edge": round(prob - be, 3),
            "stopPct": round(stp, 4), "lev": lev, "margin": round(margin, 2), "notional": round(notional, 2), "fill": via, "regime": (R or {}).get("regimeNow"),
            "fams": p["fams"], "rules": card.get("rules", []), "nFor": len(card.get("for", [])), "nAgainst": len(card.get("against", [])), "cfg": p["cfg"],
            "hourUTC": int((p["t"] // 3600) % 24), "session": _session_name(p["t"]), "snap": snap}

def _open(J, B, A, i, best, stp, be, S, pos, votes_, now_iso, R=None, cfg=None, T=TARGET, Hz=HORIZON, ctx=None):
    name, g, prob, _ev = best; sd = 1 if name == "long" else -1; e = float(J.O[i]); eq = A["cash"]; cfg = cfg or {}
    via = "hour open"
    if ctx is not None:                                       # honest timing: fill at the live price at decision time, not the hour's open
        if ctx.get("live") is None:
            from .account import live_prices
            ctx["live"] = live_prices(set(J.coin[np.flatnonzero(J.t == J.t[i])].tolist())) or {}; ctx["liveAt"] = int(time.time())
        lp = ctx["live"].get(str(J.coin[i]))
        if lp and abs(lp / e - 1) < 0.05: e, via = float(lp), "live price"; ctx["ft"] = int(ctx.get("liveAt") or time.time())
    if cfg.get("_entry"): e, via = float(cfg["_entry"]), "limit order at a key level"      # sniper: a resting limit order filled at its level
    flat = bool(cfg.get("flat"))                              # owner, Dec 13: the Arbiter makes NO sizing decisions; its record trades every call at ONE flat size
    mult = 1.0 if flat else ((R or {}).get("adapt") or {}).get(name, {}).get("riskMult", 1.0)
    risk = FLAT_RISK if flat else RISK["A" if g in ("A", "S") else "B"] * mult
    if cfg.get("size") == "kelly" and not flat:                            # fractional (quarter) Kelly from the calibrated odds, kept within 0.5x-1.5x of plan
        b = (T - C.FEE) / (stp + C.FEE); f = (prob * b - (1 - prob)) / b
        risk = float(np.clip(f / 4, 0.5 * risk, 1.5 * risk)) if f > 0 else 0.5 * risk
    tier = None
    if cfg.get("size") == "bold" and not flat: risk *= 2.0                 # the bold contestant: double the Arbiter's risk
    if cfg.get("size") == "tiers" and not flat:                            # conviction tiers from the calibrated edge (raw odds until the calibration has 20 moves)
        from . import integrity as IG
        edge = IG.recal_prob(R or {}, name, prob) - be; fm = S[name]["fams"]; bs_ = B["sides"][name]["base"]; nfor = sum(float(v[pos]) >= bs_ + 0.03 for v in fm.values())
        reg_ = str((R or {}).get("regimeNow") or ""); aligned = (sd < 0 and reg_.startswith("down")) or (sd > 0 and reg_.startswith("up"))
        if edge >= 0.08 and nfor >= 3 and aligned: tier, risk = "high conviction", 0.03 + 0.01 * min(1.0, (edge - 0.08) / 0.05)
        elif edge >= 0.03 and nfor >= 2: tier, risk = "standard", 0.01 + 0.01 * min(1.0, (edge - 0.03) / 0.05)
        elif edge > 0: tier, risk = "probe", 0.005
        else: return                                          # no calibrated edge: skip
    lev = int(cfg.get("_lev") or lev_for(stp)); cap = (cfg.get("_budget") or margin_cap(A) * (2.0 if cfg.get("size") == "bold" and not flat else 1.0)) * eq * lev
    if cfg.get("_risk") is not None and not flat: risk = cfg["_risk"]
    if cfg.get("events") and not flat:                         # events-aware contestant (owner, Dec 9): sized to the learned extra volatility around a scheduled event
        try:
            from . import events as EV
            risk *= EV.size_mult(R or {}, int(J.t[i]), str(J.coin[i]))
        except Exception: pass
    if not cfg.get("_nocap"): risk = min(risk, C.RISK_TRADE_MAX)   # HARD CEILING (config, human-set): no path can size above it. ONLY the owner-ordered shadow contestant "blitz" (paper, never the Arbiter) sets _nocap
    if flat and risk * eq / stp > cap * 1.0001: return              # review Dec 13: no room for the full flat size -> skip the call (never a smaller size)
    notional = min(risk * eq / stp, cap); margin = notional / lev
    fams = {f: round(float(v[pos]), 3) for f, v in S[name]["fams"].items()}; base = B["sides"][name]["base"]
    card = {"for": sorted([f for f, p in fams.items() if p >= base + 0.03], key=lambda f: -fams[f]), "against": [f for f, p in fams.items() if p <= base - 0.03],
            "similar": round(fams.get("similar", 0) * 100), "rules": votes_}
    p = {"coin": str(J.coin[i]), "side": "LONG" if sd > 0 else "SHORT", "sd": sd, "t": int(J.t[i]), "entry": e, "grade": g, "prob": round(prob, 3), "be": round(be, 3),
         "stop": e * (1 - sd * stp), "target": e * (1 + sd * T), "tgtPct": T, "maxHold": (min(int(Hz) + 24, 12) if (cfg or {}).get("cap12") else int(Hz) + 24), "stopPct": round(stp, 4), "lev": lev, "units": [[e, notional]],
         "margin": round(margin, 2), "realized": 0.0, "best": e, "half": False, "added": False, "notional": round(notional, 2), "avgEntry": e, "mark": e, "card": card,
         "fams": fams, "row": int(i), "lastBar": int(J.t[i]), "fill": via, **({"ft": int(ctx["ft"])} if via == "live price" and ctx and ctx.get("ft") else {}), "cfg": {k: v for k, v in cfg.items() if v != CHAMP_DEFAULT.get(k)}, "lock": bool(cfg.get("lock")), "timestop": bool(cfg.get("timestop")), **({"steps": _steps_of(cfg, float(J.dvol[i])), "sl3": float(cfg.get("sl3") or 0.01)} if cfg.get("steps") else {}), "riskPct": round(notional * stp / max(1e-9, eq) * 100, 2), **({"tier": tier} if tier else {}), **({"noadd": True, "flat": True} if flat else {})}
    if R is not None:
        from . import integrity as IG
        IG.audit(R, "risk_tier", f"{p['coin']}, {p['side']}, edge {prob - be:+.3f}, tier {tier or ('bold' if cfg.get('size') == 'bold' else 'grade ' + str(g))}, risk_pct {p['riskPct']}, "
                 f"witnesses {len(card['for'])}, regime {R.get('regimeNow')}, portfolio_risk_after {round(sum(q.get('notional', 0) * q.get('stopPct', 0) for q in A['open'] + [p]) / max(1e-9, eq) * 100, 2)}")
    p["entryFeat"] = _entry_feat(J, i, R, p, card, prob, be, stp, lev, margin, notional, via)
    A["open"].append(p); A["decisions"].append({"at": now_iso, "t": p["t"], "coin": p["coin"], "side": p["side"], "grade": g, "prob": p["prob"], "card": card,
                                                "target": T, "fill": via})

CHAMP_DEFAULT = {"shape": "fixed", "pace": "daily1", "risk": "plain", "size": "fixed", "odds": "weekly", "shock": False, "doubt": False, "cointrust": False, "rules": False, "alloc": False, "lowbar": False, "lock": False, "curious": False, "curiousSide": False, "spec": None, "trend": "v1", "statebar": False, "gate": False, "bestofday": False, "timestop": False, "weekpace": False, "gate2": None, "steps": False, "sl3": None, "tide": False, "noregime": False, "onlySide": None, "active": False, "climate": False, "events": False, "flat": False}

def val_signs(J, B):
    """per side and measurement: its relationship with winning on the validation year (the 'expected' sign)"""
    V = _rows(J, J.val0, J.hold0, every=6); cols = sorted({c for v in fam_cols(J.P).values() for c in v}); X = _X(J.P, V, cols); out = {}
    for name in B["sides"]:
        y = barrier(J, V, 1 if name == "long" else -1, TARGET, stop_pct(J.dvol[V]), HORIZON)[0].astype(float); out[name] = {}
        for k, c in enumerate(cols):
            ok = np.isfinite(X[:, k])
            if ok.sum() > 2000 and X[ok, k].std() > 0: out[name][c] = round(float(np.corrcoef(X[ok, k], y[ok])[0, 1]), 4)
    return out

def measure_drift(J, R, Hd):
    """inside the witnesses: which single measurements point the WRONG way on live scored candidates compared with what the brain learned
    (live relationship opposite to the validation year). Shown on the dashboard; persistent offenders are research targets."""
    import pandas as pd
    from . import archive
    vs = (Hd or {}).get("valSigns")
    if not vs: return
    L = [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None]
    idx = pd.MultiIndex.from_arrays([J.coin, J.t]); out = {}
    for name, signs in vs.items():
        d = [x for x in L if x["side"] == name]
        if len(d) < 150: continue
        r = idx.get_indexer(pd.MultiIndex.from_arrays([[x["coin"] for x in d], [x["t"] for x in d]])); ok = r >= 0
        if ok.sum() < 150: continue
        cols = list(signs); X = _X(J.P, r[ok], cols); y = np.array([x["y"] for x in d], float)[ok]; bad = []
        for k, c in enumerate(cols):
            m = np.isfinite(X[:, k])
            if m.sum() < 120 or X[m, k].std() == 0 or y[m].std() == 0: continue
            live = float(np.corrcoef(X[m, k], y[m])[0, 1])
            if abs(live) >= 0.15 and abs(signs[c]) >= 0.02 and np.sign(live) != np.sign(signs[c]): bad.append((abs(live), c, round(live, 2), signs[c]))
        out[name] = {"n": int(ok.sum()), "misleading": [{"measurement": c, "live": lv, "learned": vv} for _, c, lv, vv in sorted(bad, reverse=True)[:6]]}
    R["drift"] = out

def unf_key(side, fams, base, reg):
    """the 'kind' of an unfamiliar situation: side, market state and which two witnesses lean hardest each way"""
    ranked_ = sorted(fams.items(), key=lambda kv: kv[1] - base)
    return f"{side}|{reg}|+{ranked_[-1][0]}|-{ranked_[0][0]}"

def unf_tables(R, L):
    """every unfamiliar candidate is recorded and scored like any other; groups of similar ones that keep ending the same way
    become a category with a track record (proven: tradable; failing: avoided; mixed: it is what it is)"""
    g = {}
    for x in L:
        if x.get("unf") and x.get("fams"): g.setdefault(unf_key(x["side"], x["fams"], x.get("base", 0.5), x.get("reg")), []).append(x)
    out = {}
    for k, xs in g.items():
        n = len(xs); hit = float(np.mean([x["y"] for x in xs])); be = float(np.mean([x["be"] for x in xs])); avg = float(np.mean([x["ret"] for x in xs]))
        out[k] = {"n": n, "hit": round(hit, 3), "be": round(be, 3), "avg": round(avg * 100, 2),
                  "state": "proven" if n >= 15 and hit >= be + 0.05 and avg > 0 else "failing" if n >= 15 and hit < be else "learning"}
    R["unfTrust"] = out
    side = {}                                                       # the coarse version: side and market state only (evidence builds in weeks)
    for x in L:
        if x.get("unf"): side.setdefault(f'{x["side"]}|{x.get("reg")}', []).append(x)
    o2 = {}
    for k, xs in side.items():
        mv = len({int(x["t"]) // 21600 for x in xs}); hit = float(np.mean([x["y"] for x in xs])); be = float(np.mean([x["be"] for x in xs])); avg = float(np.mean([x["ret"] for x in xs]))
        o2[k] = {"n": len(xs), "moves": mv, "hit": round(hit, 3), "be": round(be, 3), "avg": round(avg * 100, 2),
                 "state": "proven" if mv >= 20 and hit >= be + 0.05 and avg > 0 else "failing" if mv >= 20 and hit < be else "learning"}
    R["unfSide"] = o2

def ctx_votes(R, J, rows, side):
    """logit adjustment from the rules firing on these rows: +0.3 per rule live-trusted in this market state, -0.3 per rule that keeps failing there"""
    T = R.get("ruleTrust") or {}; vt = R.get("_votes") or {}; reg = R.get("regimeNow")
    out = np.zeros(len(rows))
    for k, i in enumerate(rows):
        for no in vt.get(int(i), []):
            if no[0] != ("L" if side == "long" else "S"): continue
            st = (T.get(no[1:]) or {}).get(reg) or {}
            out[k] += 0.3 if st.get("state") == "trusted" else -0.3 if st.get("state") == "warning" else 0.0
    return out

def trust_tables(R):
    """from every scored candidate: each rule's live record per market state, each coin group's calibration, and which witness misled"""
    from . import archive
    from .witnesses import SECTOR_OF
    L = [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None]
    base = {}
    for x in L: base.setdefault((x["side"], x.get("reg")), []).append(x["y"])
    rt = {}
    for x in L:
        for no in x.get("rules") or []: rt.setdefault(no, {}).setdefault(x.get("reg"), []).append((x["y"], x["side"], x.get("reg"), int(x["t"])))
    newest_t = max((int(x["t"]) for x in L), default=0); recent_from = newest_t - 30 * 86400
    prev = R.get("ruleTrust") or {}; trust = {}; log_ = R.setdefault("ruleLog", [])
    for no, regs in rt.items():
        for reg, ys in regs.items():
            n = len(ys); hit = float(np.mean([y for y, _, _, _ in ys])); b = float(np.mean(base.get((ys[0][1], reg), [0.5])))
            state = "trusted" if n >= 20 and hit >= b + 0.08 else "warning" if n >= 20 and hit <= b - 0.08 else "learning"
            rec = [y for y, _, _, tt in ys if tt >= recent_from]
            r30 = {"n": len(rec), "hit": round(float(np.mean(rec)), 3) if rec else None}
            r30["trend"] = round(r30["hit"] - round(hit, 3), 3) if rec and len(rec) >= 10 else None   # last 30 days vs the whole record (+ = strengthening)
            trust.setdefault(no, {})[str(reg)] = {"n": n, "hit": round(hit, 3), "base": round(b, 3), "state": state, "last30": r30}
            was = ((prev.get(no) or {}).get(str(reg)) or {}).get("state")
            if was is not None and was != state:                       # the why/when record: every change of state, with the numbers at that moment
                log_.append({"t": newest_t, "rule": no, "regime": str(reg), "from": was, "to": state, "n": n, "hit": round(hit, 3), "base": round(b, 3), "last30hit": r30["hit"], "last30n": r30["n"]})
    del log_[:max(0, len(log_) - 500)]
    R["ruleTrust"] = trust
    ct = {}
    for g in set(SECTOR_OF.values()) | {"other"}:
        d = [x for x in L if SECTOR_OF.get(x["coin"], "other") == g]
        if len(d) >= 30: ct[g] = round(float(np.clip(np.mean([x["prob"] for x in d]) - np.mean([x["y"] for x in d]), 0, 0.10)), 3)
    R["coinTrust"] = ct
    unf_tables(R, L)     # > 0: this witness pushed the odds the wrong way on average


def _size(p): return sum(n for _, n in p["units"])
def _avg(p): return sum(px * n for px, n in p["units"]) / max(1e-9, _size(p))

def _close(A, p, px, how, t, part=1.0, fee=None):
    """fee: the round-trip cost charged on this part (default config.FEE; a trade that mirrors a real one passes the real commissions, Dec 14)"""
    n = _size(p) * part; r = p["sd"] * (px / _avg(p) - 1)
    pnl = n * r - n * (C.FEE if fee is None else fee); A["cash"] = round(A["cash"] + pnl, 2); p["realized"] = round(p["realized"] + pnl, 2)
    if part < 1: p["units"] = [[a, b * (1 - part)] for a, b in p["units"]]; return
    A["open"] = [x for x in A["open"] if x is not p]
    ex = {"exit": px, "exitT": t, "how": how, "usd": p["realized"], "hitTarget": bool(p["half"]) or str(how).startswith("target"), "net": round(p["realized"] / max(1e-9, p["margin"]) * 100, 2),
          "pct": round(p["sd"] * (px / p["entry"] - 1) * 100, 2), "hours": round((t - p["t"]) / 3600, 2), "mfe": round(p.get("mfe", 0) * 100, 2),
          "mae": round(max(p.get("mae", 0), max(0.0, -p["sd"] * (px / p["entry"] - 1))) * 100, 2)}
    try:
        from . import archive; archive.keep("tradefeatures", [{**(p.get("entryFeat") or {}), **ex}])
    except Exception as e: print("tradefeatures write failed:", e)
    A["closed"].append({k: v for k, v in p.items() if k not in ("units", "sd", "row", "fams", "entryFeat")} | {"exit": px, "exitT": t, "how": how, "usd": p["realized"], "after": A["cash"],
                        "hitTarget": bool(p["half"]) or str(how).startswith("target"), "hit2": bool(p["half"]) or p.get("mfe", 0) >= TARGET or (str(how).startswith("target") and p.get("tgtPct", TARGET) >= TARGET), "exitPx": px, "roe": round(p["realized"] / max(1e-9, p["margin"]) * 100, 1), "pct": round(p["sd"] * (px / p["entry"] - 1) * 100, 2)})
    A["curve"].append([t, A["cash"]])

FILL_LAG = 20 * 60        # trades opened before Dec 10 have no fill time: the hourly run fills about 20 minutes into the entry hour

def _decided_at(A, p):
    """the minute the account logged its decision for this trade (UTC), if it did"""
    import calendar
    for d in reversed((A or {}).get("decisions") or []):
        if d.get("coin") == p.get("coin") and int(d.get("t") or -1) == int(p["t"]) and d.get("at"):
            try: return calendar.timegm(time.strptime(str(d["at"])[:16], "%Y-%m-%d %H:%M"))
            except Exception: return None
    return None

def fill_time(p, A=None):
    """when a live-price trade was really filled (None: it filled at the hour's open, so the whole hour counts).
    Recorded since Dec 10; before that the minute of the logged decision, else about 20 minutes into the entry hour."""
    if p.get("fill") != "live price": return None
    if p.get("ft"): return int(p["ft"])
    d = _decided_at(A, p)
    if d and p["t"] + H <= d < p["t"] + 3 * H: return d + 30
    return int(p["t"] + H + FILL_LAG)

_MIN_CACHE = {}
def _minutes_after(coin, ft, end, close_ref=None):
    """(high, low) of the 1-minute prices from the first full minute after the fill to the end of the hour, from Binance's public
    data (spot prices, shifted onto the futures level by the hour's close). None = could not be fetched; (None, None) = no whole
    minute left after the fill."""
    t0 = (int(ft) // 60 + 1) * 60
    if t0 >= end: return (None, None)
    key = (coin, t0, end)
    if key in _MIN_CACHE: return _MIN_CACHE[key]
    import requests
    tries = [(coin, 1.0)] + ([(coin[4:], 1000.0)] if coin.startswith("1000") else [])     # spot may list 1000PEPE as PEPE
    out = None
    for sym, mul in tries:
        try:
            r = requests.get("https://data-api.binance.vision/api/v3/klines", params={"symbol": f"{sym}USDT", "interval": "1m", "startTime": t0 * 1000,
                             "endTime": end * 1000 - 1, "limit": 1000}, timeout=15)
            k = r.json() if r.ok else None
        except Exception: k = None
        if not (isinstance(k, list) and k): continue
        hi = max(float(x[2]) for x in k) * mul; lo = min(float(x[3]) for x in k) * mul; last = float(k[-1][4]) * mul
        if not (close_ref and last and abs(close_ref / last - 1) < 0.02): continue        # not the same price level: never trust it
        f = close_ref / last; out = (hi * f, lo * f); break
    _MIN_CACHE[key] = out
    return out

def _manage(J, B, p, A, newest):
    """replay the new hours of an open trade: stop, half at target + break-even, evidence-based hold/close, one add, max hold.
    The entry hour counts only from the fill on (owner, Dec 10: the whole hour let prices from BEFORE a live entry book phantom exits)."""
    T, O, Hh, Ll, Cc = J._bars(p["coin"]); sd = p["sd"]
    j = int(np.searchsorted(T, p.get("lastBar", p["t"] - H) + H)); ft = fill_time(p, A)
    while j < len(T) and T[j] <= newest:
        t = int(T[j]); hi, lo = Hh[j], Ll[j]
        if ft and ft >= t + H: p["lastBar"] = t; j += 1; continue  # the whole hour came before the fill (a late run): nothing to judge
        if ft and t < ft < t + H:                                 # the entry hour: only what happened after the fill
            m = _minutes_after(p["coin"], ft, t + H, float(Cc[j]))
            if m is None and int(p.get("minTries", 0)) < 3:
                p["minTries"] = int(p.get("minTries", 0)) + 1; return          # no minute prices yet: judge this hour next run, never guess
            if m == (None, None): hi = lo = float(Cc[j]); p["entryHour"] = "judged on its close (filled in its last minute)"
            elif m is None:                                       # still no minute prices: a stop anywhere in the hour counts (never miss
                p["entryHour"] = "no minute prices: stop on the whole hour, target on the close"     # a real stop), a target only on the close
                if (sd > 0 and lo <= p["stop"]) or (sd < 0 and hi >= p["stop"]):
                    _close(A, p, p["stop"], "stop" if not p["half"] else "break-even / trailing stop", t + H); return
                hi = lo = float(Cc[j])
            else: hi, lo = max(m[0], float(Cc[j])), min(m[1], float(Cc[j])); p["entryHour"] = "minute prices after the fill"
        if (sd > 0 and lo <= p["stop"]) or (sd < 0 and hi >= p["stop"]):
            _close(A, p, p["stop"], "stop" if not p["half"] else "break-even / trailing stop", t + H); return
        if not p["half"] and ((sd > 0 and hi >= p["target"]) or (sd < 0 and lo <= p["target"])):
            if p.get("fullExit"): _close(A, p, p["target"], f"target +{p.get('tgtPct', TARGET)*100:.1f}% (full exit)", t + H); return
            _close(A, p, p["target"], f"half at +{p.get('tgtPct', TARGET)*100:.0f}%", t + H, part=0.5); p["half"] = True
            p["stop"] = p["entry"] * (1 + sd * C.BE_PCT)                         # rest is now risk-free (break-even; fixed offset, owner Dec 8)
        if p.get("steps") and p["half"]:          # three-step exit (lab test Nov 16): 25% more at +3% (stop to +1%), the last 25% at +4.5%
            fav = (hi / p["entry"] - 1) if sd > 0 else (1 - lo / p["entry"]); k = p.get("stepK", 0); lv = p["steps"]
            if k == 0 and fav >= lv[0]:
                _close(A, p, p["entry"] * (1 + sd * lv[0]), f"second target +{lv[0]*100:.0f}% (25%)", t + H, part=0.5); p["stepK"] = k = 1
                s1 = p["entry"] * (1 + sd * p.get("sl3", 0.01)); p["stop"] = max(p["stop"], s1) if sd > 0 else min(p["stop"], s1)
            if k == 1 and fav >= lv[1]:
                _close(A, p, p["entry"] * (1 + sd * lv[1]), f"third target +{lv[1]*100:.1f}% (last 25%)", t + H); return
        fv = (hi / p["entry"] - 1) if sd > 0 else (1 - lo / p["entry"]); av = (1 - lo / p["entry"]) if sd > 0 else (hi / p["entry"] - 1)
        p["mfe"] = max(p.get("mfe", 0), fv); p["mae"] = max(p.get("mae", 0), av)
        p["best"] = max(p["best"], hi) if sd > 0 else min(p["best"], lo); p["lastBar"] = t
        if p.get("smart") and not p["half"]:                                      # blitz-smart: exits decided by the trade's own state, checked every hour
            from . import shorts as SH
            why = SH.smart_reason(p, Cc, j)
            if why: _close(A, p, float(Cc[j]), why, t + H); return
        if p.get("timestop") and not p["half"] and (t + H - p["t"]) / H >= 24 and p["sd"] * (float(Cc[j]) / p["entry"] - 1) < 0.005:
            _close(A, p, float(Cc[j]), "time stop (no progress in 24h)", t + H); return
        mh = p.get("maxHold", MAX_HOLD)
        if (t + H - p["t"]) / H >= mh: _close(A, p, float(Cc[j]), f"time ({mh}h)", t + H); return
        # evidence-based decisions at the close of this hour
        if B is not None:
            rowmask = np.flatnonzero((J.coin == p["coin"]) & (J.t == t + H))
            if len(rowmask):
                r = int(rowmask[0]); side = "long" if sd > 0 else "short"; sdm = B["sides"][side]
                cont = float(sdm["exit"].predict_proba(_X(J.P, [r], sdm["exitCols"]))[0, 1]); p["cont"] = round(cont, 3)
                px = float(Cc[j]); gain = sd * (px / p["entry"] - 1)
                dv = float(J.dvol[r]) if np.isfinite(J.dvol[r]) else p["stopPct"]
                peak = sd * (p["best"] / p["entry"] - 1)
                if p.get("lock") and not p["half"] and peak >= 0.6 * p.get("tgtPct", TARGET):          # a good start: never let it turn into a loss
                    be_ = p["entry"] * (1 + sd * C.BE_PCT); p["stop"] = max(p["stop"], be_) if sd > 0 else min(p["stop"], be_)
                if p["half"]:
                    if cont < 0.40: _close(A, p, px, "evidence: move fading, profit secured", t + H); return
                    p["trailPct"] = round((1.5 if cont >= 0.6 else 1.0) * dv, 5)                      # handed to the server, which trails every minute
                    trail = p["best"] * (1 - sd * (1.5 if cont >= 0.6 else 1.0) * dv)
                    if p.get("lock"): trail = p["entry"] * (1 + sd * 0.5 * peak) if sd * (trail / p["entry"] - 1) < 0.5 * peak else trail   # keep at least half of the best open profit
                    p["stop"] = max(p["stop"], trail) if sd > 0 else min(p["stop"], trail)
                elif not p["added"] and not p.get("noadd") and gain >= 0.01 and cont >= 0.6:
                    p["units"].append([px, _size(p) * 0.5]); p["added"] = True
                    p["stop"] = p["entry"] if sd > 0 else p["entry"]                    # whole position now stops at the first entry
                    p["margin"] = round(_size(p) / p.get("lev", LEV), 2)
        j += 1

def _mark(A):
    from .account import live_prices
    lp = live_prices({p["coin"] for p in A["open"]}); unreal = 0.0
    for p in A["open"]:
        px = lp.get(p["coin"]) or p.get("mark") or p["entry"]; p["mark"] = px
        p["unreal"] = round(_size(p) * (p["sd"] * (px / _avg(p) - 1)) - _size(p) * C.FEE, 2); unreal += p["unreal"]
        p["size"] = round(_size(p) / _avg(p), 6); p["avgEntry"] = _avg(p); p["notional"] = round(_size(p), 2)
        p["liq"] = _avg(p) * (1 - p["sd"] * (1 / p.get("lev", LEV) - 0.005))       # isolated margin: liquidation ~(1/leverage - 0.5%) against the average entry
        p["roe"] = round(p["unreal"] / max(1e-9, p["margin"]) * 100, 2); p["hours"] = round((time.time() - p["t"]) / H, 1)
    A["equity"] = round(A["cash"] + unreal, 2)


RETRAIN_BEFORE = "2026-12-21 12:00"     # owner, Dec 21: retrain NOW, once, instead of waiting for Thursday (the Arbiter is paused until a new brain). Was "2026-11-11 21:00" (Hyperliquid history finished downloading after the Nov 7 training). The weekly slot moves with it: the next one is 7 days after this training

def maybe_train(J, mem, log=print, time_left=1e9):
    """retrain once a week (or when there is no model yet), only if there is enough time left in this run.
    A failed training keeps the previous model; with no model at all the referee simply waits."""
    R = mem.setdefault("referee", {}); B = load(); age = None
    if B is not None:
        try: age = (time.time() - time.mktime(time.strptime(B["trainedAt"], "%Y-%m-%d %H:%M"))) / 86400
        except Exception: age = 99
    if B is not None and B["trainedAt"] < RETRAIN_BEFORE: age = 99      # the brain predates a data change: retrain now, not at the weekly slot
    fresh_fams = set(fam_cols(J.P)) - {"invented"}
    if B is not None and age < 7 and fresh_fams <= set(B["fams"]): return False      # also retrain when new kinds of evidence appear
    if time_left < 20 * 60: log(f"referee: training postponed ({time_left/60:.0f} min left in this run)"); R["trainNote"] = "postponed: not enough time this run"; return False
    from . import approved as AP
    live_ = {k: v for k, v in AP.voter_changes({"voterChanges": {f: c for f, c in (R.get("voterChanges") or {}).items() if isinstance(c, dict) and str(c.get("state") or "").startswith("live since")}}).items()}
    t0 = time.time(); B = train(J, log, importance=True, changes=live_)                               # the groups as they are live today
    save(B)                                                                                         # saved first: a trial that is cut off never costs the week's training
    if AP.voter_waiting(R):                                                                          # owner, Dec 22: approved formula changes get their with / without trial here
        if time_left - (time.time() - t0) > 2.2 * (time.time() - t0) + 8 * 60:
            try:
                at_ = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); B2 = AP.trial(R, J, B, lambda ch: train(J, log, importance=True, changes=ch), at_, log)
                if B2 is not B:
                    try: save(B2); B = B2
                    except Exception:
                        for c_ in (R.get("voterChanges") or {}).values():                            # not saved = not live: the approvals wait again
                            if isinstance(c_, dict) and c_.get("answeredAt") == at_: c_["state"] = "approved, waiting for its reviewed change"; c_.pop("answeredAt")
                        raise
            except Exception as e: log(f"invented formulas: the trial failed, the brain stays as it was ({str(e)[:120]}); tried again at the next retrain")
        else: log("invented formulas: not enough time left in this run for the trial; tried again at the next retrain")
    R["trainNote"] = f"trained {B['trainedAt']} UTC in {time.time()-t0:.0f}s on {B['coins']} coins"
    R["trainings"] = (R.get("trainings") or [])[-20:] + [{"at": B["trainedAt"], **{n: {"exam": sd["exam"], "margin": sd["margin"], "off": sd["off"], "live": sd["live"]} for n, sd in B["sides"].items()}}]
    from . import lanes as _LN; _A = _LN.arbiter_acct(R) or {}
    if _A.get("paused") and not _A.get("killed"): (_A.__setitem__("paused", None), _A.__setitem__("pausedAt", None), _A.__setitem__("killFrom", time.time()))          # a fresh model gets a fresh chance (and its own 20 trades for the hit-rate test)
    return True


CRASHES = {"May 2021 crash": ("2021-05-10", "2021-05-25"), "LUNA collapse": ("2022-05-05", "2022-05-20"), "FTX collapse": ("2022-11-05", "2022-11-20"),
           "Aug 2024 carry unwind": ("2024-08-01", "2024-08-12"), "Nov 2026 sell-off": ("2026-11-01", "2026-11-09")}

def crash_rehearsal(J, B, log=print):
    """replay the champion's policy through past shocks: trades, wins, worst single trade and worst drop of the account.
    Shocks before the final-exam months were inside its training years (marked: optimistic)."""
    import datetime as dt
    out = {}
    for name, (a, b) in CRASHES.items():
        t0 = int(dt.datetime.fromisoformat(a).replace(tzinfo=dt.timezone.utc).timestamp()); t1 = int(dt.datetime.fromisoformat(b).replace(tzinfo=dt.timezone.utc).timestamp())
        rows = _rows(J, t0, t1, every=1)
        if not len(rows): continue
        S = score(J, B, rows); stp = stop_pct(J.dvol[rows]); be = breakeven(stp); picks = []
        for nm, sd in B["sides"].items():
            if not (sd.get("live") and not sd.get("off")): continue
            fams = S[nm]["fams"]; sup, ag = (lambda F: ((F >= sd["base"] + 0.03).sum(1), (F <= sd["base"] - 0.03).sum(1)))(np.column_stack([np.asarray(v) for v in fams.values()]))
            ok = (S[nm]["prob"] >= be + sd["margin"]) & (sup >= 2) & (ag <= 1) & ~np.asarray(S[nm]["unfamiliar"])
            y, r = barrier(J, rows[ok], 1 if nm == "long" else -1, TARGET, stp[ok], HORIZON)
            picks += [(int(J.t[i]), float(rr), float(s_)) for i, rr, s_ in zip(rows[ok], r, stp[ok])]
        picks.sort(); seen = set(); eq = 1.0; peak = 1.0; dd = 0.0; worst = 0.0; n = w = 0
        for t, rr, s_ in picks:
            if t // 86400 in seen: continue
            seen.add(t // 86400); ch = max(rr * min(RISK["A"] / s_, MAX_MARGIN * LEV), -MAX_MARGIN)
            eq *= 1 + ch; peak = max(peak, eq); dd = max(dd, 1 - eq / peak); worst = min(worst, ch); n += 1; w += rr > 0
        out[name] = {"trades": n, "won": w, "result": round((eq - 1) * 100, 1), "worstTrade": round(worst * 100, 1), "maxDrop": round(dd * 100, 1),
                     "inTraining": t1 < J.hold0}
    log(f"   crash rehearsal: {out}")
    return out

def maybe_fit_heads(J, mem, log=print, time_left=1e9):
    """the trade-shape models and subtraction combiners for the CURRENT brain (refit whenever the brain is retrained)"""
    from . import challengers as CH
    B = load()
    if B is not None and CH.load_heads(B) is not None:
        R_ = mem.setdefault("referee", {})
        if (R_.get("crash") is None or R_.get("crashFor") != B["trainedAt"]) and time_left > 6 * 60:     # once per brain
            try: R_["crash"] = crash_rehearsal(J, B, log); R_["crashFor"] = B["trainedAt"]
            except Exception as e: log(f"crash rehearsal failed: {e}")

        Hd_ = CH.load_heads(B)
        if "statebar" not in Hd_ and time_left > 8 * 60:                 # once per brain
            try: Hd_["statebar"] = CH.fit_statebar(J, B, log); CH.save_heads(Hd_); R_["stateBar"] = {k: Hd_["statebar"].get(k) for k in ("plan", "exam", "val", "todayExam", "fitAt")}
            except Exception as e: log(f"state bars failed: {e}")
        if "valSigns" not in Hd_ and time_left > 6 * 60:
            try: Hd_["valSigns"] = val_signs(J, B); CH.save_heads(Hd_)
            except Exception as e: log(f"validation signs failed: {e}")
        return False
    if B is None: return False
    if time_left < 10 * 60: log("shape models: postponed (not enough time this run)"); return False
    Hd = CH.fit_heads(J, B, log)
    try: Hd["statebar"] = CH.fit_statebar(J, B, log); mem.setdefault("referee", {})["stateBar"] = {k: Hd["statebar"].get(k) for k in ("plan", "exam", "val", "todayExam", "fitAt")}
    except Exception as e: log(f"state bars failed: {e}")
    CH.save_heads(Hd)
    try:
        from . import guard; mem["referee"]["guardRule"] = guard.learn(J, log)
    except Exception as e: log(f"shock memory failed: {e}")
    try: mem["referee"]["crash"] = crash_rehearsal(J, B, log); mem["referee"]["crashFor"] = B["trainedAt"]
    except Exception as e: log(f"crash rehearsal failed: {e}")
    return True

INTERACT_PAIRS = [("flow", "positioning"), ("trend", "volatility"), ("leverage", "mood"), ("realmoney", "flow")]

def _online_interact_feats(fams, base):
    v = []
    for a, b in INTERACT_PAIRS:
        if a in fams and b in fams:
            v.append((fams[a] - base) * (fams[b] - base) * 16.0)
        else:
            v.append(0.0)
    return np.asarray(v, dtype=float)

def _online_interact_adj(R, side, fams, base):
    oi = (R.get("onlineInteract") or {}).get(side)
    if not oi or oi.get("n", 0) < 20:
        return 0.0
    w = np.asarray(oi.get("w", [0.0] * len(INTERACT_PAIRS)), dtype=float)
    x = _online_interact_feats(fams, base)
    return float(np.clip(np.dot(w, x), -0.06, 0.06))

def _online_interact_update(R, side, fams, base, y, prob):
    if not fams or y is None:
        return
    oi_all = R.setdefault("onlineInteract", {})
    oi = oi_all.setdefault(side, {"w": [0.0] * len(INTERACT_PAIRS), "n": 0})
    w = np.asarray(oi["w"], dtype=float)
    x = _online_interact_feats(fams, base)
    lr = 0.05
    # Online regularized residual update with forgetting decay
    err = float(y) - float(prob)
    w = 0.995 * w + lr * err * x
    w = np.clip(w, -0.5, 0.5)
    oi["w"] = [round(float(z), 5) for z in w]
    oi["n"] = int(oi.get("n", 0)) + 1

# ── shadow book: every A/B call on BOTH sides is scored against what really happened (live, out-of-sample) ────────────
REG_ON_MOVES = 15      # independent market moves in a regime before a side is switched on there
REG_OFF_MOVES = 30     # ... and before it is switched off there (the same bar we use to judge anything)

def _climate_side(R, name, t):
    """None until the climate model's 3-day forecast is proven (then the normal side gate decides); otherwise True / False. Never raises.
    Only the Arbiter's own paper record asks (_trade), and only a False counts. Blitz and the real copy never ask (rm/shorts.py; locked by test_climate.py)."""
    try:
        from . import climate as CL
        return CL.side_ok(R, name, t)
    except Exception: return None

def side_live(R, name, sd, reg=None):
    """a side trades if its exams passed, unless its own live shadow record has since proven otherwise (either way).
    The most specific evidence wins: its live record in THIS market regime, then its overall live record, then its exams.
    BOCPD changepoint detection fast-tracks long unlocking when regime transitions are confirmed live."""
    rv = ((R.get("regimeOverride") or {}).get(name) or {}).get(reg) if reg else None
    if rv is not None: return rv["live"]
    ov = (R.get("override") or {}).get(name)
    if ov is not None: return ov["live"]
    if name == "long" and (R.get("bocpd") or {}).get("unlocked"):
        return True
    return (not sd.get("off")) and sd.get("live", True)

def _shadow_add(J, B, R, rows, S, REG=None):
    sh = R.setdefault("shadow", []); recent = {(x["coin"], x["side"]): x["t"] for x in sh[-400:]}
    for pos in range(len(rows)):
        i = int(rows[pos]); stp = float(stop_pct(J.dvol[i])); be = breakeven(stp)
        for name, sd in B["sides"].items():
            g = grade(S[name]["prob"][pos], {f: v[pos] for f, v in S[name]["fams"].items()}, sd["base"], sd["margin"], be, S[name]["unfamiliar"][pos])
            if not g: continue
            key = (str(J.coin[i]), name)
            if int(J.t[i]) - recent.get(key, -10 ** 12) < 24 * H: continue          # one call per coin and side per day
            sh.append({"t": int(J.t[i]), "coin": key[0], "side": name, "grade": g, "prob": round(float(S[name]["prob"][pos]), 3), "be": round(be, 3), "stop": round(stp, 4),
                       "reg": (REG or {}).get(int(J.t[i])), "px": float(J.O[i]),
                       "fams": {f: round(float(S[name]["fams"][f][pos]), 3) for f in S[name]["fams"]}})
            recent[key] = int(J.t[i])
    from . import archive; archive.trim(sh, 3000, "scorecard")

def _shadow_resolve(J, R, newest):
    sh = R.get("shadow") or []
    for x in sh:
        if "y" in x or x["t"] + HORIZON * H > newest + H: continue
        r = np.flatnonzero((J.coin == x["coin"]) & (J.t == x["t"]))
        if not len(r): x["y"] = None; continue
        y, ret = barrier(J, r[:1], 1 if x["side"] == "long" else -1, TARGET, np.array([x["stop"]]), HORIZON)
        x["y"] = int(y[0]); x["ret"] = round(float(ret[0]), 4)
        _online_interact_update(R, x["side"], x.get("fams"), 0.5, x["y"], x.get("prob", 0.5))
        try:                                     # the whole path, so any trade shape can be judged afterwards (not only +2%)
            sd_ = 1 if x["side"] == "long" else -1; m = (J.coin == x["coin"]) & (J.t > x["t"]) & (J.t <= x["t"] + HORIZON * H)
            idx = np.flatnonzero(m); idx = idx[np.argsort(J.t[idx])]; e = x["px"]
            if len(idx):
                fav = (J.H[idx] / e - 1) if sd_ > 0 else (1 - J.L[idx] / e); adv = (1 - J.L[idx] / e) if sd_ > 0 else (J.H[idx] / e - 1)
                x["mfe"] = round(float(fav.max()), 4); x["mae"] = round(float(adv.max()), 4)
                x["mfeH"] = int(np.argmax(fav)) + 1; x["maeH"] = int(np.argmax(adv)) + 1
                x["end"] = round(float(sd_ * (J.Cl[idx[-1]] / e - 1)), 4)
        except Exception: pass
    stats = {}
    led = _ledger_calls(R, sh)
    for name in ("long", "short"):
        cutn = (R.get("sideRecordFrom") or {}).get(name, 10 ** 12)
        d = sorted([x for x in sh if x["side"] == name and x.get("y") is not None and x["t"] <= cutn] + [x for x in led if x["side"] == name], key=lambda x: x["t"])
        if not d: continue
        last = _last_moves(d)
        stats[name] = {"n": len(d), "recentN": len(last), "hit": round(float(np.mean([x["y"] for x in last])), 3), "pred": round(float(np.mean([x["prob"] for x in last])), 3),
                       "be": round(float(np.mean([x["be"] for x in last])), 3), "avg": round(float(np.mean([x["ret"] for x in last])) * 100, 3),
                       "open": sum(1 for x in sh if x["side"] == name and "y" not in x), "moves": len(_moves(last)),
                       "from": int(last[0]["t"]), "to": int(last[-1]["t"]),
                       "hitMoves": round(float(np.mean([m["y"] for m in _moves(last)])), 3)}
        f = _last_moves(d, RECORD_FAST); fm = _moves(f)                    # the brake: the last 10 moves alone may switch a side off, never on
        stats[name]["fast"] = {"n": len(f), "moves": len(fm), "hit": round(float(np.mean([x["y"] for x in f])), 3), "be": round(float(np.mean([x["be"] for x in f])), 3), "avg": round(float(np.mean([x["ret"] for x in f])) * 100, 3),
                               "hitMoves": round(float(np.mean([m["y"] for m in fm])), 3)}
        stats[name]["fast"]["bad"] = bool(len(fm) >= RECORD_FAST and stats[name]["fast"]["avg"] < 0 and max(stats[name]["fast"]["hit"], stats[name]["fast"]["hitMoves"]) < stats[name]["fast"]["be"])
    wk = [x for x in sh if x["t"] > newest - 7 * 86400]
    R["callRate"] = {g: round(sum(1 for x in wk if x["grade"] == g) / 7, 2) for g in ("A", "B")}          # calls per day, last 7 days (both sides)
    # owner, Dec 12: the per-side call rate counts the Arbiter's REAL graded calls (the ledger's champion grade, on the calibrated odds it trades on).
    # It used to count this raw-odds scorecard, which has not graded a call since Dec 5 (raw short odds run ~11 pts low), so it showed 0 shorts a day.
    lw = [x for x in (R.get("ledger") or []) if x["t"] > newest - 7 * 86400]
    R["callRateBySide"] = {n: {g: round(sum(1 for x in lw if x["side"] == n and ((x.get("cp") or {}).get("champion") or {}).get("g") == g) / 7, 2) for g in ("A", "B")} for n in ("long", "short")}
    R["callRate"] = {g: round(R["callRateBySide"]["long"][g] + R["callRateBySide"]["short"][g], 2) for g in ("A", "B")}
    R["shadowStats"] = stats
    # promotion / demotion on live evidence (at least 25 resolved calls)
    ov = R.setdefault("override", {})
    for name in list(ov):                                                # evidence that no longer meets the standard is withdrawn
        if stats.get(name, {}).get("moves", 0) < RECORD_MIN: ov.pop(name)
    for name, st in stats.items():
        if st["moves"] < RECORD_MIN: continue                            # 10 independent market moves, not 25 calls from one move
        fs = st["fast"]
        if fs["bad"]: ov[name] = {"live": False, "why": f"their last {fs['moves']} separate market moves lost on average: {fs['n']} calls, hit {fs['hit']:.0%} vs {fs['be']:.0%}, avg {fs['avg']:+.2f}%"}
        elif st["avg"] > 0.15 and st["hit"] >= st["be"] + 0.03 and st["hitMoves"] >= st["be"] + 0.03:     # Dec 9: must also hold per market move, not only per call
            ov[name] = {"live": True, "why": f"live shadow record, last {st['recentN']} calls ({st['moves']} separate market moves, {_d(st['from'])} to {_d(st['to'])}): hit {st['hit']:.0%} vs break-even {st['be']:.0%}, avg {st['avg']:+.2f}% after costs; {'not yet enough separate moves to rule out luck' if _z(st) < 2 else 'unlikely to be luck'}"}
        elif st["avg"] < 0 and st["hit"] < st["be"]: ov[name] = {"live": False, "why": f"live shadow record below break-even: {st['recentN']} calls ({st['moves']} separate market moves, {_d(st['from'])} to {_d(st['to'])}), hit {st['hit']:.0%} vs {st['be']:.0%}, avg {st['avg']:+.2f}%"}

def postmortem(J, x):
    """plain-English account of one finished trade: what the evidence said, what the price did, and the verdict"""
    T, O, Hh, Ll, Cc = J._bars(x["coin"]); sd = 1 if x["side"] == "LONG" else -1
    a = int(np.searchsorted(T, x["t"])); b = int(np.searchsorted(T, x["exitT"] - H, side="right"))
    if b <= a: return "too short to analyse"
    e = x["entry"]; fav = (Hh[a:b].max() / e - 1) if sd > 0 else (1 - Ll[a:b].min() / e); adv = (1 - Ll[a:b].min() / e) if sd > 0 else (Hh[a:b].max() / e - 1)
    k_f = int(np.argmax(Hh[a:b] if sd > 0 else -Ll[a:b])); hrs = (x["exitT"] - x["t"]) / H
    card = x.get("card") or {}
    said = f"It went {x['side'].lower()} on {x['coin']} with {round(x['prob']*100)}% odds (grade {x['grade']})" + (f"; for: {', '.join(card.get('for', []))}" if card.get("for") else "") + "."
    did = f" Best point {fav*100:+.1f}% after {k_f+1}h, worst {-adv*100:.1f}%; closed after {hrs:.0f}h ({x['how']}), {x['usd']:+.2f} USD."
    if x["usd"] > 0 and fav > 0.04: v = " Verdict: right call; the move kept going, exits could have held longer."
    elif x["usd"] > 0: v = " Verdict: right call, profit taken."
    elif fav >= 0.015: v = " Verdict: the idea worked for a while (nearly reached the target) but reversed; timing/exit issue more than a wrong read."
    elif adv > x.get("stopPct", 0.02) and k_f < 2: v = " Verdict: wrong read; price went against it almost immediately."
    else: v = " Verdict: no follow-through; the evidence did not play out."
    return said + did + v


# ── adapting: the referee reshapes its own behaviour from live evidence, every hour ──────────────────────────
def regimes(J, ts):
    """market regime per hour, from BTC: trend (above/below its 50-day average) x temperature (volatility in its top 30% = wild)"""
    P = J.P; b = P[(P.coin == "BTC") & P.t.isin(ts)][["t", "tr50", "p_vol24"]]
    out = {}
    for t, tr, pv in b.itertuples(index=False):
        if not np.isfinite(tr): continue
        out[int(t)] = ("up" if tr > 0 else "down") + "-" + ("wild" if (np.isfinite(pv) and pv >= 0.7) else "calm")
    return out

def _steps_of(cfg, dv):
    """TP2 / TP3 as moves from the entry: fixed +3% / +4.5%, or scaled to the coin's own typical move ('coin': TP1 + k2 x and TP1 + k3 x it)"""
    k = cfg.get("stepsK")
    if not k or not np.isfinite(dv): return [0.03, 0.045]
    return [round(TARGET + k[0] * dv, 4), round(TARGET + k[1] * dv, 4)]

def _ledger_calls(R, sh):
    """Dec 9: the shadow scorecard graded with the static bar and stopped finding calls on Dec 5 while the Arbiter kept trading, so the
    side switch froze on old data. The record now CONTINUES with the calls the champion itself graded A or B in the ledger (the grading
    it trades on). The switch-over point is fixed once per side (R['sideRecordFrom']) so the record only ever grows; one call per coin,
    side and UTC day; only calls scored at the standard +2% / 48 h shape (same barrier, stop and costs as the shadow calls)."""
    cut = R.setdefault("sideRecordFrom", {})
    for side in ("long", "short"):
        if side not in cut: cut[side] = int(max((x["t"] for x in sh if x["side"] == side), default=0))
    # Dec 23: the scored calls of the last 60 moves of each side are kept here (the ledger holds only its newest 4000 rows, about 12 days): when a side went quiet, its newest calls fell out and its old ones came back
    kept = R.setdefault("sideCalls", {"long": [], "short": []}); out = [dict(x) for s in ("long", "short") for x in kept.setdefault(s, []) if x["t"] > cut.get(s, 0)]
    seen = {(x["coin"], x["side"], x["t"] // 86400) for x in sh if x["t"] <= cut.get(x["side"], 0)} | {(x["coin"], x["side"], x["t"] // 86400) for x in out}
    for x in sorted(R.get("ledger") or [], key=lambda x: x["t"]):
        cp = (x.get("cp") or {}).get("champion") or {}; g = cp.get("g")
        if g not in ("A", "B") or "T" in cp or "Hz" in cp or x["t"] <= cut.get(x["side"], 0) or x.get("y") is None or x.get("ret") is None: continue
        k = (x["coin"], x["side"], x["t"] // 86400)
        if k in seen: continue
        seen.add(k); out.append({"t": x["t"], "coin": x["coin"], "side": x["side"], "grade": g, "y": x["y"], "ret": x["ret"], "be": x["be"], "prob": cp.get("p", x.get("prob"))}); kept.setdefault(x["side"], []).append(dict(out[-1]))
    for s in kept: kept[s] = _last_moves(sorted(kept[s], key=lambda x: x["t"]), 2 * RECORD_MOVES)
    return sorted(out, key=lambda x: x["t"])

RECORD_MOVES, RECORD_MIN, RECORD_FAST = 30, 10, 10          # Dec 23: a side is judged on its last 30 separate market moves (it was the last 60 calls: at 50 calls a day that is 2 days and never 10 moves)

def _last_moves(d, k=RECORD_MOVES):
    """every call made in the last k separate market moves (6-hour windows with calls); d sorted by time"""
    w = sorted({x["t"] // (6 * H) for x in d})[-k:]
    return [x for x in d if x["t"] // (6 * H) >= w[0]] if w else []

def _d(t): return time.strftime("%b %d", time.gmtime(int(t)))
def _z(st):
    """how many standard errors the hit rate sits above break-even, counting separate market moves (not calls) as the sample"""
    be = min(max(st["be"], 0.01), 0.99); return (st["hit"] - be) / math.sqrt(be * (1 - be) / max(1, st["moves"]))

def margin_of(R, name, sd):
    return max(0.0, sd["margin"] + ((R.get("adapt") or {}).get(name, {}).get("marginAdj", 0.0)))   # never below break-even itself

def _moves(d):
    """calls made in the same 6-hour window are one market move: returns one averaged record per move"""
    g = {}
    for x in d: g.setdefault(x["t"] // (6 * H), []).append(x)
    return [{k: float(np.mean([x[k] for x in v])) for k in ("y", "prob", "ret", "be")} for v in g.values()]

def drift_damp(R, B=None):
    """LIVE DRIFT DAMPER (between weekly retrains): a family whose opinion has pointed the WRONG way on scored candidates, consistently
    across at least 10 separate market moves since the brain was trained (t >= 2.5 on per-move averages), has its vote shrunk toward
    'no opinion': 30% at t >= 2.5, 50% at t >= 3. Released below t = 1.5. Everything resets when the brain retrains. Its own
    opinion keeps being recorded, so recovery is measured too."""
    L = [x for x in (R.get("ledger") or [])[-4000:] if x.get("y") is not None and x.get("fams")]
    since = 0
    try: since = time.mktime(time.strptime((B or {}).get("trainedAt") or (R.get("model") or {}).get("trainedAt"), "%Y-%m-%d %H:%M"))
    except Exception: pass
    old = R.get("damp") or {}; out = {}
    if old.get("_bundle") and old.get("_bundle") != ((B or {}).get("trainedAt") or (R.get("model") or {}).get("trainedAt")): old = {}
    for side in ("long", "short"):
        d = [x for x in L if x["side"] == side and x["t"] >= since]; blocks = {}
        for x in d:
            for f, p in x["fams"].items():
                blocks.setdefault(f, {}).setdefault(x["t"] // (6 * H), []).append((p - x.get("base", 0.5)) * (1 if x["y"] == 0 else -1))
        res = {}
        for f, bl in blocks.items():
            v = np.array([np.mean(a) for a in bl.values()])
            if len(v) < 10 or v.std(ddof=1) == 0: continue
            t = float(v.mean() / (v.std(ddof=1) / np.sqrt(len(v)))); prev = (old.get(side) or {}).get(f, {}).get("d", 0.0)
            dd = 0.5 if t >= 3 else 0.3 if t >= 2.5 else (prev if t >= 1.5 else 0.0)
            if dd > 0: res[f] = {"d": dd, "t": round(t, 2), "moves": len(v), "since": (old.get(side) or {}).get(f, {}).get("since") or time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
        out[side] = res
    out["_bundle"] = (B or {}).get("trainedAt") or (R.get("model") or {}).get("trainedAt")
    R["damp"] = out
    return out

def adapt(R):
    """three self-adjustments, each bounded and each explained on the dashboard:
    1) CALIBRATION: if live calls hit less often than predicted, demand more (raise the bar); if more often, relax it - symmetric,
       up to 10 points either way (it was 10 up / 4 down: a built-in shyness), never below break-even
    2) SIZE: risk per trade scales 0.5x-1.5x with the live edge (the hard 8% per-trade ceiling still applies)
    3) REGIME: a side is switched on/off separately in each market regime once it has 15 live calls there"""
    sh = [x for x in (R.get("shadow") or []) if x.get("y") is not None]; ad = {}; rov = {}
    # evidence = graded calls PLUS every scanned candidate in the decision band (up to 10 points below the bar, scored 48h later).
    # Graded calls alone are a trap: when the bar is high (wild markets), the near-misses are never graded, so the record that
    # could prove the bar too high never grows. One record per coin, side and 6 hours.
    seen = {(x["coin"], x["side"], x["t"] // (6 * H)) for x in sh}
    for x in (R.get("ledger") or [])[-3000:]:
        if x.get("y") is None or x.get("unf") or x["prob"] < x.get("need", 1) - 0.10: continue
        k = (x["coin"], x["side"], x["t"] // (6 * H))
        if k in seen: continue
        seen.add(k); sh.append({"t": x["t"], "coin": x["coin"], "side": x["side"], "y": x["y"], "ret": x["ret"], "prob": x["prob"], "be": x["be"], "reg": x.get("reg")})
    sh.sort(key=lambda x: x["t"])
    for name in ("long", "short"):
        d = _moves([x for x in sh if x["side"] == name][-200:])
        if len(d) >= 10:                                               # at least 10 independent market moves, not 20 calls from one move
            hit = np.mean([x["y"] for x in d]); pred = np.mean([x["prob"] for x in d]); avg = np.mean([x["ret"] for x in d])
            adj = float(np.clip(pred - hit, -0.10, 0.10)); mult = 1.0      # owner, Dec 13: no sizing in the Arbiter (the size multiplier is gone; the key stays at 1.0)
            ad[name] = {"marginAdj": round(adj, 3), "riskMult": round(mult, 2), "n": len(d), "hit": round(float(hit), 3), "pred": round(float(pred), 3), "avg": round(float(avg) * 100, 3),
                        "why": (f"live calls hit {hit:.0%} vs predicted {pred:.0%}: " + ("bar raised" if adj > 0.005 else "bar relaxed" if adj < -0.005 else "well calibrated")
                                + f" ({adj*100:+.1f} pts)")}
        byreg = {}
        for x in sh:
            if x["side"] == name and x.get("reg"): byreg.setdefault(x["reg"], []).append(x)
        for reg, d in byreg.items():
            d = _moves(d[-150:])
            if len(d) < REG_ON_MOVES: continue                              # too few independent moves: the overall record decides
            hit = np.mean([x["y"] for x in d]); be = np.mean([x["be"] for x in d]); avg = np.mean([x["ret"] for x in d])
            live = bool(avg > 0 and hit >= be)
            if not live and len(d) < REG_OFF_MOVES: continue                # switching a side OFF needs 30 moves (was 8): a thin losing record must not silence a side
            rov.setdefault(name, {})[reg] = {"live": live, "n": len(d), "hit": round(float(hit), 3), "be": round(float(be), 3), "avg": round(float(avg) * 100, 3)}
    R["adapt"] = ad; R["regimeOverride"] = rov


# ── calibration ledger: EVERY scanned candidate (both sides, all grades), scored 48h later. Recording only. ──────
def _ledger_add(J, B, R, rows, S, REG=None, Hd=None, V=None):
    """every scanned candidate (newest hour, once per coin, side and 6 hours), with every witness's opinion and what EACH challenger
    would have said about it; scored 48h later. This is what challengers are judged on."""
    from . import challengers as CH
    L = R.setdefault("ledger", []); seen = {(x["coin"], x["side"], x["t"] // (6 * H)) for x in L[-3000:]}
    newest = int(J.t[rows].max()); pos_new = np.flatnonzero(J.t[rows] == newest)
    if not len(pos_new): return
    sub = rows[pos_new]; Ssub = {n: {"prob": np.asarray(v["prob"])[pos_new], "fams": {f: np.asarray(x)[pos_new] for f, x in v["fams"].items()},
                                     "unfamiliar": np.asarray(v["unfamiliar"])[pos_new]} for n, v in S.items()}
    cfgs = {"champion": CH.cfg_of(R, "champion")}; cfgs.update({n: CH.cfg_of(R, n) for n, c in (R.get("chal") or {}).items() if c.get("kind") == "odds" or any(k in c.get("change", {}) for k in ("odds", "shape", "doubt", "cointrust", "rules", "lowbar", "curious", "curiousSide", "statebar", "gate", "bestofday", "flowconfirm"))})
    K = {n: _cands(J, B, R, Hd, c, sub, Ssub, REG or {}) for n, c in cfgs.items()}
    for k in range(len(sub)):
        i = int(sub[k]); stp = float(stop_pct(J.dvol[i])); be = breakeven(stp)
        for name, sd in B["sides"].items():
            key = (str(J.coin[i]), name, int(J.t[i]) // (6 * H))
            if key in seen: continue
            fp = {f: float(v[k]) for f, v in Ssub[name]["fams"].items()}; pr = float(Ssub[name]["prob"][k])
            cp = {}
            for n, KK in K.items():
                q = KK[name]; e = {"p": round(float(q["pt"][k]), 4), "g": q["grade"][k]}
                if abs(float(q["T"][k]) - TARGET) > 1e-9 or int(q["Hz"][k]) != HORIZON: e.update(T=float(q["T"][k]), Hz=int(q["Hz"][k]))
                cp[n] = e
            L.append({"t": int(J.t[i]), "coin": key[0], "side": name, "prob": round(pr, 3), "be": round(be, 3), "stop": round(stp, 4), "px": float(J.O[i]),
                      "need": round(be + margin_of(R, name, sd), 3), "nfor": sum(p >= sd["base"] + 0.03 for p in fp.values()),
                      "nag": sum(p <= sd["base"] - 0.03 for p in fp.values()), "reg": (REG or {}).get(int(J.t[i])),
                      "grade": grade(pr, fp, sd["base"], margin_of(R, name, sd), be, Ssub[name]["unfamiliar"][k]),
                      "fams": {f: round(p, 3) for f, p in fp.items()}, "base": round(float(sd["base"]), 3), "unf": bool(Ssub[name]["unfamiliar"][k]), "cp": cp,
                      "rules": [v[1:] for v in (V or {}).get(i, []) if v[0] == ("L" if name == "long" else "S")]})
            seen.add(key)
    from . import archive; archive.trim(L, 4000, "ledger")

def _ledger_resolve(J, R, newest, Hd=None):
    """score candidates whose 48h (or their own shape's horizon) has passed; returns the newly scored ones (for online learning)"""
    L = R.get("ledger") or []; newly = []
    for x in L:
        if "y" in x or x["t"] + HORIZON * H > newest + H: continue
        r = np.flatnonzero((J.coin == x["coin"]) & (J.t == x["t"]))
        if not len(r): x["y"] = None; continue
        sdn = 1 if x["side"] == "long" else -1
        y, ret = barrier(J, r[:1], sdn, TARGET, np.array([x["stop"]]), HORIZON)
        x["y"] = int(y[0]); x["ret"] = round(float(ret[0]), 4); newly.append(x)
        try:                                     # the whole path, so any trade shape can be judged afterwards (not only +2%)
            m = (J.coin == x["coin"]) & (J.t > x["t"]) & (J.t <= x["t"] + HORIZON * H)
            idx = np.flatnonzero(m); idx = idx[np.argsort(J.t[idx])]; e = x["px"]
            if len(idx):
                fav = (J.H[idx] / e - 1) if sdn > 0 else (1 - J.L[idx] / e); adv = (1 - J.L[idx] / e) if sdn > 0 else (J.H[idx] / e - 1)
                x["mfe"] = round(float(fav.max()), 4); x["mae"] = round(float(adv.max()), 4)
                x["mfeH"] = int(np.argmax(fav)) + 1; x["maeH"] = int(np.argmax(adv)) + 1
                x["end"] = round(float(sdn * (J.Cl[idx[-1]] / e - 1)), 4)
        except Exception: pass
    for x in L:                                  # challengers that asked a different question (another target / horizon) get their own answer
        for n, e in (x.get("cp") or {}).items():
            if "T" in e and "y" not in e and x.get("y", 0) is not None and x["t"] + e["Hz"] * H <= newest + H:
                r = np.flatnonzero((J.coin == x["coin"]) & (J.t == x["t"]))
                if len(r):
                    yy, rr = barrier(J, r[:1], 1 if x["side"] == "long" else -1, e["T"], np.array([x["stop"]]), e["Hz"]); e["y"] = int(yy[0]); e["r"] = round(float(rr[0]), 4)
            elif "T" in e and "y" not in e: e["y"] = None if x["t"] + e["Hz"] * H <= newest + H and x.get("y") is None else e.get("y")
            if "T" not in e and "r" not in e and x.get("ret") is not None: e["r"] = x["ret"]
    done = [x for x in L if x.get("y") is not None]; bands = []
    for lo, hi in ((0, .5), (.5, .55), (.55, .6), (.6, .65), (.65, .7), (.7, .75), (.75, 1.01)):
        d = [x for x in done if lo <= x["prob"] < hi]
        if d: bands.append({"band": f"{int(lo*100)}-{min(100, int(hi*100))}%", "n": len(d), "pred": round(float(np.mean([x["prob"] for x in d])), 3),
                            "hit": round(float(np.mean([x["y"] for x in d])), 3), "avg": round(float(np.mean([x["ret"] for x in d])) * 100, 3)})
    R["calibration"] = {"recorded": len(L), "scored": len(done), "bands": bands, "bySide": _bands_by(done, "side"), "byRegime": _bands_by(done, "reg")}
    R["review"] = review(done)
    return newly

def _early_marks(J, R, newest):
    """owner, Dec 9: a call whose target or stop has ALREADY been touched is decided; mark it now (yE / retE / tE) instead of waiting
    for the 48 h window. Only the warning and the dashboard read these marks: early results lean toward wins (the +2% target is
    closer than the ~4% stop), so the margins and calibrations keep using complete 48 h results."""
    todo = [x for x in R.get("ledger") or [] if "y" not in x and "yE" not in x and x["t"] + H <= newest]
    if not todo: return
    recent = np.flatnonzero(J.t >= min(x["t"] for x in todo)); by = {}                 # one pass over the panel: the last ~50 hours, per coin
    for c in {x["coin"] for x in todo}:
        m = recent[J.coin[recent] == c]; by[c] = m[np.argsort(J.t[m])]
    for x in todo:
        m = by.get(x["coin"]); 
        if m is None or not len(m): continue
        m = m[(J.t[m] >= x["t"]) & (J.t[m] <= min(newest, x["t"] + HORIZON * H - H))]
        if not len(m) or int(J.t[m[0]]) != x["t"]: continue
        e = J.O[m[0]]; sdn = 1 if x["side"] == "long" else -1
        tg = e * (1 + sdn * TARGET); st = e * (1 - sdn * x["stop"])
        for k in m:
            hs = (J.L[k] <= st) if sdn > 0 else (J.H[k] >= st); ht = (J.H[k] >= tg) if sdn > 0 else (J.L[k] <= tg)
            if hs or ht:                                         # the stop is checked first within an hour (as in barrier)
                x["yE"] = 0 if hs else 1; x["retE"] = round((-x["stop"] if hs else TARGET) - C.FEE, 4); x["tE"] = int(J.t[k]) + H; break

def _bands_by(done, key):
    out = {}
    for v in sorted({str(x.get(key)) for x in done}):
        d = [x for x in done if str(x.get(key)) == v]
        if len(d) >= 10: out[v] = {"n": len(d), "pred": round(float(np.mean([x["prob"] for x in d])), 3), "hit": round(float(np.mean([x["y"] for x in d])), 3)}
    return out

def review(done):
    """the skipped-trade review: what kind of error each miss was, and whether caution is costing money"""
    types = {"wrong read": 0, "right direction, stopped first": 0, "no follow-through": 0, "worked": 0}
    for x in done:
        if x["y"] == 1: types["worked"] += 1
        elif x.get("mfe", 0) >= 0.75 * TARGET: types["right direction, stopped first"] += 1
        elif x.get("mae", 0) >= x["stop"] and x.get("mfe", 0) < 0.005: types["wrong read"] += 1
        else: types["no follow-through"] += 1
    near = [x for x in done if x.get("grade") is None and not x.get("unf") and x["need"] - 0.10 <= x["prob"] < x["need"]]       # just below the bar: the skips that matter
    taken = [x for x in done if x.get("grade") == "A"]
    return {"types": types, "nearMiss": {"n": len(near), "hit": round(float(np.mean([x["y"] for x in near])), 3) if near else None,
                                          "avg": round(float(np.mean([x["ret"] for x in near])) * 100, 3) if near else None},
            "gradeA": {"n": len(taken), "hit": round(float(np.mean([x["y"] for x in taken])), 3) if taken else None,
                       "avg": round(float(np.mean([x["ret"] for x in taken])) * 100, 3) if taken else None},
            "cautionCosts": bool(near and len(near) >= 30 and np.mean([x["ret"] for x in near]) > 0.002)}
