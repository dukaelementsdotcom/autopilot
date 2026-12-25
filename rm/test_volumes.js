// offline test of api/volumes.js: node rm/test_volumes.js
const assert = require("assert"); let mode = "ok", asked = [];
const H = 3600000, top = Math.floor(Date.now() / H) * H;
global.fetch = async (u) => { const s = new URL(u).searchParams.get("symbol"); asked.push(s); const h = { get: (k) => (k === "x-mbx-used-weight-1m" ? (mode === "full" ? "2000" : "10") : null) };
  if (mode === "ban") return { ok: false, status: 429, headers: { get: () => "90" } };
  if (!["BTCUSDT", "1000PEPEUSDT"].includes(s)) return { ok: false, status: 400, headers: h };
  return { ok: true, status: 200, headers: h, json: async () => Array.from({ length: 374 }, (_, i) => { const t = top - (373 - i) * H; return [t, "1", "2", "0.5", "1.5", "10", t + H - 1, "123.6"]; }) }; };
const call = async (q) => { const o = { h: {} }; await require("../relay/api/volumes.js")({ query: q }, { setHeader: (k, v) => (o.h[k] = v), end: (x) => (o.b = JSON.parse(x)) }); return o; };
(async () => {
  let r = await call({ coins: "btc,PEPE,NOPE,../x" }); assert.deepStrictEqual(Object.keys(r.b.coins).sort(), ["BTC", "PEPE"]); assert.strictEqual(r.b.coins.PEPE.s, "1000PEPE"); assert.deepStrictEqual(r.b.none, ["NOPE"]);
  const k = r.b.coins.BTC.k; assert.strictEqual(k.length, 190); assert.strictEqual(r.b.coins.BTC.n, 373); assert.deepStrictEqual(k[189], [(top - H) / 1000, 1.5, 124]);            // the running hour is left out
  assert(r.h["Cache-Control"].includes("s-maxage"));
  asked = []; mode = "ban"; r = await call({ coins: Array.from({ length: 40 }, (_, i) => "A" + i).join(",") }); assert(asked.length <= 5 && Object.keys(r.b.errors).length === 40 && r.h["Cache-Control"] === "no-store");   // a refusal stops everything
  console.log("volumes.js: all fine");
})().catch((e) => { console.error(e); process.exit(1); });
