"""Dec 9: REAL Blitz copy. A fake Binance checks: sizing, skips, stop always placed (or closed at once), exits, kill switch, no touching
positions it did not open, nothing without keys."""
import time, pytest
from rm import realcopy as RC

H = 3600

class FakeBinance:
    def __init__(self, wallet=3.0, mark=0.0471, held=None, fail_stop=False, dual=False, lose_answer=False, one_closeall=False, fail_close=False, gtx_reject=False, pnl="0.20"):
        self.wallet = wallet; self.mark = mark; self.held = dict(held or {}); self.orders = []; self.calls = []; self.fail_stop = fail_stop; self.dual = dual
        self.lose_answer = lose_answer; self.one_closeall = one_closeall; self.fail_close = fail_close; self.by_cid = {}; self.gtx_reject = gtx_reject; self.pnl = pnl
    def __call__(self, method, path, signed=True, **p):
        self.calls.append((method, path, p))
        if path == "/fapi/v2/account":
            return {"totalWalletBalance": str(self.wallet), "availableBalance": str(self.wallet),
                    "positions": [{"symbol": s, "positionAmt": str(a), "unrealizedProfit": "0", "entryPrice": str(getattr(self, "entry", {}).get(s, self.mark))} for s, a in self.held.items()]}
        if path == "/fapi/v1/positionSide/dual": return {"dualSidePosition": self.dual}
        if path == "/fapi/v1/multiAssetsMargin": return {"multiAssetsMargin": getattr(self, "multi", False)}
        if path == "/fapi/v1/openOrders":
            live = [o for o in self.orders if o[0] in ("STOP_MARKET", "TAKE_PROFIT_MARKET", "LIMIT") and not o[1].get("_gone") and o[1].get("symbol", p.get("symbol")) == p.get("symbol", o[1].get("symbol"))]
            return [{"orderId": o[1]["_id"], "type": o[0], "side": o[1].get("side"), "stopPrice": o[1].get("stopPrice", "0"), "price": o[1].get("price", "0"),
                     "clientOrderId": o[1].get("newClientOrderId", ""), "reduceOnly": True} for o in live]
        if path == "/fapi/v1/allOrders" and getattr(self, "no_history", False): raise IOError("HTTP 400 /fapi/v1/allOrders: {'msg': 'path not allowed'}")
        if path == "/fapi/v1/allOrders":
            return [dict(o, clientOrderId=c) for c, o in self.by_cid.items() if o.get("symbol") == p["symbol"]] + list(getattr(self, "foreign", []))
        if path == "/fapi/v1/openAlgoOrders": return []
        if path == "/fapi/v1/exchangeInfo":
            return {"symbols": [{"symbol": "HBARUSDT", "status": "TRADING", "filters": [{"filterType": "LOT_SIZE", "stepSize": "1", "minQty": "1"}, {"filterType": "PRICE_FILTER", "tickSize": "0.00001"}, {"filterType": "MIN_NOTIONAL", "notional": "5"}]},
                                {"symbol": "BTCUSDT", "status": "TRADING", "filters": [{"filterType": "LOT_SIZE", "stepSize": "0.001", "minQty": "0.001"}, {"filterType": "PRICE_FILTER", "tickSize": "0.1"}, {"filterType": "MIN_NOTIONAL", "notional": "100"}]}]}
        if path == "/fapi/v1/premiumIndex": return {"markPrice": str(self.mark)}
        if path in ("/fapi/v1/marginType", "/fapi/v1/leverage"): return {}
        if path == "/fapi/v1/order" and method == "GET":
            o = self.by_cid.get(p["origClientOrderId"])
            if not o: raise IOError("HTTP 400 /fapi/v1/order: {'code': -2013, 'msg': 'Order does not exist.'}")
            return o
        if path == "/fapi/v1/order" and p.get("type") == "MARKET":
            if p.get("reduceOnly") and self.fail_close: raise IOError("HTTP 503 /fapi/v1/order: busy")
            q = float(p["quantity"]) * (1 if p["side"] == "BUY" else -1); s = p["symbol"]
            if p.get("newClientOrderId"): self.by_cid[p["newClientOrderId"]] = {"status": "FILLED", "executedQty": p["quantity"], "avgPrice": str(self.mark), "symbol": s,
                                                                         "side": p["side"], "reduceOnly": bool(p.get("reduceOnly")), "updateTime": int(time.time() * 1000) + len(self.orders)}
            self.held[s] = round(self.held.get(s, 0) + q, 8)
            if self.held[s] == 0: self.held.pop(s)
            self.orders.append(("MARKET", p))
            if self.lose_answer and not p.get("reduceOnly"): self.lose_answer = False; raise IOError("HTTP 502 /fapi/v1/order: timeout")
            return {"avgPrice": str(self.mark), "orderId": 1}
        if path == "/fapi/v1/order" and p.get("type") == "LIMIT":
            assert p["reduceOnly"] == "true" and p["timeInForce"] == "GTX"
            if self.gtx_reject: raise IOError("HTTP 400 /fapi/v1/order: {'code': -5022, 'msg': 'Post Only order will be rejected'}")
            p = dict(p); p["_id"] = len(self.orders) + 100; self.orders.append(("LIMIT", p))
            self.by_cid[p["newClientOrderId"]] = {"status": "NEW", "executedQty": "0", "orderId": p["_id"]}; return {"orderId": p["_id"], "status": "NEW"}
        if path == "/fapi/v1/order":
            if self.fail_stop: raise IOError("HTTP 400 /fapi/v1/order: boom")
            if self.one_closeall and p.get("closePosition") and any(o[1].get("closePosition") for o in self.orders if o[0] != "MARKET" and o[0] != "CANCEL"):
                raise IOError("HTTP 400 /fapi/v1/order: {'code': -4130, 'msg': 'An open stop or take profit order with GTE and closePosition in the direction is existing.'}")
            p = dict(p); p["_id"] = len(self.orders) + 100; self.orders.append((p["type"], p)); return {"orderId": p["_id"]}
        if path == "/fapi/v1/income": return [{"incomeType": "REALIZED_PNL", "income": self.pnl, **({"time": self.ptime} if getattr(self, "ptime", None) else {})}, {"incomeType": "COMMISSION", "income": "-0.01"}]
        if path in ("/fapi/v1/allOpenOrders", "/fapi/v1/algoOpenOrders"):
            for o in self.orders:
                if o[0] in ("STOP_MARKET", "TAKE_PROFIT_MARKET", "LIMIT"): o[1]["_gone"] = True
            self.orders.append(("CANCEL", p)); return {}
        raise AssertionError(path)

