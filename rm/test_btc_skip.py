"""Owner rule Dec 14: Blitz does not pick BTC while the real account cannot open a BTC order (REAL_TOO_SMALL_CHECK = {"BTC"})."""
import json, time, numpy as np, pytest
from rm import realcopy as RC, shorts as SH, referee as RF

NOW = 1_800_000_000; T = NOW // 3600 * 3600
BTC_INFO = {"step": 0.001, "minQty": 0.001, "tick": 0.1, "minNotional": 100.0, "status": "TRADING"}

class FJ:
    coin = np.array(["BTC", "ETH", "SOL"]); t = np.array([T, T, T]); O = np.array([47000.0, 3000.0, 150.0]); dvol = np.array([0.02, 0.02, 0.02])

def real(wallet=100.0, sym=True, active=True):
    X = {"mode": RC.MODE if active else None, "start": 100.0, "wallet": wallet, "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    if sym: X["symInfo"] = {"BTC": dict(BTC_INFO, t=int(time.time()))}
    return X

def run_blitz(monkeypatch, R, order=(0, 1, 2)):
    """Blitz with candidates ranked by `order` (index into FJ; evs 0.30, 0.20, 0.10); returns the opened coin or None"""
    K = {"long": {"grade": np.array(["A", "B", "B"]), "ev": np.array([0.30, 0.20, 0.10]), "pt": np.array([0.6, 0.55, 0.5])}}
    monkeypatch.setattr(RF, "_cands", lambda *a, **k: K); monkeypatch.setattr(SH, "_entry_cfg", lambda R: {})
    opened = []
    def fake_open(J, B, A, i, best, stp, be, S, pos, v, now_iso, R=None, cfg=None, **kw):
        opened.append(str(J.coin[i])); A["open"].append({"t": int(J.t[i]), "coin": str(J.coin[i])})
    monkeypatch.setattr(RF, "_open", fake_open); A = {"open": [], "closed": []}
    rows = np.array([0, 1, 2]); pos_new = [p for p in range(3) if p in order]
    SH._blitz(FJ, {}, R, A, rows, {}, pos_new, "now", T, {T: "up"}, {}, "blitz")
    return opened[0] if opened else None

SMALL, BIG = 20.0, 40.0       # raw: a $20 wallet = $120 order = 0.002 BTC = $94 < $100 minimum; with headroom (price x1.03, wallet x0.75) $40 gives 0.003 BTC at $48,410 = $145 ok

def test_a_btc_top_but_too_small_takes_next_call_same_as_without_btc(monkeypatch):
    R = {"real": real(wallet=SMALL)}
    assert run_blitz(monkeypatch, R) == "ETH"
    assert run_blitz(monkeypatch, {}, order=(1, 2)) == "ETH"                     # identical to BTC never being a candidate
    s = R["blitzSkipReal"][0]
    assert s["coin"] == "BTC" and s["side"] == "long" and s["wallet"] == SMALL and "too small" in s["reason"] and s["prob"] == 0.6 and s["t"] == T
    assert s["need"] == pytest.approx(0.003 * 47000 * 1.03 / 6 / 0.75, abs=0.011)   # 0.003 BTC at the 3% higher price, one stop-out of headroom -> about $32.27
    ok, _ = RC.real_can_open({"real": real(wallet=s["need"])}, "BTC", 47000.0); assert ok       # that wallet really is enough
    ok, _ = RC.real_can_open({"real": real(wallet=s["need"] - 0.02)}, "BTC", 47000.0); assert not ok
    run_blitz(monkeypatch, R); assert len(R["blitzSkipReal"]) == 1                 # same hour is not recorded twice

def test_headroom_blocks_just_above_raw_threshold():
    raw = 0.003 * 47000 / 6                                                           # $23.50: the raw minimum wallet (0.003 BTC at the plain price)
    R = {"real": real(wallet=raw + 0.5)}
    I = BTC_INFO; assert RC.size(raw + 0.5, 0.3, 20, 47000.0, I)[1] is None            # the real order itself would pass...
    assert RC.real_can_open(R, "BTC", 47000.0)[0] is False                              # ...but the rule blocks (headroom)
    need = RC.real_check(R, "BTC", 47000.0)[2]; assert need > raw
    assert RC.real_can_open({"real": real(wallet=need)}, "BTC", 47000.0)[0] and not RC.real_can_open({"real": real(wallet=need - 0.02)}, "BTC", 47000.0)[0]
    assert RC.size(need * 0.75, 0.3, 20, 47000.0 * 1.03, I)[1] is None and RC.min_wallet(I, 47000.0) == need
    assert RC.min_wallet({"step": 0.001, "minQty": 0.001, "minNotional": float("inf")}, 47000.0) is None    # never found -> unknown

def test_failed_fetch_not_repeated_within_an_hour(monkeypatch):
    calls = []
    def bad(sym): calls.append(sym); raise IOError("451")
    monkeypatch.setattr(RC, "info", bad); R = {"real": real(wallet=BIG, sym=False)}
    for _ in range(5): assert RC.real_can_open(R, "BTC", 47000.0) == (False, "unknown minimum")
    assert len(calls) == 1 and R["real"]["symInfoFailAt"] > 0
    RC.cache_sym(R, "BTC"); assert len(calls) == 1                                       # the daily refresh respects it too
    R["real"]["symInfoFailAt"] -= 3601; RC.real_can_open(R, "BTC", 47000.0); assert len(calls) == 2
    monkeypatch.setattr(RC, "info", lambda s: dict(BTC_INFO)); R["real"]["symInfoFailAt"] -= 3601
    assert RC.real_can_open(R, "BTC", 47000.0)[0] and "symInfoFailAt" not in R["real"]

def test_stale_or_missing_status_time_skips_btc(monkeypatch):
    old = real(wallet=BIG); old["at"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - 3 * 3600))
    assert RC.real_can_open({"real": old}, "BTC", 47000.0) == (False, "unknown wallet")
    nat = real(wallet=BIG); nat.pop("at"); assert RC.real_can_open({"real": nat}, "BTC", 47000.0) == (False, "unknown wallet")
    assert run_blitz(monkeypatch, {"real": old}) == "ETH"

