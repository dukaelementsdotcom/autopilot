"""Build board (owner, Dec 10): generated every run from the live state and docs_audit/HANDOVER.md, so it cannot go stale.

Five parts:
  live     the two accounts that trade (owner, Dec 13): the real Binance account and Blitz's paper account, with their results
  racing   every contestant racing into the Arbiter (rm/lanes.py; retired ones are never listed): what it changes, age, its test so far
  waiting  open items in HANDOVER.md that need the owner (decision / action)
  next     the other open items in HANDOVER.md (the approved build queue)
  retired  parked and rejected contestants, newest first, with the reason
plus the idea board with each idea's status worked out from the contestants. (Dec 13: the page no longer lists retired contestants or the
mid-November plan; 'retired' is still built here for the record.)
"""
import time, datetime as dt, json, os, re

MAIN = {"blitz": "Blitz (paper)"}                           # Dec 13: only Blitz paper and the real copy trade; the Arbiter's own paper record is not an account on the page


def _days(stamp, now):
    try: return round((now - dt.datetime.strptime(str(stamp)[:16], "%Y-%m-%d %H:%M")).total_seconds() / 86400, 1)
    except Exception: return None


def _acct(A, name, note, now):
    if not A: return None
    start, eq = A.get("start"), A.get("equity")
    closed = A.get("closed") or []
    wins = sum(1 for c in closed if (c.get("usd") or 0) > 0)
    return {"name": name, "note": note, "start": start, "equity": eq, "pct": round((eq / start - 1) * 100, 1) if start and eq is not None else None,
            "open": [f'{p.get("coin")} {p.get("side")}' for p in (A.get("open") or [])], "closed": len(closed), "wins": wins,
            "born": A.get("born"), "days": _days(A.get("born"), now)}


def _live(R, now):
    out = []
    X = R.get("real") or {}
    if X.get("start"):
        closed = X.get("closed") or []
        out.append({"name": "Real Binance account", "real": True, "note": "real money; copies Blitz trade by trade (stop, limit target, time limit)",
                    "start": X.get("start"), "equity": X.get("equity"), "pct": round((X["equity"] / (X["start"] + (X.get("netDeposits") or 0)) - 1) * 100, 1) if X.get("equity") is not None and X["start"] + (X.get("netDeposits") or 0) > 0 else None,
                    "open": [f'{p.get("coin")} {p.get("side")}' for p in (X.get("pos") or {}).values()], "closed": len(closed),
                    "wins": sum(1 for c in closed if (c.get("usd") or 0) > 0), "born": X.get("startedAt"), "days": _days(X.get("startedAt"), now), "at": X.get("at")})
    for k, nm in MAIN.items():
        c = (R.get("chal") or {}).get(k)
        if c and c.get("acct"):
            out.append(_acct(c["acct"], nm, "takes the Arbiter's best graded call, one at a time, 30% margin at 20x · paper", now))
    return [x for x in out if x]


def _racing(R, now):
    from .lanes import lane_of
    S = R.get("chalScores") or {}; out = []; parked = set(R.get("parked") or {})
    for k, c in sorted((R.get("chal") or {}).items(), key=lambda kv: str(kv[1].get("born") or "")):
        if lane_of(k, c) != "arbiter" or c.get("parked") or k in parked: continue          # Dec 13: the Arbiter lane only, never a retired contestant
        s = S.get(k) or {}; A = c.get("acct") or {}
        out.append({"name": k, "what": (c.get("what") or "")[:220], "kind": c.get("kind"), "born": c.get("born"), "days": _days(c.get("born"), now),
                    "state": s.get("state"), "bets": s.get("bets"), "lead": s.get("lead"), "zNeeded": s.get("zNeeded"), "decision": s.get("decision"),
                    "equity": A.get("equity"), "start": A.get("start"), "trades": len(A.get("closed") or []) if A else None})
    return out


