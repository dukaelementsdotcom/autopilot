"""THE VOTERS (owner, Dec 13 07:30 Nairobi: "list and live stream the voters grouped in categories, each group's vote weight, its history of how
it became a voter, what exactly influenced a trade, and invalidation: if a voter was the most influential on trades that then fail, flag it
for examination - not removal - maybe we are not reading it as we should").

Computed every hourly run from what executes (R['voters']):
  groups     the brain's evidence families (each a group of measurements), with each side's vote weight (the combiner's weight, and its
             share of all weights), how it came to vote (trained weekly, exam on unseen months, its 'without' check from rm/layers.py),
             and its weight history across retrains
  influence  for a call: each family's push = weight x (its log-odds - the base rate's log-odds); positive pushes FOR the trade
  calls      the newest scanned calls and Blitz's open trade, with every family's push and the most influential one
  trades     every closed trade (Blitz and the Arbiter's record, archive 'tradefeatures'): which family pushed hardest, and how those trades
             ended; a family whose top-influence trades clearly lose more than the rest is flagged EXAMINE (not removed)
  witnesses  outside-data families racing to become voters (rm/layers.py add-on test), with when they entered and how far they are
Note: weights are today's brain's; a trade from before the last retrain is explained with today's weights (shown on the page)."""
import time, math

PLAIN = {
    "positioning": "who holds positions: open interest, top traders, all traders' long/short",
    "flow": "taker buying vs selling (who is hitting the market)",
    "trend": "price trend and momentum",
    "volatility": "how much the coin moves now vs normal",
    "leverage": "futures premium and funding (Binance and Hyperliquid)",
    "realmoney": "spot (real money) vs futures",
    "mood": "market mood: Bitcoin, fear and greed, Coinbase premium, options volatility, stablecoins, hour and day",
    "invented": "measurements invented by the (retired) evolution engine and staged before Dec 13",
    "similar": "what happened after the 50 most similar past moments",
}
EXAMINE_MIN = 15                # trades where a family was the top influence before it can be flagged
EXAMINE_Z = 1.96                # its trades' win rate below the OTHER families' trades' by a clear margin (two-proportion z, one-sided)
RECORD_KEYS = {"odds", "active", "v2", "relaxedBar", "flat", "events", "size"}     # the Arbiter record's own settings (anything else = a contestant)
DAYS = 90

# ---- Dec 13 (owner): the voters board in full detail: sub-voters, invented formulas, themes, dissent -------------------------------------------
GROUPS9 = ["positioning", "flow", "trend", "volatility", "leverage", "realmoney", "mood", "invented", "similar"]
BASE_NAME = {   # plain English for every measurement; a 'p_' in front means "where it sits among its OWN last 90 days (0 = lowest, 100 = highest)"
    "glob": "all traders' long/short ratio (the crowd)", "glob24": "change in the crowd's long/short ratio over 24 hours",
    "topPos": "top traders' long/short ratio (their positions)", "topPos24": "change in the top traders' position ratio over 24 hours",
    "topAcc": "top traders' long/short ratio (their accounts)", "oi1": "new leverage: open-interest change over 1 hour", "oi4": "new leverage: open-interest change over 4 hours",
    "oi24": "new leverage: open-interest change over 24 hours", "oiz": "open interest compared with its 30-day normal",
    "x_glob": "crowd long/short ratio, ranked against the other coins", "x_topPos": "top traders' position ratio, ranked against the other coins",
    "x_oi24": "24-hour open-interest change, ranked against the other coins",
    "timb1": "who is hitting the market: taker buy minus sell share, last 1 hour", "timb4": "who is hitting the market: taker buy minus sell share, last 4 hours",
    "timb24": "who is hitting the market: taker buy minus sell share, last 24 hours", "tk1": "taker buy/sell volume ratio, last 1 hour",
    "tk4": "taker buy/sell volume ratio, last 4 hours", "vr": "trading volume now compared with its 7-day normal", "x_timb24": "24-hour taker buying, ranked against the other coins",
    "r1": "price change over the last 1 hour", "r4": "price change over the last 4 hours", "r24": "price change over the last 24 hours",
    "r72": "price change over the last 3 days", "r168": "price change over the last 7 days", "pos24": "where the price sits inside its last-24-hour range (low to high)",
    "don20": "where the price sits inside its 20-day high/low range", "tr50": "price compared with its 50-day average", "emat": "long-term trend: 50-day vs 200-day average",
    "emax": "short-term trend: 12-hour vs 26-hour average", "rsi14": "RSI: how stretched the recent run is (low = oversold, high = overbought)",
    "bbz": "how far the price is from its 20-hour average (in normal swings)", "adx14": "how strong the trend is, up or down", "streak": "hours in a row the price moved the same way",
    "x_r24": "24-hour price change, ranked against the other coins", "x_r168": "7-day price change, ranked against the other coins",
    "vol24": "how much the price swings (last 24 hours)", "volr": "swing size now compared with its 30-day normal", "x_vol24": "how much the price swings, ranked against the other coins",
    "basis": "futures price vs spot price (leverage paying up over real buyers)", "basis24": "change in the futures-vs-spot gap over 24 hours",
    "hlprem": "Hyperliquid futures premium", "hlprem24": "Hyperliquid futures premium, 24-hour average", "hlfund24": "Hyperliquid funding, 24-hour average",
    "sshare": "share of trading done in spot (real money), last 24 hours", "sshare7": "change in spot's share of trading over 7 days", "stimb24": "real buyers vs sellers in spot, last 24 hours",
    "btc_r1": "Bitcoin's price change over the last 1 hour", "btc_r24": "Bitcoin's price change over the last 24 hours", "fg": "fear and greed index",
    "fg7": "change in the fear and greed index over 7 days", "cbp": "Coinbase premium (US buyers paying up over Binance)", "cbp24": "Coinbase premium, 24-hour average",
    "dvol": "Bitcoin options fear gauge", "dvol24": "change in the Bitcoin options fear gauge over 24 hours", "dvole": "Ethereum options fear gauge",
    "stab7": "new stablecoin money arriving over 7 days", "hour": "hour of the day (UTC)", "dow": "day of the week",
}
OWN90 = " (rank among its own last 90 days)"
RANK_LIKE = ("x_", "p_")

