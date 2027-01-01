"""Dec 31: the daily check of the 5x accounts finds what it is there to find, and stays quiet when all is right"""
import copy, json, re, shutil, pytest
from rm import potcheck as K, report, sheriff as SF, fivex as F
NOW = 1_800_000_000 // 60 * 60; MIN = 60
def bad(R): return [t for ok, t in R if not ok]
def test_data():
    s = {"ats": [NOW - 600, NOW - 300], "errors": {}}; S = {l: copy.deepcopy(s) for l in K.LANES}; assert not bad(K.data(S, NOW))
    S["draft"]["errors"] = {"x": "y"}; S["liquid"]["ats"] = [NOW - 9000, NOW - 300]; S["fivex"]["ats"] = [NOW - 3000]; del S["netshield"]; assert len(bad(K.data(S, NOW))) == 4
def pot(**k): return {"born": NOW - 9999, "t0": NOW - 9999, "cash": 510., "n": 2, "won": 1, "runs": [], "open": {}, "done": ["draft|A|%d" % (NOW - 4000)], "ats": [NOW - 60], "log": [{"t": 2, "text": "closed A: +3.00%, +$1,030.00, pot $1,510.00"}, {"t": 1, "text": "closed B: -2.00%, −$1,020.00, pot $480.00"}], **k}
def test_money():
    S = pot(); assert K.gains(S) == [1030., -1020.] and not bad(K.money("p", S, None)) and not bad(K.money("p", S, {"cash": -520., "n": 1, "runs": 0}))
    assert bad(K.money("p", pot(cash=511.), None)) and bad(K.money("p", S, {"cash": 0., "n": 1, "runs": 0})) and "not added up" in K.money("p", pot(n=9), None)[0][1]
def test_pot():
    x = {"c": "A", "s": -1, "kind": "usual", "at": NOW - 4000, "now": .02}; k = K.key("draft", x); L = {"draft": {"open": [x], "closed": [], "ats": [NOW - 90]}, "sheriff": {"open": [], "closed": [], "ats": [NOW]}}
    p = {"l": "draft", "c": "A", "s": -1, "at": x["at"], "usd": 1000., "lev": 20, "base": .01, "r": .01 - F.OPENCOST}; f = lambda S, L=L: bad(K.pot("p", S, ("sheriff", "draft"), L, NOW))
    assert not f(pot(open={k: p})) and f(pot(open={k: {**p, "r": .2}})) and f(pot(open={k: {**p, "lev": 50}})) and f(pot(done=[]))
    assert f(pot(open={k: p}), {**L, "draft": {**L["draft"], "open": [], "closed": [{**x, "exit": NOW - 3000, "r": .1}]}}) and f(pot(log=[{"t": NOW - 5, "text": "Q: seen too late, left out"}])) and not f(pot(log=[{"t": NOW - 5, "text": "Q: no margin left for it, left out"}]))
def test_prices():
    a = NOW - 3600; bars = [[a + i * MIN, 100., 100.2, 99.8, 100.] for i in range(60)]; hit = copy.deepcopy(bars); hit[20][3] = 89.
    g = lambda B: (lambda c, gran, s, e: [b for b in B if s <= b[0] < e]); o = {"c": "A", "s": -1, "at": a + 5, "x": [.1, .08, 24], "in": 100., "out": a + 86400, "kind": "usual"}; f = lambda L, B, fund=lambda *_: 0.: bad(K.prices("l", {"open": [], "closed": [], **L}, NOW, g(B), fund))
    assert not f({"open": [o]}, bars) and "still open" in f({"open": [o]}, hit)[0] and "entry" in f({"open": [{**o, "in": 105.}]}, bars)[0] and "should have closed" in f({"open": [{**o, "out": NOW - 3000}]}, bars)[0]
    c = {"c": "A", "s": -1, "at": a + 5, "exit": a + 20 * MIN, "in": 100., "out": 90., "how": "target", "coin": .1 - 2 * SF.FEE, "shield": .01, "r": .11 - 2 * SF.FEE}
    assert not f({"closed": [c]}, hit) and "is not a price" in f({"closed": [c]}, bars)[0] and "make" in f({"closed": [c]}, hit, lambda *_: .01)[0] and "add up" in f({"closed": [{**c, "r": .2}]}, hit)[0]
    hit[10][3] = 89.; assert "already reached" in f({"closed": [c]}, hit)[0] and "could not be read" in bad(K.prices("l", {"open": [o], "closed": []}, NOW, lambda *a: 1 / 0))[0]
@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_display():
    ten = [10. + i for i in range(10)]; x = {"c": "A", "s": -1, "at": 5, "in": 2., "ten": ten}; L = {"draft": {"at": 1, "open": [x]}, "sheriff": {"open": []}, "liquid": {"open": []}}; V = {"fivex": {"open": [{"c": "A", "s": -1, "k": "draft", "at": 5, "usd": 1000., "off": .001}]}}; P = {**{c: t * 1.02 for c, t in zip(SF.TEN, ten)}, "A": 1.9}
    page = report.PAGE.replace("__DATA__", '{"referee":{"fivex":{"at":%d}}}' % (NOW - 60)); f = lambda h=page, P=P: K.display(h, V, L, P, NOW)
    assert not bad(f()) and "1 open trades show the right dollars" in f()[-1][1] and K.dollars(V["fivex"]["open"][0], x, P) == pytest.approx(66.4)
    assert bad(f(page.replace(".0026", ".0126"))) and bad(f(page.replace(str(NOW - 60), str(NOW - 90000)))) and bad(f("<script>1</script>")) and bad(f(page.replace("const HG=", "const HG=(;const HG=", 1)))

def test_joins():
    now = K.JOINFIX + 7200; t = K.JOINFIX + 3600; x = {"c": "US", "s": -1, "kind": "sheriff", "at": t - 290, "in": 2.}; L = {"sheriff": {"open": [x], "closed": []}, "draft": {"open": [], "closed": []}}; k = K.key("sheriff", x); op = {"t": t, "text": "shorted $1,000 of US with its shield (Surest First)"}
    g = lambda S, L=L: K.joins("p", S, ("sheriff", "draft"), L, now, lambda *a: [[t, 1.9, 1.91, 1.89, 1.9]]); assert not bad(g({"log": [op], "open": {k: {"base": .05}}})) and "1 trades" in g({"log": [op], "open": {k: {"base": .05}}})[0][1] and "Bitget says" in bad(g({"log": [op], "open": {k: {"base": 0.}}}))[0]
    done = {**L, "sheriff": {"open": [], "closed": [{**x, "exit": t + 900, "r": -.08}]}}; cl = lambda r: {"log": [{"t": t + 900, "text": f"closed US: {r}%, −$9.00, pot $1.00"}, op], "open": {}}
    assert not bad(g(cl("-13.00"), done)) and bad(g(cl("-8.00"), done)) and not bad(g({"log": [{**op, "t": K.JOINFIX - 9}], "open": {k: {"base": 0.}}}))
    over = {**L, "sheriff": {"open": [], "closed": [{**x, "exit": t - 60, "r": -.08}]}}; assert not bad(g(cl("-8.00"), over)) and "over in its lane" in bad(g(cl("-3.00"), over))[0]