@pytest.mark.parametrize("kind", ["blitz-rotate", "blitz-smart"])
def test_rotate_and_smart_still_take_btc(monkeypatch, kind):
    R = {"real": real(wallet=SMALL)}
    K = {"long": {"grade": np.array(["A", "B", "B"]), "ev": np.array([0.30, 0.20, 0.10]), "pt": np.array([0.6, 0.55, 0.5])}}
    monkeypatch.setattr(RF, "_cands", lambda *a, **k: K); monkeypatch.setattr(SH, "_entry_cfg", lambda R: {}); opened = []
    monkeypatch.setattr(RF, "_open", lambda J, B, A, i, *a, **k: (opened.append(str(J.coin[i])), A["open"].append({"t": int(J.t[i]), "coin": str(J.coin[i])})))
    SH._blitz(FJ, {}, R, {"open": [], "closed": []}, np.array([0, 1, 2]), {}, [0, 1, 2], "now", T, {T: "up"}, {}, kind)
    assert opened == ["BTC"] and not R.get("blitzSkipReal")

def test_two_sided_skip_recorded_and_status_every_run(monkeypatch):
    R = {"real": real(wallet=SMALL)}
    blk = {"reason": "x", "wallet": SMALL, "need": 30.0}
    SH._note_skip(R, FJ, 0, "long", 0.6, blk, log=lambda *a: None); SH._note_skip(R, FJ, 0, "short", 0.58, blk, log=lambda *a: None); SH._note_skip(R, FJ, 0, "long", 0.6, blk, log=lambda *a: None)
    assert [(x["coin"], x["side"]) for x in R["blitzSkipReal"]] == [("BTC", "long"), ("BTC", "short")]
    class NoBtc(FJ): coin = np.array(["ETH", "SOL", "XRP"])                              # BTC has no row this hour
    SH._real_status(R, FJ, T); assert R["btcRule"]["BTC"]["on"] and R["btcRule"]["BTC"]["px"] == 47000.0
    SH._real_status(R, NoBtc, T + 3600); b = R["btcRule"]["BTC"]
    assert b["t"] == T + 3600 and b["on"] and b["px"] == 47000.0                          # still evaluated, with the last known price

def test_b_btc_taken_when_wallet_big_enough(monkeypatch):
    R = {"real": real(wallet=BIG)}
    assert run_blitz(monkeypatch, R) == "BTC" and not R.get("blitzSkipReal")
    assert run_blitz(monkeypatch, {}) == "BTC"                                      # exactly as with no real account

def test_c_other_coins_never_affected(monkeypatch):
    R = {"real": real(wallet=0.5)}                                                   # nothing could be opened, but only BTC is screened
    assert run_blitz(monkeypatch, R, order=(1, 2)) == "ETH" and not R.get("blitzSkipReal")
    assert RC.real_can_open(R, "ETH", 3000.0) == (True, "rule off")

def test_d_real_not_active_rule_off(monkeypatch):
    for R in ({}, {"real": real(SMALL, active=False)}, {"real": {"mode": RC.MODE}}):    # none / not started / started=None
        assert RC.real_can_open(R, "BTC", 47000.0)[0] is True
        assert run_blitz(monkeypatch, R) == "BTC" and not R.get("blitzSkipReal")

