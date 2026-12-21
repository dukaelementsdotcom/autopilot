"""Build board (Dec 10): generated from state + HANDOVER.md"""
import datetime as dt
from rm import board

HO = """# Volvox handover
Last updated: 2026-12-10 02:00 Nairobi. Owner: x.
## Open items (in priority order)
1. **Market climate panel**: one card (see FOUND above).
2. Owner decision: fix the look-ahead
   and re-grade Blitz.
4b. REAL test running; owner adds the key.
## Where to look
- nothing
"""

def mem():
    acct = lambda eq, born="2026-12-01 00:00": {"start": 500.0, "equity": eq, "born": born, "open": [{"coin": "SOL", "side": "SHORT"}], "closed": [{"usd": 5}, {"usd": -3}]}
    return {"referee": {"acct": acct(510.0), "real": {"start": 6.12, "equity": 5.85, "startedAt": "2026-12-09 12:45", "pos": {}, "closed": [{"usd": -0.27}]},
        "chal": {"blitz": {"what": "Blitz: x", "acct": acct(2600.0)}, "active": {"what": "Active: y", "acct": acct(460.0)},
                 "sig-donchian": {"what": "Donchian", "kind": "odds", "born": "2026-12-10 08:30"},
                 "witness-liq": {"what": "Liquidation witness", "kind": "odds", "born": "2026-12-03 08:30"}},
        "chalScores": {"witness-liq": {"state": "collecting", "bets": 18, "lead": 0.8, "zNeeded": 3.79}},
        "parked": {"squeeze-auto-2026-12-01": {"parkedAt": "2026-12-01 10:00", "why": "stalled", "start": 500, "equity": 500, "closed": []}},
        "chalRejected": {"witness-cvd": "the test gave up"}}}

def test_board_from_state_and_handover(tmp_path):
    (tmp_path / "docs_audit").mkdir(); (tmp_path / "docs_audit" / "HANDOVER.md").write_text(HO)
    b = board.build(mem(), root=str(tmp_path), now=dt.datetime(2026, 12, 10, 0, 0))
    names = [x["name"] for x in b["live"]]
    assert names == ["Real Binance account", "Blitz (paper)"] and b["live"][0]["pct"] == -4.4      # Dec 13: only the two accounts that trade
    assert [r["name"] for r in b["racing"]] == ["witness-liq", "sig-donchian"] and b["racing"][0]["bets"] == 18
    assert [w["no"] for w in b["waiting"]] == ["2", "4b"] and "and re-grade Blitz" in b["waiting"][0]["text"]
    assert b["next"][0]["text"] == "Market climate panel: one card."
    assert b["handoverUpdated"] == "2026-12-10 02:00 Nairobi"
    assert [r["name"] for r in b["retired"]] == ["squeeze-auto-2026-12-01", "witness-cvd"]
    st = {i["id"]: i["status"] for i in b["ideas"]["ideas"]}
    assert st["squeeze"].startswith("tested Dec 22") and st["rel-strength"].startswith("PASSED") and st["liq-cascade"].startswith("racing as witness-liq") and st["donchian"].startswith("racing as sig-donchian")

def test_board_survives_missing_parts(tmp_path):
    b = board.build({"referee": {}}, root=str(tmp_path))
    assert b["live"] == [] and b["waiting"] == [] and b["racing"] == []
