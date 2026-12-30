"""REAL MONEY: Blitz copied on the owner's real Binance futures account (owner, Dec 9: "test it this month with 3 dollars").

What it does, every hourly run and every fast-lane run (idempotent):
  1. ENTRY: when Blitz (the paper account) opens a trade, the same coin and side are opened here with the same leverage (20x) and the
     same share of the account as margin (Blitz's budget, 30%), CROSS margin (owner, Dec 9), at market. Blitz's stop and target go on Binance as
     close orders right away, so Binance itself closes the trade at the stop or the target, to the second.
     Skipped (and recorded) when: the trade is more than 2 hours old, the price is already past its stop or target, the stop is so far
     away that the position would be liquidated before reaching it, Binance's minimum order size is not reached (BTC needs a $100
     order, ETH ~$20; most coins $5), or ANY position is already open on the account (one at a time).
  1b. TARGET AS A LIMIT ORDER (owner, Dec 9: "exit at the desired price, lower fees"): a resting reduce-only, post-only LIMIT order sits
     exactly at Blitz's target, so a target exit fills at that price with the maker fee (0.02% instead of the 0.05% taker fee, and no
     slippage). A take-profit market trigger stays as a BACKUP just past the target (BACKUP_GAP), so the trade still closes if the
     limit order is ever missing. If the limit order cannot be placed, the take-profit trigger goes exactly at the target (the old way)
     and the reason is shown. The stop is always placed FIRST and is never replaced by a limit order.
  2. EXIT: when Binance closed it (stop or target hit), it is booked with what Binance itself charged and paid. When Blitz's paper trade
     ends for any other reason (its time limit), the real trade is closed at market (first), then its stop / target are cancelled.
  3. SAFETY (independent review, Dec 9, docs_audit/ESCALATIONS.md):
     - Binance, not our memory, is the record: every entry order carries an ID made from the Blitz trade (vx-COIN-time). Before an
       entry the ID is looked up on Binance, so a trade is never copied twice even if our memory was lost; if the answer to an entry
       order is lost, the next run finds the order by its ID and adopts the position.
     - Every run checks that each own position has its stop and target; if not, they are placed again, and if that fails the position
       is closed at market; a failed close is retried every run.
     - Kill switch: below half the money put in (start + deposits - withdrawals, from Binance's TRANSFER income; never below KILL_FLOOR = $1.50,
       fixed in code, so a lost memory cannot remove it) no new trades open until the owner presses Resume ("kill:resume"; "real:resume" still counts) (newer than the pause).
       After a resume the floor is half the account at that moment, plus half of later deposits. A withdrawal lowers the floor by half of it
       and never trips the switch by itself; a real trading loss still does.
     - Hard caps in code: leverage <= 20, margin <= 30% of the account (with cross margin the trade is ~6x the account, so a failed or
       gapped stop can cost more than that margin). Multi-Assets mode is refused (other assets would back the trade). Hedge mode is refused. A position this module did not open is
       never closed. The secret never reaches the server; the key has no withdrawal permission and accepts only the server's address.
Keys: BINANCE_REAL_KEY / BINANCE_REAL_SECRET (GitHub secrets). Without them this module does nothing."""
import os, re, time, calendar, hmac, hashlib, math, urllib.parse, requests

H = 3600
S = requests.Session()
MAX_AGE = 2 * H              # a Blitz trade older than this (from the close of its signal hour) is not chased
KILL_FLOOR = 1.50            # owner's $3 test: new entries stop below $1.50 (half) until "approve: real:resume"
MAX_LEV, MAX_BUDGET = 20, 0.30
LIQ_ROOM = 0.8               # the stop must sit inside 80% of the distance to liquidation
MAX_STOP = 0.10              # and never more than 10% away (maintenance margin, fees, mark vs last price; review Dec 9)
OWNER_FORCE = {"HBAR|1796803200"}   # owner, Dec 9 15:43 Nairobi: "let it take the HBAR trade now, at the current price, with the right stops"
                                     # (a one-time test: only the 2-hour age rule is waived; every other check still applies)
# owner, Dec 9: CROSS margin. The whole account backs the one open trade, so liquidation is ~1 / (budget x leverage) = ~16% away
# (vs ~4.5% isolated at 20x) and Blitz's 1.5-4.5% stops fire first. Trade-off accepted by the owner: the trade is ~6x the account, so
# a stop that failed or filled far past its price (a gap) can cost far more than the 30% margin, up to the whole account. Mitigation:
# the account holds only Volvox's money, one trade at a time, and every run asks BINANCE whether the stop and target still exist.
MODE = "real-blitz-v1"
OWNER_PAUSE = "paused by you on Dec 30 2026: no new real trades"      # owner, Dec 30 2026: "Pause/disable real-money mirroring ... immediately". Not empty = no NEW entry, ever; an open trade keeps its stop,
                             # target and time limit and is closed as always. The Resume button does not lift it: only a reviewed code change, with the owner's yes, does. Paper Blitz goes on untouched.
BACKUP_GAP = 0.0015          # the backup take-profit trigger sits 0.15% past the target (the limit order at the target fills first)
MIN_FUNDED = 1.0             # below this the account is treated as "not funded yet": no start balance, no kill switch, no trades

def _keys(): return os.environ.get("BINANCE_REAL_KEY", "").strip(), os.environ.get("BINANCE_REAL_SECRET", "").strip()

def req(method, path, signed=True, **params):
    """signed here; sent through the own server (/real/fwd), the only address the key accepts"""
    k, s = _keys()
    if signed:
        params["timestamp"] = int(time.time() * 1000); params.setdefault("recvWindow", 5000)
        q = urllib.parse.urlencode(params); q += "&signature=" + hmac.new(s.encode(), q.encode(), hashlib.sha256).hexdigest()
    else: q = urllib.parse.urlencode(params)
    via = os.environ.get("RM_OWN_RELAY", "").strip()
    if not via: raise IOError("no own server address (RM_OWN_RELAY): real orders only go through the own server")
    base = via.split("/api/")[0].rstrip("/")
    r = S.post(base + "/real/fwd", json={"method": method, "path": path, "query": q, "key": k}, headers={"x-relay-key": os.environ.get("RM_RELAY_KEY", "")}, timeout=30)
    try: j = r.json()
    except Exception: j = {"raw": r.text[:200]}
    if r.status_code >= 400: raise IOError(f"HTTP {r.status_code} {path}: {str(j)[:200]}")
    return j

TIMER_GRACE = 120            # seconds: if the server's exact-second time limit has not closed it by then, GitHub closes it (fallback)
OWN_EXITS = ("stop", "target", "time", "break-even")     # Blitz exits that Binance's resting orders or the server's timer carry out themselves

def timer(body=None):
    """the own server's exact-second time limits (owner, Dec 10). GET with body None; POST arms or cancels. None if unreachable."""
    via = os.environ.get("RM_OWN_RELAY", "").strip()
    if not via: return None
    base = via.split("/api/")[0].rstrip("/"); h = {"x-relay-key": os.environ.get("RM_RELAY_KEY", "")}
    try:
        r = S.post(base + "/real/timer", json=body, headers=h, timeout=15) if body is not None else S.get(base + "/real/timer", headers=h, timeout=15)
        return r.json() if r.status_code < 400 else None
    except Exception: return None

def _arm(sym, p, I):
    """hand the server this position's time limit (the second Blitz's paper exits at); returns True if the server will do it"""
    if not p.get("tEnd"): return False
    a = timer({"cid": p["cid"], "symbol": sym, "side": p["side"], "at": int(p["tEnd"]) * 1000, "qty": p["qty"], "step": I.get("step", 0.001)})
    ok = bool(a and a.get("ok") and a.get("armed"))
    p["timer"] = {"at": int(p["tEnd"]), "armed": ok, "sentAt": int(time.time()), **({} if ok else {"why": (a or {}).get("msg") or ("the server has no Binance key" if a else "the server did not answer")})}
    return ok