def blitz(t, coin="HBAR", side="SHORT", entry=0.0471, stop=0.0487, target=0.04657):
    return {"chal": {"blitz": {"acct": {"open": [{"coin": coin, "side": side, "t": t, "entry": entry, "stop": stop, "target": target, "lev": 20, "maxHold": 5, "cfg": {"_budget": 0.3}}]}}}}

class FakeTimer:
    """the own server's /real/timer"""
    def __init__(self, armed=True): self.armed = armed; self.timers = {}; self.done = {}; self.cancels = []; self.down = False
    def __call__(self, body=None):
        if self.down: return None
        if body is None: return {"armed": self.armed, "timers": list(self.timers.values()), "done": self.done}
        if body.get("cancel"): self.cancels.append(body["cancel"]); self.timers.pop(body["cancel"], None); return {"ok": True}
        self.timers[body["cid"]] = dict(body); return {"ok": True, "armed": self.armed}
    def fire(self, fb, cid, px_ms):
        t = self.timers.pop(cid); fb.held.pop(t["symbol"], None); self.done[cid] = {"result": "closed", "firedAt": px_ms, "at": t["at"]}

@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("BINANCE_REAL_KEY", "k"); monkeypatch.setenv("BINANCE_REAL_SECRET", "s"); RC._INFO.clear()
    monkeypatch.setattr(RC, "OWNER_PAUSE", "")                       # Dec 30: the owner's pause is on in the shipped code (rm/test_owner_pause.py); these tests check the machine behind it
    def use(fb): monkeypatch.setattr(RC, "req", fb); return fb
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=False))         # default: the server holds no Binance key (old behaviour)
    yield use
    RC._INFO.clear()

def test_nothing_without_keys(monkeypatch):
    monkeypatch.delenv("BINANCE_REAL_KEY", raising=False); R = blitz(0)
    assert "skipped" in RC.run(R) and "real" not in R

def test_copies_blitz_entry_with_its_size_stop_and_target(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H - 600)
    out = RC.run(R, log=lambda *a: None, now=now)
    p = R["real"]["pos"]["HBARUSDT"]
    assert p["qty"] == 382 and p["lev"] == 20 and abs(p["margin"] - 0.9) < 1e-9          # 3 x 30% x 20 = $18 -> 382 HBAR at 0.0471
    ords = [o for o in fb.orders if o[0] != "CANCEL"]; kinds = [o[0] for o in ords]; assert kinds == ["MARKET", "STOP_MARKET", "LIMIT", "TAKE_PROFIT_MARKET"]
    assert ords[0][1]["side"] == "SELL" and ords[0][1]["newClientOrderId"] == f"vx-HBAR-{now - H - 600}" and ords[1][1]["closePosition"] == "true" and ords[1][1]["side"] == "BUY"
    assert float(ords[1][1]["stopPrice"]) > 0.0471 > float(ords[2][1]["price"]) > float(ords[3][1]["stopPrice"])   # short: stop above; limit at target; backup past it
    assert ("POST", "/fapi/v1/marginType", {"symbol": "HBARUSDT", "marginType": "CROSSED"}) in [(m, pth, {k: v for k, v in pp.items() if k in ("symbol", "marginType")}) for m, pth, pp in fb.calls if pth == "/fapi/v1/marginType"]
    assert out["actions"][0]["open"] == "HBARUSDT"
    RC.run(R, log=lambda *a: None, now=now + 300)                                          # idempotent: no second entry
    assert [o[0] for o in fb.orders].count("MARKET") == 1

def test_skips_too_small_old_and_past_target(env):
    now = 1_800_000_000
    fb = env(FakeBinance(mark=90000.0)); R = blitz(now - H, coin="BTC", entry=90000, stop=93000, target=89000)
    RC.run(R, log=lambda *a: None, now=now); assert not R["real"]["pos"] and "too small" in list(R["real"]["skipped"].values())[0]["why"]
    RC._INFO.clear(); fb = env(FakeBinance()); R = blitz(now - 4 * H)
    RC.run(R, log=lambda *a: None, now=now); assert not R["real"]["pos"] and "2 hours" in list(R["real"]["skipped"].values())[0]["why"]
    RC._INFO.clear(); fb = env(FakeBinance(mark=0.0465)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); assert not R["real"]["pos"] and "target" in list(R["real"]["skipped"].values())[0]["why"]
    assert not [o for o in fb.orders if o[0] == "MARKET"]

