"""LAYERED ODDS and DATA FAMILIES (phase E, owner's plan steps 3-5; built Dec 13).

ONE DOOR PER FAMILY. A data family (a witness, the full-data model, a signal family 'sig-*') enters the Arbiter through exactly one door:
its own odds for a candidate, read the same way live (referee.odds_door) and on the ledger (the contestant's recorded odds, cp[name].p).
What the family ADDS is its log-odds difference to the Arbiter's raw odds: delta = logit(family odds) - logit(raw odds).

LAYERS. The Arbiter's odds are built in layers, per side:
    raw brain odds -> stack (a regularised logistic layer on [logit(raw), delta of every stacked family]) -> recal (isotonic, the top layer)
With no stacked family the stack is skipped entirely, so the odds are exactly what they were before this module (raw -> recal).
A LAYER ADDS ONLY WHAT IT KNOWS (Dec 23, after the first family ever was stacked): the add-on test may use back-filled history, the live odds may
not. An approved family therefore LEARNS first: it changes no odds at all until LIVE_DAYS separate days of its own LIVE opinions are scored on each
side. From then on logit(odds) = logit(raw) + k x (its delta - its average delta), with k = its fitted weight / the raw odds' fitted weight (between
0 and 1: never read upside down, never more than its own odds in full). No opinion, a shut door or a missing row = exactly neutral. That is the model the add-on test judged, up to a level and a slope that recal sets anyway, but a weight of zero now means exactly the raw
odds: before, a zero-weight layer still re-fitted level and slope and moved every short by about 2 points without knowing anything.
The stack is refit every hour on the scored ledger (calls made in the same 6 hours count as one market move), and recal is refit on the
STACK's output (integrity.fit_recal reads ledger_prob), so recal is always the Arbiter's own top layer, refit after each addition.

ADD-ON TEST (the only way in). A family races against the CURRENT whole: walk-forward on the ledger (5 time folds; fit on the past folds
with a 48 h embargo, each arm calibrated in-fold like recal, judged on the next fold), current stack vs current stack + the family, log loss
averaged per DAY (both sides together; t over days). THE DAY-AWARE BAR (Dec 13) is the only pass rule for a data family (verdict + the Holm
step in update; nothing else may decide a pass). It passes with
  - at least EARLY_DAYS judged days, and a t at or above t_bar(days): strict while days are few (3.46 at 10 days, 2.83 at 15, 2.45 at 20),
    T_PASS = 2.0 from MIN_MOVES days on, and a positive average gain,
  - a gain above zero in at least FOLDS_POS of the 4 judged time folds, and a block-bootstrap p (blocks of BOOT_BLOCK neighbouring days
    keep their similarity) of at most ALPHA,
  - the Holm step-down over every family racing at once (many families racing means some would pass by luck), and
  - the TRADE-COUNT RULE (owner, Dec 13): it may not lower the calls the Arbiter would TAKE per day (one per side and 6 hours, over
    break-even + 2 points, agreement rule) unless those calls earn more per day.
A pass goes to "Needs you" (layer:<name>); only the owner's Approve stacks it (that changes the live odds Blitz and the real account follow).

RACING. At most MAX_RACING families race at a time; the rest wait in line. A family judged on 2 x MIN_MOVES days below T_FAIL, or not
passed after MAX_DAYS_RACING days, leaves the race (its record stays in R['layers']['done']) and the next in line starts.

DECAY ("without family X"). Every stacked family is re-tested the other way round on the recent ledger: stack without X vs stack. If
dropping X is not worse (t <= T_DECAY over MIN_MOVES days), X is shown under "Needs you" (unlayer:<name>) for removal. The brain's own
nine families are checked the same way through their 'without-<family>' contestants (report only: removing one needs a retrain)."""
import time, math, numpy as np