def plain_name(col, blocks=None):
    """plain-English name of any column the brain uses"""
    c = str(col)
    if c.startswith("p_u_"):
        b = next((b for b in (blocks or []) if "p_" + b.get("id", "") == c), None)
        return (f"invented formula: {_title(b.get('name') or c[4:])}" if b else "invented formula (no longer in the list)") + OWN90
    if c.startswith("p_"):
        n = BASE_NAME.get(c[2:]); return (n + OWN90) if n else c
    return BASE_NAME.get(c, c)

def _title(n): return str(n).replace("_", " ")
WORDS = [(0.2, "very low"), (0.4, "low"), (0.6, "middle"), (0.8, "high"), (1.01, "very high")]
DAYS7 = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

def live_text(col, v):
    """a live value in plain words: a percentile-like column as 'high (82 of 100)', the rest as a plain number"""
    if v is None or v != v: return None
    c = str(col)
    if c == "hour": return f"{int(v)}:00 UTC"
    if c == "dow": return DAYS7[int(v) % 7]
    if c.startswith(RANK_LIKE) or c == "don20":
        w = next(t for lim, t in WORDS if v < lim); return f"{w} ({int(round(min(max(v, 0), 1) * 100))} of 100)"
    if c == "rsi14": return f"{v:.0f} of 100"
    if c == "streak": return f"{abs(int(v))} hours {'up' if v >= 0 else 'down'} in a row"
    return f"{v:.3g}"

def sub_importance(R, fam, side):
    """{column: share of the group's total importance} for one side from the saved model, or None before the first retrain that saves it"""
    imp = (((R.get("model") or {}).get(side) or {}).get("importance") or {}).get(fam)
    if not imp: return None
    tot = sum(max(0.0, float(v)) for v in imp.values())
    return {c: (round(max(0.0, float(v)) / tot, 3) if tot > 0 else 0.0) for c, v in imp.items()}

# --- invented formulas in plain English -------------------------------------------------------------------------------------------------------
ING = {"o": "the opening price", "h": "the highest price", "l": "the lowest price", "c": "the price", "v": "trading volume", "tb": "taker buying volume",
       "oi": "open interest", "glob": "the crowd's long/short ratio", "topPos": "top traders' long/short positions", "topAcc": "top traders' long/short accounts", "tk": "the taker buy/sell ratio"}
ING_GROUP = {"o": "trend", "h": "trend", "l": "trend", "c": "trend", "v": "flow", "tb": "flow", "tk": "flow", "oi": "positioning", "glob": "positioning", "topPos": "positioning", "topAcc": "positioning"}

def _span(h):
    h = int(h)
    if h % 24 == 0 and h >= 24: d = h // 24; return f"{d} day{'s' if d > 1 else ''}"
    return f"{h} hour{'s' if h > 1 else ''}"

def _ing_name(n):
    return ING.get(n) or BASE_NAME.get(n) or n

def _group_of_ing(n):
    if n in ING_GROUP: return ING_GROUP[n]
    from . import referee as RF
    for f, cols in RF.FAMILIES.items():
        if n in cols or "p_" + n in cols: return f
    return None

