"""Dec 9: REAL Blitz copy. A fake Binance checks: sizing, skips, stop always placed (or closed at once), exits, kill switch, no touching
positions it did not open, nothing without keys."""
import time, pytest
from rm import realcopy as RC

H = 3600

class FakeBinance:
    def __init__(self, wallet=3.0, mark=0.0471, held=None, fail_stop=False, dual=False, lose_answer=False, one_closeall=False, fail_close=False):
        self.wallet = wallet; self.mark = mark; self.held = dict(held or {}); self.orders = []; self.calls = []; self.fail_stop = fail_stop; self.dual = dual
        self.lose_answer = lose_answer; self.one_closeall = one_closeall; self.fail_close = fail_close; self.by_cid = {}
    def __call__(self, method, path, signed=True, **p):
        self.calls.append((method, path, p))
        if path == "/fapi/v2/account":
            return {"totalWalletBalance": str(self.wallet), "availableBalance": str(self.wallet),
                    "positions": [{"symbol": s, "positionAmt": str(a), "unrealizedProfit": "0"} for s, a in self.held.items()]}
        if path == "/fapi/v1/positionSide/dual": return {"dualSidePosition": self.dual}
        if path == "/fapi/v1/multiAssetsMargin": return {"multiAssetsMargin": getattr(self, "multi", False)}
        if path == "/fapi/v1/openOrders":
            live = [o for o in self.orders if o[0] in ("STOP_MARKET", "TAKE_PROFIT_MARKET") and not o[1].get("_gone")]
            return [{"orderId": o[1]["_id"]} for o in live]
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
            if p.get("newClientOrderId"): self.by_cid[p["newClientOrderId"]] = {"status": "FILLED", "executedQty": p["quantity"], "avgPrice": str(self.mark)}
            self.held[s] = round(self.held.get(s, 0) + q, 8)
            if self.held[s] == 0: self.held.pop(s)
            self.orders.append(("MARKET", p))
            if self.lose_answer and not p.get("reduceOnly"): self.lose_answer = False; raise IOError("HTTP 502 /fapi/v1/order: timeout")
            return {"avgPrice": str(self.mark), "orderId": 1}
        if path == "/fapi/v1/order":
            if self.fail_stop: raise IOError("HTTP 400 /fapi/v1/order: boom")
            if self.one_closeall and p.get("closePosition") and any(o[1].get("closePosition") for o in self.orders if o[0] != "MARKET" and o[0] != "CANCEL"):
                raise IOError("HTTP 400 /fapi/v1/order: {'code': -4130, 'msg': 'An open stop or take profit order with GTE and closePosition in the direction is existing.'}")
            p = dict(p); p["_id"] = len(self.orders) + 100; self.orders.append((p["type"], p)); return {"orderId": p["_id"]}
        if path == "/fapi/v1/income": return [{"incomeType": "REALIZED_PNL", "income": "0.20"}, {"incomeType": "COMMISSION", "income": "-0.01"}]
        if path in ("/fapi/v1/allOpenOrders", "/fapi/v1/algoOpenOrders"):
            for o in self.orders:
                if o[0] in ("STOP_MARKET", "TAKE_PROFIT_MARKET"): o[1]["_gone"] = True
            self.orders.append(("CANCEL", p)); return {}
        raise AssertionError(path)

def blitz(t, coin="HBAR", side="SHORT", entry=0.0471, stop=0.0487, target=0.04657):
    return {"chal": {"blitz": {"acct": {"open": [{"coin": coin, "side": side, "t": t, "entry": entry, "stop": stop, "target": target, "lev": 20, "maxHold": 5, "cfg": {"_budget": 0.3}}]}}}}

@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("BINANCE_REAL_KEY", "k"); monkeypatch.setenv("BINANCE_REAL_SECRET", "s"); RC._INFO.clear()
    def use(fb): monkeypatch.setattr(RC, "req", fb); return fb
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
    ords = [o for o in fb.orders if o[0] != "CANCEL"]; kinds = [o[0] for o in ords]; assert kinds == ["MARKET", "STOP_MARKET", "TAKE_PROFIT_MARKET"]
    assert ords[0][1]["side"] == "SELL" and ords[0][1]["newClientOrderId"] == f"vx-HBAR-{now - H - 600}" and ords[1][1]["closePosition"] == "true" and ords[1][1]["side"] == "BUY"
    assert float(ords[1][1]["stopPrice"]) > 0.0471 > float(ords[2][1]["stopPrice"])                  # short: stop above, target below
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
    c = R["real"]["closed"][-1]; assert "Binance" in c["how"] and c["usd"] == 0.19 and not R["real"]["pos"]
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
