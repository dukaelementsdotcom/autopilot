"""DASHBOARD TRUTH CHECK (owner, Dec 12-13: "a page that never lies"). Once a day, right after the hourly run has written the page, this
re-derives the page's key claims from the EXECUTED state, with its own code (not the code that built the page), and compares:

  Blitz paper     equity and open trades          <- R['chal']['blitz']['acct'] (the account the real copy follows)
  Real Binance    account value and open trades   <- R['real'] (written from Binance itself by rm/realcopy.py)
  contestants     how many race into the Arbiter  <- R['chal'] filtered by rm/lanes.lane_of, minus R['parked']
  Needs you       which decisions / problems wait <- R['real'] problems and the *Pending queues
  side switch     each side on/off                <- referee.side_live (the one function that switches a side)
  the bar         the live adjustment per side    <- R['adapt2'] (the one tracker that moves Blitz's bar)
  the page itself no unfilled ⟦placeholders⟧ and none of the removed panels' wording
  real, independently  the open positions per the copier's own event log (R['real']['log']) and the last Binance check time
  fast-lane path  the same claims rebuilt through report.refresh_accounts (what the 5-minute lane publishes)

It also checks that the page's own account blocks agree with its headline tiles. Result stored in mem['truthCheck'] =
{at, status OK|WARN, mismatches, checked}. rm/health.py shows it as the check "dashboard tells the truth" (WARN, never an e-mail).
Display only: it changes nothing that trades."""
import os, json, time
from . import config as C

DAY = 86400
REMOVED = ("cautious", "Binance demo", "Volvox is growing", "This week's plan", "Old regime composite", "Kelly", "best-rule account",
           "Waiting for you</span>", "On track</span>")        # removed panels (Dec 13); their wording must not come back

def _recent(at, days=14):
    """a Decline pressed within the last 14 days hides a layer card"""
    if not at: return False
    try: return __import__("time").time() - __import__("calendar").timegm(__import__("time").strptime(str(at)[:16], "%Y-%m-%d %H:%M")) < days * 86400
    except Exception: return False

def approved_waiting(R, key, since=""):
    """owner, Dec 20: an Approve (newer than `since`, newer than any Decline, not yet used) that the next hourly run applies: such a card is not
    a 'Needs you' item and shows no buttons"""
    from . import challengers as CH
    ok, no = CH._owner_decisions(); at = ok.get(key)
    if not (at and at >= since and at > no.get(key, "") and f"{key}|{at}" not in (R.get("approvalsUsed") or [])): return False
    from . import releases as RL                                          # Dec 24 (Dec 21 review): an Approve older than the appliers' 14 days
    try: age = (__import__("time").time() - __import__("calendar").timegm(__import__("time").strptime(str(at)[:16], "%Y-%m-%d %H:%M"))) / DAY
    except Exception: age = 0.0
    return age <= CH.APPROVAL_DAYS or RL.was_queued(R, key)               # expires there unless already queued, so it is not 'waiting' here either

def unreversed(R):
    """names of promotions the owner declined but the code could not reverse by itself (receipt 'not reversed: ...'): a Needs-you notice each"""
    last = {}                                                            # Dec 24 (Dec 21 review): only the NEWEST press of a name counts, so a later
    for x in R.get("approvalLog") or []:                                 # Approve / Decline, or a receipt rewritten after a hand reversal, clears it
        if isinstance(x, dict) and x.get("name") and str(x.get("at") or "") >= str((last.get(x["name"]) or {}).get("at") or ""): last[x["name"]] = x
    return sorted(n for n, x in last.items() if str(x.get("outcome") or "").startswith("not reversed"))