def english(expr):
    """a block's formula (rm/blocks.py grammar) in plain words, e.g. 'z(tb/v,168)-z(glob,168)' ->
    '(how unusual taker buying volume divided by trading volume is vs the last 7 days) minus (how unusual the crowd's long/short ratio is vs the last 7 days)'"""
    import ast
    try: tree = ast.parse(str(expr), mode="eval").body
    except Exception: return None
    def ev(n, top=False):
        if isinstance(n, ast.Constant): return f"{n.value:g}"
        if isinstance(n, ast.Name): return _ing_name(n.id)
        if isinstance(n, ast.UnaryOp): return ("the opposite of " if isinstance(n.op, ast.USub) else "") + ev(n.operand)
        if isinstance(n, ast.BinOp):
            op = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times", ast.Div: "divided by"}[type(n.op)]
            wrap = lambda m: ev(m) if isinstance(m, (ast.Name, ast.Constant)) else f"({ev(m)})"
            return f"{wrap(n.left)} {op} {wrap(n.right)}"
        f = n.func.id; a = n.args; x = ev(a[0])
        w = lambda i: _span(a[i].value) if len(a) > i and isinstance(a[i], ast.Constant) else "?"
        return {"z": lambda: f"how unusual {x} is vs the last {w(1)}", "pct": lambda: f"the % change in {x} over {w(1)}", "diff": lambda: f"{x} now minus {x} {w(1)} ago",
                "lag": lambda: f"{x} as it was {w(1)} ago", "mean": lambda: f"the average of {x} over the last {w(1)}", "std": lambda: f"how much {x} swings over the last {w(1)}",
                "max": lambda: f"the highest {x} in the last {w(1)}", "min": lambda: f"the lowest {x} in the last {w(1)}", "rank": lambda: f"where {x} stands among its last {w(1)} (0 to 100)",
                "ema": lambda: f"the smoothed {x} (last {w(1)})", "sum": lambda: f"the total of {x} over the last {w(1)}", "abs": lambda: f"the size of {x}",
                "log": lambda: f"the log of {x}", "sign": lambda: f"the direction of {x} (up or down)", "sqrt": lambda: f"the square root of {x}",
                "clip": lambda: f"{x} held between {a[1].value:g} and {a[2].value:g}", "corr": lambda: f"how closely {x} and {ev(a[1])} move together over the last {w(2)}"}.get(f, lambda: f"{f}({x})")()
    try: return ev(tree)
    except Exception: return None

def natural_group(expr):
    """the group of most of the formula's inputs (price -> trend, volume and taker flow -> flow, open interest and long/short ratios -> positioning,
    swings (std of price) -> volatility ...); ties go to the input named first"""
    import ast
    try: tree = ast.parse(str(expr), mode="eval").body
    except Exception: return None, []
    seen = []; names = []
    def walk(n, in_std=False):
        if isinstance(n, ast.Name):
            g = _group_of_ing(n.id); names.append(n.id)
            if g: seen.append("volatility" if in_std and g == "trend" else g)
        kids = n.args if isinstance(n, ast.Call) else list(ast.iter_child_nodes(n))
        for ch in kids: walk(ch, in_std or (isinstance(n, ast.Call) and getattr(n.func, "id", "") == "std"))
    walk(tree)
    if not seen: return None, names
    cnt = {g: seen.count(g) for g in seen}; best = max(cnt.values())
    return next(g for g in seen if cnt[g] == best), sorted(set(names))

SIGNIF = 0.05           # an invented formula carries real weight if it is at least this share of the invented group's importance
ZERO_W = 0.05           # the invented group's weight is 'about zero' when both sides' weights are below this

def proposal(group_w, share, natural):
    """(action, group, text) for one invented formula. group_w = the largest |weight| of the invented group over both sides;
    share = this formula's share of the group's importance (None until the first retrain that saves it)"""
    if group_w is None: return "none", None, "waiting for the brain's weights"
    if group_w < ZERO_W: return "remove", None, "remove (weight about zero: the whole invented group counts for almost nothing)"
    if share is None: return "none", None, "no proposal yet: its importance appears after the next weekly retrain"
    if share >= SIGNIF and natural: return "rehome", natural, f"re-home to {natural} (it carries {share:.0%} of the invented group)"
    return "remove", None, f"remove (weight about zero: {share:.0%} of the invented group)"

def invented_view(R, mem, blocks_in=None):
    blocks = blocks_in if blocks_in is not None else ((mem or {}).get("blocks") or [])
    M = R.get("model") or {}; w = {s: ((M.get(s) or {}).get("weights") or {}).get("invented") for s in ("short", "long")}
    gw = max([abs(v) for v in w.values() if v is not None], default=None)
    sh = {s: sub_importance(R, "invented", s) for s in ("short", "long")}
    decided = R.get("voterChanges") or {}; out = []
    cols = {"p_" + b["id"]: b for b in blocks if b.get("id")}
    for c in sh["short"] or {}: cols.setdefault(c, None)
    for c in sh["long"] or {}: cols.setdefault(c, None)
    for col, b in cols.items():
        expr = (b or {}).get("expr"); nat, ins = natural_group(expr) if expr else (None, [])
        per = {s: (sh[s] or {}).get(col) for s in ("short", "long")}
        have = [(abs(w[s]), per[s]) for s in ("short", "long") if w.get(s) is not None and per[s] is not None]
        share = (sum(a * p for a, p in have) / (sum(a for a, _ in have) or 1.0)) if have else (None if not any(per.values()) else max(v for v in per.values() if v is not None))
        act, grp, txt = proposal(gw, share, nat); fid = (b or {}).get("id") or col[2:]
        out.append({"id": fid, "col": col, "name": _title((b or {}).get("name") or fid), "expr": expr, "english": english(expr) if expr else "(formula no longer in the list)",
                    "why": (b or {}).get("why"), "inputs": [_ing_name(i) for i in ins], "natural": nat, "share": share,
                    "weight": {s: (round(w[s] * per[s], 4) if w.get(s) is not None and per[s] is not None else None) for s in ("short", "long")},
                    "action": act, "to": grp, "proposal": txt, "decided": decided.get(fid)})
    return out

