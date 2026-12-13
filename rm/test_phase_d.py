"""Phase D (owner, Dec 12-13): the dashboard shows only what executes. Two accounts (Blitz paper + the real Binance copy), the decision
chain, approval receipts, Arbiter-lane contestants only, no removed panels, the weekly AI planner switched off, and a daily truth check."""
import glob, json, os, re, time
import pytest
from rm import config as C, report, truth, board, planner

T0 = 1797109200          # a signal hour (bar start)

def mem():
    blitz_closed = [{"coin": "CRV", "side": "SHORT", "t": T0 - 6 * 3600, "exitT": T0 - 2 * 3600, "entry": 0.1268, "avgEntry": 0.127, "target": 0.12557125,
                     "tgtPct": 0.01125, "lev": 20, "margin": 693.13, "usd": 96.5, "how": "target: limit order filled (maker fee) (real account)", "grade": "A"},
                    {"coin": "ARB", "side": "SHORT", "t": T0 - 12 * 3600, "exitT": T0 - 9 * 3600, "entry": 0.0980561, "target": 0.0971, "tgtPct": 0.01125, "lev": 20,
                     "margin": 700.0, "usd": 101.5, "how": "target: limit order filled (maker fee) (real account)", "restored": "re-adopted from Binance after its record was lost (Dec 11)"}]
    R = {"regimeNow": "down-calm",
         "model": {"short": {"base": 0.63, "margin": 0.1, "live": False, "why": "too few exam trades (13)", "exam": {"trades": 13, "win": 61.5, "monthly": 0.9}},
                   "long": {"base": 0.6, "margin": 0.04, "live": False, "off": True, "why": "failed its final exam"}, "trainedAt": "2026-12-10 00:24"},
         "regimeOverride": {"short": {"down-calm": {"live": True, "n": 22, "hit": 0.9, "be": 0.61, "avg": 1.4}}},
         "override": {"long": {"live": False, "why": "live shadow record below break-even"}},
         "adapt2": {"short": {"marginAdj": 0.065, "n": 10, "hit": 0.69, "pred": 0.755, "why": "10 market moves"}, "long": {"marginAdj": 0.0, "n": 6, "why": "needs 10"}},
         "adapt": {"short": {"marginAdj": -0.04}}, "shadowStats": {"short": {"n": 252, "recentN": 60, "hit": 0.67, "be": 0.7, "avg": -0.15, "moves": 8, "hitMoves": 0.75}},
         "blitzStream": {"t": T0, "regime": "down-calm", "calls": [{"coin": "ZEC", "side": "short", "grade": "A", "ev": 0.0048, "pt": 0.7787, "stop": 0.03742}]},
         "look": {"t": T0, "at": "2026-12-12 22:34", "rows": []}, "squeeze": {}, "recal": {},
         "chal": {"blitz": {"what": "Blitz", "acct": {"start": 500.0, "cash": 2417.99, "equity": 2380.92, "born": "2026-11-28 15:04", "curve": [],
                                                       "open": [{"coin": "ZEC", "side": "SHORT", "t": T0, "entry": 726.14, "target": 717.97, "stop": 753.31, "margin": 725.4,
                                                                 "lev": 20, "notional": 14507.94, "tgtPct": 0.01125, "stopPct": 0.0374, "unreal": -37.07, "units": [[1, 2]], "fams": {}}],
                                                       "closed": blitz_closed}},
                  "active": {"what": "the Arbiter's paper record", "acct": {"start": 500.0, "cash": 500.0, "equity": 500.4, "open": [], "closed": []}},
                  "witness-liq": {"what": "Liquidation witness", "kind": "odds", "born": "2026-12-03 08:30"},
                  "climate-side": {"what": "Climate side switch", "kind": "policy", "born": "2026-12-09 20:00"},
                  "events-aware": {"what": "event sizing (retired lane)", "kind": "policy", "born": "2026-12-09 20:00"},
                  "orb-long": {"what": "breakout longs (parked)", "kind": "spec", "born": "2026-12-10 20:00"}},
         "parked": {"orb-long-retired-Dec12": {"parkedAt": "2026-12-12 10:00", "why": "a strategy, not data", "start": 500, "equity": 490, "closed": []}},
         "chalScores": {"witness-liq": {"state": "collecting", "bets": 18}},
         "approvalLog": [{"name": "events-aware", "at": "2026-12-12 09:50", "outcome": "applied 2026-12-12 22:34", "checked": "2026-12-12 22:34"}],
         "promotionHeld": {"witness-news": {"since": "2026-12-12 20:00", "why": "held: it would REPLACE the Arbiter's odds (recal)"}},
         "real": {"mode": "real-blitz-v1", "start": 6.12, "startedAt": "2026-12-09 12:35", "equity": 6.9566, "wallet": 6.9572, "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "unknown": [],
                  "log": [{"at": "2026-12-12 19:34", "close": "CRVUSDT", "usd": 0.34}, {"at": "2026-12-12 22:34", "open": "ZECUSDT", "side": "SHORT"}],
                  "pos": {"ZECUSDT": {"pid": f"ZEC|{T0}", "coin": "ZEC", "side": "SHORT", "qty": 0.057, "fill": 726.0, "lev": 20, "margin": 2.09, "stop": 753.31, "target": 717.97,
                                      "at": "2026-12-12 22:34"}},
                  "closed": [{"pid": f"CRV|{T0 - 6 * 3600}", "coin": "CRV", "side": "SHORT", "fill": 0.1268, "exit": 0.1256, "lev": 20, "margin": 1.9627, "usd": 0.3438,
                              "how": "target: limit order filled (maker fee)", "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(T0 - 5 * 3600 + 36 * 60)), "closedAt": "2026-12-12 19:34"},
                             {"coin": "ARB", "side": "SHORT", "fill": 0.0980561, "exit": 0.0971, "lev": 20, "margin": 1.94, "usd": 0.351,   # older record: no id, matched by coin and time
                              "how": "target: limit order filled (maker fee)", "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime(T0 - 11 * 3600 + 120 * 60)), "closedAt": "2026-12-10 22:45"}],
                  "skipped": {}},
         "acct": {"start": 500, "cash": 588, "equity": 588, "open": [], "closed": []},                       # the retired one-a-day account (still in old states)
         "demo": {"acct": {"start": 500, "cash": 584, "equity": 584, "open": [], "closed": []}}}
    return {"born": "2026-11-01 12:05", "tests": {}, "families": {}, "runs": [{"at": "2026-12-12 22:30", "tested": 10, "counts": {}, "validated": 0, "secs": 60, "problems": []}],
            "events": [], "lessons": [], "ai": {}, "total_tests": 10, "referee": R, "blitz": {"arms": {}},
            "healthSummary": {"overall": "OK", "at": "2026-12-12 22:35", "checks": [["hourly runs happen", "OK", "fine"]]}}

@pytest.fixture
def page(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "DOCS_DIR", str(tmp_path / "docs")); monkeypatch.setattr(C, "STATE_DIR", str(tmp_path / "state"))
    m = mem(); report.write(m, None, log=lambda *a: None)
    d = json.load(open(tmp_path / "docs" / "summary.json")); html = open(tmp_path / "docs" / "index.html", encoding="utf-8").read()
    return m, d, html, str(tmp_path / "docs")

def test_no_placeholders_left(page):
    _, _, html, _ = page
    assert "⟦" not in html and "__DATA__" not in html
    assert "⟦" not in report._tokens(report.PAGE, mem())

def test_removed_panels_are_gone(page):
    _, d, html, _ = page
    tpl = report.PAGE
    for w in ("cautious", "Binance demo", "Volvox is growing", "This week's plan", "Old regime composite", "Kelly", "best-rule account", "gsph", "regimePanel", "goals.json"):
        assert w not in tpl, w
    for k in ("goals", "plan", "proposals", "wishlist", "regimeVotes", "regimeBacktest", "account", "growth"):
        assert k not in d, k
    for k in ("acct", "focus", "demoAcct", "demoSync", "demo", "chalOpen", "obs"):
        assert k not in d["referee"], k
    assert "paper money (never real money)" not in tpl and "Real Binance</b> copies Blitz with your real money" in tpl

def test_only_two_accounts(page, tmp_path):
    m, d, html, _ = page
    rf = d["referee"]
    assert rf["blitz"]["equity"] == 2380.92 and rf["real"]["equity"] == 6.9566
    assert "units" not in rf["blitz"]["open"][0] and "fams" not in rf["blitz"]["open"][0]
    (tmp_path / "docs_audit").mkdir(); (tmp_path / "docs_audit" / "HANDOVER.md").write_text("# x\n## Open items\n1. Owner decision: something.\n")
    b = board.build(m, root=str(tmp_path))
    assert [x["name"] for x in b["live"]] == ["Real Binance account", "Blitz (paper)"]

def test_same_trades_paired_and_restored_flagged(page):
    _, d, _, _ = page
    P = {(p["coin"], p["status"]) for p in d["referee"]["pairs"]}
    assert ("ZEC", "open on Binance") in P and ("CRV", "copied") in P and ("ARB", "copied") in P
    arb = next(p for p in d["referee"]["pairs"] if p["coin"] == "ARB")
    assert arb["paper"]["restored"] and arb["real"]["delayMin"] == 120
    G = d["referee"]["gap"]
    assert G["n"] == 2 and G["nominal"] == 22.5 and 17 < G["realNet"] < 19 and G["fromFill"] > G["realNet"]

def test_receipts_and_needs(page):
    _, d, _, _ = page
    rc = d["referee"]["receipts"]
    assert rc["log"][0]["name"] == "events-aware" and rc["log"][0]["outcome"].startswith("applied")
    assert rc["held"][0]["name"] == "witness-news"
    assert 'id="receipts"' in report.PAGE and "receiptsHTML()" in report.PAGE
    R = mem()["referee"]; R["real"]["paused"] = "fell below the floor"; R["labPending"] = {"wide": {"label": "wide", "perTrade": 3, "blitzPerTrade": 1}}
    keys = [n["key"] for n in report.needs(R)]
    assert keys == ["real:resume", "lab:wide", "bbar:raise"] and report.needs(R)[0]["btn"] == [["Resume", "approve", "real:resume"]]

def test_retired_contestants_not_counted(page):
    _, d, _, _ = page
    assert [c["name"] for c in d["referee"]["lane"]] == ["witness-liq", "climate-side"]
    assert d["referee"]["claims"]["contestants"] == 2
    b = board.build(mem(), root="/nonexistent")
    assert [r["name"] for r in b["racing"]] == ["witness-liq", "climate-side"]

def test_side_switch_and_bar_match_what_executes(page):
    _, d, _, _ = page
    S = d["referee"]["now"]["sides"]
    assert S["short"]["on"] is True and S["short"]["source"] == "state" and S["long"]["on"] is False and S["long"]["source"] == "overall"
    assert "Exam" not in S["short"]["sentence"] and S["long"]["state"].startswith("no verdict yet: needs 15 separate market moves")
    B = d["referee"]["now"]["bar"]
    assert B["short"]["adj"] == 0.065 and B["short"]["bAdd"] == 0.065
    call = d["referee"]["now"]["call"]["calls"][0]
    assert call["coin"] == "ZEC" and call["needB"] < call["needA"]

def test_truth_check_ok_then_catches_a_lie(page):
    m, d, html, docs = page
    r = truth.check(m, docs)
    assert r["status"] == "OK" and not r["mismatches"] and "Blitz equity" in r["checked"]
    m["referee"]["chal"]["blitz"]["acct"]["equity"] = 2000.0                 # executed state moved on; the page still says 2380.92
    m["referee"]["real"]["pos"] = {}
    r = truth.check(m, docs)
    assert r["status"] == "WARN" and any(x.startswith("Blitz equity") for x in r["mismatches"]) and any(x.startswith("real open trades") for x in r["mismatches"])

def test_truth_check_reads_the_page_text(page):
    m, d, html, docs = page
    open(os.path.join(docs, "index.html"), "w", encoding="utf-8").write(html.replace("<h2>Health</h2>", "<h2>Health ⟦X⟧ Volvox is growing</h2>"))
    r = truth.check(m, docs)
    assert r["status"] == "WARN" and any("placeholders" in x for x in r["mismatches"]) and any("Volvox is growing" in x for x in r["mismatches"])

def test_truth_check_runs_once_a_day(page):
    m, _, _, docs = page
    now = 1797120000
    assert truth.daily(m, docs, log=lambda *a: None, now=now)["status"] == "OK" and m["truthCheck"]["t"] == now
    assert truth.daily(m, docs, log=lambda *a: None, now=now + 3600) is None
    assert truth.daily(m, docs, log=lambda *a: None, now=now + 86400) is not None

def test_fast_lane_refresh_keeps_claims_true(page):
    m, d, _, docs = page
    R = m["referee"]; R["chal"]["blitz"]["acct"]["equity"] = 2500.0; R["chal"]["blitz"]["acct"]["open"] = []
    d2 = report.refresh_accounts(d, R, m)
    assert d2["referee"]["claims"]["blitzEquity"] == 2500.0 and d2["referee"]["claims"]["blitzOpen"] == []
    json.dump(d2, open(os.path.join(docs, "summary.json"), "w"))
    assert truth.check(m, docs)["status"] == "OK"

def test_weekly_planner_is_switched_off(monkeypatch):
    here = os.path.dirname(__file__); root = os.path.dirname(here)
    for wf in glob.glob(os.path.join(root, ".github", "workflows", "*.yml")):
        txt = open(wf).read()
        assert not re.search(r"^\s*run:.*rm\.planner", txt, re.M), wf
    for py in glob.glob(os.path.join(here, "*.py")):
        if os.path.basename(py) in ("planner.py", "test_phase_d.py"): continue
        assert not re.search(r"(from \. import .*\bplanner\b|import rm\.planner|from \.planner|rm\.planner)", open(py).read()), py
    called = []
    monkeypatch.setattr(planner, "digest", lambda: called.append(1) or {})
    monkeypatch.setattr(planner, "ENABLED", False)
    planner.main()
    assert not called

def test_truth_check_uses_independent_real_evidence_and_the_fast_lane_path(page):
    m, d, html, docs = page
    r = truth.check(m, docs)
    assert r["status"] == "OK" and "real ZECUSDT open (vs the copier's own log)" in r["checked"] and any(c.startswith("fast-lane refresh") for c in r["checked"])
    m["referee"]["real"]["log"].append({"at": "2026-12-12 23:00", "close": "ZECUSDT", "usd": 0.1})     # the copier says it closed ZEC; the page still shows it open
    r = truth.check(m, docs)
    assert r["status"] == "WARN" and any("ZECUSDT open (vs the copier's own log)" in x for x in r["mismatches"])
    r = truth.check(m, docs, now=time.time() + 3 * 3600)
    assert any("last checked with Binance" in x for x in r["mismatches"])

def test_truth_check_never_raises(page, monkeypatch):
    m, _, _, docs = page
    monkeypatch.setattr(truth, "check", lambda *a, **k: 1 / 0)
    res = truth.daily(m, docs, log=lambda *a: None, now=1797120000)
    assert res["status"] == "WARN" and "failed" in res["mismatches"][0]

def test_broken_pending_entries_do_not_crash_the_page():
    R = mem()["referee"]; R["labPending"] = {"x": None}; R["arbiterPending"] = {"shape": "oops"}; R["aftershockPending"] = {"a": None}; R["promotionPending"] = {"p": None}
    assert [n["key"] for n in report.needs(R)] == ["promo:p", "bbar:raise"]
    M = mem(); M["referee"] = R
    assert truth.expected(M)["needs"] == ["bbar:raise", "promo:p"]

def test_stored_equity_is_never_replaced_by_live_prices():
    tpl = report.PAGE
    assert "acctval" not in tpl and "xunr" not in tpl and ".upnl\")" not in tpl
    assert "Live estimate" in tpl and 'querySelector(".liveest")' in tpl

def test_board_page_has_no_retired_list_or_archive():
    assert 'id="bdRet"' not in report.PAGE and "Archive: the original plan" not in report.PAGE and 'id="roadmap"' not in report.PAGE