def check_timers(X, srv):
    """every run (review Dec 10): the server's real timers decide. Ours missing or different -> not armed (re-armed below);
    timers on the server that belong to no open copy are cancelled, so none can outlive its trade."""
    if srv is None: return []
    out = []; mine = {p.get("cid"): p for p in X["pos"].values()}; there = {t.get("cid"): t for t in srv.get("timers") or []}
    for cid, t in there.items():
        if cid not in mine: timer({"cancel": cid}); out.append({"timerCancelled": cid})
    busy = set(srv.get("firing") or []) | set((srv.get("done") or {}).keys())
    for p in X["pos"].values():
        cid = p.get("cid"); t = there.get(cid)
        if t and int(t.get("at") or 0) != int(p.get("tEnd") or 0) * 1000:          # a timer for another time: never ours to keep
            timer({"cancel": cid}); t = None; out.append({"timerWrongTime": cid, "alarm": True}); X["alarm"] = f"{time.strftime('%Y-%m-%d %H:%M', time.gmtime())}: a time limit on the server had the wrong time ({cid}); cancelled and set again"; X["alarmAt"] = int(time.time())
        ok = bool(srv.get("armed") and (t or cid in busy))               # firing or already fired counts as handled (no double close)
        if p.get("timer") is not None or ok: p.setdefault("timer", {})["armed"] = ok
    return out

def _paper(R):
    return (((R.get("chal") or {}).get("blitz") or {}).get("acct")) or None

def mirror_fee(how):
    """Dec 14: the round-trip cost of a paper trade that mirrors a real one = Binance's commissions only (the real prices already include slippage):
    entry taker (market order) + exit maker when the real take-profit limit order filled, else taker (stop, trigger, timer, market close)"""
    from . import config as C
    return C.FEE_TAKER + (C.FEE_MAKER if "limit order filled" in str(how) else C.FEE_TAKER)

NO_SYNC = ("closed at once",)       # an infrastructure failure (the stop could not be placed) is not the strategy's exit: Blitz keeps its own

def sync_paper(R, p, ex, how, closed_t):
    """owner, Dec 10: the real account is the truth. Blitz's paper copy of this trade takes the REAL fill and the REAL exit (price and
    time), so the two can never tell different stories. Open paper trade -> closed now at the real exit; already closed -> re-booked."""
    from . import referee as RF, config as C
    A = _paper(R)
    if not A or not p.get("fill") or not ex or str(how).startswith(NO_SYNC): return None
    sd = 1 if p["side"] == "LONG" else -1; fill = float(p["fill"]); lab = f"{how} (real account)"
    b = next((x for x in A.get("open") or [] if _pid(x) == p["pid"]), None)
    if b is not None:
        n = RF._size(b); b["paperEntry"] = b.get("paperEntry", b["entry"]); b["entry"] = fill; b["units"] = [[fill, n]]
        fee = mirror_fee(how); b["feeMirrored"] = round(fee, 6)
        # Blitz exits in full (no partial exits), so there is no earlier part to correct; a part banked earlier would keep its config.FEE (no refund: referee._mark overwrites b["notional"] each step, so the original size is not stored)
        RF._close(A, b, float(ex), lab, int(closed_t), fee=fee); A["equity"] = A["cash"]
        return {"paper": "closed at the real exit", "coin": p["coin"]}
    c = next((x for x in reversed(A.get("closed") or []) if _pid(x) == p["pid"] and not x.get("realSynced")), None)
    if c is None and p.get("adopted") and not any(_pid(x) == p["pid"] for x in A.get("closed") or []):
        return _restore_paper(A, p, float(ex), lab, int(closed_t))
    if c is None: return None
    n = float(c.get("notional") or 0)
    if not n: return None
    fee = mirror_fee(how)
    new = round(n * sd * (float(ex) / fill - 1) - n * fee, 2); old = float(c.get("usd") or 0); delta = round(new - old, 2)
    c["paper"] = {k: c.get(k) for k in ("entry", "exit", "exitT", "how", "usd")}
    c.update({"entry": fill, "exit": float(ex), "exitPx": float(ex), "exitT": int(closed_t), "how": lab, "usd": new, "realSynced": True, "feeMirrored": round(fee, 6),
              "pct": round(sd * (float(ex) / fill - 1) * 100, 2), "hitTarget": lab.startswith("target"),
              "roe": round(new / max(1e-9, float(c.get("margin") or 0)) * 100, 1) if c.get("margin") else c.get("roe")})
    A["cash"] = round(A["cash"] + delta, 2); A["equity"] = round(float(A.get("equity") or A["cash"]) + delta, 2)
    return {"paper": "re-booked at the real prices", "coin": p["coin"], "delta": delta}

def _restore_paper(A, p, ex, lab, closed_t):
    """the paper record of a re-adopted trade was lost with the run that opened it: written back as Blitz would have booked it (30% of
    Blitz's cash as margin at the real leverage, the real entry and exit, Binance's commissions), marked restored"""
    from . import config as C
    sd = 1 if p["side"] == "LONG" else -1; fill = float(p["fill"]); lev = int(p.get("lev") or MAX_LEV)
    margin = round(float(A.get("cash") or 0) * MAX_BUDGET, 2); n = margin * lev; fee = mirror_fee(lab); usd = round(n * sd * (ex / fill - 1) - n * fee, 2)
    t = int(str(p["pid"]).split("|")[1])
    rec = {"coin": p["coin"], "side": p["side"], "t": t, "entry": fill, "stop": p.get("stop"), "target": p.get("target"), "maxHold": p.get("maxHold"),
           "lev": lev, "margin": margin, "notional": round(n, 2), "exit": ex, "exitPx": ex, "exitT": closed_t, "how": lab, "usd": usd,
           "pct": round(sd * (ex / fill - 1) * 100, 2), "roe": round(usd / max(1e-9, margin) * 100, 1), "hitTarget": lab.startswith("target"),
           "hours": round((closed_t - t) / H, 1), "realSynced": True, "feeMirrored": round(fee, 6), "restored": "re-adopted from Binance after its record was lost (Dec 11)"}
    A["cash"] = round(float(A.get("cash") or 0) + usd, 2); rec["after"] = A["cash"]; A["equity"] = A["cash"]
    A["closed"] = (A.get("closed") or []) + [rec]
    return {"paper": "restored from the real trade", "coin": p["coin"], "usd": usd}

_INFO = {}
def info(sym):
    if not _INFO:
        for x in req("GET", "/fapi/v1/exchangeInfo", signed=False)["symbols"]:
            f = {g["filterType"]: g for g in x["filters"]}
            _INFO[x["symbol"]] = {"step": float(f["MARKET_LOT_SIZE"]["stepSize"]) if "MARKET_LOT_SIZE" in f else float(f["LOT_SIZE"]["stepSize"]),
                                  "minQty": float(f["LOT_SIZE"]["minQty"]), "tick": float(f["PRICE_FILTER"]["tickSize"]),
                                  "minNotional": float((f.get("MIN_NOTIONAL") or {}).get("notional", 5)), "status": x.get("status")}
    return _INFO.get(sym)

def _fl(x, step): return math.floor(x / step + 1e-9) * step
def _fmt(x, step): d = max(0, -int(math.floor(math.log10(step)))) if step < 1 else 0; return f"{x:.{d}f}"
def _px(x, tick): return _fmt(round(x / tick) * tick, tick)
def _cid(pid): c, t = pid.split("|"); return f"vx-{c}-{t}"[:36]                # Binance client order ID (letters, digits, -)