def expected(mem):
    """the claims as the executed state says they are"""
    from . import lanes as LN
    from .referee import side_live
    R = mem.get("referee") or {}
    B = (((R.get("chal") or {}).get("blitz") or {}).get("acct")) or {}
    X = R.get("real") or {}
    parked = set(R.get("parked") or {})
    lane = [n for n, c in (R.get("chal") or {}).items() if LN.lane_of(n, c) == "arbiter" and n not in parked and not c.get("parked")]
    keys = set()
    from . import killswitch as _KS
    if _KS.stops(R): keys.add(_KS.KEY)
    keys |= {p_["key"] for p_ in ((R.get("decisions") or {}).get("problems") or []) if isinstance(p_, dict) and p_.get("key")}
    keys |= {f"noreverse:{n}" for n in unreversed(R)}
    if X.get("error"): keys.add("real:error")
    if X.get("alarm"): keys.add("real:alarm")
    if X.get("unknown"): keys.add("real:unknown")
    for pre, q in (("lab", "labPending"), ("arbiter", "arbiterPending"), ("aftershock", "aftershockPending"), ("calm", "calmPending"), ("fluid", "fluidPending"), ("impulse", "impulsePending")):
        keys |= {f"{pre}:{k}" for k, v in (R.get(q) or {}).items() if isinstance(v, dict) and not v.get("approved")}
    keys |= {f"promo:{k}" for k, v in (R.get("promotionPending") or {}).items() if not approved_waiting(R, k, (v if isinstance(v, dict) else {}).get("since") or "")}
    LYS = R.get("layers") or {}                                        # phase E: layered odds decisions
    dcl = LYS.get("declined") or {}
    keys |= {f"layer:{k}" for k, v in (LYS.get("pending") or {}).items() if isinstance(v, dict) and not _recent(dcl.get(f"layer:{k}")) and not approved_waiting(R, f"layer:{k}")}
    keys |= {f"unlayer:{k}" for k, v in (LYS.get("decayed") or {}).items() if isinstance(v, dict) and not _recent(dcl.get(f"unlayer:{k}")) and not approved_waiting(R, f"unlayer:{k}")}
    try:                                                               # owner, Dec 13: voter re-home / remove proposals (rm/voters.py)
        from . import voters as VT
        keys |= {VT.card_key(p_) for p_ in VT.open_cards(R)}
    except Exception: pass
    try:                                                               # handover: the B-bar decision card (rm/bbar.py)
        from . import bbar as BB
        if BB.open_card(R): keys.add(BB.KEY)                          # a live or pending approval is not a Needs-you item (Dec 20)
    except Exception: pass
    keys |= {f"release:{b.get('at')}" for b in ((R.get("releases") or {}).get("batches") or [])[-4:] if (b.get("countRule") or {}) and not b["countRule"].get("ok")}
    force, queued = set(), set()                                       # Dec 20: decisions in force / approved and queued for the next hourly run
    try:
        from . import bbar as BB, layers as LY
        if (R.get("arbiterShape") or {}).get("target"): force.add(R["arbiterShape"].get("key") or "arbiter:shape")
        from .report import live_formulas
        force |= {k for k, _ in live_formulas(R)}
        if BB.raise_on(R): force.add(BB.KEY)
        elif BB.on_card(R): queued.add(BB.KEY)
        S_ = R.get("layers") or {}
        force |= {f"layer:{n}" for n in LY.members(R) if any(h.get("added") == n and h.get("approvedAt") for h in S_.get("history") or [])}
        ch_ = R.get("champ") or {}; last = next((h for h in reversed(ch_.get("history") or []) if h.get("promoted") or h.get("undone")), None)
        if last and last.get("promoted") and last.get("owner") and ch_.get("prev") and isinstance(last.get("evidence"), dict) and last["evidence"].get("approvedAt"): force.add(last["promoted"])
    except Exception: pass
    queued |= {f"promo:{k}" for k, v in (R.get("promotionPending") or {}).items() if approved_waiting(R, k, (v if isinstance(v, dict) else {}).get("since") or "")}
    queued |= {f"{pre}:{k}" for pre, q in (("layer", "pending"), ("unlayer", "decayed")) for k, v in (LYS.get(q) or {}).items()
               if isinstance(v, dict) and not _recent(dcl.get(f"{pre}:{k}")) and approved_waiting(R, f"{pre}:{k}")}
    mc = [c for c in ((mem.get("healthSummary") or {}).get("checks") or []) if c[0] == "saved memory size" and c[1] != "OK"]
    if mc: keys.add("memory")
    M = R.get("model") or {}; reg = R.get("regimeNow")
    sides = {s: bool(side_live(R, s, M[s], reg)) if M.get(s) else False for s in ("short", "long")}
    return {"blitzEquity": None if B.get("equity") is None else round(float(B["equity"]), 2),
            "blitzOpen": sorted(f"{p.get('coin')} {p.get('side')}" for p in B.get("open") or []),
            "realEquity": X.get("equity"), "realOpen": sorted(f"{p.get('coin')} {p.get('side')}" for p in (X.get("pos") or {}).values()),
            "contestants": len(lane), "needs": sorted(keys), "inForce": sorted(force), "queued": sorted(queued), "sides": sides,
            "bar": {s: float(((R.get("adapt2") or {}).get(s) or {}).get("marginAdj", 0.0)) for s in ("short", "long")}, "regime": reg}

def real_from_log(X):
    """the real account's open positions as its own event log says (rm/realcopy.py appends every open / re-adoption / close it does on
    Binance): the last event per symbol decides. Independent of X['pos'], the record the page is built from. None when the log is empty."""
    last = {}
    for e in (X or {}).get("log") or []:
        if not isinstance(e, dict): continue
        for k, st in (("open", True), ("readopted", True), ("close", False)):
            if isinstance(e.get(k), str): last[e[k]] = (st, e)
    return {sym: st for sym, (st, e) in last.items()} if last else None

def _real_checks(mem, P, page_at, same, mis, now):
    """real-account claims against independent evidence: the copier's own event log, and how long ago it last asked Binance"""
    X = (mem.get("referee") or {}).get("real") or {}
    if not X.get("mode"): return
    L = real_from_log(X)
    if L is not None:
        page_syms = {f"{x.split(' ')[0]}USDT" for x in P.get("realOpen") or []}
        log_open = {s for s, st in L.items() if st}
        for s in sorted(set(L) | page_syms):
            if s not in L: continue                      # older than the kept log: nothing independent to compare with
            same(f"real {s} open (vs the copier's own log)", s in page_syms, s in log_open)
    from .report import _ts
    at = _ts(X.get("at"))
    same("last Binance check time on the page", page_at, X.get("at"))
    if at is None: mis.append("the real account has no 'last checked with Binance' time")
    elif now - at > 90 * 60: mis.append(f"the real account was last checked with Binance {round((now - at) / 60)} minutes ago (it should be every 5)")

