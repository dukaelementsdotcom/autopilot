"""Dec 31: the live hedge on the 5x cards is display only: what it needs is published, and its two sides add up to the lane's own result"""
import json, re, shutil, subprocess, pytest
from rm import report, sheriff as SF, fivex as F, fivexl as X, liquid as LQ
from rm.test_fivexl import lane, book, B0, TI
def test_the_views_publish_the_entry_of_both_sides():
    S = SF.fresh(B0); S["open"] = [{"c": "A", "s": -1, "kind": "usual", "at": B0, "out": B0 + 9, "now": .01, "in": 2., "ten": [1.] * 10}]; o = SF.view(S)["open"][0]; assert o["in"] == 2. and len(o["ten"]) == 10
    L = lane([("A", 0, .03)]); a = F.view(F.run(F.fresh(B0), B0 + 100, lambda: lane(), lambda: L, TI))["open"][0]; b = X.view(X.run(X.fresh(B0), B0 + 100, lambda: lane(), lambda: L, TI, book))["open"][0]; assert (a["k"], a["at"], a["off"]) == ("draft", B0, .03) and (b["k"], b["at"], b["off"]) == ("liquid", B0, 0.)
@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_both_sides_add_up(tmp_path):
    js = max(re.findall(r"<script[^>]*>(.*?)</script>", report.PAGE, re.S), key=len); i = js.index("const HG="); hg = js[i:js.index("})();", js.index("return{html,calc,sum,P,L}")) + 5]; ten = [10. + i for i in range(10)]
    RF = {"draft": {"at": 1, "open": [{"c": "A", "s": -1, "at": 5, "in": 2., "ten": ten}]}}; new = {c + "": t * 1.02 for c, t in zip(SF.TEN, ten)}; new["A"] = 1.9
    (tmp_path / "h.js").write_text("globalThis.setInterval=()=>0;globalThis.fetch=async()=>({ok:false});const RF=" + json.dumps(RF) + ",esc=String;" + hg + "Object.assign(HG.P," + json.dumps(new) + ");const o={c:'A',s:-1,k:'draft',at:5,usd:1000,off:.001};console.log(JSON.stringify({...HG.calc(o),two:HG.sum([o,o]),some:HG.sum([o,o,{...o,c:'B'}]),one:HG.sum([o]),h:HG.html({...o,off:-.02})}));")
    r = json.loads(subprocess.run(["node", str(tmp_path / "h.js")], capture_output=True, text=True).stdout); assert r["coin"] == pytest.approx(50) and r["sh"] == pytest.approx(20) and r["fee"] == pytest.approx(-1000 * F.OPENCOST) and r["late"] == pytest.approx(-1) and r["all"] == pytest.approx(66.4)
    assert re.search(r'TEN="([A-Z ]+)"', hg).group(1).split() == list(SF.TEN)
    assert all(x in r["two"] for x in ("All 2 open trades added up", "+$100.00", "+$40.00", "−$5.20", "joined later −$2.00", "+$132.80")) and "2 of 3 open trades" in r["some"] and r["one"] == ""       # both sides summed; a coin without a price is said, never hidden
    assert "Fees −$2.60 · joined later +$20.00" in r["h"]                                    # a fee is never a plus