# --- the owner's decisions on these proposals ('voter:rehome:<id>:<group>', 'voter:remove:<id>') -------------------------------------------
WAIT_MONDAY = "approved, waiting for its reviewed change"
OLD_WAIT = "waiting for Monday's release"      # an older saved state: still accepted
WITHDRAWN = "withdrawn by your Decline"
APPROVAL_DAYS_ = 14                                                    # same window as layers.APPROVAL_DAYS / challengers.APPROVAL_DAYS
def _age_days_(at):
    from .layers import _age_days
    return _age_days(at)
def card_key(p):
    """'voter:rehome:<id>:<group>' / 'voter:remove:<id>'; over 60 characters the id is cut and a short hash of the full key keeps it unique"""
    full = f"voter:rehome:{p['id']}:{p['to']}" if p["action"] == "rehome" else f"voter:remove:{p['id']}"
    if len(full) <= 60: return full
    h = __import__("hashlib").sha1(full.encode()).hexdigest()[:6]; pre = "voter:rehome:" if p["action"] == "rehome" else "voter:remove:"; tail = f":{p['to']}" if p["action"] == "rehome" else ""
    return f"{pre}{str(p['id'])[:max(1, 60 - len(pre) - len(tail) - 7)]}-{h}{tail}"[:60]

def open_cards(R):
    """the proposals waiting for the owner: not decided yet and not declined in the last 14 days"""
    from .truth import _recent
    dcl = (R.get("voters") or {}).get("declined") or {}
    return [p for p in ((R.get("voters") or {}).get("invented") or []) if p.get("action") in ("rehome", "remove") and not p.get("decided")
            and not _recent(dcl.get(card_key(p)))]

def apply_approvals(R, log=print):
    """Approve on 'voter:...' = recorded with a receipt and kept in R['voterChanges'] as 'approved, waiting for its reviewed change'. Nothing here changes the brain:
    the re-home / removal itself is built in a separately reviewed change. Each approval is used once. A Decline hides the card for 14 days and
    withdraws an approval it comes after. Per formula the newest decision wins; an approval counts only for a card still proposed, and for 14 days."""
    from . import challengers as CH
    ok, no = CH._owner_decisions(); used = R.setdefault("approvalsUsed", []); V = R.setdefault("voters", {}); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    chg = R.setdefault("voterChanges", {}); props = {card_key(p): p for p in (V.get("invented") or []) if p.get("action") in ("rehome", "remove")}
    tok = lambda k: k.split(":")[2] if k.count(":") >= 2 else ""
    last_ok, last_no = {}, {}                                          # newest Approve / Decline per formula (across both card kinds)
    for k, at in ok.items():
        if k.startswith("voter:"): last_ok[tok(k)] = max(last_ok.get(tok(k), ""), at)
    for k, at in no.items():
        if k.startswith("voter:"): last_no[tok(k)] = max(last_no.get(tok(k), ""), at)
    for key, at in sorted(ok.items(), key=lambda kv: kv[1]):
        if not key.startswith("voter:") or f"{key}|{at}" in used: continue
        def final(outcome): CH._receipt(R, key, at, outcome); used.append(f"{key}|{at}"); del used[:-200]
        parts = key.split(":"); kind = parts[1] if len(parts) > 2 else ""; fid = parts[2] if len(parts) > 2 else ""
        if last_no.get(fid, "") >= at: final(f"withdrawn: you declined it at {last_no[fid]}"); continue
        if last_ok.get(fid, "") > at: final(f"replaced: you decided on this formula again at {last_ok[fid]}; the newest decision counts"); continue
        if kind not in ("rehome", "remove") or not fid: final("not applied: unknown voter decision"); continue
        if _age_days_(at) > APPROVAL_DAYS_: final(f"expired: not applied within {APPROVAL_DAYS_} days (approve it again if you still want it)"); continue
        if key not in props: final("not applied: that card is no longer proposed (the formula changed or was decided); approve it again if it comes back"); continue
        grp = parts[3] if kind == "rehome" and len(parts) > 3 else None
        chg[fid] = {"action": kind, "group": grp, "approvedAt": at, "state": WAIT_MONDAY}
        if props[key]["id"] != fid: chg[fid]["id"] = props[key]["id"]     # the key carried a shortened id: map back to the full one
        final(f"{WAIT_MONDAY}: {'re-home to ' + grp if grp else 'remove'} {props[key]['id']}; tried at the next weekly retrain (the brain with and without it); used only if the odds are as good, the number of calls holds and a call earns no less")
        log(f"voters: {key} approved at {at}: {WAIT_MONDAY}")
    for x_ in R.get("approvalLog") or []:                              # receipts written before Dec 22 promised a hand-built change; the trial at the retrain replaced it
        if isinstance(x_, dict) and "built in a separately reviewed change" in str(x_.get("outcome")): x_["outcome"] = str(x_["outcome"]).split("; built in")[0] + "; tried at the next weekly retrain, used only if nothing gets worse"
    for f_, c_ in chg.items():                                         # a Decline after a used Approve withdraws it: nothing downstream may act on it
        if isinstance(c_, dict) and c_.get("state") in (WAIT_MONDAY, OLD_WAIT) and last_no.get(f_, "") >= c_.get("approvedAt", ""): c_["state"] = WITHDRAWN
        elif isinstance(c_, dict) and str(c_.get("state") or "").startswith("live since") and last_no.get(f_, "") >= c_.get("approvedAt", ""): c_["state"] = f"reversed {now}: the brain goes back to the old groups for it at the next weekly retrain"
    for key, at in no.items():
        if key.startswith("voter:") and at > (V.setdefault("declined", {}).get(key) or ""): V["declined"][key] = at

