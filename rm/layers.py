"""LAYERED ODDS and DATA FAMILIES (phase E, owner's plan steps 3-5; built Dec 13).

ONE DOOR PER FAMILY. A data family (a witness, the full-data model, a signal family 'sig-*') enters the Arbiter through exactly one door:
its own odds for a candidate, read the same way live (referee.odds_door) and on the ledger (the contestant's recorded odds, cp[name].p).
What the family ADDS is its log-odds difference to the Arbiter's raw odds: delta = logit(family odds) - logit(raw odds).

LAYERS. The Arbiter's odds are built in layers, per side:
    raw brain odds -> stack (a regularised logistic layer on [logit(raw), delta of every stacked family]) -> recal (isotonic, the top layer)
With no stacked family the stack is skipped entirely, so the odds are exactly what they were before this module (raw -> recal).
The stack is refit every hour on the scored ledger (calls made in the same 6 hours count as one market move), and recal is refit on the
STACK's output (integrity.fit_recal reads ledger_prob), so recal is always the Arbiter's own top layer, refit after each addition.

ADD-ON TEST (the only way in). A family races against the CURRENT whole: walk-forward on the ledger (5 time folds; fit on the past folds
with a 48 h embargo, each arm calibrated in-fold like recal, judged on the next fold), current stack vs current stack + the family, log loss
averaged per DAY (both sides together; t over days). It passes with
  - at least MIN_MOVES judged days, a t of at least T_PASS, and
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
MAX_RACING = 4
MIN_MOVES = 30                  # independent DAYS judged out of sample (review Dec 13: days, both sides merged, not 6-hour buckets)
MAX_DAYS_RACING = 90            # a family that has not passed after this many judged days leaves the race (frees its slot)
EMBARGO = 48 * H                # training rows whose 48 h outcome reaches into the judged fold are left out
T_PASS, T_FAIL, T_DECAY = 2.0, 0.5, 0.5
C_REG = 0.5                     # L2 strength on the families' deltas (smaller = stronger shrink toward "this family adds nothing")
RAW_SCALE = 50.0                # the raw-odds column is scaled up before the fit, so its coefficient is effectively not shrunk
FOLDS = 5
MARGIN = 0.02                   # the live bar's minimum above break-even (referee.V2_MIN_MARGIN)
RECENT_DAYS = 60                # decay checks look at the recent ledger only
FAMILY_PREFIX = ("witness-", "sig-")
FAMILY_NAMES = ("full-data",)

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

def _X(rows, fams):
    return np.column_stack([_lg([x["prob"] for x in rows])] + [[_delta(x, f) for x in rows] for f in fams])

def _weights(rows):
    """calls made in the same 6 hours are one market move: each move weighs 1 in total"""
    g = {}
    for x in rows: g[x["t"] // (6 * H)] = g.get(x["t"] // (6 * H), 0) + 1
    return np.array([1.0 / g[x["t"] // (6 * H)] for x in rows])

def _fit(rows, fams):
    from sklearn.linear_model import LogisticRegression
    y = np.array([x["y"] for x in rows], int)
    if len(rows) < 30 or y.min() == y.max(): return None
    X = _X(rows, fams); X[:, 0] *= RAW_SCALE                          # review: the raw odds are (almost) unpenalised; only the families' deltas shrink
    m = LogisticRegression(C=C_REG, max_iter=1000).fit(X, y, sample_weight=_weights(rows))
    c = [float(v) for v in m.coef_[0]]; c[0] *= RAW_SCALE
    return {"icpt": float(m.intercept_[0]), "coef": c, "fams": list(fams)}

def _apply(fit, raw_logit, deltas):
    z = fit["icpt"] + fit["coef"][0] * raw_logit
    for c, d in zip(fit["coef"][1:], deltas): z = z + c * d
    return _sig(z)

def _scored(R):
    from . import integrity as IG
    return IG._scored(R)

# ── the live stack ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def refit(R, rows=None, log=print):
    """refit the stack per side on the whole scored ledger (called every hour before recal is refit)"""
    S = state(R); st = S["stack"]
    if not st: S["fit"] = {}; return S["fit"]
    rows = _scored(R) if rows is None else rows; out = {}
    for side in ("long", "short"):
        d = [x for x in rows if x["side"] == side]; f = _fit(d, st)
        if f: f.update(n=len(d), moves=len({x["t"] // (6 * H) for x in d}), at=time.strftime("%Y-%m-%d %H:%M", time.gmtime())); out[side] = f
    S["fit"] = out; return out

def ledger_prob(R, x):
    """the stack's odds for a scored ledger row (= its raw odds when nothing is stacked); recal is fitted on this"""
    f = (((R or {}).get("layers") or {}).get("fit") or {}).get(x["side"])
    if not stack_of(R) or not f or f.get("fams") != stack_of(R): return float(x["prob"])
    return float(_apply(f, float(_lg(x["prob"])), [_delta(x, g) for g in f["fams"]]))