def test_e_active_but_no_info_skips_btc_unknown_minimum(monkeypatch):
    def nofetch(sym): raise IOError("no own server")
    monkeypatch.setattr(RC, "info", nofetch)
    R = {"real": real(wallet=BIG, sym=False)}
    assert RC.real_can_open(R, "BTC", 47000.0) == (False, "unknown minimum")
    assert run_blitz(monkeypatch, R) == "ETH" and R["blitzSkipReal"][0]["reason"] == "unknown minimum" and R["blitzSkipReal"][0]["need"] is None
    R2 = {"real": {"mode": RC.MODE, "start": 1.0, "symInfo": {"BTC": dict(BTC_INFO, t=int(time.time()))}}}      # no wallet known
    assert RC.real_can_open(R2, "BTC", 47000.0) == (False, "unknown wallet")

def test_e2_cache_used_without_network_stale_used_when_fetch_fails(monkeypatch):
    calls = []
    monkeypatch.setattr(RC, "info", lambda sym: calls.append(sym) or None)
    assert RC.real_can_open({"real": real(wallet=BIG)}, "BTC", 47000.0)[0] and not calls      # fresh cache: no network
    old = real(wallet=BIG); old["symInfo"]["BTC"]["t"] = int(time.time()) - 8 * 86400
    assert RC.real_can_open({"real": old}, "BTC", 47000.0)[0] and calls == ["BTCUSDT"]         # stale: tries, fails, stale value still used
    good = lambda sym: dict(BTC_INFO)
    monkeypatch.setattr(RC, "info", good); R = {"real": real(wallet=BIG, sym=False)}
    assert RC.real_can_open(R, "BTC", 47000.0)[0] and R["real"]["symInfo"]["BTC"]["minNotional"] == 100.0 and R["real"]["symInfo"]["BTC"]["t"] > 0   # fetched once and cached

def test_f_order_quantity_unchanged():
    I = {"step": 0.001, "minQty": 0.001, "minNotional": 100.0}
    expected = [((20.0, 0.3, 20, 47000.0), (0.0, None)), ((30.0, 0.3, 20, 47000.0), (0.003, None)), ((100.0, 0.3, 20, 47000.0), (0.012, None))]
    for (w, b, l, px), (q, why) in expected:
        got = RC.size(w, b, l, px, I)
        if q == 0.0: assert got[0] == 0.0 and got[1].startswith("too small for Binance: $120.00 order vs its $100 minimum")
        else: assert got == pytest.approx((q, why)) or got[0] == pytest.approx(q)
    H = {"step": 1.0, "minQty": 1.0, "minNotional": 5.0}; assert RC.size(3.0, 0.3, 20, 0.0471, H)[0] == 382 and RC.size(0.1, 0.3, 20, 0.0471, H)[0] == 0.0

def test_g_nothing_else_qualifies_no_trade(monkeypatch):
    R = {"real": real(wallet=SMALL)}
    assert run_blitz(monkeypatch, R, order=(0,)) is None and R["blitzSkipReal"][0]["coin"] == "BTC"

def test_h_json_and_cap(monkeypatch):
    R = {"real": real(wallet=SMALL), "blitzSkipReal": [{"t": i, "coin": "BTC"} for i in range(100)]}
    run_blitz(monkeypatch, R); assert len(R["blitzSkipReal"]) == 100 and R["blitzSkipReal"][-1]["t"] == T
    json.dumps(R)

def test_i_arbiter_ledger_still_sees_btc_and_stream_follows_blitz(monkeypatch):
    R = {"real": real(wallet=SMALL)}
    K = {"long": {"grade": np.array(["A", "B", "B"]), "ev": np.array([0.30, 0.20, 0.10]), "pt": np.array([0.6, 0.55, 0.5])}}
    monkeypatch.setattr(RF, "_cands", lambda *a, **k: K); monkeypatch.setattr(SH, "_entry_cfg", lambda R: {})
    seen = []
    import rm.gatekeeper as GK; monkeypatch.setattr(GK, "record", lambda R, K, J, rows, pos_new, newest: seen.append(K))
    SH._stream(FJ, {}, R, np.array([0, 1, 2]), {}, [0, 1, 2], T, {})
    assert seen and seen[0]["long"]["grade"][0] == "A"                               # the Arbiter's graded record still holds the BTC call
    assert [c["coin"] for c in R["blitzStream"]["calls"]] == ["ETH", "SOL"]          # Lab arms see Blitz's actual choices
    SH._real_status(R, FJ, T)                                                          # trade() runs this every hourly run
    assert R["btcRule"]["BTC"]["on"] is True and R["btcRule"]["BTC"]["need"] > SMALL
    from rm import report; v = report.btc_rule(R); assert v["need"] > SMALL and v["n7"] == 0; json.dumps(R)
    R["real"]["wallet"] = BIG; R.pop("blitzStream"); SH._stream(FJ, {}, R, np.array([0, 1, 2]), {}, [0, 1, 2], T, {}); SH._real_status(R, FJ, T)
    assert [c["coin"] for c in R["blitzStream"]["calls"]] == ["BTC", "ETH", "SOL"] and report.btc_rule(R) is None   # comes back by itself