H = 3600
MAX_RACING = 24                # owner, Dec 13: no logic in racing only 4 - every family races at once (each is tested on its own against the current stack)
MIN_MOVES = 30                  # independent DAYS judged out of sample (review Dec 13: days, both sides merged, not 6-hour buckets)
MAX_DAYS_RACING = 90            # a family that has not passed after this many judged days leaves the race (frees its slot)
EMBARGO = 48 * H                # training rows whose 48 h outcome reaches into the judged fold are left out
T_PASS, T_FAIL, T_DECAY = 2.0, 0.5, 0.5     # T_PASS is the bar from MIN_MOVES days on (t_bar); it is read ONLY by t_bar and by the report-only 'still helps' labels
EARLY_DAYS = 10                 # owner, Dec 13 (smarter strictness): a family may pass from 10 judged days if its t clears a boundary that is strict when days are few ...
ALPHA = 0.025                   # ... one-sided error budget for the whole race (Holm step-down over every family racing) ...
BOOT_BLOCK, BOOT_DRAWS = 3, 2000    # ... and a block bootstrap of the daily gains (days next to each other are alike) replaces the plain t
FOLDS_POS = 3                   # the gain must be positive in at least 3 of the 4 judged time folds
C_REG = 0.5                     # L2 strength on the families' deltas (smaller = stronger shrink toward "this family adds nothing")
RAW_SCALE = 50.0                # the raw-odds column is scaled up before the fit, so its coefficient is effectively not shrunk
FOLDS = 5
MARGIN = 0.02                   # the live bar's minimum above break-even (referee.V2_MIN_MARGIN)
LAYER_RESET = {"witness-whales": 1797163200, "witness-auto-cftc": 1797163200}   # 2026-12-13 12:00 UTC: fixed and un-parked, so their old recorded odds do not count
RECENT_DAYS = 60               # decay checks look at the recent ledger only
LIVE_DAYS = EARLY_DAYS          # an approved family changes no live odds before this many separate days of its own LIVE opinions are scored
DELTA_MIN, DELTA_MAX = 0.005, 1.0   # smaller than this is rounding (a shut door records the raw odds) = no opinion; one opinion never counts for more than 1 log-odds
K_MAX = 1.0                     # at most the family's own odds in full
FAMILY_PREFIX = ("witness-", "sig-")
FAMILY_NAMES = ()                # owner, Dec 13: the full-data Arbiter no longer races (a lump that cannot say which source helps); it stays a plain shadow reference
SIG_CACHE = {}                  # back-filled signal-family odds (integrity._sig_back)

def is_family(name):
    return bool(name) and (name.startswith(FAMILY_PREFIX) or name in FAMILY_NAMES)

def _lg(p):
    p = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3); return np.log(p / (1 - p))

def _sig(z): return 1.0 / (1.0 + np.exp(-np.asarray(z, float)))

def state(R):
    return R.setdefault("layers", {"stack": [], "fit": {}, "racing": [], "queue": [], "done": {}, "tests": {}, "pending": {}, "decayed": {}, "history": []})

def stack_of(R):
    return list(((R or {}).get("layers") or {}).get("stack") or [])

# ── features ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _delta(x, f):
    """what family f added to this ledger row (0 = no opinion recorded, i.e. neutral)"""
    e = (x.get("cp") or {}).get(f)
    if not e or e.get("p") is None: return 0.0
    return float(_lg(e["p"]) - _lg(x["prob"]))

BRAIN = ("positioning", "flow", "trend", "volatility", "leverage", "realmoney", "mood", "invented", "similar")
STATES = ("up-calm", "up-wild", "down-calm", "down-wild")
STATE_K = 20.0                  # per-state weights are shrunk to the overall ones: trust = days in that state / (days + 20)
STATE_OPT = "state-weights"     # the per-state option races like a family (add-on test) and needs the owner's Approve

def _bdelta(x, f):
    v = (x.get("fams") or {}).get(f); b = x.get("base")
    return 0.0 if v is None or b is None else float(_lg(v) - _lg(b))

def _X(rows, fams, brain=False):
    cols = [_lg([x["prob"] for x in rows])] + [[_delta(x, f) for x in rows] for f in fams]
    if brain: cols += [[_bdelta(x, f) for x in rows] for f in BRAIN]
    return np.column_stack(cols)

