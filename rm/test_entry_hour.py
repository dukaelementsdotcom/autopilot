"""Owner, Dec 10: a live-price trade's entry hour counts only from the fill on (no exits booked on prices from before the entry),
and the one-time re-grade of past records."""
import time
import numpy as np
from rm import referee as RF, regrade as RG

H = 3600; T0 = 1_796_860_800        # an hour start

class J1:
    def __init__(self, bars): self.b = bars
    def _bars(self, coin): return self.b

def bars(rows):
    T = np.array([T0 + k * H for k in range(len(rows))]); a = np.array(rows, dtype=float)
    return T, a[:, 0], a[:, 1], a[:, 2], a[:, 3]

def trade(fill="live price", ft=None, **kw):
    p = {"coin": "JUP", "sd": -1, "side": "SHORT", "t": T0 - H, "entry": 0.2053, "stop": 0.2135, "target": 0.20299, "half": False, "fullExit": True,
         "tgtPct": 0.011, "best": 0.2053, "units": [[0.2053, 1000.0]], "realized": 0.0, "margin": 50.0, "lev": 20, "maxHold": 4,
         "lastBar": T0 - H, "fill": fill, "added": False}
    if ft: p["ft"] = ft
    p.update(kw); return p

def acct(p): return {"open": [p], "closed": [], "cash": 500.0, "curve": []}

# entry hour (T0..T0+H): low 0.2020 at 02:05, before the fill at ~02:20; the 2nd hour never comes near the target
B2 = bars([(0.2050, 0.2060, 0.2020, 0.2050), (0.2050, 0.2060, 0.2045, 0.2055)])

def test_phantom_target_before_the_fill_is_not_booked(monkeypatch):
    monkeypatch.setattr(RF, "_minutes_after", lambda coin, ft, end, ref=None: (0.2060, 0.2045))      # after the fill: no target
    p = trade(); A = acct(p); RF._manage(J1(B2), None, p, A, T0 + H)
    assert p in A["open"] and not A["closed"] and p["entryHour"] == "minute prices after the fill"

def test_the_same_trade_before_the_fix_would_have_booked_it(monkeypatch):
    p = trade(fill="hour open"); A = acct(p); RF._manage(J1(B2), None, p, A, T0 + H)       # filled at the hour's open: the whole hour counts
    assert A["closed"] and A["closed"][0]["how"].startswith("target")

def test_real_target_after_the_fill_is_booked(monkeypatch):
    monkeypatch.setattr(RF, "_minutes_after", lambda coin, ft, end, ref=None: (0.2060, 0.2025))
    p = trade(); A = acct(p); RF._manage(J1(B2), None, p, A, T0 + H)
    assert A["closed"][0]["how"].startswith("target") and A["closed"][0]["exit"] == 0.20299

def test_stop_after_the_fill_still_counts(monkeypatch):
    monkeypatch.setattr(RF, "_minutes_after", lambda coin, ft, end, ref=None: (0.2140, 0.2045))
    b = bars([(0.2050, 0.2140, 0.2020, 0.2050)]); p = trade(); A = acct(p); RF._manage(J1(b), None, p, A, T0)
    assert A["closed"][0]["how"] == "stop"

def test_no_minute_prices_waits_then_judges_on_the_close(monkeypatch):
    monkeypatch.setattr(RF, "_minutes_after", lambda coin, ft, end, ref=None: None)
    p = trade(); A = acct(p)
    for k in range(3):
        RF._manage(J1(B2), None, p, A, T0); assert p["lastBar"] == T0 - H and p in A["open"]      # waits, never guesses
    RF._manage(J1(B2), None, p, A, T0)
    assert p["lastBar"] == T0 and p in A["open"] and "no minute prices" in p["entryHour"]         # close 0.2050: no exit

def test_fill_time_recorded_or_estimated():
    assert RF.fill_time(trade(ft=T0 + 1234)) == T0 + 1234
    assert RF.fill_time(trade()) == T0 + RF.FILL_LAG and RF.fill_time(trade(fill="hour open")) is None

