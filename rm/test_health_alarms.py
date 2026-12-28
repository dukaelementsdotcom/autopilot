"""Dec 28: alarms must be true. A retrain, a weekend and a long training run are not failures; a stuck source and an unprotected trade are"""
import time
import pytest
from rm import health as HL, inventions as I, overseer as OV, situations as Z
ago = lambda h: time.strftime("%Y-%m-%d %H:%M", time.gmtime(time.time() - h * 3600))
def global_(brain, waited, state="waiting to be trained"):
    mem = {"referee": {"model": {"trainedAt": ago(brain)}, "witnesses": {"global": {"state": state}}}, "overseer": {"waitingSince": {"global": int(time.time() - waited * 3600)}}}
    return next(p for p in OV.promises(mem, None) if p["user"] == "witness-global"), mem
def test_the_clock_starts_again_at_a_retrain(): assert global_(2, 169)[0]["status"] == "on track" and "(2h so far" in global_(2, 169)[0]["detail"]
def test_a_source_that_is_really_stuck_still_fails(): assert global_(60, 169)[0]["status"] == "BROKEN" and global_(100, 30)[0]["status"] == "on track"
def test_a_failed_exam_ends_the_waiting(): p, mem = global_(100, 90, "failed its exams (x)"); assert p["status"] == "on track" and "global" not in mem["overseer"]["waitingSince"]
def test_no_known_retrain_changes_nothing():
    mem = {"referee": {"witnesses": {}}, "overseer": {"waitingSince": {"global": int(time.time() - 99 * 3600)}}}; assert next(p for p in OV.promises(mem, None) if p["user"] == "witness-global")["status"] == "BROKEN"
OKP = {"stopRef": 1, "tgtRef": 2, "tEnd": 5, "timer": {"armed": True}}
def test_a_planned_pause_only_when_everything_is_protected():
    f = HL.planned_pause; assert f({"pos": {"A": OKP}}, 42, 48) and f({}, 21, 30)
    assert not f({"pos": {"A": OKP}}, 42, 13) and not f({"pos": {"A": OKP}}, 80, 90)                          # longer than this run explains, or too long in any case
    for k, v in (("stopRef", None), ("tgtRef", None), ("timer", {"armed": False})): assert not f({"pos": {"A": OKP, "B": {**OKP, k: v}}}, 30, 48)
def test_the_dollar_may_sleep_over_the_weekend_but_nothing_else():
    now = time.time(); V = lambda born, *names: {"situations": {"at": now, "born": now - born * 86400, "n": 900, "lost": 0, "late": 0, "nopx": 0, "done": 1, "errors": {}, "groups": {"g": [[n, 0] for n in names]}}}
    assert Z.health(V(1, Z.PLAIN["dollar24"]), now)[0] and not Z.health(V(5, Z.PLAIN["dollar24"]), now)[0] and not Z.health(V(1, Z.PLAIN["mcap24"]), now)[0]
def test_one_hiccup_of_github_is_not_a_problem(monkeypatch):
    n = []; monkeypatch.setattr(I.time, "sleep", lambda s: None)
    class R:
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s, *a): return b'{"at": 1}'
    def op(*a, **k):
        n.append(1)
        if len(n) < 2: raise OSError("503")
        return R()
    monkeypatch.setattr(I.urllib.request, "urlopen", op); assert I.look("https://x.y") == {"at": 1} and len(n) == 2
    monkeypatch.setattr(I.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("503")))
    with pytest.raises(OSError): I.look("https://x.y")