def _utc(ms): return time.strftime("%Y-%m-%d %H:%M", time.gmtime(int(ms) / 1000))
def _stamp_ms(st):
    """'YYYY-MM-DD HH:MM' (UTC) -> ms, +60 s (the stamp is the start of its minute); None if unreadable"""
    try: return (calendar.timegm(time.strptime(str(st)[:16], "%Y-%m-%d %H:%M")) + 60) * 1000
    except Exception: return None

TRANSFER_KEEP, TRANSFER_IDS = 300, 500

def track_transfers(X, now):
    """pure bookkeeping: money moved into / out of the futures wallet (Binance income type TRANSFER only), so a deposit is not profit and a
    withdrawal is not a loss. Never raises; on failure the old values stay and X['transfersError'] says why."""
    try:
        sm = X.get("startMs")
        if not isinstance(sm, int) or isinstance(sm, bool):
            sm = _stamp_ms(X.get("startedAt"))
            if sm is None: return
            X["startMs"] = sm
        arch = dict(X.get("transferArch") or {}); ids = set(arch.get("ids") or []); lst = [dict(t) for t in (X.get("transfers") or [])]
        seen = {t.get("id") for t in lst} | ids; top = tmx = int(X.get("transferCursor") or sm); cursor = max(sm, top - 86400000); new = []      # re-read the last day: a late record is never missed (ids dedupe)
        for _ in range(10):
            rows = req("GET", "/fapi/v1/income", incomeType="TRANSFER", startTime=cursor, limit=1000)
            if not isinstance(rows, list): raise ValueError("unexpected answer")
            mx = cursor
            for r in rows:
                if not isinstance(r, dict): continue
                t = int(r.get("time") or 0); mx = max(mx, t)
                if r.get("incomeType") != "TRANSFER" or str(r.get("asset") or "USDT") != "USDT" or t < sm or t <= int(arch.get("t") or 0): continue     # archived = counted
                tmx = max(tmx, t)
                k = str(r.get("tranId")) if r.get("tranId") not in (None, "") else f"{t}|{r.get('income')}"
                if k in seen: continue
                seen.add(k); new.append({"id": k, "t": t, "usd": round(float(r.get("income")), 4), "at": _utc(t), "info": str(r.get("info") or "")[:40]})
            top = max(top, tmx)
            if len(rows) >= 1000 and mx > cursor: cursor = mx
            else: break
        lst = sorted(lst + new, key=lambda t: t["t"])
        if len(lst) > TRANSFER_KEEP:
            old, lst = lst[:-TRANSFER_KEEP], lst[-TRANSFER_KEEP:]; rms = X.get("resumedAtMs") or (_stamp_ms(X.get("resumedAt")) if X.get("resumedAt") else 0) or 0
            arch["n"] = int(arch.get("n") or 0) + len(old); arch["net"] = round(float(arch.get("net") or 0) + sum(t["usd"] for t in old), 4)
            arch["out"] = round(float(arch.get("out") or 0) + sum(-t["usd"] for t in old if t["usd"] < 0), 4)
            after = [t for t in old if t["t"] > rms]
            arch["netR"] = round(float(arch.get("netR") or 0) + sum(t["usd"] for t in after), 4)
            arch["outR"] = round(float(arch.get("outR") or 0) + sum(-t["usd"] for t in after if t["usd"] < 0), 4)
            arch["ids"] = (list(arch.get("ids") or []) + [t["id"] for t in old])[-TRANSFER_IDS:]
            arch["t"] = max(int(arch.get("t") or 0), max(t["t"] for t in old))
        X["transfers"] = lst; X["transferArch"] = arch; X["transferCursor"] = top
        X["netDeposits"] = round(float(arch.get("net") or 0) + sum(t["usd"] for t in lst), 4); X["transfersAt"] = _utc(now * 1000)
        X.pop("transfersError", None); X.pop("transfersErrorAt", None); X.pop("transfersFailN", None)
    except Exception as e:
        try: X["transfersError"] = (str(e) or type(e).__name__)[:120]; X["transfersErrorAt"] = _utc(int(now) * 1000); X["transfersFailN"] = int(X.get("transfersFailN") or 0) + 1
        except Exception: pass

def money_in(X):
    """the money put in: the start plus deposits less withdrawals"""
    return round(float(X.get("start") or 0) + float(X.get("netDeposits") or 0), 4)

def kill_floor(X):
    """(floor, withdrawn): the kill floor and the withdrawals counted in its window (all, or since the last Resume)"""
    X = X or {}; resumed = bool(X.get("resumedAt")); arch = X.get("transferArch") or {}; lst = X.get("transfers") or []
    rms = X.get("resumedAtMs") if X.get("resumedAtMs") is not None else (_stamp_ms(X.get("resumedAt")) if resumed else None)
    win = [t for t in lst if t.get("t", 0) > rms] if resumed and rms is not None else list(lst)
    net = sum(t.get("usd", 0) for t in win) + float(arch.get("netR" if resumed else "net") or 0)
    wout = sum(-t.get("usd", 0) for t in win if t.get("usd", 0) < 0) + float(arch.get("outR" if resumed else "out") or 0)
    f = max(KILL_FLOOR, float(X.get("floor") or 0) + net / 2) if resumed else max(KILL_FLOOR, (float(X.get("start") or 0) + net) / 2)
    return round(f, 4), round(wout, 4)

def size(wallet, budget, lev, px, I):
    """the order quantity for Blitz's share of this account, or (0, why) when Binance would refuse it"""
    margin = wallet * budget; qty = _fl(margin * lev / px, I["step"])
    if qty < I["minQty"] or qty * px < I["minNotional"]:
        return 0.0, f"too small for Binance: ${margin * lev:.2f} order vs its ${I['minNotional']:.0f} minimum for this coin"
    return qty, None

# ---- owner rule (Dec 14): Blitz must not pick a coin the real account cannot open (read-only helpers; no order logic) ----
REAL_TOO_SMALL_CHECK = {"BTC"}   # only these coins are screened; every other coin keeps realcopy's own "too small" skip
SYM_TTL = 7 * 86400              # a cached symbol record younger than this is used without any network call

def real_active(R):
    """the real account exists and has started (funded, mode set); otherwise the BTC rule is off"""
    X = (R or {}).get("real") or {}
    return X.get("mode") == MODE and X.get("start") is not None

FAIL_WAIT = 3600                 # after a failed symbol-info fetch, no new attempt for an hour (R['real']['symInfoFailAt'])
STATUS_MAX_AGE = 2 * 3600        # the real account's last status (R['real']['at']) must be this fresh, or its wallet is "unknown"
HEAD_PX, HEAD_WALLET = 1.03, 0.75   # headroom: the order must still pass at a 3% higher price and with one stop-out (30% of the wallet) lost

def cache_sym(R, coin, now=None):
    """refresh R['real']['symInfo'][coin] through info() (the same exchangeInfo path the orders use); never raises; returns the record or None.
    A failure is remembered (symInfoFailAt) and no new attempt is made for FAIL_WAIT seconds."""
    now = int(now or time.time()); X = R.setdefault("real", {})
    if now - int(X.get("symInfoFailAt") or 0) < FAIL_WAIT: return None
    try:
        I = info(coin + "USDT")
        if I:
            rec = {k: I[k] for k in ("step", "minQty", "tick", "minNotional", "status")}; rec["t"] = now
            X.setdefault("symInfo", {})[coin] = rec; X.pop("symInfoFailAt", None); return rec
    except Exception: pass
    X["symInfoFailAt"] = now
    return None