def _books(R, now):
    """Dec 22: contestants with their own trades and exits (they never touch Blitz or the real account)"""
    out = []; S = R.get("fluid") or {}; C_ = R.get("calmTrend") or {}
    if S.get("born"):
        e = S.get("exam") or {}; out.append({"name": "The Arbiter's book", "what": "slow judge: longs with the trend, pairs, and calm-trend shorts held together, long and short at once", "days": _days(S["born"], now), "equity": S.get("equity"), "start": S.get("start"),
                    "test": f"day {e.get('days') or 0} of 30 before its safety check"})
    if C_.get("born"):
        e = C_.get("exam") or {}; out.append({"name": "Calm trend", "what": "breakouts in calm coins, 4% stop trailed 8%, both sides; its shorts are the book's crash arm", "days": _days(C_["born"], now), "equity": C_.get("equity"), "start": C_.get("start"),
                    "test": f"closed trades: {(e.get('long') or {}).get('n', 0)} long, {(e.get('short') or {}).get('n', 0)} short; a side is judged every 40"})
    try:                                                    # Dec 23: squeeze engine + chair calls, paper only, 30% margin x 20x, three exit shapes each
        from . import impulse, chairs
        _st = lambda e: time.strftime("%Y-%m-%d %H:%M", time.gmtime(float(e))) if e else None
        I = impulse.summary(R); A = I.get("accounts") or {}
        WHAT = {"SQZ_LONG": "buys a coin while forced short covering runs (10x normal, 90% shorts) with buyers and bids confirming",
                "SNAP_SHORT": "shorts the snap-back once a squeeze has run 2%+ and its forced buying has dried up",
                "FLUSH_SHORT": "shorts a coin while forced long selling runs (10x normal, 90% longs) with sellers confirming",
                "BOUNCE_LONG": "buys the bounce once a flush has fallen 2%+ and its forced selling has dried up",
                "CHAIR_LONG": "long calls the regime mask unlocks (voter groups that point the wrong way in this market are muted)",
                "CHAIR_SHORT": "short calls the regime mask unlocks (voter groups that point the wrong way in this market are muted)"}
        if I.get("born"):
            for trig, w in WHAT.items():
                sh = {k.split("|")[1]: v for k, v in A.items() if k.split("|")[0] == trig}
                txt = "; ".join(f"{s.lower()} {v['n']} trades" + (f", {v['meanR']:+.2f}% avg, {v['exam']}" if v["n"] else "") for s, v in sorted(sh.items())) or "no trade yet"
                out.append({"name": f"Squeeze engine: {trig.replace('_', ' ').lower()}" if not trig.startswith("CHAIR") else f"Chair calls: {trig.split('_')[1].lower()}",
                            "what": w + " (exits: micro +0.6% / mid +2.5% / runner +5% with a profit lock)", "days": _days(_st(I["born"]), now),
                            "equity": (sh.get("MID") or {}).get("equity"), "start": 500.0, "test": txt + "; judged every 30 trades"})
        G = chairs.summary(R)
        if G.get("born"):
            ver = [f"{n} {s}: {v}" for n, g in (G.get("gate") or {}).items() for s, v in g.items() if not str(v).startswith("waiting")]
            out.append({"name": "Chair gate (shadow)", "what": "tests every racing layer as a new independent voter (unlike volatility and trend) or as a replacement for one (same signal, earlier); mutes "
                        + (", ".join(G.get("masked") or []) or "nothing yet"), "days": _days(_st(G["born"]), now), "equity": None, "start": None,
                        "test": "; ".join(ver) if ver else "waiting for 300 scored calls over 10 days per side"})
    except Exception: pass
    return out


def _retired(R):
    out = []
    for k, v in (R.get("parked") or {}).items():
        v = v if isinstance(v, dict) else {}
        out.append({"name": k, "at": v.get("parkedAt"), "why": v.get("why") or "", "start": v.get("start"), "equity": v.get("equity"),
                    "trades": v.get("closedN") if v.get("closedN") is not None else len(v.get("closed") or [])})
    for k, why in (R.get("chalRejected") or {}).items():
        out.append({"name": k, "at": None, "why": why if isinstance(why, str) else json.dumps(why)[:200], "rejected": True})
    return sorted(out, key=lambda x: str(x["at"] or ""), reverse=True)


