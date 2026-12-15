"""STUDY (read-only): is each "examine" row of the dashboard's "When a group disagrees with the leader" a real, usable warning?
(owner, Dec 15). Uses exactly the calls rm/voters.dissent() uses (R['ledger'] + archive 'ledger', same dedup, same pushes, same AGAINST cut).
Importable; nothing runs on import. Run:  python3 -m rm.dissent_study  M8_JSON  LEDGER_JSONL  TRADEFEATURES_JSONL  OUT_JSON
(M8_JSON = the memory dump with ['referee']; LEDGER_JSONL / TRADEFEATURES_JSONL = the unzipped state archives.)  Changes nothing in the brain."""
import json, math, sys, time, collections
import numpy as np

AGAINST = -0.02
BUCKETS = [("-0.02..-0.05", -0.05, -0.02), ("-0.05..-0.10", -0.10, -0.05), ("below -0.10", -9.0, -0.10)]
TARGET = 0.02
NBOOT = 2000
SEED = 20261215


def load(m8_path, ledger_path, tf_path=None):
    j = json.load(open(m8_path)); R = j["referee"]
    arch = [json.loads(l) for l in open(ledger_path) if l.strip()]
    tf = [json.loads(l) for l in open(tf_path) if l.strip()] if tf_path else []
    return R, list(R.get("ledger") or []) + arch, tf


def build_calls(R, ledger):
    """the calls dissent() grades (same filters and dedup), each with its pushes, the leader, and the money numbers"""
    from . import voters as V
    M = R.get("model") or {}; seen = set(); out = []
    for x in ledger:
        if x.get("y") is None or not x.get("fams"): continue
        k = (x.get("coin"), x.get("side"), x.get("t"))
        if k in seen: continue
        seen.add(k); side = str(x.get("side", "")).lower(); p = V.pushes(x["fams"], side, M, R.get("damp")); lead = V.top(p)
        if not lead: continue
        cp = (x.get("cp") or {}).get("champion") or {}
        out.append({"coin": x["coin"], "side": side, "t": int(x["t"]), "day": int(x["t"] // 86400), "reg": x.get("reg") or "unknown", "lost": int(x["y"]) == 0,
                    "y": int(x["y"]), "ret": float(x.get("ret") or 0.0), "stop": float(x.get("stop") or 0.0), "prob": float(x.get("prob") or 0), "be": float(x.get("be") or 0),
                    "need": float(x.get("need") or 0), "nfor": x.get("nfor"), "nag": x.get("nag"), "unf": bool(x.get("unf")),
                    "grade": cp.get("g"), "pc": cp.get("p"), "push": p, "lead": lead})
    # money: the stored ret was booked with the fee of its day (0.1% before Dec 8, 0.25% after); put every call on config.FEE
    from . import config as C
    fee_day = collections.defaultdict(list)
    for c in out:
        if c["y"] == 1: fee_day[c["day"]].append(TARGET - c["ret"])
    fd = {d: float(np.median(v)) for d, v in fee_day.items()}; days = sorted(fd)
    for c in out:
        f = fd[c["day"]] if c["day"] in fd else (fd[min(days, key=lambda d: abs(d - c["day"]))] if days else C.FEE)
        c["net"] = (TARGET if c["y"] == 1 else c["ret"] + f) - C.FEE
        p_ = c["pc"] if c["pc"] is not None else c["prob"]
        c["ev"] = p_ * TARGET - (1 - p_) * c["stop"] - C.FEE
    return out


def decision_flags(calls):
    """DECISION SET = calls the Arbiter graded A or B at the time (the grade stored in the ledger's cp['champion'], which is the Arbiter whose calls Blitz takes).
    RULESET = the plain rule the owner named (familiar, 2+ families for, at most 2 against, prob at or above the B bar = be + half the margin); reported as a cross-check."""
    for c in calls:
        c["dec"] = c["grade"] in ("A", "B")
        c["rule"] = (not c["unf"]) and (c["nfor"] or 0) >= 2 and (c["nag"] if c["nag"] is not None else 9) <= 2 and c["prob"] >= c["be"] + (c["need"] - c["be"]) / 2
    return calls


def dissents(c, g): return c["lead"] != g and c["push"].get(g, 0.0) <= AGAINST


def _rate(xs): return (sum(c["lost"] for c in xs) / len(xs)) if xs else float("nan")


def boot_diff(dis, rest, rng=None, n=NBOOT):
    """day-block bootstrap of (loss rate of the dissent cases) - (loss rate of the other calls of the side); returns (low5, high95) or None"""
    rng = rng or np.random.default_rng(SEED)
    days = sorted({c["day"] for c in dis + rest})
    if len(dis) < 10 or len(rest) < 10 or len(days) < 4: return None
    ix = {d: i for i, d in enumerate(days)}; a = np.zeros((len(days), 4))
    for c in dis: a[ix[c["day"]], 0] += 1; a[ix[c["day"]], 1] += c["lost"]
    for c in rest: a[ix[c["day"]], 2] += 1; a[ix[c["day"]], 3] += c["lost"]
    out = []
    for _ in range(n):
        s = a[rng.integers(0, len(days), len(days))].sum(0)
        if s[0] > 0 and s[2] > 0: out.append(s[1] / s[0] - s[3] / s[2])
    return (round(float(np.percentile(out, 5)), 3), round(float(np.percentile(out, 95)), 3)) if out else None


def adjusted(S, g, rng=None, bins=10, n=NBOOT):
    """does the dissent still show once the call's own probability is held equal? Each dissent case is compared with the other calls of the side in the same probability bin
    (deciles of prob). Returns {"diff", "ci90", "probDis", "probRest"}: positive diff = dissent cases lose more than equally-confident calls without the dissent"""
    rng = rng or np.random.default_rng(SEED)
    if len(S) < 100: return None
    q = np.quantile([c["prob"] for c in S], np.linspace(0, 1, bins + 1)[1:-1]); b = lambda c: int(np.searchsorted(q, c["prob"]))
    dis = [c for c in S if dissents(c, g)]; rest = [c for c in S if not dissents(c, g)]
    if len(dis) < 10: return None
    rl = collections.defaultdict(lambda: [0, 0])
    for c in rest: rl[b(c)][0] += 1; rl[b(c)][1] += c["lost"]
    days = sorted({c["day"] for c in dis}); ix = {d: i for i, d in enumerate(days)}; a = np.zeros((len(days), 2))
    for c in dis:
        r = rl.get(b(c))
        if not r or r[0] < 5: continue
        a[ix[c["day"]], 0] += 1; a[ix[c["day"]], 1] += c["lost"] - r[1] / r[0]
    if a[:, 0].sum() == 0: return None
    pt = a[:, 1].sum() / a[:, 0].sum(); bs = []
    for _ in range(n):
        s_ = a[rng.integers(0, len(days), len(days))].sum(0)
        if s_[0] > 0: bs.append(s_[1] / s_[0])
    return {"diff": round(float(pt), 3), "ci90": [round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)],
            "probDis": round(float(np.mean([c["prob"] for c in dis])), 3), "probRest": round(float(np.mean([c["prob"] for c in rest])), 3)}