# --- witnesses as add-on layers by theme ---------------------------------------------------------------------------------------------------
THEMES = ["Order book & liquidations", "On-chain & stablecoins", "Outside markets & macro", "News", "Events", "Whales & big traders", "Price-pattern signals", "Evolved formulas"]
_THEME_OF = {"book": 0, "liq": 0, "recorder": 0, "cvd": 0, "xoi": 0, "flows": 1, "onchain": 1, "stables": 1, "macro": 2, "global": 2, "mood": 2, "sectors": 2,
             "news": 3, "cmkt": 6, "volx": 6, "weather": 6, "recent": 6, "horizons": 6, "events": 4, "climate": 4, "shock": 4, "whales": 5, "cftc": 5}
_AUTO_KEYS = (("defi", 1), ("tvl", 1), ("stable", 1), ("chain", 1), ("macro", 2), ("yield", 2), ("rate", 2), ("dxy", 2), ("news", 3), ("whale", 5))
VERDICT_PLAIN = {"racing": "still being tested", "passed": "passed the test (waiting for your decision)", "out": "did not earn a place", "unclear": "no clear result yet",
                 "earns its place": "earns its place", "adds nothing lately": "adds nothing lately", "decayed (adds nothing lately)": "adds nothing lately"}

def theme_of(name):
    n = str(name)
    if n.startswith("sig-"): return THEMES[6]
    if n.startswith("witness-evo"): return THEMES[7]
    if n.startswith("witness-auto-"):
        k = n[13:].lower()
        for kw, i in _AUTO_KEYS:
            if kw in k: return THEMES[i]
        return f"Other: auto-found data ({k})"
    if n.startswith("witness-"):
        i = _THEME_OF.get(n[8:].lower())
        return THEMES[i] if i is not None else f"Other: {n[8:]}"
    return f"Other: {n}"

def themes_view(wit):
    out = {}
    for w in wit:
        v = dict(w); v["verdictPlain"] = VERDICT_PLAIN.get(w.get("verdict"), w.get("verdict") or "no result yet")
        out.setdefault(theme_of(w["name"]), []).append(v)
    order = {t: i for i, t in enumerate(THEMES)}
    return [{"theme": t, "items": its} for t, its in sorted(out.items(), key=lambda kv: (order.get(kv[0], 99), kv[0]))]

# --- the dissent record ---------------------------------------------------------------------------------------------------------------------
AGAINST = -0.02         # a group 'pushes clearly against' a call at this push or lower
DISSENT_MIN = 30        # cases before a row is shown
DISSENT_DAYS = 90
DISSENT_MIN_DAYS = 5    # and on at least this many separate days (calls of one day lose together)

def _cell(n, right, loss_n, loss_lost, days):
    """one row: n cases where the group pushed against the leader, right = the call lost; the rest = all other graded calls on that side"""
    c = {"n": n}
    if n < DISSENT_MIN: return c
    rest = loss_n - n; rl = loss_lost - right
    c.update(right=right, rightRate=round(right / n, 3), days=days)
    if rest >= DISSENT_MIN:
        p1, p2 = 1 - right / n, 1 - rl / rest; pp = (n - right + rest - rl) / (n + rest)       # win rate of the dissent cases vs the other calls
        se = math.sqrt(max(1e-9, pp * (1 - pp) * (1 / n + 1 / rest))); z = (p1 - p2) / se
        c.update(base=round(rl / rest, 3), z=round(z, 2))
        if z <= -EXAMINE_Z and days >= DISSENT_MIN_DAYS: c["flag"] = True
    return c