def test_hour_entirely_before_a_late_fill_is_skipped(monkeypatch):
    monkeypatch.setattr(RF, "_minutes_after", lambda *a, **k: (0.2060, 0.2045))
    p = trade(ft=T0 + H + 600); A = acct(p); RF._manage(J1(B2), None, p, A, T0)
    assert p in A["open"] and p["lastBar"] == T0

# ---- one-time re-grade of past records
def closed(how="target +1.1% (full exit)", exit_=0.20299, usd=136.94, **kw):
    c = {"coin": "JUP", "side": "SHORT", "t": T0 - H, "entry": 0.2053, "stop": 0.2135, "target": 0.20299, "maxHold": 4, "fill": "live price",
         "exitT": T0 + H, "how": how, "exit": exit_, "exitPx": exit_, "usd": usd, "notional": 12000.0}
    c.update(kw); return c

def mins(lows, start=T0 + RG.H * 0 + 21 * 60, hi=0.2060, close=0.2050):
    return [(start + 60 * k, hi, lo, close) for k, lo in enumerate(lows)]

def test_regrade_phantom_target_replays_to_the_time_limit():
    c = closed(); R = {"acct": None, "chal": {"blitz": {"acct": {"closed": [c], "cash": 2640.0, "equity": 2640.0}}}}
    st = RG.run(R, log=lambda *a: None, fetch=lambda coin, a, b: mins([0.2045] * 200), now=T0 + 10 * H)
    A = R["chal"]["blitz"]["acct"]; d = c["regraded"]["delta"]
    assert c["regraded"]["result"] == "phantom" and c["how"].startswith("time (4h)") and c["exit"] == 0.2050
    assert abs(d - round(12000 * -1 * (0.2050 - 0.20299) / 0.2053, 2)) < 1e-9 and A["cash"] == round(2640 + d, 2) and d < -100
    assert st["accounts"]["blitz"]["phantom"] == 1 and st["finished"]
    RG.run(R, log=lambda *a: None, fetch=lambda *a: 1 / 0); assert A["cash"] == round(2640 + d, 2)     # once only

def test_regrade_confirms_a_real_hit_and_leaves_others_alone():
    real = closed(); later = closed(exitT=T0 + 2 * H); timed = closed(how="time (4h)", exit_=0.205); minute = closed(how="target +1.1% (full exit, to the minute)")
    half = closed(how="break-even / trailing stop"); R = {"chal": {"b": {"acct": {"closed": [real, later, timed, minute, half], "cash": 100.0}}}}
    RG.run(R, log=lambda *a: None, fetch=lambda coin, a, b: mins([0.2045, 0.2030, 0.2029]), now=T0 + 10 * H)
    assert real["regraded"]["result"] == "confirmed" and R["chal"]["b"]["acct"]["cash"] == 100.0
    assert not any(x.get("regraded") for x in (later, timed, minute, half))

def test_regrade_phantom_stop_becomes_a_target():
    c = closed(how="stop", exit_=0.2135, usd=-80.0)
    R = {"chal": {"b": {"acct": {"closed": [c], "cash": 100.0}}}}
    RG.run(R, log=lambda *a: None, fetch=lambda coin, a, b: mins([0.2045, 0.2040, 0.2028]), now=T0 + 10 * H)
    assert c["how"].startswith("target") and c["regraded"]["delta"] > 0 and c["usd"] > 0

def test_regrade_resumes_when_out_of_budget_or_offline():
    cs = [closed() for _ in range(3)]; R = {"chal": {"b": {"acct": {"closed": cs, "cash": 100.0}}}}
    st = RG.run(R, log=lambda *a: None, max_fetch=2, fetch=lambda *a: None, now=T0 + 10 * H)
    assert st["pending"] == 3 and not st.get("finished") and not any(c.get("regraded") for c in cs)
    st = RG.run(R, log=lambda *a: None, fetch=lambda coin, a, b: mins([0.2045] * 50), now=T0 + 10 * H)
    assert st["finished"] and all(c["regraded"]["result"] == "phantom" for c in cs)

# ---- review (Dec 10) cases
class Resp:
    def __init__(self, k): self.k = k; self.ok = True
    def json(self): return self.k