def _stat(dis, rest):
    return {"nDis": len(dis), "daysDis": len({c["day"] for c in dis}), "lossDis": round(_rate(dis), 3) if dis else None, "nRest": len(rest), "lossRest": round(_rate(rest), 3) if rest else None,
            "diff": round(_rate(dis) - _rate(rest), 3) if dis and rest else None}


def money(sub, no_good):
    """sub = the decision-set calls of one side in one period. Two views of 'skip the calls where the group dissents':
    A) no replacement: just drop them. B) with replacement: Blitz takes ONE call per scan hour (the best expected value); skipping makes it take the best call that does not dissent."""
    keep = [c for c in sub if not no_good(c)]
    d0 = len({c["day"] for c in sub}) or 1
    def view(calls):
        return {"calls": len(calls), "perDay": round(len(calls) / d0, 2), "win": round(1 - _rate(calls), 3) if calls else None,
                "avgNet": round(float(np.mean([c["net"] for c in calls])) * 100, 3) if calls else None, "profitPerDay": round(sum(c["net"] for c in calls) * 100 / d0, 2)}
    def picks(calls):
        by = collections.defaultdict(list)
        for c in calls: by[c["t"]].append(c)
        return [max(v, key=lambda c: c["ev"]) for v in by.values()]
    return {"noReplace": {"before": view(sub), "after": view(keep)}, "replace": {"before": view(picks(sub)), "after": view(picks(keep))}}


