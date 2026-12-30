"""Dec 31: the live hedge on the 5x cards is display only: what it needs is published, and its two sides add up to the lane's own result"""
import json, re, shutil, subprocess, pytest
from rm import report, sheriff as SF, fivex as F, fivexl as X, liquid as LQ
from rm.test_fivexl import lane, book, B0, TI
def test_the_views_publish_the_entry_of_both_sides():
    S = SF.fresh(B0); S["open"] = [{"c": "A", "s": -1, "kind": "usual", "at": B0, "out": B0 + 9, "now": .01, "in": 2., "ten": [1.] * 10}]; o = SF.view(S)["open"][0]; assert o["in"] == 2. and len(o["ten"]) == 10
    L = lane([("A", 0, .03)]); a = F.view(F.run(F.fresh(B0), B0 + 100, lambda: lane(), lambda: L, TI))["open"][0]; b = X.view(X.run(X.fresh(B0), B0 + 100, lambda: lane(), lambda: L, TI, book))["open"][0]; assert (a["k"], a["at"], a["off"]) == ("draft", B0, .03) and (b["k"], b["at"], b["off"]) == ("liquid", B0, 0.)
@pytest.mark.skipif(not shutil.which("node"), reason="no node")
def test_both_sides_add_up(tmp_path):
    js = max(re.findall(r"<script[^>]*>(.*?)</script>", report.PAGE, re.S), key=len); i = js.index("const HG="); hg = js[i:js.index("})();", js.index("return{html,calc,P,L}")) + 5]; ten = [10. + i for i in range(10)]
    RF = {"draft": {"at": 1, "open": [{"c": "A", "s": -1, "at": 5, "in": 2., "ten": ten}]}}; new = {c + "": t * 1.02 for c, t in zip(SF.TEN, ten)}; new["A"] = 1.9
    (tmp_path / "h.js").write_text("globalThis.setInterval=()=>0;globalThis.fetch=async()=>({ok:false});const RF=" + json.dumps(RF) + ",esc=String;" + hg + "Object.assign(HG.P," + json.dumps(new) + ");console.log(JSON.stringify(HG.calc({c:'A',s:-1,k:'draft',at:5,usd:1000,off:.001})));")
    r = json.loads(subprocess.run(["node", str(tmp_path / "h.js")], capture_output=True, text=True).stdout); assert r["coin"] == pytest.approx(50) and r["sh"] == pytest.approx(20) and r["fee"] == pytest.approx(-1000 * (F.OPENCOST + .001)) and r["all"] == pytest.approx(66.4)
    assert re.search(r'TEN="([A-Z ]+)"', hg).group(1).split() == list(SF.TEN)