def _sym_record(R, coin, now):
    c = ((R.get("real") or {}).get("symInfo") or {}).get(coin)
    if c and now - int(c.get("t") or 0) < SYM_TTL: return c
    return cache_sym(R, coin, now) or c                      # no fresh fetch possible: the older cached value still counts

def _status_age(X, now):
    try: return now - calendar.timegm(time.strptime(str(X.get("at")), "%Y-%m-%d %H:%M"))
    except Exception: return None

def _safe_size(wallet, I, px):
    """size() with headroom: price x 1.03 and the wallet x 0.75"""
    return size(wallet * HEAD_WALLET, MAX_BUDGET, MAX_LEV, px * HEAD_PX, I)

def min_wallet(I, px, budget=MAX_BUDGET, lev=MAX_LEV):
    """the smallest wallet (to the cent) whose order passes size() WITH the headroom above; None if none is found (unknown)"""
    p2 = px * HEAD_PX
    if not all(math.isfinite(x) for x in (I["minQty"], I["minNotional"], I["step"], p2)) or I["step"] <= 0 or p2 <= 0: return None
    steps = max(math.ceil(I["minQty"] / I["step"] - 1e-9), math.ceil(I["minNotional"] / (p2 * I["step"]) - 1e-9), 1)
    w = steps * I["step"] * p2 / (budget * lev) / HEAD_WALLET
    for _ in range(200):
        w = math.ceil(w * 100 - 1e-9) / 100
        if size(w * HEAD_WALLET, budget, lev, p2, I)[1] is None: return w
        w *= 1.0005
    return None

def real_check(R, coin, px, now=None):
    """-> (ok, reason, need, wallet). ok False = the real account cannot open this coin now (only for coins in REAL_TOO_SMALL_CHECK, only when
    the real account is active). Same size() as the real order, checked with headroom (price x 1.03, wallet x 0.75) so any error blocks.
    Unknown wallet (missing or status older than 2 h) / symbol info -> False (safe side)."""
    try:
        if coin not in REAL_TOO_SMALL_CHECK or not real_active(R): return True, "rule off", None, None
    except Exception: return True, "rule off", None, None
    wallet = None
    try:
        now = int(now or time.time()); X = R.get("real") or {}; wallet = X.get("wallet")
        age = _status_age(X, now)
        if wallet is None or age is None or age > STATUS_MAX_AGE or age < -600: return False, "unknown wallet", None, wallet
        I = _sym_record(R, coin, now)
        if not I or not px or px <= 0: return False, "unknown minimum", None, wallet
        wallet = float(wallet)
        if I.get("status") not in (None, "TRADING"): return False, "not tradable on Binance futures", None, wallet
        qty, why = _safe_size(wallet, I, float(px))
        if not why: return True, "ok", None, wallet
        return False, "too small for Binance (with safety margin): " + why.split(": ", 1)[-1], min_wallet(I, float(px)), wallet
    except Exception: return False, "unknown minimum", None, wallet

def real_can_open(R, coin, px, now=None):
    """(bool, reason): can the real account open this coin at this price right now (see real_check)"""
    ok, why, _, _ = real_check(R, coin, px, now); return ok, why

def _cond(sym, side, typ, trigger, tick, qty, step):
    """a stop / take-profit waiting on Binance (last price, like the paper account). Close-all first; Binance keeps only ONE close-all
    order per direction (-4130), so the second one is sized to the position (reduce-only) instead. Returns a reference."""
    for sized in (False, True):
        base = dict(symbol=sym, side=side, type=typ, workingType="CONTRACT_PRICE")
        base.update({"quantity": _fmt(qty, step), "reduceOnly": "true"} if sized else {"closePosition": "true"})
        try:
            try:
                o = req("POST", "/fapi/v1/order", stopPrice=_px(trigger, tick), **base); return ["o", o.get("orderId")]
            except IOError as e:
                if "-4120" not in str(e) and "lgo" not in str(e): raise
            o = req("POST", "/fapi/v1/algoOrder", algoType="CONDITIONAL", triggerPrice=_px(trigger, tick), **base); return ["a", o.get("algoId")]
        except IOError as e:
            if sized or "-4130" not in str(e): raise

def cancel_all(sym):
    ok = True
    for path in ("/fapi/v1/allOpenOrders", "/fapi/v1/algoOpenOrders"):
        try: req("DELETE", path, symbol=sym)
        except IOError: ok = False
    return ok

def _market(sym, side, qty, step, reduce=False, cid=None):
    kw = {"reduceOnly": "true"} if reduce else {}
    if cid: kw["newClientOrderId"] = cid
    o = req("POST", "/fapi/v1/order", symbol=sym, side=side, type="MARKET", quantity=_fmt(qty, step), newOrderRespType="RESULT", **kw)
    return float(o.get("avgPrice") or 0) or None

def _lookup(sym, cid):
    """the entry order with this ID on Binance: the order, or None if Binance has never seen it"""
    try: return req("GET", "/fapi/v1/order", symbol=sym, origClientOrderId=cid)
    except IOError as e:
        if "-2013" in str(e): return None                     # "Order does not exist"
        raise

def _income(sym, t0ms, parts=False):
    """what Binance booked for this trade since it opened: the total (P&L, fees, funding), or (total, price P&L only) with parts=True"""
    try: rows = req("GET", "/fapi/v1/income", symbol=sym, startTime=int(t0ms), limit=1000)
    except IOError: return (None, None) if parts else None
    tot = round(sum(float(x["income"]) for x in rows if x.get("incomeType") in ("REALIZED_PNL", "COMMISSION", "FUNDING_FEE", "INSURANCE_CLEAR")), 4)
    pnl = sum(float(x["income"]) for x in rows if x.get("incomeType") == "REALIZED_PNL")
    has = any(x.get("incomeType") == "REALIZED_PNL" for x in rows)
    if parts == "time": return max((int(x.get("time") or 0) for x in rows if x.get("incomeType") == "REALIZED_PNL"), default=0) // 1000 or None
    return (tot, pnl if has else None) if parts else tot

def _posted(sym, t0ms):
    """has Binance posted the closing P&L yet? (it can lag the close by a few seconds)"""
    return _income(sym, t0ms, parts=True)[1] is not None

def _exit_px(p, pnl):
    """the average exit price, worked back from Binance's own price P&L: pnl = (exit - entry) x qty x direction"""
    if pnl is None or not p.get("fill") or not p.get("qty"): return None
    sd = 1 if p["side"] == "LONG" else -1
    return p["fill"] + pnl / (p["qty"] * sd)

def _liquidated(sym, t0ms):
    try: rows = req("GET", "/fapi/v1/income", symbol=sym, startTime=int(t0ms), limit=1000)
    except IOError: return False
    return any(x.get("incomeType") == "INSURANCE_CLEAR" for x in rows)

def _verify(sym, p):
    """ask BINANCE whether this position's stop and target still wait there (not just our memory). A missing one loses its reference,
    so it is placed again this run. Returns None when Binance could not be asked (then nothing is changed)."""
    try:
        o = req("GET", "/fapi/v1/openOrders", symbol=sym); a = req("GET", "/fapi/v1/openAlgoOrders", symbol=sym)
    except IOError: return None
    if not isinstance(o, list) or not isinstance(a, list): return None
    if any("algoId" not in x for x in a) or any("orderId" not in x for x in o): return None
    have = {("o", str(x["orderId"])) for x in o} | {("a", str(x["algoId"])) for x in a}
    lost = []
    for k in ("stopRef", "tgtRef", "limRef"):
        r = p.get(k)
        if r and (r[0], str(r[1])) not in have: p.pop(k); lost.append(k)
    return lost