def test_stop_failure_closes_at_once(env):
    now = 1_800_000_000; fb = env(FakeBinance(fail_stop=True)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    assert "HBARUSDT" not in fb.held                                                       # never held without its stop
    assert R["real"]["pos"] == {} or R["real"]["pos"]["HBARUSDT"].get("error")

def test_exit_when_binance_closed_it_and_when_blitz_ends(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    fb.held.pop("HBARUSDT")                                                                # Binance hit the target
    RC.run(R, log=lambda *a: None, now=now + 300)
    c = R["real"]["closed"][-1]; assert "target" in c["how"] and c["usd"] == 0.19 and not R["real"]["pos"]
    R2 = blitz(now - H, coin="HBAR"); R2["real"] = {}; RC._INFO.clear(); fb = env(FakeBinance()); RC.run(R2, log=lambda *a: None, now=now)
    R2["chal"]["blitz"]["acct"]["open"] = []                                               # Blitz's paper trade ended (time limit)
    RC.run(R2, log=lambda *a: None, now=now + 300)
    assert "HBARUSDT" not in fb.held and "closed with Blitz" in R2["real"]["closed"][-1]["how"]

def test_never_touches_positions_it_did_not_open(env):
    now = 1_800_000_000; fb = env(FakeBinance(held={"HBARUSDT": -100.0})); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    assert fb.held == {"HBARUSDT": -100.0} and not fb.orders and R["real"]["unknown"] == ["HBARUSDT"]

def test_kill_switch_at_half(env):
    now = 1_800_000_000; fb = env(FakeBinance(wallet=3.0)); R = {"chal": {"blitz": {"acct": {"open": []}}}}
    RC.run(R, log=lambda *a: None, now=now)
    fb.wallet = 1.4; R["chal"] = blitz(now + H)["chal"]
    RC.run(R, log=lambda *a: None, now=now + 2 * H)
    assert R["real"]["paused"] and not R["real"]["pos"] and not [o for o in fb.orders if o[0] == "MARKET"]

def test_hedge_mode_refused(env):
    now = 1_800_000_000; fb = env(FakeBinance(dual=True)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); assert "One-way" in R["real"]["error"] and not fb.orders

def test_lost_entry_answer_is_adopted_and_protected(env):
    now = 1_800_000_000; fb = env(FakeBinance(lose_answer=True)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    assert fb.held == {"HBARUSDT": -382.0} and R["real"]["pos"]["HBARUSDT"].get("opening")           # filled, answer lost
    RC.run(R, log=lambda *a: None, now=now + 300)
    p = R["real"]["pos"]["HBARUSDT"]; assert not p.get("opening") and p["stopRef"] and p["tgtRef"]
    assert [o[0] for o in fb.orders].count("MARKET") == 1                                              # never a second entry

def test_never_copied_twice_even_if_memory_is_lost(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); fb.held.clear()                                          # opened, then stopped out
    R.pop("real")                                                                                      # memory lost
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert [o[0] for o in fb.orders].count("MARKET") == 1                                              # Binance's order ID says: already copied

def test_one_closeall_per_direction_falls_back_to_sized_target(env):
    now = 1_800_000_000; fb = env(FakeBinance(one_closeall=True)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    p = R["real"]["pos"]["HBARUSDT"]; assert p["stopRef"] and p["tgtRef"]
    tp = [o for o in fb.orders if o[0] == "TAKE_PROFIT_MARKET"][0][1]; assert tp["reduceOnly"] == "true" and tp["quantity"] == "382"

def test_failed_close_is_retried_and_position_stays_tracked(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); fb.fail_close = True; n0 = len(fb.orders)
    R["chal"]["blitz"]["acct"]["open"] = []                                                            # Blitz ended
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert "HBARUSDT" in R["real"]["pos"] and "close failed" in R["real"]["error"]
    assert not any(o[0] == "CANCEL" for o in fb.orders[n0:])                                              # stop and target kept while still open
    fb.fail_close = False; RC.run(R, log=lambda *a: None, now=now + 600)
    assert "HBARUSDT" not in fb.held and not R["real"]["pos"] and "error" not in R["real"]

def test_stop_beyond_liquidation_is_skipped(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H, stop=0.0471 * 1.15)              # 15% stop: cross liquidation (~16.7%) is too close
    RC._INFO.clear(); ok = env(FakeBinance()); R2 = blitz(now - H, stop=0.0471 * 1.045)                 # 4.5% stop: fine with cross (was skipped with isolated)
    RC.run(R2, log=lambda *a: None, now=now); assert "HBARUSDT" in R2["real"]["pos"]
    RC._INFO.clear(); fb = env(FakeBinance())
    RC.run(R, log=lambda *a: None, now=now)
    assert not R["real"]["pos"] and "liquidation" in list(R["real"]["skipped"].values())[0]["why"]

def test_caps_hold_even_if_blitz_asks_for_more(env):
    now = 1_800_000_000; fb = env(FakeBinance(wallet=10.0)); R = blitz(now - H)
    R["chal"]["blitz"]["acct"]["open"][0].update({"lev": 50, "cfg": {"_budget": 1.0}})
    RC.run(R, log=lambda *a: None, now=now)
    p = R["real"]["pos"]["HBARUSDT"]; assert p["lev"] == 20 and abs(p["margin"] - 3.0) < 1e-9

def test_kill_switch_uses_balance_after_exits_and_survives_memory_loss(env):
    now = 1_800_000_000; fb = env(FakeBinance(wallet=1.7)); R = blitz(now - H)
    R["real"] = {"mode": RC.MODE, "pos": {}, "closed": [], "log": [], "skipped": {}, "start": 3.0}
    fb.wallet = 1.4; RC.run(R, log=lambda *a: None, now=now)
    assert R["real"]["paused"] and not [o for o in fb.orders if o[0] == "MARKET"]
    R.pop("real"); RC.run(R, log=lambda *a: None, now=now + 300)                                       # memory lost: the floor is in the code
    assert R["real"]["paused"] and not [o for o in fb.orders if o[0] == "MARKET"]

def test_empty_account_waits_for_money(env):
    now = 1_800_000_000; fb = env(FakeBinance(wallet=0.0)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    assert "waiting" in R["real"] and "start" not in R["real"] and not R["real"].get("paused") and not fb.orders
    fb.wallet = 3.0; RC.run(R, log=lambda *a: None, now=now + 300)
    assert R["real"]["start"] == 3.0 and "waiting" not in R["real"] and "HBARUSDT" in R["real"]["pos"]

def test_kill_floor_is_half_of_a_bigger_start(env):
    now = 1_800_000_000; fb = env(FakeBinance(wallet=6.12)); R = {"chal": {"blitz": {"acct": {"open": []}}}}
    RC.run(R, log=lambda *a: None, now=now); assert R["real"]["start"] == 6.12 and not R["real"].get("paused")
    fb.wallet = 3.0; RC.run(R, log=lambda *a: None, now=now + 300)
    assert R["real"]["paused"] and "3.06" in R["real"]["paused"]

def test_a_stop_missing_on_binance_is_placed_again(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    [o for o in fb.orders if o[0] == "STOP_MARKET"][0][1]["_gone"] = True                           # someone cancelled the stop in the app
    out = RC.run(R, log=lambda *a: None, now=now + 300)
    assert any("missingOnBinance" in a for a in out["actions"]) and len([o for o in fb.orders if o[0] == "STOP_MARKET"]) == 2
    RC.run(R, log=lambda *a: None, now=now + 600)
    assert len([o for o in fb.orders if o[0] == "STOP_MARKET"]) == 2                                   # protected again: nothing more placed

def test_multi_assets_mode_refused(env):
    now = 1_800_000_000; fb = env(FakeBinance()); fb.multi = True; R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); assert "Multi-Assets" in R["real"]["error"] and not fb.orders

def test_owner_forced_trade_ignores_only_the_age_rule(env):
    now = 1796803200 + 5 * H; fb = env(FakeBinance()); R = blitz(1796803200)
    R["real"] = {"mode": RC.MODE, "pos": {}, "closed": [], "log": [], "skipped": {"HBAR|1796803200": {"why": "old"}}, "start": 3.0}
    RC.run(R, log=lambda *a: None, now=now); assert "HBARUSDT" in R["real"]["pos"]
    RC._INFO.clear(); fb = env(FakeBinance(mark=0.0465)); R = blitz(1796803200)                         # past its target: still refused
    RC.run(R, log=lambda *a: None, now=now); assert not R["real"]["pos"]

def test_time_limit_closes_on_time_not_at_the_next_hourly_run(env):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60)
    RC.run(R, log=lambda *a: None, now=t + 5 * H - 60); assert "HBARUSDT" in fb.held                  # one minute before the limit: still open
    RC.run(R, log=lambda *a: None, now=t + 5 * H + 120)                                                 # Blitz has not booked it yet, the real one closes now
    assert "HBARUSDT" not in fb.held and "time limit" in R["real"]["closed"][-1]["how"]

def test_real_orders_follow_a_moved_stop(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    R["chal"]["blitz"]["acct"]["open"][0]["stop"] = 0.0480
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert R["real"]["pos"]["HBARUSDT"]["stop"] == 0.0480 and float([o for o in fb.orders if o[0] == "STOP_MARKET"][-1][1]["stopPrice"]) == 0.048


# ---- Dec 9 evening: the target as a resting LIMIT order (maker fee, exact price) + backup trigger; exit price shown
def _o(fb, kind): return [o[1] for o in fb.orders if o[0] == kind]

def test_limit_target_at_the_exact_price_and_backup_just_past_it(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    out = RC.run(R, log=lambda *a: None, now=now)
    lim = _o(fb, "LIMIT")[0]; tp = _o(fb, "TAKE_PROFIT_MARKET")[0]
    assert lim["price"] == "0.04657" and lim["side"] == "BUY" and lim["quantity"] == "382" and lim["newClientOrderId"].endswith("-t1")
    assert abs(float(tp["stopPrice"]) - 0.04657 * (1 - RC.BACKUP_GAP)) < 1e-5 and float(tp["stopPrice"]) < 0.04657
    assert "limit target" in out["actions"][0]["protect"]
    RC.run(R, log=lambda *a: None, now=now + 300); assert len(_o(fb, "LIMIT")) == 1                      # checked on Binance, nothing re-placed

def test_long_backup_sits_above_the_target(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H, side="LONG", stop=0.0455, target=0.0485)
    RC.run(R, log=lambda *a: None, now=now)
    assert _o(fb, "LIMIT")[0]["side"] == "SELL" and float(_o(fb, "TAKE_PROFIT_MARKET")[0]["stopPrice"]) > 0.0485

def test_refused_limit_falls_back_to_trigger_at_the_target_and_keeps_the_trade(env):
    now = 1_800_000_000; fb = env(FakeBinance(gtx_reject=True)); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    p = R["real"]["pos"]["HBARUSDT"]; assert "HBARUSDT" in fb.held and p["limOff"] and not p.get("closing") and not p.get("error")
    assert _o(fb, "TAKE_PROFIT_MARKET")[0]["stopPrice"] == "0.04657"
    RC.run(R, log=lambda *a: None, now=now + 300); assert len(_o(fb, "TAKE_PROFIT_MARKET")) == 1          # not retried every run

def test_stop_is_placed_before_the_limit(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    kinds = [o[0] for o in fb.orders if o[0] != "CANCEL"]; assert kinds.index("STOP_MARKET") < kinds.index("LIMIT")

def test_limit_fill_is_booked_as_target_with_its_exit_price(env):
    now = 1_800_000_000; fb = env(FakeBinance(pnl=str(round((0.0471 - 0.04657) * 382, 6)))); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now)
    cid = R["real"]["pos"]["HBARUSDT"]["limCid"]; fb.by_cid[cid].update({"status": "FILLED", "executedQty": "382"}); fb.held.pop("HBARUSDT")
    RC.run(R, log=lambda *a: None, now=now + 300)
    c = R["real"]["closed"][-1]; assert c["how"] == "target: limit order filled (maker fee)" and abs(c["exit"] - 0.04657) < 1e-8

def test_stop_exit_is_named_and_priced(env):
    now = 1_800_000_000; fb = env(FakeBinance(pnl=str(round((0.0471 - 0.0487) * 382, 6)))); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); fb.held.pop("HBARUSDT")
    RC.run(R, log=lambda *a: None, now=now + 300)
    c = R["real"]["closed"][-1]; assert c["how"] == "stop" and abs(c["exit"] - 0.0487) < 1e-8

def test_market_close_shows_a_price_not_None(env):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance(pnl="-0.10")); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); fb.mark = 0.0480                 # the price rose against the short
    RC.run(R, log=lambda *a: None, now=t + 5 * H + 120)
    c = R["real"]["closed"][-1]; assert "None" not in c["how"] and c["exit"] == 0.048        # GitHub's own close: its actual fill price

def test_lost_limit_is_placed_again_with_a_new_id(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); _o(fb, "LIMIT")[0]["_gone"] = True                          # cancelled in the app
    out = RC.run(R, log=lambda *a: None, now=now + 300)
    L = _o(fb, "LIMIT"); assert len(L) == 2 and L[0]["newClientOrderId"] != L[1]["newClientOrderId"] and any("missingOnBinance" in a for a in out["actions"])
    assert len(_o(fb, "STOP_MARKET")) == 1                                                                 # the stop was left alone

def test_part_filled_limit_is_not_replaced(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); _o(fb, "LIMIT")[0]["_gone"] = True; fb.held["HBARUSDT"] = -200.0
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert len(_o(fb, "LIMIT")) == 1 and "part" in R["real"]["pos"]["HBARUSDT"]["limOff"]

def test_moved_target_moves_the_limit(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H)
    RC.run(R, log=lambda *a: None, now=now); R["chal"]["blitz"]["acct"]["open"][0]["target"] = 0.0460
    RC.run(R, log=lambda *a: None, now=now + 300)
    L = [o for o in _o(fb, "LIMIT") if not o.get("_gone")]; assert len(L) == 1 and L[0]["price"] == "0.04600"
    assert len([o for o in _o(fb, "STOP_MARKET") if not o.get("_gone")]) == 1


# ---- review findings (Dec 9): stop after a part-filled limit is named stop; result waits for Binance's P&L; stop checked while the limit is re-placed
def test_part_limit_then_stop_is_named_stop(env):
    now = 1_800_000_000; lq = 229; pnl = lq * (0.0471 - 0.04657) + (382 - lq) * (0.0471 - 0.0487)
    fb = env(FakeBinance(pnl=str(round(pnl, 6)))); R = blitz(now - H); RC.run(R, log=lambda *a: None, now=now)
    fb.by_cid[R["real"]["pos"]["HBARUSDT"]["limCid"]].update({"executedQty": str(lq)}); fb.held.pop("HBARUSDT")
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert R["real"]["closed"][-1]["how"].startswith("stop (limit filled 229")

def test_result_waits_until_binance_posts_it(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H); RC.run(R, log=lambda *a: None, now=now)
    orig = fb.__call__
    def no_pnl(method, path, signed=True, **p):
        if path == "/fapi/v1/income": return [{"incomeType": "COMMISSION", "income": "-0.01"}]
        return orig(method, path, signed, **p)
    env(no_pnl); fb.held.pop("HBARUSDT")
    out = RC.run(R, log=lambda *a: None, now=now + 300)
    assert any("waitingForResult" in a for a in out["actions"]) and "HBARUSDT" in R["real"]["pos"]
    env(fb); fb.pnl = "0.20"; RC.run(R, log=lambda *a: None, now=now + 600)
    assert not R["real"]["pos"] and R["real"]["closed"][-1]["usd"] == 0.19

def test_old_position_gets_a_limit_and_its_stop_is_still_checked(env):
    now = 1_800_000_000; fb = env(FakeBinance()); R = blitz(now - H); RC.run(R, log=lambda *a: None, now=now)
    p = R["real"]["pos"]["HBARUSDT"]; [p.pop(k) for k in ("limRef", "limCid", "limN")]          # opened by the old code: no limit
    [o for o in fb.orders if o[0] == "STOP_MARKET"][0][1]["_gone"] = True                       # and its stop vanished
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert len(_o(fb, "STOP_MARKET")) == 2 and R["real"]["pos"]["HBARUSDT"].get("limRef")


# ---- owner, Dec 10: "in sync to the second", "nothing outside our control"
def _rich(t, **kw):
    """a Blitz paper trade as the referee keeps it"""
    p = {"coin": "HBAR", "side": "SHORT", "sd": -1, "t": t, "entry": 0.0471, "stop": 0.0487, "target": 0.04657, "lev": 20, "maxHold": 5, "cfg": {"_budget": 0.3},
         "units": [[0.0471, 600.0]], "realized": 0.0, "margin": 30.0, "half": False, "fullExit": True, "best": 0.0471, "added": False}
    p.update(kw); return p

def _R(t, **kw):
    return {"chal": {"blitz": {"acct": {"open": [_rich(t, **kw)], "closed": [], "cash": 1000.0, "equity": 1000.0, "curve": []}}}}

def test_entry_hands_the_server_the_exact_time_limit(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    out = RC.run(R, log=lambda *a: None, now=t + H + 60)
    p = R["real"]["pos"]["HBARUSDT"]; tm = T.timers[p["cid"]]
    assert p["tEnd"] == t + 5 * H and tm["at"] == (t + 5 * H) * 1000 and tm["side"] == "SHORT" and tm["symbol"] == "HBARUSDT" and tm["qty"] == p["qty"]
    assert p["timer"]["armed"] and out["actions"][0]["timer"] is True

def test_server_closes_at_the_second_and_github_does_not_race_it(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance(pnl="0.30")); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); cid = R["real"]["pos"]["HBARUSDT"]["cid"]; n0 = len(fb.orders)
    out = RC.run(R, log=lambda *a: None, now=t + 5 * H + 30)                     # time is up, the server has not answered yet
    assert any("serverTimer" in a for a in out["actions"]) and len(fb.orders) == n0 and "HBARUSDT" in R["real"]["pos"]
    T.fire(fb, cid, (t + 5 * H) * 1000 + 180)
    RC.run(R, log=lambda *a: None, now=t + 5 * H + 300)
    c = R["real"]["closed"][-1]; assert "server" in c["how"] and "to the second" in c["how"] and not any(o[0] == "MARKET" and o[1].get("reduceOnly") for o in fb.orders)

def test_server_missed_github_closes_after_the_grace(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60)
    RC.run(R, log=lambda *a: None, now=t + 5 * H + RC.TIMER_GRACE + 1)
    assert not R["real"]["pos"] and "server missed it" in R["real"]["closed"][-1]["how"]

def test_without_a_server_key_github_closes_at_once(env):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); RC.run(R, log=lambda *a: None, now=t + 5 * H + 5)
    assert not R["real"]["pos"] and "closed by GitHub" in R["real"]["closed"][-1]["how"]

def test_paper_target_first_does_not_force_the_real_trade_out(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); n0 = len(fb.orders)
    A = R["chal"]["blitz"]["acct"]; b = A["open"].pop(); A["closed"] = [{**b, "how": "target +1.1% (full exit, to the minute)", "usd": 5.0}]
    out = RC.run(R, log=lambda *a: None, now=t + H + 400)
    assert "HBARUSDT" in R["real"]["pos"] and len(fb.orders) == n0 and any("paperClosedFirst" in a for a in out["actions"])

def test_paper_closed_for_another_reason_closes_the_real_trade(env):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t); RC.run(R, log=lambda *a: None, now=t + H + 60)
    A = R["chal"]["blitz"]["acct"]; b = A["open"].pop(); A["closed"] = [{**b, "how": "evidence: move fading", "usd": 1.0}]
    RC.run(R, log=lambda *a: None, now=t + H + 400)
    assert not R["real"]["pos"] and R["real"]["closed"][-1]["how"] == "closed with Blitz"

def test_lost_paper_record_closes_the_real_trade(env):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t); RC.run(R, log=lambda *a: None, now=t + H + 60)
    R["chal"]["blitz"]["acct"]["open"] = []                                       # neither open nor closed: we lost track -> out
    RC.run(R, log=lambda *a: None, now=t + H + 400); assert not R["real"]["pos"]