def check(mem, docs_dir=None, now=None):
    """compare the published page (summary.json + index.html in docs_dir) with the executed state; returns the result (does not store it)"""
    docs_dir = docs_dir or C.DOCS_DIR; mis = []; checked = []
    try: d = json.load(open(os.path.join(docs_dir, "summary.json")))
    except Exception as e: return {"status": "WARN", "mismatches": [f"the page's data could not be read: {str(e)[:120]}"], "checked": []}
    try: page = open(os.path.join(docs_dir, "index.html"), encoding="utf-8").read()
    except Exception: page = ""
    i, j = page.find("const D="), page.find(";const $=")
    if 0 <= i < j: page = page[:i] + page[j:]          # the page's wording only: stored records (reasons, names) may quote old words
    RF = d.get("referee") or {}; P = RF.get("claims") or {}; E = expected(mem); now = now or time.time()
    def same(name, a, b, tol=None):
        checked.append(name)
        ok = (a is None and b is None) if (a is None or b is None) else (abs(float(a) - float(b)) <= tol if tol is not None else a == b)
        if not ok: mis.append(f"{name}: the page says {a!r}, what executed says {b!r}")
    same("Blitz equity", P.get("blitzEquity"), E["blitzEquity"], 0.01)
    same("Blitz open trades", P.get("blitzOpen"), E["blitzOpen"])
    same("real account value", P.get("realEquity"), E["realEquity"], 0.005)
    same("real open trades", P.get("realOpen"), E["realOpen"])
    same("contestants racing", P.get("contestants"), E["contestants"])
    same("Needs you", P.get("needs"), E["needs"])
    for s in ("short", "long"):
        same(f"{s} side on/off", ((P.get("sides") or {}).get(s) or {}).get("on"), E["sides"][s])
        same(f"{s} bar adjustment", (P.get("bar") or {}).get(s), E["bar"][s], 1e-6)
    same("market state", P.get("regime"), E["regime"])
    # the page's own blocks must agree with its headline claims (one source per number)
    BL = RF.get("blitz") or {}; X = RF.get("real") or {}
    same("Blitz account block vs headline", None if BL.get("equity") is None else round(float(BL["equity"]), 2), P.get("blitzEquity"), 0.01)
    same("real account block vs headline", X.get("equity"), P.get("realEquity"), 0.005)
    same("contestant table vs headline", len(RF.get("lane") or []), P.get("contestants"))
    same("Decisions in force", P.get("inForce"), E["inForce"])
    same("Approved, queued for the next run", P.get("queued"), E["queued"])
    same("Needs-you list vs headline", sorted(n.get("key") for n in RF.get("needs") or []), P.get("needs"))
    try:                                                  # the real account vs independent evidence (its own event log, the last Binance check)
        _real_checks(mem, P, (RF.get("real") or {}).get("at"), same, mis, now)
    except Exception as e: mis.append(f"real-account cross-check failed: {str(e)[:120]}")
    try:                                                  # the 5-minute fast lane rebuilds the page with report.refresh_accounts: that path must tell the truth too
        import copy
        from .report import refresh_accounts
        P2 = (refresh_accounts(copy.deepcopy(d), mem.get("referee") or {}, mem).get("referee") or {}).get("claims") or {}
        for k in ("blitzEquity", "blitzOpen", "realEquity", "realOpen", "contestants", "needs", "inForce", "queued", "sides", "regime"):
            a, b = P2.get(k), E.get(k)
            if k == "sides": a = {s: (v or {}).get("on") for s, v in (a or {}).items()}
            same(f"fast-lane refresh: {k}", a, b, 0.01 if k in ("blitzEquity", "realEquity") else None)
    except Exception as e: mis.append(f"fast-lane refresh path failed: {str(e)[:120]}")
    checked.append("page text")
    if "⟦" in page: mis.append("the page has unfilled ⟦placeholders⟧")
    for w in REMOVED:
        if w in page: mis.append(f"removed wording is back on the page: {w!r}")
    return {"status": "OK" if not mis else "WARN", "mismatches": mis, "checked": checked}

def daily(mem, docs_dir=None, log=print, now=None):
    """once a day (call right after the page is written): run the check and store it in mem['truthCheck']; returns the result when it ran"""
    now = now or time.time(); last = (mem.get("truthCheck") or {}).get("t") or 0
    if now - last < DAY - 600: return None
    try: res = check(mem, docs_dir, now=now)
    except Exception as e: res = {"status": "WARN", "mismatches": [f"the check itself failed: {str(e)[:150]}"], "checked": []}
    res["t"] = int(now); res["at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime(now))
    mem["truthCheck"] = res
    log(f"dashboard truth check: {res['status']}" + (f" ({'; '.join(res['mismatches'])[:300]})" if res["mismatches"] else ""))
    return res