def dissent(R, ledger):
    """for every graded call: the leader = the largest positive push; every other group with push <= -0.02 'dissents' and was right if the call lost.
    Returns {group: {side: {"all": cell, "states": {state: cell}}}, "n": calls, "days": 90}"""
    M = R.get("model") or {}; cut = time.time() - DISSENT_DAYS * 86400; seen = set(); calls = []
    for x in ledger:
        if x.get("y") is None or not x.get("fams") or (x.get("t") or 0) < cut: continue
        k = (x.get("coin"), x.get("side"), x.get("t"))
        if k in seen: continue
        seen.add(k); side = str(x.get("side", "")).lower(); p = pushes(x["fams"], side, M, R.get("damp")); lead = top(p)
        if lead: calls.append((side, x.get("reg") or "unknown", int(x["y"]) == 0, int((x.get("t") or 0) // 86400), p, lead))
    tot = {}; dis = {}
    for side, reg, lost, day, p, lead in calls:
        for key in ((side, "all"), (side, reg)):
            t = tot.setdefault(key, [0, 0]); t[0] += 1; t[1] += lost
        for g, v in p.items():
            if g == lead or v > AGAINST: continue
            for key in ((g, side, "all"), (g, side, reg)):
                d = dis.setdefault(key, [0, 0, set()]); d[0] += 1; d[1] += lost; d[2].add(day)
    out = {"n": len(calls), "days": DISSENT_DAYS, "min": DISSENT_MIN, "groups": {}}
    for (g, side, reg), (n, right, ds) in dis.items():
        ln, ll_ = tot[(side, reg)]; cell = _cell(n, right, ln, ll_, len(ds)); G = out["groups"].setdefault(g, {}).setdefault(side, {"all": {"n": 0}, "states": {}})
        if reg == "all": G["all"] = cell
        else: G["states"][reg] = cell
    return out

def result_word(pct, usd=None):
    """the word shown for a closed trade follows its shown return: won if > 0, lost if < 0, 'even' if it rounds to 0.0 (display only; stats keep using usd)"""
    try:
        v = round(float(pct), 1)
        return "won" if v > 0 else "lost" if v < 0 else "even"
    except (TypeError, ValueError):
        return None if usd is None else ("won" if float(usd) > 0 else "lost")

def _recent_ledger(R):
    rows = list(R.get("ledger") or [])
    try:
        from . import archive
        rows += archive.read("ledger")
    except Exception: pass
    return rows

def _lg(p):
    p = min(max(float(p), 1e-3), 1 - 1e-3); return math.log(p / (1 - p))

def pushes(fams, side, model, damp=None):
    """each family's push on one call, exactly as the combiner adds it: weight x (1 - drift damping) x (logit(its odds) - logit(base));
    positive = for the trade. (Stacked outside families and the small online adjustment are not in it.)"""
    m = (model or {}).get(side) or {}; w = m.get("weights") or {}; b = m.get("base"); d = ((damp or {}).get(side) or {})
    if not fams or b is None: return {}
    return {f: round(float(w.get(f, 0.0)) * (1 - float((d.get(f) or {}).get("d", 0.0))) * (_lg(p) - _lg(b)), 4) for f, p in fams.items() if p is not None and f in w}

def top(push):
    pos = {f: v for f, v in push.items() if v > 0}
    return max(pos, key=pos.get) if pos else None

HIST_CAP = 48

def _live_row(J, coin, cols):
    """the newest hour of one coin in the panel: {column: value}"""
    import numpy as np
    idx = np.flatnonzero(J.coin == coin)
    if not len(idx): return {}
    i = int(idx[np.argmax(J.t[idx])]); out = {}
    for c in cols:
        if c in J.P.columns:
            try: v = float(J.P[c].values[i])
            except Exception: continue
            if v == v and abs(v) != float("inf"): out[c] = v
    return out

def _subs(R, V, groups, blocks, calls, J, now):
    """every measurement inside every group: plain name, importance inside its group (|share| from the saved model, per side), live value for the
    newest call's coin (Blitz's open trade first), and a rolling history (one value per hourly run, newest last, 48 kept)"""
    names = {}
    cols_of = {}
    for g in groups:
        f = g["name"]
        if f == "invented": cols_of[f] = ["p_" + b["id"] for b in blocks if b.get("id")] or sorted((sub_importance(R, f, "short") or sub_importance(R, f, "long") or {}))
        else: cols_of[f] = list(g["members"])
    allc = sorted({c for v in cols_of.values() for c in v})
    live = {}; coin = None
    if J is not None and calls:
        coin = calls[0].get("coin")
        try: live = _live_row(J, coin, allc)
        except Exception as e: V["subsError"] = f"live values: {str(e)[:80]}"
    H = V.setdefault("subHist", {}); stamp = now[:13]; fresh = V.get("histAt") != stamp
    if live and fresh:
        for c, v in live.items(): h = H.setdefault(c, []); h.append(round(v, 3)); del h[:-HIST_CAP]
        V["histAt"] = stamp
    if live: V["liveCoin"] = coin; V["liveAt"] = now; V["live"] = {c: round(v, 3) for c, v in live.items()}
    lv = V.get("live") or {}
    for g in groups:
        f = g["name"]; imp = {s: sub_importance(R, f, s) for s in ("short", "long")}; subs = []
        for c in cols_of[f]:
            v = lv.get(c)
            subs.append({"col": c, "name": plain_name(c, blocks), "imp": {s: (imp[s] or {}).get(c) for s in ("short", "long")} if (imp["short"] or imp["long"]) else None,
                         "live": live_text(c, v) if v is not None else None, "hist": (H.get(c) or [])[-HIST_CAP:]})
        g["subs"] = subs; g["impNote"] = None if (imp["short"] or imp["long"]) else "importance appears after the next weekly retrain"
    V["subsAbout"] = "live values are for " + (f"{V.get('liveCoin')}" if V.get("liveCoin") else "no coin yet") + (f" (as of {V.get('liveAt')} UTC)" if V.get("liveAt") else "")

def build(R, mem=None, trades=None, J=None, ledger=None):
    from . import referee as RF, lanes as LN
    M = R.get("model") or {}; V = R.setdefault("voters", {}); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    try: apply_approvals(R)                                             # the owner's 'voter:' decisions: receipt + R['voterChanges'] (nothing in the brain changes)
    except Exception as e: V["approvalsError"] = str(e)[:100]
    try:
        from . import bbar as BB; BB.update(R)                          # handover: the B-bar decision card (applies the owner's standing B-bar approval; the flag is read in referee._b_bar_add)
    except Exception as e: V["bbarError"] = str(e)[:100]
    blocks = (mem or {}).get("blocks") or V.get("blocks") or []
    hist = V.setdefault("weightHist", [])
    if M.get("trainedAt") and (not hist or hist[-1]["at"] != M["trainedAt"]):
        hist.append({"at": M["trainedAt"], **{s: (M.get(s) or {}).get("weights") for s in ("long", "short")}}); del hist[:-12]
    LY = (R.get("layers") or {}).get("baseFamilies") or {}
    groups = []
    for f in list(RF.FAMILIES) + ["invented", "similar"]:
        g = {"name": f, "plain": PLAIN.get(f, ""), "members": (list(RF.KNN_FEATS) if f == "similar" else ["the staged evolved measurements (p_u_*)"] if f == "invented" else list(RF.FAMILIES.get(f, []))), "sides": {}}
        for s in ("short", "long"):
            w = ((M.get(s) or {}).get("weights") or {})
            if f in w:
                tot = sum(abs(x) for x in w.values()) or 1.0
                g["sides"][s] = {"weight": w[f], "share": round(abs(w[f]) / tot, 3), "history": [round((h.get(s) or {}).get(f, 0.0), 3) for h in hist if h.get(s)]}
        bc = LY.get(f) or {}
        g["check"] = {"verdict": bc.get("verdict"), "days": bc.get("moves"), "t": bc.get("t")} if bc else None
        g["how"] = (f"one of the brain's evidence groups since it was built; retrained every week (last {M.get('trainedAt') or '?'}), its weight learned on a "
                    f"validation year; the brain's latest exam on unseen months - short: {((M.get('short') or {}).get('why')) or '?'}; long: {((M.get('long') or {}).get('why')) or '?'}. "
                    "Its 'without it' check (right) re-tests it on the live calls every hour")
        groups.append(g)
    V["groups"] = groups
    calls = []
    for x in ((R.get("look") or {}).get("rows") or [])[:8]:
        side = str(x.get("side", "")).lower(); p = pushes(x.get("fams"), side, M, R.get("damp"))
        calls.append({"coin": x.get("coin"), "side": side, "prob": x.get("prob"), "need": x.get("need"), "off": x.get("off"), "push": p, "top": top(p), "kind": "scanned call"})
    for q in ((((R.get("chal") or {}).get("blitz") or {}).get("acct") or {}).get("open") or []):
        side = str(q.get("side", "")).lower(); p = pushes(q.get("fams"), side, M, R.get("damp"))
        calls.insert(0, {"coin": q.get("coin"), "side": side, "prob": q.get("prob"), "push": p, "top": top(p), "kind": "Blitz's open trade (the real account copies it)"})
    V["calls"] = calls
    try: _subs(R, V, groups, blocks, calls, J, now)
    except Exception as e: V["subsError"] = str(e)[:100]
    if trades is None:
        from . import archive
        try: trades = archive.read("tradefeatures")
        except Exception: trades = []
    cut = time.time() - DAYS * 86400; rows = []; seen = set()
    for t in trades:
        cfg = t.get("cfg") or {}; spec = cfg.get("spec")
        if (t.get("t") or 0) < cut or t.get("usd") is None or not t.get("fams"): continue
        if spec == "blitz": who = "Blitz"
        elif spec is None and cfg.get("v2") and set(cfg) <= RECORD_KEYS: who = "Arbiter record"     # review: only the record, not other contestants
        else: continue
        key = (who, t.get("coin"), t.get("side"), t.get("t"))
        if key in seen: continue
        seen.add(key); side = str(t.get("side", "")).lower(); p = pushes(t["fams"], side, M, R.get("damp")); tp = top(p)
        ag = [g for g, v in sorted(p.items(), key=lambda kv: kv[1]) if v <= AGAINST][:3]                       # who pushed AGAINST it, strongest first
        rows.append({"who": who, "top": tp, "against": ag, "won": float(t["usd"]) > 0, "res": result_word(t.get("pct"), t["usd"]), "pct": t.get("pct"), "t": t.get("t"), "coin": t.get("coin"), "side": side, "push": p})
    allw = (sum(r["won"] for r in rows) / len(rows)) if rows else None; stats = {}; infl = {}
    inflS = {}
    for r in rows:
        for f, v in r["push"].items(): infl.setdefault(f, []).append(abs(v)); inflS.setdefault(r["side"], {}).setdefault(f, []).append(abs(v))
        if r["top"]: s_ = stats.setdefault(r["top"], {"n": 0, "won": 0}); s_["n"] += 1; s_["won"] += int(r["won"])
    exam = []
    for f, s_ in stats.items():
        s_["winRate"] = round(s_["won"] / s_["n"], 3)
        on, ow = len(rows) - s_["n"], sum(r["won"] for r in rows) - s_["won"]          # review: compared with the OTHER families' trades
        if s_["n"] >= EXAMINE_MIN and on >= EXAMINE_MIN:
            p1, p2 = s_["won"] / s_["n"], ow / on; pp = (s_["won"] + ow) / (s_["n"] + on)
            se = math.sqrt(max(1e-9, pp * (1 - pp) * (1 / s_["n"] + 1 / on))); z = (p1 - p2) / se; s_["z"] = round(z, 2); s_["othersWin"] = round(p2, 3)
            if z <= -EXAMINE_Z:
                s_["examine"] = (f"when {f} pushed hardest, {s_['won']} of {s_['n']} trades won ({p1:.0%}) vs {p2:.0%} when another group did "
                                 f"(clear gap, z {z:.1f}): examine how it is read (not removed)")
                exam.append(f)
    tot = sum(sum(v) / len(v) for v in infl.values()) or 1.0
    V["influence"] = {f: {"meanPush": round(sum(v) / len(v), 4), "share": round(sum(v) / len(v) / tot, 3)} for f, v in infl.items()}
    V["influenceBySide"] = {sd: {f: round(sum(v) / len(v), 4) for f, v in d.items()} for sd, d in inflS.items()}
    for r in rows: r.pop("push", None)
    V["trades"] = {"n": len(rows), "winRate": round(allw, 3) if allw is not None else None, "byTop": stats, "examine": exam, "days": DAYS,
                   "recent": sorted(rows, key=lambda r: -(r["t"] or 0))[:12]}
    S = R.get("layers") or {}; chal = R.get("chal") or {}; W = R.get("witnesses") or {}; wit = []
    from . import layers as L_
    for n in sorted(chal):
        if not L_.is_family(n): continue
        te = (S.get("tests") or {}).get(n) or {}
        wit.append({"name": n, "entered": chal[n].get("born"), "what": str(chal[n].get("what") or (W.get(n[8:]) or {}).get("what") or "")[:160],
                    "status": ("stacked (votes now)" if n in L_.live_families(R) else "approved, still learning (no vote yet)" if n in (S.get("stack") or []) else "racing" if n in (S.get("racing") or []) else
                               "waiting in line" if n in (S.get("queue") or []) else "left the race" if n in (S.get("done") or {}) else "recording"),
                    "days": te.get("moves"), "t": te.get("t"), "verdict": te.get("verdict")})
    V["witnesses"] = wit; V["at"] = now; V["trainedAt"] = M.get("trainedAt")
    try: V["themes"] = themes_view(wit)
    except Exception as e: V["themesError"] = str(e)[:100]
    try: V["invented"] = invented_view(R, mem, blocks); V["blocks"] = [{k: b.get(k) for k in ("id", "expr", "name", "why")} for b in blocks]
    except Exception as e: V["inventedError"] = str(e)[:100]
    try: V["dissent"] = dissent(R, _recent_ledger(R) if ledger is None else ledger)
    except Exception as e: V["dissentError"] = str(e)[:100]
    return V