def test_minutes_are_rescaled_to_futures_and_refused_when_far_off(monkeypatch):
    import requests
    k = [[(T0 + 1260 + 60 * i) * 1000, "1", "0.2100", "0.2000", "0.2050"] for i in range(5)]
    monkeypatch.setattr(requests, "get", lambda url, params=None, timeout=None: Resp(k)); RF._MIN_CACHE.clear()
    hi, lo = RF._minutes_after("JUP", T0 + 1200, T0 + H, 0.2060)
    f = 0.2060 / 0.2050; assert abs(hi - 0.21 * f) < 1e-12 and abs(lo - 0.20 * f) < 1e-12
    RF._MIN_CACHE.clear(); assert RF._minutes_after("JUP", T0 + 1200, T0 + H, 0.30) is None        # 46% apart: not the same price

def test_1000_coins_try_both_spot_names(monkeypatch):
    import requests; seen = []
    def get(url, params=None, timeout=None):
        seen.append(params["symbol"])
        return Resp([] if params["symbol"] == "1000PEPEUSDT" else [[(T0 + 1260) * 1000, "1", "0.0000110", "0.0000100", "0.0000105"]])
    monkeypatch.setattr(requests, "get", get); RF._MIN_CACHE.clear()
    hi, lo = RF._minutes_after("1000PEPE", T0 + 1200, T0 + H, 0.0105)
    assert seen == ["1000PEPEUSDT", "PEPEUSDT"] and abs(hi - 0.011) < 1e-9

def test_decision_minute_is_the_fill_time():
    import calendar; at = calendar.timegm(time.strptime("2026-12-10 00:00", "%Y-%m-%d %H:%M"))
    p = trade(t=at - H - 600); A = {"decisions": [{"coin": "JUP", "t": at - H - 600, "at": "2026-12-10 00:00"}]}
    assert RF.fill_time(p, A) == at + 30 and RF.fill_time(p, {"decisions": []}) == p["t"] + H + RF.FILL_LAG

def test_without_minute_prices_a_real_stop_is_never_missed(monkeypatch):
    monkeypatch.setattr(RF, "_minutes_after", lambda *a, **k: None)
    b = bars([(0.2050, 0.2140, 0.2020, 0.2020)]); p = trade(minTries=3); A = acct(p); RF._manage(J1(b), None, p, A, T0)
    assert A["closed"][0]["how"] == "stop"
    b = bars([(0.2050, 0.2060, 0.2020, 0.2040)]); p = trade(minTries=3); A = acct(p); RF._manage(J1(b), None, p, A, T0)
    assert p in A["open"]                                                     # a target touched only before the fill: not booked

def test_regrade_waits_for_the_time_limit_and_gives_up_after_5_failures():
    c = closed(); R = {"chal": {"b": {"acct": {"closed": [c], "cash": 100.0}}}}
    st = RG.run(R, log=lambda *a: None, fetch=lambda *a: 1 / 0, now=T0 + 2 * H)       # 4h limit not over yet: not even fetched
    assert st["pending"] == 1 and not c.get("regraded")
    for _ in range(5): st = RG.run(R, log=lambda *a: None, fetch=lambda *a: None, now=T0 + 10 * H)
    assert c["regraded"]["result"].startswith("no minute prices") and st["finished"] and R["chal"]["b"]["acct"]["cash"] == 100.0

def test_regrade_long_side_and_two_part_count():
    c = closed(side="LONG", entry=1.00, stop=0.98, target=1.011, exit_=1.011)
    h = closed(how="break-even / trailing stop", half=True, exitT=T0 + 3 * H)
    R = {"chal": {"b": {"acct": {"closed": [c, h], "cash": 100.0}}}}
    st = RG.run(R, log=lambda *a: None, fetch=lambda coin, a, b: [(T0 + 1260 + 60 * k, 1.005, 0.995, 1.002) for k in range(240)], now=T0 + 10 * H)
    assert c["regraded"]["result"] == "phantom" and c["how"].startswith("time") and c["regraded"]["delta"] < 0
    assert st["accounts"]["b"]["twoPart"] == 1 and not h.get("regraded")