def analyse_row(calls, g, side, rng):
    S = [c for c in calls if c["side"] == side]
    dis = [c for c in S if dissents(c, g)]; rest = [c for c in S if not dissents(c, g)]
    res = {"group": g, "side": side, "all": _stat(dis, rest), "ci90": boot_diff(dis, rest, rng)}
    days = sorted({c["day"] for c in S}); mid = days[len(days) // 2]
    for nm, f in (("firstHalf", lambda c: c["day"] < mid), ("secondHalf", lambda c: c["day"] >= mid)):
        d_ = [c for c in dis if f(c)]; r_ = [c for c in rest if f(c)]; res[nm] = {**_stat(d_, r_), "ci90": boot_diff(d_, r_, rng, 600)}
    res["splitDay"] = time.strftime("%Y-%m-%d", time.gmtime(mid * 86400))
    res["adjustedForProb"] = adjusted(S, g, rng)
    res["byRegime"] = {}
    for rg in sorted({c["reg"] for c in S}):
        d_ = [c for c in dis if c["reg"] == rg]; r_ = [c for c in rest if c["reg"] == rg]
        res["byRegime"][rg] = {**_stat(d_, r_), "ci90": boot_diff(d_, r_, rng, 600)}
    res["byStrength"] = {}
    for nm, lo, hi in BUCKETS:
        d_ = [c for c in dis if lo < c["push"][g] <= hi]
        res["byStrength"][nm] = _stat(d_, rest)
    Sd = [c for c in S if c["dec"]]; dd = [c for c in dis if c["dec"]]; rd = [c for c in Sd if not dissents(c, g)]
    Sr = [c for c in S if c["rule"]]; dr = [c for c in dis if c["rule"]]; rr = [c for c in Sr if not dissents(c, g)]
    res["overlap"] = {"dissentCases": len(dis), "inDecisionSet": len(dd), "shareBlockedByGradeBar": round(1 - len(dd) / len(dis), 3) if dis else None, "inRuleSet": len(dr)}
    res["decision"] = {**_stat(dd, rd), "ci90": boot_diff(dd, rd, rng)}
    dh = sorted({c["day"] for c in Sd}); mm = dh[len(dh) // 2] if dh else 0
    for nm, f in (("firstHalf", lambda c: c["day"] < mm), ("secondHalf", lambda c: c["day"] >= mm)):
        res["decision"][nm] = _stat([c for c in dd if f(c)], [c for c in rd if f(c)])
    res["ruleSet"] = _stat(dr, rr)
    res["money"] = {"all": money(Sd, lambda c: dissents(c, g))}
    if dh:
        res["money"]["firstHalf"] = money([c for c in Sd if c["day"] < mm], lambda c: dissents(c, g))
        res["money"]["secondHalf"] = money([c for c in Sd if c["day"] >= mm], lambda c: dissents(c, g))
        res["money"]["splitDay"] = time.strftime("%Y-%m-%d", time.gmtime(mm * 86400))
    res["money"]["calmOnly"] = money([c for c in Sd if c["reg"] == "down-calm"], lambda c: dissents(c, g))
    return res


def combined(calls, groups, side, rng):
    S = [c for c in calls if c["side"] == side]; f = lambda c: any(dissents(c, g) for g in groups)
    dis = [c for c in S if f(c)]; rest = [c for c in S if not f(c)]
    Sd = [c for c in S if c["dec"]]; dd = [c for c in Sd if f(c)]; rd = [c for c in Sd if not f(c)]
    out = {"groups": groups, "side": side, "all": _stat(dis, rest), "ci90": boot_diff(dis, rest, rng), "decision": {**_stat(dd, rd), "ci90": boot_diff(dd, rd, rng)}, "money": {"all": money(Sd, f)}}
    dm = sorted({c["day"] for c in Sd}); mm = dm[len(dm) // 2]
    out["money"]["firstHalf"] = money([c for c in Sd if c["day"] < mm], f); out["money"]["secondHalf"] = money([c for c in Sd if c["day"] >= mm], f)
    out["money"]["calmOnly"] = money([c for c in Sd if c["reg"] == "down-calm"], f)
    def phi(a, b, pool):
        A = np.array([dissents(c, a) for c in pool], float); B = np.array([dissents(c, b) for c in pool], float)
        return round(float(np.corrcoef(A, B)[0, 1]), 2) if A.std() > 0 and B.std() > 0 else None
    out["corr"] = {f"{a}~{b}": {"all": phi(a, b, S), "decision": phi(a, b, Sd)} for i, a in enumerate(groups) for b in groups[i + 1:]}
    out["sameCalls"] = {"anyDissent": len(dis), **{g: sum(dissents(c, g) for c in S) for g in groups}, "allGroups": sum(all(dissents(c, g) for g in groups) for c in S)}
    return out


def blitz_trades(R, tf):
    """Blitz's own closed trades (archive tradefeatures, cfg.spec == 'blitz'): pushes recomputed with today's weights; result = usd as booked"""
    from . import voters as V
    M = R.get("model") or {}; rows = []; seen = set()
    for t in tf:
        if (t.get("cfg") or {}).get("spec") != "blitz" or t.get("usd") is None or not t.get("fams"): continue
        k = (t.get("coin"), t.get("side"), t.get("t"))
        if k in seen: continue
        seen.add(k); side = str(t["side"]).lower(); p = V.pushes(t["fams"], side, M, R.get("damp")); rows.append({"side": side, "usd": float(t["usd"]), "pct": float(t.get("pct") or 0), "t": t["t"], "push": p, "lead": V.top(p)})
    return rows


def blitz_by_group(rows, groups):
    out = {}
    f = lambda xs: {"n": len(xs), "win": round(sum(r["usd"] > 0 for r in xs) / len(xs), 3) if xs else None, "usdSum": round(sum(r["usd"] for r in xs), 1), "usdAvg": round(sum(r["usd"] for r in xs) / len(xs), 2) if xs else None}
    for g in groups:
        d = [r for r in rows if r["lead"] and r["lead"] != g and r["push"].get(g, 0) <= AGAINST]; o = [r for r in rows if r not in d]
        out[g] = {"dissent": f(d), "other": f(o)}
    return out


def run(m8_path, ledger_path, tf_path, out_path):
    import unittest.mock as mock
    from . import voters as V
    R, led, tf = load(m8_path, ledger_path, tf_path)
    with mock.patch("time.time", return_value=R.get("scanT", time.time()) + 3600): dash = V.dissent(R, led)      # the dashboard's own numbers, as at its build time
    calls = decision_flags(build_calls(R, led)); rng = np.random.default_rng(SEED)
    chk = {"calls": len(calls), "dashboardCalls": dash["n"]}
    for g, s in (("positioning", "short"), ("trend", "long"), ("volatility", "short")): chk[f"{g}.{s}"] = {"mine": sum(1 for c in calls if c["side"] == s and dissents(c, g)), "dashboard": dash["groups"][g][s]["all"]["n"]}
    rows = {}
    for g in V.GROUPS9:
        for s in ("short", "long"):
            if sum(1 for c in calls if c["side"] == s and dissents(c, g)) >= 30: rows[f"{g}.{s}"] = analyse_row(calls, g, s, rng)
    dashflag = sorted(f"{g}.{s}" for g, v in dash["groups"].items() for s, w in v.items() if w["all"].get("flag"))
    bt = blitz_trades(R, tf)
    res = {"check": chk, "dashboardFlagged": dashflag, "rows": rows, "combinedShort": combined(calls, ["positioning", "volatility", "trend"], "short", rng),
           "combinedLong": combined(calls, ["leverage", "volatility", "trend"], "long", rng), "blitzOwn": blitz_by_group(bt, V.GROUPS9), "blitzOwnN": len(bt),
           "decisionSetSize": {s: sum(1 for c in calls if c["dec"] and c["side"] == s) for s in ("short", "long")},
           "ruleVsGrade": {"both": sum(1 for c in calls if c["dec"] and c["rule"]), "gradeOnly": sum(1 for c in calls if c["dec"] and not c["rule"]), "ruleOnly": sum(1 for c in calls if c["rule"] and not c["dec"])},
           "period": [time.strftime("%Y-%m-%d", time.gmtime(min(c["t"] for c in calls))), time.strftime("%Y-%m-%d", time.gmtime(max(c["t"] for c in calls)))],
           "days": len({c["day"] for c in calls})}
    json.dump(res, open(out_path, "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    run(*sys.argv[1:5])