def _handover(path):
    """the numbered 'Open items' of HANDOVER.md, split into owner items and build items"""
    try: txt = open(path, encoding="utf-8").read()
    except Exception: return {"waiting": [], "next": [], "updated": None}
    up = re.search(r"Last updated:\s*(.+?)(?:\.\s|\.?$)", txt, re.M)
    m = re.search(r"^## Open items[^\n]*\n(.*?)(?=^## |\Z)", txt, re.S | re.M)
    items, cur = [], None
    for ln in (m.group(1).splitlines() if m else []):
        h = re.match(r"^(\d+[a-z]?)\.\s+(.*)", ln)
        if h: cur = {"no": h.group(1), "text": h.group(2).strip()}; items.append(cur)
        elif cur and ln.strip(): cur["text"] += " " + ln.strip()
    clean = lambda t: re.sub(r"\s*\((?:see [^)]*above|step \d+ above)\)", "", re.sub(r"\*\*(.+?)\*\*", r"\1", re.sub(r"`([^`]*)`", r"\1", t)))
    waiting, nxt = [], []
    for it in items:
        it["text"] = clean(it["text"])
        (waiting if re.search(r"\bowner (decision|action|adds|sets|to decide)|owner sets|needs the owner", it["text"], re.I) else nxt).append(it)
    return {"waiting": waiting, "next": nxt, "updated": up.group(1).strip() if up else None}


def _ideas(R, path):
    try: ib = json.load(open(path))
    except Exception: return None
    from .lanes import lane_of
    names = [(k, "racing", None, c.get("born")) for k, c in (R.get("chal") or {}).items() if lane_of(k, c) == "arbiter" and not c.get("parked")]
    names += [(k, "parked", (v or {}).get("why") if isinstance(v, dict) else None, (v or {}).get("parkedAt") if isinstance(v, dict) else None) for k, v in (R.get("parked") or {}).items()]
    out = []
    for i in ib.get("ideas") or []:
        root = re.split(r"[-_]", str(i.get("id") or ""))[0].lower()
        root = {"orb": "orb", "donchian": "donchian"}.get(root, root)
        hit = [n for n in names if root and len(root) >= 3 and re.split(r"[-_ ]", re.sub(r"^sig-", "", n[0].lower()))[0] == root]
        hit += [n for n in names if root == "liq" and n[0] == "witness-liq"]
        if hit:
            n = sorted(hit, key=lambda x: (x[1] != "racing", str(x[3] or "")))[0] if any(h[1] == "racing" for h in hit) else sorted(hit, key=lambda x: str(x[3] or ""))[-1]
            st = f"racing as {n[0]} since {str(n[3])[:10]}" if n[1] == "racing" else f"tried as {n[0]}; parked {str(n[3])[:10]}" + (f": {n[2]}" if n[2] else "")
        else: st = i.get("status") or "to test"
        if i.get("result"): st = i["result"]                               # tested: its own result, not the contestant that once carried a similar name
        out.append({**i, "status": st})
    return {"note": ib.get("note"), "ideas": out}


def _lab(R):
    """flow lab (Dec 10): what it has collected, whether each data source is long enough, test verdicts, promoted rules"""
    L = R.get("flowlab") or {}
    if not L: return None
    rules = []
    for fam, r in (L.get("rules") or {}).items():
        A = r.get("acct") or {}; cl = A.get("closed") or []
        rules.append({"family": fam, "what": r.get("what"), "passedAt": r.get("passedAt"), "retired": r.get("retired"), "equity": A.get("cash"), "start": A.get("start"),
                      "trades": len(cl), "won": sum(1 for c in cl if (c.get("pct") or 0) > 0), "open": sorted((A.get("open") or {}).keys())})
    return {"ready": L.get("ready"), "collected": (L.get("collected") or {}).get("at"), "testedAt": L.get("testedAt"), "tests": L.get("tests"), "rules": rules,
            "bridge": L.get("confirm"), "racing": "flow-confirm" in (R.get("chal") or {}), "why": (R.get("chalRejected") or {}).get("flow-confirm")}


def build(mem, root=".", now=None):
    now = now or dt.datetime.utcnow(); R = mem.get("referee") or {}
    h = _handover(os.path.join(root, "docs_audit", "HANDOVER.md"))
    rg = R.get("regradeDec10") or {}
    regrade = {"finished": rg.get("finished"), "pending": rg.get("pending"),
               "accounts": {k: v for k, v in (rg.get("accounts") or {}).items() if v.get("checked") or v.get("twoPart")}} if rg else None
    return {"at": now.strftime("%Y-%m-%d %H:%M UTC"), "handoverUpdated": h["updated"], "live": _live(R, now), "regrade": regrade, "lab": _lab(R), "racing": _racing(R, now), "books": _books(R, now),
            "waiting": h["waiting"], "next": h["next"], "retired": _retired(R),
            "ideas": _ideas(R, os.path.join(os.path.dirname(__file__), "idea_board.json"))}
