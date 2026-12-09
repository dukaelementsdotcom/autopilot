"""Dec 9: a stop/target whose price was already passed (-2021) closes at market instead of failing."""
from rm import demo as D

def test_passed_stop_closes_at_market(monkeypatch):
    calls = []
    def req(method, path, **kw):
        calls.append((method, path, kw))
        if path in ("/fapi/v1/order",) and kw.get("type") == "STOP_MARKET": raise IOError("HTTP 400 /fapi/v1/order: algo order required")
        if path == "/fapi/v1/algoOrder": raise IOError("HTTP 400 /fapi/v1/algoOrder: {'code': -2021, 'msg': 'Order would immediately trigger.'}")
        if path == "/fapi/v2/positionRisk": return [{"positionAmt": "-12.5"}]
        return {"orderId": 7}
    monkeypatch.setattr(D, "req", req)
    assert D.cond("XRPUSDT", "BUY", "STOP_MARKET", 2.0, 0.0001) == ("m", 7)
    m = [c for c in calls if c[2].get("type") == "MARKET"][0][2]
    assert m["reduceOnly"] == "true" and float(m["quantity"]) == 12.5 and m["side"] == "BUY"