def live_prob(R, side, raw, doors):
    """live: raw odds (array) + each stacked family's odds from its door ({family: array}) -> the stack's odds (array).
    A family whose door is shut right now (no model) counts as neutral, exactly as a missing ledger opinion does."""
    raw = np.asarray(raw, float); f = (((R or {}).get("layers") or {}).get("fit") or {}).get(side)
    if not stack_of(R) or not f or f.get("fams") != stack_of(R): return raw
    lr = _lg(raw); deltas = []
    for g in f["fams"]:
        p = doors.get(g)
        deltas.append(np.zeros(len(raw)) if p is None else _lg(p) - lr)
    return _apply(f, lr, deltas)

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

def walk_forward(rows, fams_a, fams_b, folds=FOLDS):
    """judge stack fams_b against stack fams_a on the ledger, out of sample: 5 time folds, fit on the earlier folds (with a 48 h embargo),
    calibrate each arm's output in-fold (isotonic, like recal), judge the next fold. Gains are log loss per call, averaged per DAY
    (both sides together: the independent unit), t over days. Calls the Arbiter would take and their results per day, before/after."""
    rows = sorted(rows, key=lambda x: x["t"]); days = sorted({x["t"] // 86400 for x in rows})
    if len(days) < folds + 1: return {"moves": 0}
    cut = [days[int(len(days) * k / folds)] * 86400 for k in range(folds)] + [(days[-1] + 1) * 86400]
    gains = {}; taken = {"a": [], "b": []}; judged = []
    for k in range(1, folds):
        for side in ("long", "short"):
            tr = [x for x in rows if x["side"] == side and x["t"] + EMBARGO <= cut[k]]
            te = [x for x in rows if x["side"] == side and cut[k] <= x["t"] < cut[k + 1]]
            if not te or len(tr) < 60: continue
            fa, fb = _fit(tr, fams_a), _fit(tr, fams_b)
            if not fa or not fb: continue
            ya = np.array([x["y"] for x in tr], float); w = _weights(tr)
            za = lambda R_, f: _sig(f["icpt"] + _X(R_, f["fams"]) @ np.array(f["coef"]))
            ia, ib = _cal(za(tr, fa), ya, w), _cal(za(tr, fb), ya, w)
            pa = np.clip(ia.predict(za(te, fa)), 0.01, 0.99); pb = np.clip(ib.predict(za(te, fb)), 0.01, 0.99)
            for x, a, b in zip(te, pa, pb):
                y = x["y"]; gains.setdefault(x["t"] // 86400, []).append(-math.log(a if y else 1 - a) + math.log(b if y else 1 - b))
            taken["a"] += _pick(te, pa); taken["b"] += _pick(te, pb); judged += te
    if len(gains) < 3: return {"moves": len(gains)}
    g = np.array([np.mean(v) for v in gains.values()]); sd = float(g.std(ddof=1))
    t = float(g.mean() / (sd / math.sqrt(len(g)))) if sd > 0 else 0.0; nd = _days(judged)
    return {"moves": int(len(g)), "gain": round(float(g.mean()), 5), "t": round(t, 2),
            "callsPerDay": {"before": round(len(taken["a"]) / nd, 2), "after": round(len(taken["b"]) / nd, 2)},
            "earnPerDay": {"before": round(sum(float(x.get("ret") or 0) for x in taken["a"]) * 100 / nd, 3),
                           "after": round(sum(float(x.get("ret") or 0) for x in taken["b"]) * 100 / nd, 3)}}

def count_rule_ok(res):
    """owner, Dec 13: no change may lower Grade-A-level calls per day unless it earns more per day"""
    c = res.get("callsPerDay") or {}; e = res.get("earnPerDay") or {}
    return (c.get("after", 0) >= c.get("before", 0)) or (e.get("after", 0) > e.get("before", 0))

def verdict(res):
    if (res.get("moves") or 0) < MIN_MOVES: return "racing"
    if (res.get("t") or 0) >= T_PASS and (res.get("gain") or 0) > 0:
        return "passed" if count_rule_ok(res) else "fails the trade-count rule"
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
    return [n for n in sorted(chal) if is_family(n) and chal[n].get("kind") == "odds" and n not in S["stack"] and n not in S["done"]]

def update(R, log=print, rows=None):
    """one hourly pass: owner approvals first, refit the stack, keep 3-4 families racing (their add-on tests), then the decay checks"""
    S = state(R); rows = _scored(R) if rows is None else rows
    apply_approvals(R, rows, log)                                       # review: the owner's decisions never wait behind a failing check
    refit(R, rows, log)
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); st = S["stack"]; cand = candidates(R)
    S["racing"] = [n for n in S["racing"] if n in cand]
    while True:
        S["queue"] = [n for n in cand if n not in S["racing"] and n not in S["done"]]
        new = []
        while len(S["racing"]) < MAX_RACING and S["queue"]: n = S["queue"].pop(0); S["racing"].append(n); new.append(n)
        if not new and any(n in S["tests"] and S["tests"][n].get("at") == now for n in S["racing"]): break
        out = False
        for n in [n for n in S["racing"] if not (n in S["tests"] and S["tests"][n].get("at") == now)]:
            mine = [x for x in rows if n in (x.get("cp") or {})]       # judged only on calls where the family's door was open
            res = walk_forward(mine, st, st + [n]); v = verdict(res)
            S["tests"][n] = {**res, "verdict": v, "at": now, "against": list(st)}
            if v == "passed": S["pending"][n] = {"since": (S["pending"].get(n) or {}).get("since") or now, "evidence": S["tests"][n]}
            else: S["pending"].pop(n, None)
            if v == "out":
                S["done"][n] = {"at": now, "why": f"no add-on value after {res['moves']} judged days (t {res.get('t')})", "evidence": S["tests"][n]}
                S["racing"].remove(n); out = True; log(f"layers: {n} leaves the race (no add-on value); next in line starts")
        if not out: break
    try:
        cutoff = max([x["t"] for x in rows] or [0]) - RECENT_DAYS * 86400; recent = [x for x in rows if x["t"] >= cutoff]
        S["decayed"] = {k: v for k, v in S["decayed"].items() if k in st}
        for n in st:                                                   # "without family X": is the stack better without it lately?
            res = walk_forward([x for x in recent if n in (x.get("cp") or {})], [g for g in st if g != n], st)
            dec = (res.get("moves") or 0) >= MIN_MOVES and (res.get("t") or 0) <= T_DECAY
            S.setdefault("without", {})[n] = {**res, "at": now, "verdict": "adds nothing lately" if dec else "still helps" if (res.get("t") or 0) >= T_PASS else "unclear"}
            if dec: S["decayed"][n] = S["decayed"].get(n) or {"since": now, "evidence": res}
            else: S["decayed"].pop(n, None)
        S["without"] = {k: v for k, v in (S.get("without") or {}).items() if k in st}
        base = {}                                                      # the brain's own families, through their without-<family> contestants (report only)
        for f in sorted({k[8:] for x in recent[-2000:] for k in (x.get("cp") or {}) if k.startswith("without-")}):
            o = [x for x in recent if f"without-{f}" in (x.get("cp") or {})]
            if len(o) >= 100: base[f] = _base_check(o, f)
        S["baseFamilies"] = base
    except Exception as e: S["checkError"] = f"{now}: {str(e)[:120]}"; log(f"layers: decay checks failed: {e}")
    return S

def _base_check(rows, f):
    """the brain WITH family f (raw odds) vs WITHOUT it (the without-f contestant's odds), both calibrated walk-forward, paired per move"""
    alt = [dict(x, cp={**(x.get("cp") or {}), "__raw": {"p": x["prob"]}}, prob=x["cp"][f"without-{f}"]["p"]) for x in rows]
    res = walk_forward(alt, [], ["__raw"])                             # positive gain = adding back the brain-with-f odds helps = f still earns its place
    res["verdict"] = "decayed (adds nothing lately)" if (res.get("moves") or 0) >= MIN_MOVES and (res.get("t") or 0) <= T_DECAY else "earns its place" if (res.get("t") or 0) >= T_PASS else "unclear"
    return res

def stack_now(R, n, at, log=print, rows=None):
    """add a passed family as the newest layer (owner's Approve) and refit; recal is refit on top in the same hourly run"""
    S = state(R); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    if n in S["stack"]: return False
    S["stack"].append(n); S["pending"].pop(n, None); S["racing"] = [x for x in S["racing"] if x != n]
    S["history"].append({"at": now, "added": n, "approvedAt": at, "evidence": (S["tests"].get(n) or {})})
    refit(R, rows, log); log(f"layers: {n} STACKED with the owner's approval of {at}"); return True

def apply_approvals(R, rows=None, log=print):
    """owner's Approve on 'layer:<name>' stacks a passed family; on 'unlayer:<name>' removes a decayed one. Each approval is used once,
    with a receipt. A Decline drops the card for 14 days (the test keeps running)."""
    from . import challengers as CH
    S = state(R); ok, no = CH._owner_decisions(); used = R.setdefault("approvalsUsed", []); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    for key, at in sorted(ok.items(), key=lambda kv: kv[1]):
        if not key.startswith(("layer:", "unlayer:")) or f"{key}|{at}" in used: continue
        kind, n = key.split(":", 1)
        def final(outcome):
            CH._receipt(R, key, at, outcome); used.append(f"{key}|{at}"); del used[:-200]
        if no.get(key, "") >= at: final(f"withdrawn: you declined it at {no[key]}"); continue
        if _age_days(at) > APPROVAL_DAYS: final(f"expired: not applied within {APPROVAL_DAYS} days (approve it again if you still want it)"); continue
        if kind == "layer":
            if n in S["stack"]: final("nothing to change: already stacked"); continue
            if n not in S["pending"]: CH._receipt(R, key, at, "waiting: its add-on test is not passing right now"); continue
            stack_now(R, n, at, log, rows); final(f"applied {now}: stacked as a layer; recal refit on top")
        else:
            if n not in S["stack"]: final("nothing to change: not stacked"); continue
            S["stack"].remove(n); S["decayed"].pop(n, None); S["done"][n] = {"at": now, "why": "removed with the owner's approval (decayed); may race again after 30 days"}
            S["history"].append({"at": now, "removed": n, "approvedAt": at}); refit(R, rows, log); final(f"applied {now}: removed from the stack")
            log(f"layers: {n} REMOVED from the stack with the owner's approval of {at}")
    for key, at in no.items():                                         # a Decline hides the card for 14 days (kept even if the verdict flickers)
        if key.startswith(("layer:", "unlayer:")) and at > (S.setdefault("declined", {}).get(key) or ""): S["declined"][key] = at