def _blitz_open(R): return list((((R.get("chal") or {}).get("blitz") or {}).get("acct") or {}).get("open") or [])
def _pid(p): return f"{p['coin']}|{int(p['t'])}"

CID_RE = re.compile(r"vx-([A-Z0-9]+)-(\d{9,11})")
ADOPT_MAX_AGE = 14 * H       # a Volvox position never lives past 12h (session cap) + its signal hour: anything older is not adopted

def _probe(sym, acc, amt, open_side, now):
    """without the order history: look up OUR entry order by its ID for every signal hour of the last ADOPT_MAX_AGE, and accept it only
    if the position is EXACTLY that order: same size (within one lot step) and the same average entry price (to 1e-6). A manual add, a
    partial change or a mix breaks the match, and then nothing is adopted (alarm). Returns a one-order 'history' or []."""
    coin = sym[:-4]; pos = next((x for x in acc.get("positions") or [] if x.get("symbol") == sym), {}) or {}
    try: entry_px = float(pos.get("entryPrice") or 0)
    except (TypeError, ValueError): entry_px = 0.0
    if not entry_px: return []
    step = (info(sym) or {}).get("step", 0.0)
    for k in range(0, ADOPT_MAX_AGE // H + 1):
        t = (int(now) // H - k) * H; cid = f"vx-{coin}-{t}"[:36]
        try: o = _lookup(sym, cid)
        except IOError: return []
        if not o or o.get("side", open_side) != open_side: continue
        q = float(o.get("executedQty") or 0); px = float(o.get("avgPrice") or 0)
        if abs(q - abs(amt)) <= max(step, 1e-12) * 0.5 and px and abs(px / entry_px - 1) <= 1e-6:
            return [dict(o, clientOrderId=cid, side=open_side, reduceOnly=False, closePosition=False, updateTime=o.get("updateTime") or t * 1000)]
        return []                                                # our newest entry, but the position is not exactly it: not adopted
    return []

def adopt(X, acc, held, now, stamp, srv=None, paper_open=None):
    """Dec 11 (owner: "ARB is open on my Binance account but is it in sync with Volvox?"): a position Volvox opened can lose its record
    (a run that crashed before saving, or an older saved state). BINANCE is the record: for every open position missing from X["pos"],
    the newest FILLED opening order on that coin and side must be one of ours (ID vx-COIN-hour) and cover the whole position; then the
    position is rebuilt from Binance's own orders (fill, size, stop, take-profit trigger, limit target) and managed as before, with its
    time limit from Blitz's session rule. A position NOT opened by Volvox (or mixed with one) is never touched: alarm only."""
    out = []
    for sym, amt in held.items():
        if sym in X["pos"]: continue
        sd = 1 if amt > 0 else -1; side = "LONG" if sd > 0 else "SHORT"; open_side = "BUY" if sd > 0 else "SELL"; close_side = "SELL" if sd > 0 else "BUY"
        try:
            oo = req("GET", "/fapi/v1/openOrders", symbol=sym); aa = req("GET", "/fapi/v1/openAlgoOrders", symbol=sym)
        except IOError: continue                                 # asked again next run
        try: orders = req("GET", "/fapi/v1/allOrders", symbol=sym, limit=100)
        except IOError: orders = _probe(sym, acc, amt, open_side, now)   # the server does not forward the order history (yet): exact-match proof
        if not all(isinstance(x, list) and all(isinstance(y, dict) for y in x) for x in (orders, oo, aa)): continue     # an odd answer: ask again next run
        opens = [o for o in orders if float(o.get("executedQty") or 0) > 0 and o.get("side") == open_side            # ANY order that opened something,
                 and str(o.get("reduceOnly")).lower() != "true" and str(o.get("closePosition")).lower() != "true"]       # whatever its status (review: a part fill)
        newest = max(opens, key=lambda o: int(o.get("updateTime") or o.get("time") or 0), default=None)
        m = CID_RE.fullmatch(str((newest or {}).get("clientOrderId") or ""))
        if not newest or not m or m.group(1) + "USDT" != sym or float(newest.get("executedQty") or 0) < abs(amt) * 0.999:
            msg = f"{sym} {side} {abs(amt):g} is open on Binance but was NOT opened by Volvox (or mixed with another order): left untouched, close it yourself if it is not yours"
            if X.get("alarm") != msg: X["alarm"] = msg; X["alarmAt"] = int(now)
            out.append({"foreign": sym}); continue
        cid = newest["clientOrderId"]; coin, t = m.group(1), int(m.group(2)); fill = float(newest.get("avgPrice") or 0) or None
        booked = {c.get("cid") for c in X.get("closed") or [] if c.get("cid")}
        if cid in booked or now - t > ADOPT_MAX_AGE or newest.get("status") not in ("FILLED",):
            msg = f"{sym} {side} {abs(amt):g} is open on Binance and could not be matched to a live Volvox trade (its last Volvox entry is booked, too old or not fully filled): left untouched, check it yourself"
            if X.get("alarm") != msg: X["alarm"] = msg; X["alarmAt"] = int(now)
            out.append({"foreign": sym}); continue
        mine = [(("o", x.get("orderId")), x) for x in oo or [] if x.get("side") == close_side] + [(("a", x.get("algoId")), x) for x in aa or [] if x.get("side") == close_side]
        def find(typ): return next(((list(r), x) for r, x in mine if (x.get("type") or x.get("orderType")) == typ), (None, None))
        sref, so = find("STOP_MARKET"); tref, to = find("TAKE_PROFIT_MARKET"); lref, lo = find("LIMIT")
        trig = lambda x: float(x.get("triggerPrice") or x.get("stopPrice") or 0) or None
        stop = trig(so) if so else None; tgt_at = trig(to) if to else None
        target = (float(lo.get("price") or 0) or None) if lo else (tgt_at / (1 + sd * BACKUP_GAP) if tgt_at else None)
        b = next((x for x in paper_open or [] if _pid(x) == f"{coin}|{t}"), None)    # Blitz still holds it: its stop / target are the truth (review I2)
        if b is not None: stop = stop or b.get("stop"); target = target or b.get("target")
        from .shorts import _session_cap
        mh = _session_cap(t)
        st = next((x for x in (srv or {}).get("timers") or [] if isinstance(x, dict) and x.get("cid") == cid), None)       # the server's own record
        try: st_at = int(st["at"]) // 1000 if st and st.get("at") else None
        except (TypeError, ValueError): st_at = None
        t_end = st_at if st_at and t + 4 * H <= st_at <= t + 12 * H else t + mh * H
        mh = (t_end - t) // H; lev = next((int(float(x.get("leverage") or 0)) for x in acc.get("positions") or [] if x.get("symbol") == sym), 0) or MAX_LEV
        p = {"pid": f"{coin}|{t}", "cid": cid, "coin": coin, "side": side, "qty": abs(amt), "fill": fill, "lev": lev,
             "margin": round((fill or 0) * abs(amt) / lev, 4), "stop": stop, "target": target, "maxHold": mh, "tEnd": t_end, "at": stamp,
             "t0ms": int(newest.get("updateTime") or newest.get("time") or now * 1000) - 1000, "adopted": f"{stamp}: re-adopted from Binance (its record had been lost)"}
        if sref: p["stopRef"] = sref
        if tref: p["tgtRef"] = tref; p["tgtAt"] = tgt_at
        if lref:
            p["limRef"] = lref; p["limCid"] = lo.get("clientOrderId")
            mm = re.search(r"-t(\d+)$", str(lo.get("clientOrderId") or "")); p["limN"] = int(mm.group(1)) if mm else 1
        elif tgt_at: p["limOff"] = "re-adopted without its limit target: the take-profit trigger closes it"; p["target"] = tgt_at
        if stop is None or p["target"] is None:                  # an own position must never stay without its stop and target
            p["error"] = "re-adopted without its stop or target on Binance: closed at once"; p["closing"] = True
        X["pos"][sym] = p; X["copied"] = (X.get("copied") or [])[-50:] + [p["pid"]]
        out.append({"readopted": sym, "side": side, "qty": abs(amt), "fill": fill, "stop": stop, "target": p["target"], "tEnd": p["tEnd"]})
    return out

def _resume_at():
    from .killswitch import resume_at; return resume_at()          # Dec 21: the one Resume button ('kill:resume'; the old 'real:resume' still counts)

def _account():
    acc = req("GET", "/fapi/v2/account")
    held = {p["symbol"]: float(p["positionAmt"]) for p in acc["positions"] if float(p["positionAmt"])}
    return acc, float(acc["totalWalletBalance"]), float(acc["availableBalance"]), held

def _limit(sym, side, px, tick, qty, step, cid):
    """the resting target: reduce-only, post-only (GTX: Binance refuses it rather than let it take, so it always pays the maker fee)"""
    o = req("POST", "/fapi/v1/order", symbol=sym, side=side, type="LIMIT", timeInForce="GTX", price=_px(px, tick), quantity=_fmt(qty, step),
            reduceOnly="true", newClientOrderId=cid)
    if o.get("status") in ("EXPIRED", "REJECTED", "CANCELED"): raise IOError(f"limit order refused by Binance ({o.get('status')}: the price was already at the target)")
    return ["o", o.get("orderId")]

def _lcid(p): return (p["cid"] + "-t" + str(int(p.get("limN") or 0)))[:36]    # each limit order gets a new ID (Binance never reuses one)

def needs(p):
    """the orders an open position must have on Binance: stop, take-profit trigger, and the limit target unless it is switched off"""
    return ("stopRef", "tgtRef") + (() if p.get("limOff") else ("limRef",))

def _protect(sym, p, I, qty=None):
    """place the stop (always first), the limit target and the take-profit trigger of an own position. A failed stop or take-profit
    marks it for closing at market; a failed limit order only switches the limit off (the take-profit trigger then sits at the target)."""
    close_side = "BUY" if p["side"] == "SHORT" else "SELL"; sd = 1 if p["side"] == "LONG" else -1; qty = qty or p["qty"]
    try:
        if not p.get("stopRef"): p["stopRef"] = _cond(sym, close_side, "STOP_MARKET", p["stop"], I["tick"], qty, I["step"])
        if not p.get("limOff") and not p.get("limRef"):
            p["limN"] = int(p.get("limN") or 0) + 1
            try: p["limRef"] = _limit(sym, close_side, p["target"], I["tick"], qty, I["step"], _lcid(p)); p["limCid"] = _lcid(p)
            except IOError as e:
                p["limOff"] = str(e)[:140]           # an existing backup trigger stays where it is (0.15% past): the stop is never touched for this
        if not p.get("tgtRef"):
            at = p["target"] if p.get("limOff") else p["target"] * (1 + sd * BACKUP_GAP)
            p["tgtRef"] = _cond(sym, close_side, "TAKE_PROFIT_MARKET", at, I["tick"], qty, I["step"]); p["tgtAt"] = at
        p.pop("error", None); return "protected" + ("" if p.get("limOff") else " (limit target)")
    except Exception as e:                                       # never hold a real trade without its stop: close it now
        p["error"] = "stop / target could not be placed: " + str(e)[:140]; p["closing"] = True
        return "unprotected -> closing"

def _book(X, sym, p, stamp, how, R=None, now=None, px=None):
    usd, pnl = _income(sym, p["t0ms"], parts=True); ex = float(px) if px else _exit_px(p, pnl)     # GitHub's own close: its fill price
    fired = ((timer() or {}).get("done") or {}).get(p.get("cid") or "") if p.get("timer") else None
    if how == "BINANCE" and fired and fired.get("result") == "closed":                 # the server closed it at the time limit, to the second
        how = f"time limit (server, at {time.strftime('%H:%M:%S', time.gmtime(int(fired['firedAt']) / 1000))} UTC, to the second)"
    if how == "BINANCE" and ex:                                  # Binance closed it: which order did it
        lim = None
        if p.get("limCid"):
            try: lim = _lookup(sym, p["limCid"])
            except IOError: lim = None
        lq = float((lim or {}).get("executedQty") or 0); sd = 1 if p["side"] == "LONG" else -1
        if lq >= 0.999 * p["qty"]: how = "target: limit order filled (maker fee)"
        else:                                                    # judge the part the limit did NOT close by its own price
            rest = p["qty"] - lq; rx = p["fill"] + (pnl - lq * (p["target"] - p["fill"]) * sd) / (rest * sd)
            how = ("target: take-profit trigger" if abs(rx - p["target"]) < abs(rx - p["stop"]) else "stop") + (f" (limit filled {lq:g} of {p['qty']:g} at the target first)" if lq > 0 else "")
    elif how == "BINANCE": how = "closed by Binance (stop or target)"
    sig = max(2, 4 - int(math.floor(math.log10(abs(ex))))) if ex else 0
    rec = {**{k: p.get(k) for k in ("coin", "side", "qty", "fill", "lev", "margin", "stop", "target", "at", "cid", "pid")}, "closedAt": stamp, "how": how, "usd": usd,
           "exit": round(ex, sig) if ex else None}
    X["closed"] = (X.get("closed") or [])[-200:] + [rec]; X["pos"].pop(sym, None)
    if p.get("timer"): timer({"cancel": p["cid"]})                 # its time limit must never fire on a later position
    out = {"close": sym, "how": how, "usd": usd}
    if R is not None and ex:
        t_close = (int(fired["firedAt"]) // 1000 if fired and fired.get("result") == "closed" else
                   (None if px else _income(sym, p["t0ms"], parts="time")) or int(now or time.time()))           # Binance's own close time
        try: out["sync"] = sync_paper(R, p, ex, how, t_close)
        except Exception as e: out["sync"] = {"error": str(e)[:120]}
    return out

def run(R, log=print, now=None):
    """one pass: adopt / protect / exit own positions, then at most one entry, then the account status.
    Returns {"actions": [...], "changed": bool}."""
    if not all(_keys()): return {"skipped": "no real keys (BINANCE_REAL_KEY / BINANCE_REAL_SECRET)"}
    now = int(now or time.time()); stamp = time.strftime("%Y-%m-%d %H:%M", time.gmtime(now))
    X = R.setdefault("real", {}); before = (X.get("error"), X.get("paused"))
    if X.get("mode") != MODE: X.update({"mode": MODE, "pos": X.get("pos") or {}, "closed": X.get("closed") or [], "log": X.get("log") or [], "skipped": X.get("skipped") or {}})
    done = []
    acc, wallet, avail, held = _account()
    if not X["pos"] and not held and wallet < MIN_FUNDED and not X.get("resumedAt") and (X.get("start") or 0) < MIN_FUNDED:
        for k in ("start", "startedAt", "paused", "pausedAt", "startMs", "transfers", "netDeposits", "transferArch", "transferCursor"): X.pop(k, None)     # an empty account is waiting for its money, not a loss
        X.update({"wallet": round(wallet, 4), "equity": round(wallet, 4), "at": stamp, "waiting": f"connected; waiting for money in the USD-M Futures wallet (now ${wallet:.2f})"})
        X.pop("error", None)
        return {"actions": [], "changed": before != (X.get("error"), X.get("paused"))}
    if X.pop("waiting", None) is not None: done.append({"funded": round(wallet, 4)})       # first sight of the money: saved and shown
    if X.get("start") is None:
        X["start"] = round(wallet, 4); X["startedAt"] = stamp; X["startMs"] = now * 1000; X["transfers"] = []; X["netDeposits"] = 0; X["transferArch"] = {}; X.pop("transferCursor", None)
    if req("GET", "/fapi/v1/positionSide/dual").get("dualSidePosition"):
        X["error"] = "the account is in Hedge mode: switch Binance Futures to One-way mode (Settings > Position mode)"; X["at"] = stamp
        return {"actions": [], "changed": before != (X.get("error"), X.get("paused"))}
    try: multi = req("GET", "/fapi/v1/multiAssetsMargin").get("multiAssetsMargin")
    except IOError: multi = None                               # the server may not allow this check yet: not a reason to stop
    if multi:
        X["error"] = "the account is in Multi-Assets mode: switch Binance Futures to Single-Asset mode (Settings > Asset mode)"; X["at"] = stamp
        return {"actions": [], "changed": before != (X.get("error"), X.get("paused"))}
    B = _blitz_open(R); live_ids = {_pid(p) for p in B}
    if X.get("alarm") and now - int(X.get("alarmAt") or 0) > 86400: X.pop("alarm", None); X.pop("alarmAt", None)     # an alarm is shown for a day
    if any(s not in X["pos"] for s in held):                   # Binance is the record (Dec 11); a failure here never stops the run
        try: done += adopt(X, acc, held, now, stamp, timer(), B)
        except Exception as e: done.append({"adoptFailed": str(e)[:160]})
    if X["pos"] or X.get("timersSeen"):                         # the server's own list decides whether a time limit is armed
        srv = timer(); done += check_timers(X, srv); X["timersSeen"] = bool(srv and srv.get("timers"))

    # 1) own positions: adopt a lost entry answer, keep them protected, exit with Blitz
    for sym, p in list(X["pos"].items()):
        amt = held.get(sym, 0.0); I = info(sym) or {"step": 0.001, "tick": 0.0001}
        if p.get("opening"):                                     # the entry's answer was lost: Binance's record decides
            o = _lookup(sym, p["cid"])
            if o and float(o.get("executedQty") or 0) > 0 and amt:
                p.pop("opening"); p["qty"] = abs(amt); p["fill"] = float(o.get("avgPrice") or 0) or None; done.append({"adopted": sym})
            elif o is None or o.get("status") in ("CANCELED", "EXPIRED", "REJECTED"):
                X["pos"].pop(sym); done.append({"entryNeverFilled": sym}); continue
            elif not amt: done.append(_book(X, sym, p, stamp, "BINANCE", R, now)); continue
            else: continue                                       # still unknown: look again next run
        if amt == 0:
            if not _posted(sym, p["t0ms"]) and int(p.get("waitN") or 0) < 3:     # Binance has not posted the result yet: book it next run
                p["waitN"] = int(p.get("waitN") or 0) + 1; cancel_all(sym); done.append({"waitingForResult": sym}); continue
            how = "LIQUIDATED by Binance" if _liquidated(sym, p["t0ms"]) else "BINANCE"
            cancel_all(sym); done.append(_book(X, sym, p, stamp, how, R, now)); continue
        b = next((x for x in B if _pid(x) == p["pid"]), None)
        mh = int((b or {}).get("maxHold") or p.get("maxHold") or 0)
        if not p.get("tEnd") and mh: p["tEnd"] = int(str(p["pid"]).split("|")[1]) + mh * H     # the second Blitz's paper exits at (end of its last hour)
        if p.get("tEnd") and now >= p["tEnd"] and not p.get("closing") and not p.get("timeUp"):
            if (p.get("timer") or {}).get("armed") and now < p["tEnd"] + TIMER_GRACE:
                done.append({"serverTimer": sym, "due": p["tEnd"]}); continue          # the server closes it at that exact second
            p["timeUp"] = True                                   # no timer on the server, or it missed: GitHub closes it now (fallback)
            if (p.get("timer") or {}).get("armed"): p["timerMissed"] = True
        if b is not None and not p.get("closing") and not p.get("timeUp") and (abs(b["stop"] - p["stop"]) > 1e-12 or abs(b["target"] - p["target"]) > 1e-12):
            if cancel_all(sym):                                  # Blitz moved its stop or target: the real orders follow
                p["stop"], p["target"] = b["stop"], b["target"]; [p.pop(k, None) for k in ("stopRef", "tgtRef", "limRef")]; done.append({"follow": sym, "stop": p["stop"], "target": p["target"]})
        if not p.get("fill") and p.get("cid"):                    # fill price still unknown (answer came early): read it once more
            try: p["fill"] = float((_lookup(sym, p["cid"]) or {}).get("avgPrice") or 0) or None
            except IOError: pass
        own = None                                               # the paper trade closed: was it an exit the real orders carry out themselves?
        if p["pid"] not in live_ids and p.get("stop") is not None and p.get("target") is not None:
            A_ = _paper(R) or {}; c_ = next((x for x in reversed(A_.get("closed") or []) if _pid(x) == p["pid"]), None)
            own = (c_ is not None and str(c_.get("how") or "").startswith(OWN_EXITS)             # an exit the real orders carry out themselves,
                   and abs(float(c_.get("stop") or 0) - float(p["stop"])) <= 1e-12 * max(1.0, abs(float(p["stop"])))      # and only if the real stop and target
                   and abs(float(c_.get("target") or 0) - float(p["target"])) <= 1e-12 * max(1.0, abs(float(p["target"]))))  # are the paper's final ones
        if p.get("adopted") and p["pid"] not in live_ids and not own: own = "adopted"          # no paper trade any more: its own orders + time limit
        if (p["pid"] in live_ids or own) and not p.get("closing") and not p.get("timeUp"):
            if own and own != "adopted" and not p.get("paperClosed"): p["paperClosed"] = True; done.append({"paperClosedFirst": sym, "note": "the real orders on Binance close it"})
            lost = _verify(sym, p) if (p.get("stopRef") and p.get("tgtRef")) else []    # the stop is checked on Binance even while the limit is being (re)placed
            if lost == ["limRef"] and abs(amt) < p["qty"] * 0.999:
                p["limOff"] = "the limit order filled in part; the rest closes at the take-profit trigger or the stop"; lost = []   # not a missing order
            if lost: done.append({"missingOnBinance": sym, "orders": lost})
            if all(p.get(k) for k in needs(p)):
                tm = p.get("timer") or {}
                if p.get("tEnd") and now < p["tEnd"] and not tm.get("armed"):
                    done.append({"timer": sym, "armed": _arm(sym, p, I)})                      # (re)hand the server its time limit
                continue                                             # open, protected (checked on Binance), Blitz still holds it
            done.append({"protect": sym, "result": _protect(sym, p, I, qty=min(abs(amt), p["qty"]))})
            if not p.get("closing"):
                if p.get("tEnd") and now < p["tEnd"]: done.append({"timer": sym, "armed": _arm(sym, p, I)})
                continue
        try: px = _market(sym, "BUY" if amt < 0 else "SELL", min(abs(amt), p["qty"]), I["step"], reduce=True)    # close FIRST, then cancel
        except IOError as e:
            p["error"] = "close failed, retried next run: " + str(e)[:140]; done.append({"closeFailed": sym}); continue
        how = ("closed at once (its stop could not be placed)" if p.get("closing") else
               (f"time limit ({mh}h; the server missed it, GitHub closed it)" if p.get("timerMissed") else f"time limit ({mh}h, same as Blitz; closed by GitHub)") if p.get("timeUp")
               else "closed with Blitz")
        cancel_all(sym); done.append(_book(X, sym, p, stamp, how, R, now, px=px))
    if done: acc, wallet, avail, held = _account()            # balances after the exits (the kill switch and the size use these)
    try: track_transfers(X, now)                              # deposits / withdrawals: bookkeeping only, can never stop the run
    except Exception: pass

    # 2) kill switch (floor fixed in code; a resume needs the owner's approval newer than the pause)
    floor, wout = kill_floor(X); X["killFloor"] = floor
    late = bool(X.get("transfersError")) and int(X.get("transfersFailN") or 0) <= 2 and wallet >= KILL_FLOOR     # a failed deposit check delays a NEW pause by at most 2 runs
    hold = not X.get("paused") and wallet < floor and not X["pos"] and late     # no new trade this run either way
    if hold: done.append({"pauseDeferred": "deposit check failed; no new trade, looked at again next run"})
    elif not X.get("paused") and wallet < floor and not X["pos"]:      # floor = half the money put in (a withdrawal lowers it by half; never below $1.50)
        X["paused"] = f"the account fell to ${wallet:.2f} (below ${floor:.2f}, half of the money you put in): no new trades until you press Resume"
        X["pausedAt"] = stamp; done.append({"paused": X["paused"]})
    if X.get("paused") and _resume_at() > (X.get("pausedAt") or "9"):
        X.pop("paused"); X["resumedAt"] = stamp; X["resumedAtMs"] = now * 1000; X["floor"] = round(wallet / 2, 4); done.append({"resumed": stamp})
        if X.get("transferArch"): X["transferArch"]["netR"] = X["transferArch"]["outR"] = 0

    # 3) entry: one at a time, and only on an account with NO open position at all
    if OWNER_PAUSE != (X.get("ownerPaused") or ""):               # shown on the page; saved once
        X["ownerPaused"] = OWNER_PAUSE; X["ownerPausedAt"] = stamp; done.append({"ownerPause": OWNER_PAUSE or "lifted"})
    for b in B:
        pid = _pid(b)
        if OWNER_PAUSE:
            if pid not in X["skipped"] and pid not in (X.get("copied") or []): X["skipped"][pid] = {"at": stamp, "coin": b["coin"], "side": b["side"], "why": OWNER_PAUSE}; done.append({"skip": b["coin"] + "USDT", "why": OWNER_PAUSE})
            continue
        if X.get("paused") or hold or X["pos"] or held or (pid in X["skipped"] and pid not in OWNER_FORCE) or pid in (X.get("copied") or []): continue
        sym = b["coin"] + "USDT"; sd = 1 if b["side"] == "LONG" else -1; why = None; I = info(sym); cid = _cid(pid)
        if not I or I.get("status") != "TRADING": why = "not tradable on Binance futures"
        elif now - (int(b["t"]) + H) > MAX_AGE and pid not in OWNER_FORCE: why = "Blitz opened it more than 2 hours ago: not chased"
        elif _lookup(sym, cid) is not None: X["copied"] = (X.get("copied") or [])[-50:] + [pid]; continue      # Binance already has it: never twice
        lev = min(int(b.get("lev") or MAX_LEV), MAX_LEV); budget = min(float((b.get("cfg") or {}).get("_budget") or MAX_BUDGET), MAX_BUDGET)
        if not why:
            px = float(req("GET", "/fapi/v1/premiumIndex", signed=False, symbol=sym)["markPrice"])
            if sd * (px - b["target"]) >= 0: why = "the price already reached Blitz's target"
            elif sd * (px - b["stop"]) <= 0: why = "the price already reached Blitz's stop"
            elif abs(px - b["stop"]) / px > min(LIQ_ROOM / (budget * lev), MAX_STOP): why = f"its stop is {abs(px - b['stop']) / px * 100:.1f}% away: too close to liquidation"
        if not why:
            qty, why = size(wallet, budget, lev, px, I)
            if not why and wallet * budget > avail * 0.98: why = f"not enough free margin (${avail:.2f})"
        if why:
            X["skipped"][pid] = {"at": stamp, "coin": b["coin"], "side": b["side"], "why": why}; done.append({"skip": sym, "why": why}); continue
        cancel_all(sym)                                          # leftovers of an earlier trade in this coin (close-only orders)
        try: req("POST", "/fapi/v1/marginType", symbol=sym, marginType="CROSSED")
        except IOError as e:
            if "-4046" not in str(e): raise                     # -4046 = it is already cross
        req("POST", "/fapi/v1/leverage", symbol=sym, leverage=lev)
        p = {"pid": pid, "cid": cid, "coin": b["coin"], "side": b["side"], "qty": qty, "fill": None, "lev": lev, "margin": round(wallet * budget, 4),
             "stop": b["stop"], "target": b["target"], "maxHold": b.get("maxHold"), "at": stamp,
             **({"tEnd": int(b["t"]) + int(b["maxHold"]) * H} if b.get("maxHold") else {}), "t0ms": int(time.time() * 1000) - 1000, "paperEntry": b.get("entry"), "opening": True}
        X["pos"][sym] = p; X["copied"] = (X.get("copied") or [])[-50:] + [pid]      # recorded BEFORE the order: a lost answer is adopted next run
        try: p["fill"] = _market(sym, "BUY" if sd > 0 else "SELL", qty, I["step"], cid=cid)
        except IOError as e:
            p["error"] = "entry answer lost, checked on Binance next run: " + str(e)[:120]; done.append({"open": sym, "unknown": True}); break
        p.pop("opening")
        if not p["fill"]:                                        # Binance's answer may come before the average price is known: read it from the order
            try: p["fill"] = float((_lookup(sym, cid) or {}).get("avgPrice") or 0) or None
            except IOError: pass
        r = _protect(sym, p, I); done.append({"open": sym, "side": b["side"], "qty": qty, "fill": p["fill"], "protect": r,
                                              **({"timer": _arm(sym, p, I)} if not p.get("closing") and p.get("tEnd") else {})})
        if p.get("closing"):
            try: _market(sym, "SELL" if sd > 0 else "BUY", qty, I["step"], reduce=True)
            except IOError as e: p["error"] += f"; close failed, retried next run: {str(e)[:100]}"; break
            cancel_all(sym); done.append(_book(X, sym, p, stamp, "closed at once (its stop could not be placed)", R, now))
        break

    for c in REAL_TOO_SMALL_CHECK:                              # keep the symbol minimums cached (read-only; Blitz's BTC rule reads them)
        if now - int((((X.get("symInfo") or {}).get(c)) or {}).get("t") or 0) > 86400: cache_sym(R, c, now)     # (no attempt within an hour of a failure)
    # 4) status for the dashboard
    try: acc, wallet, avail, held = _account()
    except IOError: pass
    unreal = sum(float(x.get("unrealizedProfit") or 0) for x in acc["positions"] if x["symbol"] in X["pos"])
    X.update({"wallet": round(wallet, 4), "equity": round(wallet + unreal, 4), "at": stamp,
              "unknown": sorted(s for s in held if s not in X["pos"]), "blitzOpen": sorted(_pid(p) for p in B)})
    if not any(p.get("error") for p in X["pos"].values()): X.pop("error", None)
    else: X["error"] = "; ".join(f"{s}: {p['error']}" for s, p in X["pos"].items() if p.get("error"))[:200]; X["errorAt"] = stamp
    X["skipped"] = dict(list(X["skipped"].items())[-40:])
    X["log"] = (X.get("log") or [])[-80:] + [{"at": stamp, **d} for d in done]
    if done: log(f"   REAL account (Blitz copy): {done}")
    return {"actions": done, "changed": bool(done) or before != (X.get("error"), X.get("paused"))}