def _weights(rows):
    """calls made in the same 6 hours are one market move: each move weighs 1 in total"""
    g = {}
    for x in rows: g[x["t"] // (6 * H)] = g.get(x["t"] // (6 * H), 0) + 1
    return np.array([1.0 / g[x["t"] // (6 * H)] for x in rows])

def _lr(rows, X):
    from sklearn.linear_model import LogisticRegression
    y = np.array([x["y"] for x in rows], int)
    if len(rows) < 30 or y.min() == y.max(): return None
    X = X.copy(); X[:, 0] *= RAW_SCALE                                 # review: the raw odds are (almost) unpenalised; only the deltas shrink
    m = LogisticRegression(C=C_REG, max_iter=1000).fit(X, y, sample_weight=_weights(rows))
    c = [float(v) for v in m.coef_[0]]; c[0] *= RAW_SCALE
    return float(m.intercept_[0]), c

def _fit(rows, fams, states=False, brain=None):
    """the stack: overall weights; with states=True also per-state weights (up/down x calm/wild) over the stacked families AND the brain's
    own nine families, each shrunk to the overall weights by how many days that state has been seen"""
    brain = states if brain is None else (brain or states)
    X = _X(rows, fams, brain=brain); r = _lr(rows, X)
    if r is None: return None
    out = {"icpt": r[0], "coef": r[1], "fams": list(fams), "states": {} if states else None, "brain": bool(brain)}
    if states:
        for st in STATES:
            d = [x for x in rows if x.get("reg") == st]; days = len({x["t"] // 86400 for x in d})
            rs = _lr(d, _X(d, fams, brain=True)) if days >= 5 else None
            w = days / (days + STATE_K) if rs else 0.0
            ic, cf = (rs if rs else (r[0], r[1]))
            out["states"][st] = {"icpt": w * ic + (1 - w) * r[0], "coef": [w * a + (1 - w) * b for a, b in zip(cf, r[1])], "trust": round(w, 2), "days": days}
    return out

def _predict(fit, X, regs=None):
    """odds from a fit for feature rows X (regs = each row's market state, used only by a per-state fit)"""
    if fit.get("states") is None or regs is None: return _sig(fit["icpt"] + X @ np.array(fit["coef"]))
    out = np.empty(len(X))
    for k, rg in enumerate(regs):
        e = (fit["states"] or {}).get(rg) or fit
        out[k] = _sig(e["icpt"] + X[k] @ np.array(e["coef"]))
    return out

def _apply(fit, raw_logit, deltas):
    z = fit["icpt"] + fit["coef"][0] * raw_logit
    for c, d in zip(fit["coef"][1:], deltas): z = z + c * d
    return _sig(z)

def live_families(R):
    """the stacked families that really move the live odds now: approved AND with enough scored live days of their own (set by refit)"""
    S = (R or {}).get("layers") or {}; return [f for f in (S.get("live") or []) if f in (S.get("stack") or [])]

def active(R):
    """is anything layered on the raw odds right now? (stacked families that have finished learning, or the approved per-state weights)"""
    return bool(live_families(R)) or bool(((R or {}).get("layers") or {}).get("perState"))

def _opinion(x, f):
    """family f's LIVE opinion on this ledger row (its log-odds difference), or None: nothing recorded, back-filled, before the family's reset, or a shut door"""
    e = (x.get("cp") or {}).get(f)
    if not e or e.get("p") is None or e.get("bf") or x["t"] < LAYER_RESET.get(f, 0): return None
    d = float(_clean(_delta(x, f))); return d if math.isfinite(d) else None

def _clean(d):
    """one rule for the ledger and for live: |delta| up to DELTA_MIN (or not a number) = no opinion (NaN), beyond DELTA_MAX it is cut off there"""
    d = np.asarray(d, float); return np.where(np.abs(np.nan_to_num(d)) > DELTA_MIN, np.clip(d, -DELTA_MAX, DELTA_MAX), np.nan)

def _live_only(x, fams):
    """the row with only the live opinions of these families in it (per-state weights: back-filled opinions never set a live weight)"""
    return dict(x, cp={f: x["cp"][f] for f in fams if _opinion(x, f) is not None})

def live_days(rows, f):
    """separate days with a real live opinion of family f among the scored rows, on the side that has fewer"""
    cut = max([x["t"] for x in rows] or [0]) - RECENT_DAYS * 86400                # the same window the live layer is fitted on
    return min(len({x["t"] // 86400 for x in rows if x["side"] == s and x["t"] >= cut and _opinion(x, f) is not None}) for s in ("long", "short"))

def _fit_live(rows, fams):
    """the live layer: z = logit(raw) + sum of k x (delta - average delta) over the families. Fitted on the last RECENT_DAYS days of rows with a live
    opinion, exactly in the form it is applied: the average is taken out first and a missing opinion is 0 (review Dec 23: otherwise a family
    without skill earns weight from WHEN it had data)."""
    cut = max([x["t"] for x in rows] or [0]) - RECENT_DAYS * 86400; d = [x for x in rows if x["t"] >= cut and any(_opinion(x, f) is not None for f in fams)]
    if not d: return None
    D = np.array([[np.nan if (o := _opinion(x, f)) is None else o for f in fams] for x in d], float); has = np.isfinite(D); w = _weights(d)[:, None] * has
    m = (np.nan_to_num(D) * w).sum(0) / np.maximum(w.sum(0), 1e-9)
    r = _lr(d, np.column_stack([_lg([x["prob"] for x in d]), np.where(has, np.nan_to_num(D) - m, 0.0)]))
    if r is None or r[1][0] <= 0: return None                              # the raw odds must still point the right way; otherwise the layer stays out
    return {"icpt": 0.0, "coef": [1.0] + [float(np.clip(c / max(r[1][0], 0.5), 0.0, K_MAX)) for c in r[1][1:]],
            "mean": [float(v) for v in m], "fams": list(fams), "states": None, "brain": False, "form": "delta"}

def _scored(R):
    from . import integrity as IG
    return IG._scored(R)

# ── the live stack ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def refit(R, rows=None, log=print):
    """refit the stack per side on the whole scored ledger (called every hour before recal is refit)"""
    S = state(R)
    if not members(R): S.update(fit={}, live=[], learning={}); return S["fit"]
    rows = _scored(R) if rows is None else rows; out = {}; days = {f: live_days(rows, f) for f in S["stack"]}
    st = [f for f in S["stack"] if days[f] >= LIVE_DAYS]
    S["live"] = st; S["learning"] = {f: {"days": n, "need": LIVE_DAYS} for f, n in days.items() if f not in st}
    if not active(R): S["fit"] = {}; return S["fit"]                       # approved, still learning: the odds are exactly the raw odds
    for side in ("long", "short"):
        d = [x for x in rows if x["side"] == side]; f = _fit([_live_only(x, st) for x in d], st, states=True) if S.get("perState") else _fit_live(d, st)
        if f: f.update(n=len(d), moves=len({x["t"] // (6 * H) for x in d}), at=time.strftime("%Y-%m-%d %H:%M", time.gmtime())); out[side] = f
    S["fit"] = out; return out

def _fit_now(R, side):
    S = (R or {}).get("layers") or {}; f = (S.get("fit") or {}).get(side)
    if not active(R) or not f or f.get("fams") != live_families(R) or (f.get("states") is not None) != bool(S.get("perState")): return None
    return f if f.get("form") == "delta" or f.get("states") is not None else None      # a fit saved by the old form is never used

def _centred(f, cols):
    """each family's delta minus its average (a family without an opinion on a row, None or NaN, stays neutral)"""
    return [np.where(np.isfinite(c), np.nan_to_num(c) - m, 0.0) for c, m in zip(cols, f["mean"])]

def ledger_prob(R, x):
    """the stack's odds for a scored ledger row (= its raw odds when nothing is layered); recal is fitted on this"""
    f = _fit_now(R, x["side"])
    if f is None: return float(x["prob"])
    if f.get("form") == "delta":
        cols = [np.array([np.nan if (o := _opinion(x, g)) is None else o]) for g in f["fams"]]
        return float(_predict(f, np.column_stack([_lg([x["prob"]])] + _centred(f, cols)))[0])
    x = _live_only(x, f["fams"])
    return float(_predict(f, _X([x], f["fams"], brain=f.get("states") is not None), [x.get("reg")])[0])

def live_prob(R, side, raw, doors, brain=None, base=None, regs=None):
    """live: raw odds (array) + each stacked family's odds from its door ({family: array}) -> the stack's odds (array).
    A family whose door is shut right now (no model) counts as neutral, exactly as a missing ledger opinion does.
    brain = the brain's own family odds ({family: array}) and base = its base rate, regs = each row's market state (per-state weights)."""
    raw = np.asarray(raw, float); f = _fit_now(R, side)
    if f is None: return raw
    lr = _lg(raw); cols = [lr]
    if f.get("form") == "delta":
        cols += _centred(f, [np.full(len(raw), np.nan) if doors.get(g) is None else _clean(_lg(doors[g]) - lr) for g in f["fams"]])
        return _predict(f, np.column_stack(cols), regs)
    for g in f["fams"]:
        p = doors.get(g); cols.append(np.zeros(len(raw)) if p is None else np.nan_to_num(_lg(p) - lr))
    if f.get("states") is not None:
        for g in BRAIN:
            p = (brain or {}).get(g); cols.append(np.zeros(len(raw)) if p is None or base is None else _lg(p) - _lg(base))
    return _predict(f, np.column_stack(cols), regs)

# ── the add-on test (walk-forward, paired per market move) ─────────────────────────────────────────────────────────────────
def _days(rows):
    return max(1.0, (max(x["t"] for x in rows) - min(x["t"] for x in rows)) / 86400 + 1)

def _cal(train_p, train_y, w):
    """the in-fold top layer (isotonic, as recal): both arms are judged on calibrated odds, as the Arbiter trades them"""
    from sklearn.isotonic import IsotonicRegression
    return IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip").fit(train_p, train_y, sample_weight=w)

def _pick(rows, p):
    """what the Arbiter would TAKE: one call per side and 6 hours (the best), passing the live bar (break-even + 2 points, v2's
    minimum) and the agreement rule (2+ families for, at most 1 against, familiar situation)"""
    best = {}
    for x, q in zip(rows, p):
        if q < (x.get("be") or 1.0) + MARGIN or x.get("unf") or (x.get("nfor") or 0) < 2 or (x.get("nag") or 0) > 1: continue
        k = (x["side"], x["t"] // (6 * H))
        if k not in best or q - x["be"] > best[k][1]: best[k] = (x, q - x["be"])
    return [v[0] for v in best.values()]

def walk_forward(rows, fams_a, fams_b, folds=FOLDS, states_a=False, states_b=False, brain_a=False):
    """judge stack fams_b against stack fams_a on the ledger, out of sample: 5 time folds, fit on the earlier folds (with a 48 h embargo),
    calibrate each arm's output in-fold (isotonic, like recal), judge the next fold. Gains are log loss per call, averaged per DAY
    (both sides together: the independent unit), t over days. Calls the Arbiter would take and their results per day, before/after."""
    rows = sorted(rows, key=lambda x: x["t"]); days = sorted({x["t"] // 86400 for x in rows})
    if len(days) < folds + 1: return {"moves": 0}
    cut = [days[int(len(days) * k / folds)] * 86400 for k in range(folds)] + [(days[-1] + 1) * 86400]
    gains = {}; fold_of = {}; taken = {"a": [], "b": []}; judged = []
    for k in range(1, folds):
        for side in ("long", "short"):
            tr = [x for x in rows if x["side"] == side and x["t"] + EMBARGO <= cut[k]]
            te = [x for x in rows if x["side"] == side and cut[k] <= x["t"] < cut[k + 1]]
            if not te or len(tr) < 60: continue
            fa, fb = _fit(tr, fams_a, states_a, brain=brain_a), _fit(tr, fams_b, states_b)
            if not fa or not fb: continue
            ya = np.array([x["y"] for x in tr], float); w = _weights(tr)
            za = lambda R_, f: _predict(f, _X(R_, f["fams"], brain=f.get("brain", f.get("states") is not None)), [x.get("reg") for x in R_])
            ia, ib = _cal(za(tr, fa), ya, w), _cal(za(tr, fb), ya, w)
            pa = np.clip(ia.predict(za(te, fa)), 0.01, 0.99); pb = np.clip(ib.predict(za(te, fb)), 0.01, 0.99)
            for x, a, b in zip(te, pa, pb):
                y = x["y"]; gains.setdefault(x["t"] // 86400, []).append(-math.log(a if y else 1 - a) + math.log(b if y else 1 - b)); fold_of[x["t"] // 86400] = k
            taken["a"] += _pick(te, pa); taken["b"] += _pick(te, pb); judged += te
    if len(gains) < 3: return {"moves": len(gains)}
    ds = sorted(gains); g = np.array([np.mean(gains[d]) for d in ds]); sd = float(g.std(ddof=1))
    t = float(g.mean() / (sd / math.sqrt(len(g)))) if sd > 0 else 0.0; nd = _days(judged)
    fm = [float(np.mean([gg for d, gg in zip(ds, g) if fold_of[d] == k])) for k in sorted(set(fold_of.values()))]
    return {"moves": int(len(g)), "gain": round(float(g.mean()), 5), "t": round(t, 2), "p": round(boot_p(g), 4), "folds": [round(f, 5) for f in fm],
            "callsPerDay": {"before": round(len(taken["a"]) / nd, 2), "after": round(len(taken["b"]) / nd, 2)},
            "earnPerDay": {"before": round(sum(float(x.get("ret") or 0) for x in taken["a"]) * 100 / nd, 3),
                           "after": round(sum(float(x.get("ret") or 0) for x in taken["b"]) * 100 / nd, 3)}}

def boot_p(g, block=BOOT_BLOCK, draws=BOOT_DRAWS, seed=7):
    """one-sided p that the average daily gain is really above zero, from a block bootstrap of the days (blocks of neighbouring days keep
    their similarity, which a plain t ignores). The gains are centred, resampled, and the share of resamples at least as good as the real t is p."""
    g = np.asarray(g, float); n = len(g)
    if n < 3: return 1.0
    sd = g.std(ddof=1)
    if sd <= 0: return 1.0
    t0 = g.mean() / (sd / math.sqrt(n)); c = g - g.mean(); rng = np.random.default_rng(seed)
    nb = int(math.ceil(n / block)); starts = rng.integers(0, max(1, n - block + 1), size=(draws, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(draws, -1)[:, :n]
    xs = c[idx]; sds = xs.std(axis=1, ddof=1); sds = np.where(sds > 0, sds, np.inf)
    tb = xs.mean(axis=1) / (sds / math.sqrt(n))
    return float((np.sum(tb >= t0) + 1) / (draws + 1))

BAR_TEXT = ("A family can pass from 10 judged days, but only if its gain is clearly more than luck: the bar is strict while days are few "
            "(about 3.5 standard errors at 10 days, 2.8 at 15, 2.0 from 30 days on), the gain must be positive in at least 3 of 4 time folds, "
            "a check that treats neighbouring days as alike (block bootstrap) must give p of 0.025 or less, and it must still clear the "
            "correction for how many families race at once (Holm). It also may not cut the calls the Arbiter would take unless they earn more a day.")

def t_bar(n):
    """the sequential boundary (O'Brien-Fleming style): strict when few days have been judged, T_PASS from MIN_MOVES days on"""
    return T_PASS if n >= MIN_MOVES else T_PASS * math.sqrt(MIN_MOVES / max(n, 1))

def folds_ok(res):
    f = res.get("folds") or []
    return (not f) or sum(1 for x in f if x > 0) >= min(FOLDS_POS, len(f))

def holm(ps, alpha=ALPHA):
    """Holm step-down over every family racing at once: {name: p} -> set of names whose p clears its step"""
    out = set(); m = len(ps)
    for i, (n, p) in enumerate(sorted(ps.items(), key=lambda kv: kv[1])):
        if p <= alpha / (m - i): out.add(n)
        else: break
    return out

def count_rule_ok(res):
    """owner, Dec 13: no change may lower Grade-A-level calls per day unless it earns more per day"""
    c = res.get("callsPerDay") or {}; e = res.get("earnPerDay") or {}
    return (c.get("after", 0) >= c.get("before", 0)) or (e.get("after", 0) > e.get("before", 0))

def verdict(res):
    """provisional verdict; the race (update) then applies the Holm correction across every family testing at once"""
    n = res.get("moves") or 0
    if n < EARLY_DAYS: return "racing"
    if (res.get("t") or 0) >= t_bar(n) and (res.get("gain") or 0) > 0 and folds_ok(res) and (res.get("p") if res.get("p") is not None else 0.0) <= ALPHA:
        if count_rule_ok(res): return "passed"
        return "out" if res["moves"] >= MAX_DAYS_RACING else "fails the trade-count rule"
    if n < MIN_MOVES: return "racing"
    if res["moves"] >= 2 * MIN_MOVES and (res.get("t") or 0) < T_FAIL: return "out"
    if res["moves"] >= MAX_DAYS_RACING: return "out"
    return "racing"

# ── the race, decay checks and approvals (every hour) ──────────────────────────────────────────────────────────────────────
REDO_DAYS = 30
APPROVAL_DAYS = 14
def _age_days(at):
    try: return (time.time() - __import__("calendar").timegm(time.strptime(str(at)[:16], "%Y-%m-%d %H:%M"))) / 86400
    except Exception: return 0.0

def candidates(R):
    """families that could race: data-family contestants racing in the Arbiter lane, not stacked, not already judged out"""
    S = state(R); chal = R.get("chal") or {}
    for n in [n for n, v in S["done"].items() if n not in S["stack"] and _age_days(v.get("at")) > REDO_DAYS ]:
        S["done"].pop(n)                                               # judged out long ago: it may race again (new brain, more data)
    fam = [n for n in sorted(chal) if is_family(n) and chal[n].get("kind") == "odds" and n not in S["stack"] and n not in S["done"]]
    return ([STATE_OPT] if not S.get("perState") and STATE_OPT not in S["done"] else []) + fam      # the per-state weights race first

def _hist(R, st):
    """Dec 20 back-fill, for the family ADD-ON TESTS ONLY: the historic holdout candidates (only once completely built), keeping rows that carry an opinion from every stacked family"""
    try:
        from . import witback as WB
        return [x for x in WB.hist_rows(R) if all(g in (x.get("cp") or {}) for g in st)]
    except Exception: return []

def _with_back_fill(R, rows, st):
    try:
        from . import witback as WB
        return WB.merge_cp(rows) + _hist(R, st)
    except Exception: return rows

def members(R):
    """what is layered now: the stacked families, plus the per-state weights when approved"""
    S = state(R); return list(S["stack"]) + ([STATE_OPT] if S.get("perState") else [])

def _fam_rows(rows, n):
    """the rows a family is judged on: those where its door was open, and (if the family was reset) recorded after the reset"""
    r = LAYER_RESET.get(n, 0)
    return [x for x in rows if n in (x.get("cp") or {}) and (x["t"] >= r or (x["cp"][n] or {}).get("bf"))]     # Dec 20: a reset family's back-filled opinions (walk-forward, built from the fixed features) count

def update(R, log=print, rows=None):
    """one hourly pass: owner approvals first, refit the stack, keep 3-4 families racing (their add-on tests), then the decay checks"""
    S = state(R); rows = _scored(R) if rows is None else rows
    apply_approvals(R, rows, log)                                       # review: the owner's decisions never wait behind a failing check
    refit(R, rows, log)
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); st = S["stack"]; ps = bool(S.get("perState")); cand = candidates(R); mem_ = members(R)
    S["racing"] = [n for n in S["racing"] if n in cand]
    while True:
        S["queue"] = [n for n in cand if n not in S["racing"] and n not in S["done"]]
        new = []
        while len(S["racing"]) < MAX_RACING and S["queue"]: n = S["queue"].pop(0); S["racing"].append(n); new.append(n)
        if not new and any(n in S["tests"] and S["tests"][n].get("at") == now for n in S["racing"]): break
        out = False
        for n in [n for n in S["racing"] if not (n in S["tests"] and S["tests"][n].get("at") == now)]:
            if n == STATE_OPT:                                         # review: the STATE part must earn its place on its own ...
                res = walk_forward(rows, st, st, states_a=False, states_b=True, brain_a=True)
                whole = walk_forward(rows, st, st, states_a=False, states_b=True)     # ... AND the whole option must beat the current Arbiter
                res = {**res, "control": "same families re-weighted without states", "vsWhole": {k: whole.get(k) for k in ("moves", "gain", "t", "callsPerDay", "earnPerDay")}}
                if verdict(res) == "passed" and verdict(whole) != "passed": res["blocked"] = "the per-state part helps, but the option does not beat the current Arbiter as a whole"
            else:
                mine = _fam_rows(_with_back_fill(R, rows, st), n)   # judged only on calls where the family's door was open; + the historic holdout candidates (Dec 20 back-fill, add-on tests only)
                res = walk_forward(mine, st, st + [n], states_a=ps, states_b=ps)
            v = verdict(res) if not res.get("blocked") else ("out" if res["moves"] >= MAX_DAYS_RACING else "racing")
            if v == "out" and n != STATE_OPT and _hist(R, st): v = "racing"; res["note"] = "back-filled history counts as evidence to pass, never to evict: eviction waits for live days"
            S["tests"][n] = {**res, "verdict": v, "at": now, "against": list(st)}
            if v == "passed": S["pending"][n] = {"since": (S["pending"].get(n) or {}).get("since") or now, "evidence": S["tests"][n]}
            else: S["pending"].pop(n, None)
            if v == "out":
                S["done"][n] = {"at": now, "why": f"no add-on value after {res['moves']} judged days (t {res.get('t')})", "evidence": S["tests"][n]}
                S["racing"].remove(n); out = True; log(f"layers: {n} leaves the race (no add-on value); next in line starts")
        if not out: break
    ps = {n: S["tests"][n]["p"] for n in S["racing"] if n in S["tests"] and S["tests"][n].get("p") is not None and (S["tests"][n].get("moves") or 0) >= EARLY_DAYS}
    keep = holm(ps)                                                    # owner, Dec 13: many families race at once, so some would pass by luck; Holm raises the bar with their number
    for n in [n for n in S["racing"] if n in S["tests"] and S["tests"][n].get("verdict") == "passed" and n not in keep]:
        S["tests"][n].update(verdict="racing", holm=f"looked good (p {S['tests'][n].get('p')}) but not after correcting for the {len(ps)} families tested at once"); S["pending"].pop(n, None)
    try:
        cutoff = max([x["t"] for x in rows] or [0]) - RECENT_DAYS * 86400; recent = [x for x in rows if x["t"] >= cutoff]
        S["decayed"] = {k: v for k, v in S["decayed"].items() if k in mem_}
        for n in mem_:                                                 # "without family X": is the stack better without it lately?
            if n == STATE_OPT: res = walk_forward(recent, st, st, states_a=False, states_b=True)
            else: res = walk_forward(_fam_rows(recent, n), [g for g in st if g != n], st, states_a=ps, states_b=ps)
            dec = (res.get("moves") or 0) >= MIN_MOVES and (res.get("t") or 0) <= T_DECAY
            S.setdefault("without", {})[n] = {**res, "at": now, "verdict": "adds nothing lately" if dec else "still helps" if (res.get("t") or 0) >= T_PASS else "unclear"}
            if dec: S["decayed"][n] = S["decayed"].get(n) or {"since": now, "evidence": res}
            else: S["decayed"].pop(n, None)
        S["without"] = {k: v for k, v in (S.get("without") or {}).items() if k in mem_}
        S["grid"] = grid(rows, st)                                     # family x market state weights (report)
        base = {}                                                      # the brain's own families, through their without-<family> contestants (report only)
        for f in sorted({k[8:] for x in recent[-2000:] for k in (x.get("cp") or {}) if k.startswith("without-")}):
            o = [x for x in recent if f"without-{f}" in (x.get("cp") or {})]
            if len(o) >= 100: base[f] = _base_check(o, f)
        S["baseFamilies"] = base
    except Exception as e: S["checkError"] = f"{now}: {str(e)[:120]}"; log(f"layers: decay checks failed: {e}")
    return S

def grid(rows, st):
    """FAMILY x STATE GRID: the per-state weights (shrunk to overall) of every stacked family and the brain's nine families, per side.
    Shown on the dashboard whether or not the per-state weights are approved; days and trust say how much each state's own data counts."""
    out = {}
    for side in ("long", "short"):
        d = [x for x in rows if x["side"] == side]; f = _fit(d, st, states=True)
        if not f: continue
        names = ["raw odds"] + list(st) + list(BRAIN)
        out[side] = {"all": {n: round(c, 3) for n, c in zip(names, f["coef"])},
                     "states": {g: {"days": e["days"], "trust": e["trust"], "w": {n: round(c, 3) for n, c in zip(names, e["coef"])}} for g, e in (f["states"] or {}).items()}}
    return out

def _base_check(rows, f):
    """the brain WITH family f (raw odds) vs WITHOUT it (the without-f contestant's odds), both calibrated walk-forward, paired per move"""
    alt = [dict(x, cp={**(x.get("cp") or {}), "__raw": {"p": x["prob"]}}, prob=x["cp"][f"without-{f}"]["p"]) for x in rows]
    res = walk_forward(alt, [], ["__raw"])                             # positive gain = adding back the brain-with-f odds helps = f still earns its place
    res["verdict"] = "decayed (adds nothing lately)" if (res.get("moves") or 0) >= MIN_MOVES and (res.get("t") or 0) <= T_DECAY else "earns its place" if (res.get("t") or 0) >= T_PASS else "unclear"
    return res

def stack_now(R, n, at, log=print, rows=None):
    """add a passed family as the newest layer (owner's Approve) and refit; recal is refit on top in the same hourly run"""
    S = state(R); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    if n in members(R): return False
    if n == STATE_OPT: S["perState"] = True
    else: S["stack"].append(n)
    S["pending"].pop(n, None); S["racing"] = [x for x in S["racing"] if x != n]
    S["history"].append({"at": now, "added": n, "approvedAt": at, "evidence": (S["tests"].get(n) or {})})
    refit(R, rows, log); log(f"layers: {n} STACKED with the owner's approval of {at}"); return True

def apply_approvals(R, rows=None, log=print):
    """owner's Approve on 'layer:<name>' stacks a passed family; on 'unlayer:<name>' removes a decayed one. Each approval is used once,
    with a receipt. A Decline drops the card for 14 days (the test keeps running)."""
    from . import challengers as CH
    from . import releases as RL
    S = state(R); ok, no = CH._owner_decisions(); used = R.setdefault("approvalsUsed", []); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    for key, at in sorted(ok.items(), key=lambda kv: kv[1]):
        if not key.startswith(("layer:", "unlayer:")) or f"{key}|{at}" in used: continue
        kind, n = key.split(":", 1)
        def final(outcome):
            CH._receipt(R, key, at, outcome); used.append(f"{key}|{at}"); del used[:-200]
        if no.get(key, "") >= at: final(f"withdrawn: you declined it at {no[key]}"); continue
        from . import releases as RL
        if _age_days(at) > APPROVAL_DAYS and not RL.was_queued(R, key): final(f"expired: not applied within {APPROVAL_DAYS} days (approve it again if you still want it)"); continue
        if kind == "layer":
            if n in members(R): final("nothing to change: already stacked"); continue
            if n not in S["pending"]: CH._receipt(R, key, at, "waiting: its add-on test is not passing right now"); continue
            if not RL.window_open(R): RL.queue(R, key, f"stack {n}"); CH._receipt(R, key, at, "approved: queued, goes live at the next hourly run"); continue
            stack_now(R, n, at, log, rows); RL.note(R, key, f"stacked {n}"); final(f"applied {now}: approved as a layer. " + (f"It learns first and changes no odds until {LIVE_DAYS} days of its own live calls are scored ({S['learning'][n]['days']} so far)" if n in (S.get("learning") or {}) else "It counts in the odds now; recal refit on top"))
        else:
            if n not in members(R): final("nothing to change: not stacked"); continue
            if n not in S["decayed"]: CH._receipt(R, key, at, "waiting: the 'without' check no longer says it adds nothing"); continue
            if not RL.window_open(R): RL.queue(R, key, f"remove {n}"); CH._receipt(R, key, at, "approved: queued, goes live at the next hourly run"); continue
            RL.note(R, key, f"removed {n}")
            if n == STATE_OPT: S["perState"] = False
            else: S["stack"].remove(n)
            S["decayed"].pop(n, None); S["done"][n] = {"at": now, "why": "removed with the owner's approval (decayed); may race again after 30 days"}
            S["history"].append({"at": now, "removed": n, "approvedAt": at}); refit(R, rows, log); final(f"applied {now}: removed from the stack")
            log(f"layers: {n} REMOVED from the stack with the owner's approval of {at}")
    for key, at in no.items():                                         # owner, Dec 20: a Decline after a stacked layer's approval takes it out again at this run
        if not key.startswith("layer:") or key[6:] not in S["stack"] + ([STATE_OPT] if S.get("perState") else []): continue
        n = key[6:]; add = next((h for h in reversed(S["history"]) if h.get("added") == n), None)
        if add and at > (add.get("approvedAt") or ""):
            RL.note(R, f"reverse:{key}", f"reversed {n}")
            if n == STATE_OPT: S["perState"] = False
            else: S["stack"].remove(n)
            S["history"].append({"at": now, "removed": n, "declinedAt": at}); refit(R, rows, log)
            CH._receipt(R, key, add.get("approvedAt") or "", f"reversed {now}: your Decline of {at} took it out of the stack; recal refit")
            log(f"layers: {n} REVERSED by the owner's Decline of {at}")
    for key, at in no.items():                                         # a Decline hides the card for 14 days (kept even if the verdict flickers)
        if key.startswith(("layer:", "unlayer:")) and at > (S.setdefault("declined", {}).get(key) or ""): S["declined"][key] = at
