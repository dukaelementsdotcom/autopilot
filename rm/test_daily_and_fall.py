"""Dec 23: the daily report leads with the two accounts that trade; Blitz's top and fall are on the page; texts say what a rule does today."""
import time
from rm import overseer as O, report as RP, board as BD

NOW = 1_798_042_000
def ts(d): return RP._ts(d)

def mem(**real):
    cl = lambda usd, at: {"coin": "BTC", "side": "SHORT", "usd": usd, "exitT": ts(at), "t": ts(at) - 3600, "margin": 100.0}
    blitz = {"born": "2026-11-28 15:04", "start": 500.0, "cash": 700.0, "equity": 700.0, "open": [], "closed": [cl(1500.0, "2026-12-08 10:00"), cl(500.0, "2026-12-09 09:00"), cl(-1500.0, "2026-12-15 09:00"), cl(-300.0, "2026-12-23 09:00")]}
    X = {"mode": "real-blitz-v1", "start": 6.12, "netDeposits": 0.82, "equity": 3.03, "startedAt": "2026-12-09 12:35", "pos": {}, "closed": [{"usd": -0.5, "closedAt": "2026-12-23 09:00"}], "transfers": [], **real}
    return {"referee": {"chal": {"blitz": {"acct": blitz}}, "real": X, "adapt": {"short": {"why": "OLD TRACKER"}}, "adapt2": {"short": {"marginAdj": 0.04, "why": "30 market moves"}},
                        "demo": {"acct": {"equity": 574.55}}}, "overseer": {}}

def test_blitz_fall_uses_the_corrected_trades():
    f = RP.blitz_fall(mem()["referee"]); assert f == {"peak": 2500.0, "peakAt": "2026-12-09", "below": -72.0, "realFrom": "2026-12-09", "realThen": 2500.0, "sinceReal": -72.0}
    assert RP.blitz_fall({}) is None and RP.blitz_fall({"chal": {"blitz": {"acct": {"equity": 500.0, "start": 500.0, "closed": []}}}}) is None
    R = mem()["referee"]; R["chal"]["blitz"]["acct"]["equity"] = 3000.0; assert RP.blitz_fall(R)["below"] == 0.0                # a new top: nothing to fall from

def test_daily_report_leads_with_the_real_account_and_blitz():
    md, title = O.compose(mem(), {"checks": [], "overall": "OK"}, NOW)
    assert "real $3.03" in title and "Blitz $700.00" in title and title.endswith("nothing needs you")
    assert "-$3.91 on the $6.94 you put in" in md and "1 trade(s) closed (-$0.50)" in md and "-72.0% from its top of $2,500.00 on 2026-12-09" in md
    assert "demo" not in md.lower() and "OLD TRACKER" not in md and "30 market moves" in md

def test_a_service_hiccup_never_says_needs_you_but_a_real_problem_does():
    hic = {"checks": [{"check": "AI (Groq) answers", "status": "WARN", "detail": "HTTP 400"}], "overall": "WARN"}
    md, title = O.compose(mem(), hic, NOW); assert title.endswith("nothing needs you") and "nothing for you to do" in md
    red = {"checks": [{"check": "live relay", "status": "FAIL", "detail": "down"}], "overall": "FAIL"}
    md, title = O.compose(mem(), red, NOW); assert title.endswith("NEEDS YOU") and "Health is red" in md
    md, title = O.compose(mem(error="key refused", errorAt="now"), {"checks": [], "overall": "OK"}, NOW); assert title.endswith("NEEDS YOU") and "key refused" in md

def test_climate_text_says_what_it_does_today():
    h = {"promoted": "climate-side", "owner": True, "at": "2026-12-21 06:13", "what": "decides which side may trade", "evidence": {"approvedAt": "x"}}
    f = RP.in_force({"champ": {"history": [h], "prev": {"a": 1}, "cfg": {}}}); assert f and "may block a side" in f[0]["text"] and "decides which side" not in f[0]["text"]

def test_a_learning_layer_is_shown_as_learning():
    R = {"layers": {"stack": ["witness-x"], "learning": {"witness-x": {"days": 3, "need": 10}}, "history": [{"added": "witness-x", "approvedAt": "a", "at": "b"}]}}
    t = RP.in_force(R)[0]["text"]; assert "changes no odds yet: 3 of 10 days" in t
    assert RP.layers_view(R)["learning"]["witness-x"]["days"] == 3

def test_build_board_shows_all_money_put_in():
    a = [x for x in BD._live(mem()["referee"], __import__("datetime").datetime(2026, 12, 23)) if x.get("real")][0]; assert a["putIn"] == 6.94 and a["pct"] == -56.3