def test_booking_cancels_the_timer(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); cid = R["real"]["pos"]["HBARUSDT"]["cid"]; fb.held.pop("HBARUSDT")   # its stop filled on Binance
    RC.run(R, log=lambda *a: None, now=t + 2 * H); assert cid in T.cancels and cid not in T.timers

def test_old_position_gets_its_time_limit_from_its_id(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); p = R["real"]["pos"]["HBARUSDT"]; [p.pop(k) for k in ("tEnd", "timer")]; T.timers.clear()
    RC.run(R, log=lambda *a: None, now=t + H + 400); assert p["tEnd"] == t + 5 * H and p["cid"] in T.timers

def test_paper_takes_the_real_fill_and_exit_when_still_open(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H
    fb = env(FakeBinance(pnl=str(round((0.0471 - 0.0466) * 382, 6)))); R = _R(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); fb.held.pop("HBARUSDT")
    out = RC.run(R, log=lambda *a: None, now=t + 2 * H)
    A = R["chal"]["blitz"]["acct"]; c = A["closed"][-1]; real = R["real"]["closed"][-1]
    assert not A["open"] and c["entry"] == real["fill"] and abs(c["exit"] - real["exit"]) < 1e-6 and c["how"].endswith("(real account)") and c["exitT"] == t + 2 * H
    assert any((a.get("sync") or {}).get("paper") == "closed at the real exit" for a in out["actions"])

def test_paper_closed_first_is_rebooked_at_the_real_prices_once(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H
    fb = env(FakeBinance(pnl=str(round((0.0471 - 0.0480) * 382, 6)))); R = _R(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60)
    A = R["chal"]["blitz"]["acct"]; b = A["open"].pop()
    A["closed"] = [{**b, "how": "target +1.1% (full exit, to the minute)", "exit": 0.04657, "usd": 5.0, "notional": 600.0}]; A["cash"] = 1005.0
    RC.run(R, log=lambda *a: None, now=t + H + 400); fb.held.pop("HBARUSDT")        # paper booked the target; the real limit never filled
    RC.run(R, log=lambda *a: None, now=t + 3 * H)
    c = A["closed"][-1]; ex = R["real"]["closed"][-1]["exit"]; fill = R["real"]["closed"][-1]["fill"]
    new = round(600 * -1 * (ex / fill - 1) - 600 * (0.0005 + 0.0005), 2)       # Dec 14: a mirrored trade pays Binance's commissions only (taker in, taker out)
    assert c["realSynced"] and c["paper"]["usd"] == 5.0 and c["usd"] == new and A["cash"] == round(1005.0 + new - 5.0, 2) and new < 0
    cash = A["cash"]; RC.sync_paper(R, {**R["real"]["closed"][-1], "pid": "HBAR|%d" % t}, ex, "x", t); assert A["cash"] == cash     # never twice


# ---- review (Dec 10) of the sync change
def test_paper_exit_with_a_moved_stop_is_not_trusted_to_the_old_real_stop(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60)
    A = R["chal"]["blitz"]["acct"]; b = A["open"].pop(); A["closed"] = [{**b, "stop": 0.0472, "how": "stop", "usd": -1.0}]   # paper moved its stop and exited there
    RC.run(R, log=lambda *a: None, now=t + H + 400)
    assert not R["real"]["pos"] and R["real"]["closed"][-1]["how"] == "closed with Blitz"

def test_a_timer_the_server_lost_is_armed_again_and_strays_cancelled(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); cid = R["real"]["pos"]["HBARUSDT"]["cid"]
    T.timers.clear(); T.timers["vx-OLD-1"] = {"cid": "vx-OLD-1", "symbol": "HBARUSDT", "at": 1}           # server restarted without ours; a stray one
    out = RC.run(R, log=lambda *a: None, now=t + H + 400)
    assert cid in T.timers and "vx-OLD-1" not in T.timers and any(a.get("timerCancelled") == "vx-OLD-1" for a in out["actions"])

def test_unarmed_timer_is_retried_every_run(env, monkeypatch):
    T = FakeTimer(armed=False); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); p = R["real"]["pos"]["HBARUSDT"]; assert not p["timer"]["armed"] and "no Binance key" in p["timer"]["why"]
    T.armed = True; RC.run(R, log=lambda *a: None, now=t + H + 400); assert p["timer"]["armed"]

def test_paper_gets_binance_own_close_time(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H
    fb = env(FakeBinance(pnl=str(round((0.0471 - 0.0466) * 382, 6)))); fb.ptime = (t + H + 1234) * 1000; R = _R(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); fb.held.pop("HBARUSDT")
    RC.run(R, log=lambda *a: None, now=t + 3 * H)
    assert R["chal"]["blitz"]["acct"]["closed"][-1]["exitT"] == t + H + 1234

def test_github_close_syncs_the_paper_with_its_fill(env, monkeypatch):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = _R(t); RC.run(R, log=lambda *a: None, now=t + H + 60)
    A = R["chal"]["blitz"]["acct"]; b = A["open"].pop(); A["closed"] = [{**b, "how": "evidence: move fading", "exit": 0.0469, "usd": 1.0, "notional": 600.0}]
    RC.run(R, log=lambda *a: None, now=t + H + 400)
    c = A["closed"][-1]; assert c["realSynced"] and c["how"] == "closed with Blitz (real account)" and abs(c["exit"] / R["real"]["closed"][-1]["exit"] - 1) < 1e-5

def test_infrastructure_close_leaves_the_paper_alone(env, monkeypatch):
    t = 1_800_000_000 // H * H; fb = env(FakeBinance(fail_stop=True)); R = _R(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60)
    assert R["real"]["closed"][-1]["how"].startswith("closed at once") and R["chal"]["blitz"]["acct"]["open"]

def test_server_down_at_the_due_time_github_closes_after_the_grace(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); T.down = True              # the timer endpoint is unreachable, orders still go through
    RC.run(R, log=lambda *a: None, now=t + 5 * H + 30); assert "HBARUSDT" in R["real"]["pos"]
    RC.run(R, log=lambda *a: None, now=t + 5 * H + RC.TIMER_GRACE + 5); assert not R["real"]["pos"]

def test_a_timer_with_the_wrong_time_is_replaced_and_alarmed(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); cid = R["real"]["pos"]["HBARUSDT"]["cid"]
    T.timers[cid]["at"] = (t + 2 * H) * 1000                                     # someone moved it earlier
    out = RC.run(R, log=lambda *a: None, now=t + H + 400)
    assert T.timers[cid]["at"] == (t + 5 * H) * 1000 and R["real"]["alarm"] and any(a.get("timerWrongTime") == cid for a in out["actions"])

def test_a_firing_timer_counts_as_handled(env, monkeypatch):
    T = FakeTimer(); monkeypatch.setattr(RC, "timer", T); t = 1_800_000_000 // H * H; fb = env(FakeBinance()); R = blitz(t)
    RC.run(R, log=lambda *a: None, now=t + H + 60); cid = R["real"]["pos"]["HBARUSDT"]["cid"]; n0 = len(fb.orders)
    T.timers.pop(cid); orig = T.__call__
    monkeypatch.setattr(RC, "timer", lambda body=None: {**orig(body), "firing": [cid]} if body is None else orig(body))
    RC.run(R, log=lambda *a: None, now=t + 5 * H + 1)                            # the server is closing it right now
    assert "HBARUSDT" in R["real"]["pos"] and len(fb.orders) == n0


# ── Dec 11: a position whose record was lost (a run that crashed before saving) is re-adopted from Binance ─────────────────────
def _lost(env, now, t, armed=True, mark=0.0471):
    """Volvox opens the HBAR short, then its record is lost (the saved memory is the one from before the entry)"""
    fb = env(FakeBinance(mark=mark)); R = blitz(t); RC.run(R, log=lambda *a: None, now=now)
    assert "HBARUSDT" in fb.held
    R["real"]["pos"] = {}; R["real"]["copied"] = []; R["chal"]["blitz"]["acct"]["open"] = []        # what the lost save left behind
    R["chal"]["blitz"]["acct"].update({"cash": 2000.0, "equity": 2000.0, "closed": []})
    return fb, R

def test_lost_record_is_readopted_with_its_own_orders_and_time_limit(env, monkeypatch):
    tm = FakeTimer(armed=True); monkeypatch.setattr(RC, "timer", tm)
    t = 1_800_000_000 // H * H - 19 * 3600 % 86400 + 0                    # any hour; the session rule decides the limit
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800       # signal hour 19:00 UTC -> limit 23:00 (4 h, session rule)
    fb, R = _lost(env, now, t); n_orders = len(fb.orders)
    out = RC.run(R, log=lambda *a: None, now=now + 300)
    p = R["real"]["pos"]["HBARUSDT"]
    assert out["actions"][0]["readopted"] == "HBARUSDT" and p["adopted"] and p["pid"] == f"HBAR|{t}" and p["tEnd"] == t + 5 * H     # the server's own timer
    assert p["side"] == "SHORT" and p["qty"] == 382 and p["stop"] == 0.0487 and abs(p["target"] - 0.04657) < 1e-12
    assert p["stopRef"] and p["tgtRef"] and p["limRef"] and p["limCid"].endswith("-t1")
    assert [o for o in fb.orders[n_orders:] if o[0] in ("MARKET", "STOP_MARKET", "TAKE_PROFIT_MARKET", "LIMIT")] == []     # nothing new placed, nothing closed
    assert tm.timers[p["cid"]]["at"] == (t + 5 * H) * 1000 and p["timer"]["armed"]
    RC.run(R, log=lambda *a: None, now=now + 600)                            # the next run keeps it: no "closed with Blitz", timer kept
    assert "HBARUSDT" in fb.held and p["cid"] in tm.timers and not tm.cancels

def test_readopted_trade_closed_by_its_target_is_booked_and_written_back_into_blitz(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); RC.run(R, log=lambda *a: None, now=now + 300)
    fb.held.pop("HBARUSDT"); lim = R["real"]["pos"]["HBARUSDT"]["limCid"]; fb.by_cid[lim] = {"status": "FILLED", "executedQty": "382"}
    RC.run(R, log=lambda *a: None, now=now + 600)
    c = R["real"]["closed"][-1]; assert c["how"].startswith("target") and not R["real"]["pos"]
    A = R["chal"]["blitz"]["acct"]; r = A["closed"][-1]
    assert r["restored"] and r["realSynced"] and r["coin"] == "HBAR" and r["t"] == t and r["entry"] == 0.0471 and A["cash"] == r["after"] == round(2000.0 + r["usd"], 2)

def test_readopted_after_its_time_limit_is_closed_at_once(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t)
    RC.run(R, log=lambda *a: None, now=t + 5 * H + RC.TIMER_GRACE + 60)       # found only after its limit (and the grace)
    assert "HBARUSDT" not in fb.held and "time limit" in R["real"]["closed"][-1]["how"]

def test_readopted_without_a_stop_is_closed_at_once(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t)
    for o in fb.orders:
        if o[0] == "STOP_MARKET": o[1]["_gone"] = True                        # its stop is gone on Binance
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert "HBARUSDT" not in fb.held and "closed at once" in R["real"]["closed"][-1]["how"]

def test_a_position_volvox_did_not_open_is_never_adopted(env):
    now = 1_800_000_000; fb = env(FakeBinance(held={"HBARUSDT": -100.0}))
    fb.foreign = [{"clientOrderId": "web_abc123", "status": "FILLED", "side": "SELL", "reduceOnly": False, "executedQty": "100", "avgPrice": "0.05", "updateTime": 5, "symbol": "HBARUSDT"}]
    R = blitz(now - H); RC.run(R, log=lambda *a: None, now=now)
    assert fb.held == {"HBARUSDT": -100.0} and not [o for o in fb.orders if o[0] != "CANCEL"] and not R["real"]["pos"]
    assert "NOT opened by Volvox" in R["real"]["alarm"] and R["real"]["unknown"] == ["HBARUSDT"]

def test_a_mixed_position_is_never_adopted(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); fb.held["HBARUSDT"] -= 100                     # someone added 100 more by hand
    fb.foreign = [{"clientOrderId": "web_x", "status": "FILLED", "side": "SELL", "reduceOnly": False, "executedQty": "100", "avgPrice": "0.05", "updateTime": 10 ** 13, "symbol": "HBARUSDT"}]
    n = len(fb.orders); RC.run(R, log=lambda *a: None, now=now + 300)
    assert not R["real"]["pos"] and "NOT opened by Volvox" in R["real"]["alarm"] and not [o for o in fb.orders[n:] if o[0] != "CANCEL"]


def test_readopted_with_its_timer_lost_uses_the_session_rule(env, monkeypatch):
    tm = FakeTimer(armed=True); monkeypatch.setattr(RC, "timer", tm)
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); tm.timers.clear()                            # the ARB case: its timer was cancelled as a stray
    RC.run(R, log=lambda *a: None, now=now + 300)
    p = R["real"]["pos"]["HBARUSDT"]; assert p["tEnd"] == t + 4 * H and tm.timers[p["cid"]]["at"] == (t + 4 * H) * 1000    # 19:00 -> 23:00

# review of the re-adoption (Dec 11): the reproduced holes stay closed
def test_review_manual_partial_fill_after_an_old_bot_trade_is_never_touched(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); fb.held["HBARUSDT"] = -100.0
    for o in fb.orders: o[1]["_gone"] = True
    fb.foreign = [{"clientOrderId": "web_x", "status": "CANCELED", "side": "SELL", "reduceOnly": False, "executedQty": "100", "avgPrice": "0.05", "updateTime": 10 ** 13, "symbol": "HBARUSDT"}]
    n = len(fb.orders); RC.run(R, log=lambda *a: None, now=now + 300)
    assert fb.held.get("HBARUSDT") == -100.0 and not R["real"]["pos"] and not [o for o in fb.orders[n:] if o[0] != "CANCEL"] and R["real"]["alarm"]

def test_review_stop_missing_with_a_closed_paper_trade_does_not_crash(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t)
    for o in fb.orders:
        if o[0] == "STOP_MARKET": o[1]["_gone"] = True
    R["chal"]["blitz"]["acct"]["closed"] = [{"coin": "HBAR", "side": "SHORT", "t": t, "how": "stop", "stop": 0.0487, "target": 0.04657}]
    RC.run(R, log=lambda *a: None, now=now + 300)                            # no crash; without its stop it is closed
    assert "HBARUSDT" not in fb.held

def test_review_stop_missing_but_blitz_still_holds_it_puts_the_stop_back(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t)
    for o in fb.orders:
        if o[0] == "STOP_MARKET": o[1]["_gone"] = True
    R["chal"] = blitz(t)["chal"]                                              # Blitz's paper trade still open
    n = len(fb.orders); RC.run(R, log=lambda *a: None, now=now + 300)
    assert "HBARUSDT" in fb.held and [o[0] for o in fb.orders[n:] if o[0] != "CANCEL"] == ["STOP_MARKET"]
    assert R["real"]["pos"]["HBARUSDT"]["stop"] == 0.0487

def test_review_odd_answers_and_old_entries_never_adopt_or_crash(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); real = fb.__call__
    class Odd(FakeBinance):
        pass
    def odd(method, path, signed=True, **p):
        if path == "/fapi/v1/allOrders": return {"raw": "x"}
        return real(method, path, signed, **p)
    env(odd); out = RC.run(R, log=lambda *a: None, now=now + 300)
    assert not R["real"]["pos"] and "HBARUSDT" in fb.held
    env(fb); RC.run(R, log=lambda *a: None, now=t + RC.ADOPT_MAX_AGE + H)    # far too old to be a live Volvox trade
    assert not R["real"]["pos"] and "HBARUSDT" in fb.held and R["real"]["alarm"]

def test_review_a_booked_trade_is_never_adopted_again(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); cid = f"vx-HBAR-{t}"
    R["real"]["closed"] = [{"coin": "HBAR", "cid": cid, "how": "target"}]
    RC.run(R, log=lambda *a: None, now=now + 300)
    assert not R["real"]["pos"] and "HBARUSDT" in fb.held


# the own server does not forward /fapi/v1/allOrders (Dec 11): ownership by exact match with our entry order, looked up by its ID
def test_without_order_history_our_exact_position_is_readopted(env, monkeypatch):
    tm = FakeTimer(armed=True); monkeypatch.setattr(RC, "timer", tm)
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    fb, R = _lost(env, now, t); fb.no_history = True; tm.timers.clear()
    RC.run(R, log=lambda *a: None, now=now + 300)
    p = R["real"]["pos"]["HBARUSDT"]; assert p["adopted"] and p["tEnd"] == t + 4 * H and tm.timers[p["cid"]]["at"] == (t + 4 * H) * 1000

def test_without_order_history_a_changed_position_is_never_touched(env, monkeypatch):
    monkeypatch.setattr(RC, "timer", FakeTimer(armed=True))
    t = (1_800_000_000 // 86400) * 86400 + 19 * H; now = t + H + 1800
    for change in ("size", "price"):
        RC._INFO.clear(); fb, R = _lost(env, now, t); fb.no_history = True
        if change == "size": fb.held["HBARUSDT"] -= 10                          # someone added 10 by hand
        else: fb.entry = {"HBARUSDT": 0.0480}                                     # average entry differs: not our order alone
        n = len(fb.orders); RC.run(R, log=lambda *a: None, now=now + 300)
        assert not R["real"]["pos"] and not [o for o in fb.orders[n:] if o[0] != "CANCEL"] and R["real"]["alarm"], change
