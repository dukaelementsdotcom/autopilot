// Hourly dollar volumes of many Binance contracts, for the paper idea "Patient Fever" (rm/fever.py). Runs in Frankfurt next to live.js and shares nothing with it.
// It only READS public candles (no keys, no accounts, no orders). Asked about once an hour.
//   GET /api/volumes?coins=BTC,PEPE&h=<the hour that just began, only there to keep an older cached answer away>
//   coins: { BTC: { s: contract name, n: finished hours known (at most 373), k: [[openTime, close, dollars traded], ... the last 190 finished hours] } }
//   none:  coins without a contract;  errors: coins that did not answer
const BASE = "https://fapi.binance.com/fapi/v1/klines";
const ASK = 374, KEEP = 190, CEILING = 1500;            // 374 candles cost 2 points; Binance allows 2,400 a minute and we stop far below, so live.js always has room

let coolUntil = 0;
async function klines(symbol) {
  if (Date.now() < coolUntil) throw new Error("cooling down");
  let why = "";
  for (let i = 0; i < 2; i++) {
    try {
      const r = await fetch(BASE + "?" + new URLSearchParams({ symbol, interval: "1h", limit: ASK }), { signal: AbortSignal.timeout(12000), headers: { "User-Agent": "research-machine-relay/1.0" } });
      if (r.status === 418 || r.status === 429) coolUntil = Date.now() + 1000 * Math.min(3600, Math.max(60, parseInt(r.headers.get("retry-after") || "120", 10) || 120));
      else if (parseInt(r.headers.get("x-mbx-used-weight-1m") || "0", 10) > CEILING) coolUntil = Date.now() + 60000;
      if (r.ok) return await r.json();
      if (r.status === 400) return null;                 // no such contract
      why = "HTTP " + r.status;
    } catch (e) { why = String(e.name || e).slice(0, 40); }
    if (Date.now() < coolUntil) break;
    await new Promise((s) => setTimeout(s, 400));
  }
  throw new Error(why);
}

async function coin(c) {
  for (const s of [c, "1000" + c, "1000000" + c]) {
    const k = await klines(s + "USDT"); if (!k || !k.length) continue;
    const now = Date.now(), done = k.filter((x) => +x[6] < now);
    return { s, n: done.length, k: done.slice(-KEEP).map((x) => [Math.floor(+x[0] / 1000), +x[4], Math.round(+x[7])]) };
  }
  return null;
}

module.exports = async (req, res) => {
  const coins = [...new Set(String((req.query && req.query.coins) || "BTC").toUpperCase().split(",").filter((c) => /^[A-Z0-9]{1,15}$/.test(c)))].slice(0, 60);
  const out = { at: Math.floor(Date.now() / 1000), coins: {}, none: [], errors: {}, v: 1 }; let i = 0;
  async function worker() { while (i < coins.length) { const c = coins[i++]; try { const x = await coin(c); if (x) out.coins[c] = x; else out.none.push(c); } catch (e) { out.errors[c] = String(e.message || e).slice(0, 80); } } }
  await Promise.all(Array.from({ length: 5 }, worker));
  res.setHeader("Cache-Control", Object.keys(out.errors).length ? "no-store" : "s-maxage=300");       // a broken answer is never kept
  res.setHeader("Content-Type", "application/json"); res.statusCode = 200; res.end(JSON.stringify(out));
};
