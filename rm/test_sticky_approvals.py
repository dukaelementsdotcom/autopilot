"""owner, Dec 12: an Approve is never silently lost; the per-side call rate counts the Arbiter's real graded calls"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rm import challengers as CH

import pytest as _pt
@_pt.fixture(autouse=True)
def _release_window_open(monkeypatch):
    """these tests check what an approval does; the weekly release timing is tested in rm/test_releases.py"""
    from rm import releases as RL
    monkeypatch.setattr(RL, "window_open", lambda R, t=None: True)

CH.APPROVAL_DAYS = 10 ** 6        # the fixed test dates must not expire

def _R():
    champ = {**CH.CHAMP, "odds": "recal"}
    return {"champ": {"cfg": dict(champ), "history": [{"promoted": "recal", "owner": True, "at": "2026-12-08 21:37"}]},
            "chal": {"events-aware": {"what": "ev", "change": {"active": True, "events": True}, "acct": {"start": 500, "equity": 501, "closed": []}},
                     "active": {"what": "a", "change": {"active": True}, "acct": {"start": 500, "equity": 505, "closed": [1]}},
                     "blitz": {"what": "b", "acct": {"start": 500, "equity": 2389, "closed": [1]}}},
            "chalScores": {}, "promotionPending": {"events-aware": {"since": "2026-12-12 19:34"}}}

def _with(ok, no=None):
    old = CH._owner_decisions; CH._owner_decisions = lambda: (ok, no or {}); return old

def test_old_approval_still_applies_after_card_reraised():
    R = _R(); old = _with({"events-aware": "2026-12-12 09:50"}); CH.OWNER_PROMOTIONS_SAVE = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try: assert CH.promote(R, lambda *a: None) == "events-aware"
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = CH.OWNER_PROMOTIONS_SAVE
    cfg = R["champ"]["cfg"]; assert cfg["events"] is True and cfg["active"] is True and cfg["odds"] == "recal"     # recal odds kept
    assert R["champ"]["history"][-1]["evidence"]["approvedAt"] == "2026-12-12 09:50"
    assert "events-aware" not in R["promotionPending"]
    assert R["chal"]["active"]["acct"]["equity"] == 505 and R["chal"]["blitz"]["acct"]["equity"] == 2389       # the Arbiter's record and Blitz keep running
    assert R["approvalLog"][-1]["outcome"].startswith("applied")

def test_applies_once_and_receipt_stays():
    R = _R(); old = _with({"events-aware": "2026-12-12 09:50"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try:
        CH.promote(R, lambda *a: None); assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save
    assert len([h for h in R["champ"]["history"] if h.get("promoted") == "events-aware"]) == 1
    assert R["approvalLog"][-1]["outcome"].startswith("applied")

def test_later_decline_withdraws():
    R = _R(); old = _with({"events-aware": "2026-12-12 09:50"}, {"events-aware": "2026-12-12 10:00"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try: CH.promote(R, lambda *a: None)
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save
    assert not R["champ"]["cfg"].get("events") and R["approvalLog"][-1]["outcome"].startswith("withdrawn")

def test_non_contestant_approvals_ignored():
    R = _R(); old = _with({"real:resume": "2026-12-12 09:00", "lab:x": "2026-12-12 09:00"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try: assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save
    assert not R.get("approvalLog")

def test_blitz_sizing_never_takes_events():
    """the real account copies Blitz: Blitz opens with its own fixed sizing dict (no 'events' key), so a promoted events setting cannot touch it"""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shorts.py")).read()
    assert '{"spec": kind, "_risk": 10.0, "_nocap": True, "_lev": BLITZ_LEV, "_budget": BLITZ_MARGIN}' in src

def test_odds_swap_is_held_not_applied():
    R = _R(); R["chal"]["witness-x"] = {"what": "w", "kind": "odds", "change": {"odds": "witness:x"}}
    old = _with({"witness-x": "2026-12-12 09:50"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try: assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save
    assert R["champ"]["cfg"]["odds"] == "recal" and R["approvalLog"][-1]["outcome"].startswith("redirected") and "LAYER" in R["approvalLog"][-1]["outcome"]   # phase E: a data family stacks, never swaps

def test_non_family_odds_swap_is_still_held():
    R = _R(); R["chal"]["online-fast"] = {"what": "o", "kind": "odds", "change": {"odds": "online:0.97"}}
    old = _with({"online-fast": "2026-12-12 09:50"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try: assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save
    assert R["champ"]["cfg"]["odds"] == "recal" and R["approvalLog"][-1]["outcome"].startswith("held")

def test_used_approval_never_refires():
    R = _R(); old = _with({"events-aware": "2026-12-12 09:50"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try:
        CH.promote(R, lambda *a: None)
        R["champ"]["cfg"] = {**CH.CHAMP, "odds": "recal"}            # the champion changes later: the old approval must NOT apply again
        assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save

def test_expired_approval():
    R = _R(); CH.APPROVAL_DAYS = 14; old = _with({"events-aware": "2020-01-01 00:00"}); save = CH.OWNER_PROMOTIONS; CH.OWNER_PROMOTIONS = []
    try: assert CH.promote(R, lambda *a: None) is None
    finally: CH._owner_decisions = old; CH.OWNER_PROMOTIONS = save; CH.APPROVAL_DAYS = 10 ** 6
    assert R["approvalLog"][-1]["outcome"].startswith("expired")
