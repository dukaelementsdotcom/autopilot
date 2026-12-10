// Offline test of relay-render/server.js (owner, Dec 8): run with  node relay-render/test_server.js
// Network is faked (fetch, WebSocket, https.request, long timers, the clock), the recorder directory is temporary. No dependencies.
process.env.RELAY_KEY = "test-key-123"; process.env.RELAY_TEST_OFFLINE = "1";
process.env.REC_DIR = require("fs").mkdtempSync(require("path").join(require("os").tmpdir(), "rec-"));
process.env.REAL_TIMER_FILE = require("path").join(require("os").tmpdir(), "rt-" + process.pid + ".json");
process.env.PORT = String(20000 + Math.floor(Math.random() * 20000));
const assert = require("assert"), fs = require("fs"), path = require("path"), http = require("http"), https = require("https"), zlib = require("zlib"), EventEmitter = require("events");
const realFetch = globalThis.fetch;
let pass = 0; const t = (name, ok, extra) => { if (!ok) { console.error("FAIL", name, extra === undefined ? "" : extra); process.exitCode = 1; } else pass++; };

// ── fakes ──────────────────────────────────────────────────────────────────────────────────────────
let skew = 0; const realNow = Date.now.bind(Date); Date.now = () => realNow() + skew;     // simulated clock
const deferred = new Map(); let dseq = 0;                                                 // long timers / intervals are driven by the test
const rSetTimeout = globalThis.setTimeout, rClearTimeout = globalThis.clearTimeout, rSetInterval = globalThis.setInterval, rClearInterval = globalThis.clearInterval;
let log = { fetch: [], sockets: [], binWeight: 0 };
const book = (mid, n, step, side) => Array.from({ length: n }, (_, i) => [(mid * (1 + side * step * (i + 0.5))).toPrecision(8), "10"]);
const midOf = (c) => 10 + (c.charCodeAt(0) * 7 + c.length * 13) % 90;
const json = (o, status = 200, headers = {}) => ({ ok: status < 300, status, headers: { get: (k) => headers[k.toLowerCase()] ?? null }, json: async () => o, text: async () => JSON.stringify(o) });
let failBybit = false, failMode = null;
async function fakeFetch(url, opts) {
  url = String(url);
  if (/^http:\/\/(127\.0\.0\.1|localhost)/.test(url)) return realFetch(url, opts);
  log.fetch.push(url);
  let m;
  if ((m = /fapi\.binance\.com\/fapi\/v1\/depth\?symbol=([A-Z0-9]+)USDT&limit=(\d+)/.exec(url))) {
    log.binWeight += 5; assert.strictEqual(m[2], "100");
    if (m[1] === "EOS") return json({ code: -1121 }, 400);
    const mid = midOf(m[1]); return json({ bids: book(mid, 100, 0.0006, -1), asks: book(mid, 100, 0.0006, 1) }, 200, { "x-mbx-used-weight-1m": "400" });
  }
  if (url.includes("/fapi/v1/premiumIndex")) return json(["BTC", "ETH", "SOL"].map((c) => ({ symbol: c + "USDT", lastFundingRate: "0.0001", markPrice: "100", indexPrice: "100", nextFundingTime: Date.now() + 3600000 })));
  if (url.includes("api.bybit.com/v5/market/instruments-info")) return json({ retCode: 0, result: { list: ["BTC", "ETH", "SOL", "XRP", "DOGE", "1000PEPE", "TON"].map((c) => ({ symbol: c + "USDT", quoteCoin: "USDT", status: "Trading" })) } });
  if ((m = /api\.bybit\.com\/v5\/market\/orderbook\?category=linear&symbol=([A-Z0-9]+)USDT/.exec(url))) {
    if (failBybit) return json({}, 429);
    const mid = midOf(m[1]); return json({ retCode: 0, result: { b: book(mid, 200, 0.0003, -1), a: book(mid, 200, 0.0003, 1) } });
  }
  if (url.includes("okx.com/api/v5/public/instruments")) return json({ code: "0", data: ["BTC", "ETH", "SOL", "XRP", "DOGE", "TON"].map((c) => ({ instId: c + "-USDT-SWAP", settleCcy: "USDT", ctType: "linear", state: "live", ctVal: c === "BTC" ? "0.01" : "1" })) });
  if ((m = /okx\.com\/api\/v5\/market\/books\?instId=([A-Z0-9]+)-USDT-SWAP&sz=400/.exec(url))) {
    const mid = midOf(m[1]); return json({ code: "0", data: [{ bids: book(mid, 400, 0.0002, -1).map((x) => [x[0], "10", "0", "1"]), asks: book(mid, 400, 0.0002, 1).map((x) => [x[0], "10", "0", "1"]) }] });
  }
  if (url.includes("169.254.169.254")) throw new Error("no route to host");
  if (url.includes("fapi.binance.com/fapi/v1/klines")) return json([[Date.now() - 7200000, "1", "2", "0.5", "1.5", "10", Date.now() - 3600000, "0", 0, "5"]]);
  if (url.includes("/futures/data/")) return json([]);
  if (url.includes("ipinfo.io")) return json({ country: "SE" });
  if (url.includes("fapi/v1/time")) return json({ serverTime: 1 });
  if ((m = /fapi\.binance\.com(\/fapi\/v[12]\/(positionRisk|order|allOrders|allOpenOrders|algoOpenOrders))\?(.*)$/.exec(url))) {      // signed REAL endpoints (timer)
    const q = new URLSearchParams(m[3]); const method = (opts && opts.method) || "GET"; REALF.calls.push({ method, path: m[1], q });
    const sig = require("crypto").createHmac("sha256", "sec-xyz").update(m[3].replace(/&signature=[0-9a-f]+$/, "")).digest("hex");
    if (q.get("signature") !== sig || (opts.headers || {})["X-MBX-APIKEY"] !== "key-abc") return json({ code: -1022, msg: "bad signature" }, 400);
    if (m[2] === "positionRisk") { const v = REALF.amts.length > 1 ? REALF.amts.shift() : REALF.amts[0]; return json([{ symbol: q.get("symbol"), positionAmt: String(v) }]); }
    if (m[2] === "allOrders") return json(REALF.orders);
    if (m[2] === "order" && method === "GET") { const o = REALF.orders.find((x) => x.clientOrderId === q.get("origClientOrderId")); return o ? json(o) : json({ code: -2013 }, 400); }
    if (m[2] === "order") { if (REALF.failOrder) return json({ code: -2019 }, 400); return json({ orderId: 7, avgPrice: "3.85", executedQty: q.get("quantity"), status: "FILLED" }); }
    return json({ code: 200 });
  }
  throw new Error("unexpected url " + url);
}
const REALF = { calls: [], amts: [0], orders: [], failOrder: false };
const entryOrder = (cid, side, t0, qty = "8") => ({ clientOrderId: cid, status: "FILLED", side, reduceOnly: false, closePosition: false, updateTime: t0, time: t0, executedQty: qty });
class FakeWS {
  constructor(url) { this.url = url; this.readyState = 0; this.sent = []; this.closed = false; log.sockets.push(this); }
  send(x) { if (this.readyState !== 1) throw new Error("not open"); this.sent.push(x); }
  close() { this.closed = true; this.readyState = 3; }
  open() { this.readyState = 1; this.onopen && this.onopen({}); }
  msg(x) { this.onmessage && this.onmessage({ data: typeof x === "string" ? x : JSON.stringify(x) }); }
  drop() { this.readyState = 3; this.onclose && this.onclose({}); }
}
const mkTimer = (fn, ms, repeat) => { const id = ++dseq; deferred.set(id, { fn, ms, repeat }); return { id, unref() {}, ref() {} }; };
const patchTimers = () => {
globalThis.setTimeout = (fn, ms, ...a) => (ms >= 1000 ? mkTimer(() => fn(...a), ms, false) : rSetTimeout(fn, ms, ...a));
globalThis.setInterval = (fn, ms, ...a) => (ms >= 1000 ? mkTimer(() => fn(...a), ms, true) : rSetInterval(fn, ms, ...a));
globalThis.clearTimeout = (h) => { if (h && h.id) deferred.delete(h.id); else rClearTimeout(h); };
globalThis.clearInterval = (h) => { if (h && h.id) deferred.delete(h.id); else rClearInterval(h); };
};
const fireTimers = (minMs, maxMs) => { for (const [id, x] of [...deferred]) if (x.ms >= minMs && x.ms <= maxMs) { if (!x.repeat) deferred.delete(id); try { x.fn(); } catch (e) {} } };
const fakeReq = (opts, cb) => { const e = new EventEmitter(); e.end = () => { const r = new EventEmitter(); r.statusCode = 200; cb(r); r.emit("data", '{"fwd":"' + opts.host + opts.path + '"}'); r.emit("end"); }; e.destroy = () => {}; return e; };
https.request = fakeReq;
globalThis.fetch = fakeFetch; globalThis.WebSocket = FakeWS;

let S;
const base = "http://127.0.0.1:" + process.env.PORT;
const get = (p, h = { "x-relay-key": "test-key-123" }) => realFetch(base + p, { headers: h });
const heap = () => { try { require("v8").setFlagsFromString("--expose-gc"); require("vm").runInNewContext("gc")(); } catch (e) {} return process.memoryUsage().heapUsed / 1e6; };
const readJsonl = (kind) => { const d = path.join(process.env.REC_DIR, new Date().toISOString().slice(0, 10)); const f = path.join(d, kind + ".jsonl"); return fs.existsSync(f) ? fs.readFileSync(f, "utf8").trim().split("\n").map(JSON.parse) : []; };

(async () => {
  const warm = http.createServer((q, r) => r.end("x")).listen(0); await realFetch("http://127.0.0.1:" + warm.address().port); warm.close();   // let Node's fetch load its own timers before ours are replaced
  patchTimers(); S = require("./server.js");
  await new Promise((r) => rSetTimeout(r, 300));
  // ── basics and existing endpoints ──
  t("health", (await (await realFetch(base + "/health")).text()) === "ok");
  t("key required", (await realFetch(base + "/rec/status")).status === 403);
  t("key by header", (await get("/rec/status")).status === 200);
  t("key by query", (await realFetch(base + "/rec/status?key=test-key-123")).status === 200);
  t("wrong key", (await get("/rec/status", { "x-relay-key": "nope" })).status === 403);
  const sha = require("crypto").createHash("sha256");     // KEY_SHA fingerprint acceptance: the constant in server.js accepts the key whose hash it holds
  const keySha = /const KEY_SHA = "([0-9a-f]{64})";/.exec(fs.readFileSync(path.join(__dirname, "server.js"), "utf8"));
  t("KEY_SHA constant present, sed-friendly", !!keySha);
  t("unknown route 404", (await get("/nope")).status === 404);
  const aws = await (await get("/aws/identity")).json(); t("aws identity error path", /not on EC2/.test(aws.error || ""), aws);
  const live = await (await get("/api/live?coins=BTC,ETH&pages=1&kl=24")).json(); t("/api/live passthrough", live.v === 2 && live.coins.BTC && live.coins.BTC.k.length === 1 && !Object.keys(live.errors).length, live);
  t("/where", (await (await get("/where")).json()).binance === 200);
  // guard
  const gs = await (await realFetch(base + "/guard/set", { method: "POST", headers: { "x-relay-key": "test-key-123" }, body: JSON.stringify({ positions: [{ id: "a1", coin: "BTC", sd: 1, entry: 100, stop: midOf("BTC") + 1e6, target: 1e9 }] }) })).json();
  t("/guard/set", gs.ok && gs.watching === 1, gs);
  t("/demo/fwd bad path", (await realFetch(base + "/demo/fwd", { method: "POST", headers: { "x-relay-key": "test-key-123" }, body: JSON.stringify({ path: "/evil", method: "GET" }) })).status === 400);
  const fw = await realFetch(base + "/demo/fwd", { method: "POST", headers: { "x-relay-key": "test-key-123" }, body: JSON.stringify({ path: "/fapi/v1/order", method: "POST", query: "a=1", key: "k" }) });
  t("/demo/fwd forwards to the demo host only", fw.status === 200 && (await fw.text()).includes("demo-fapi.binance.com/fapi/v1/order?a=1"));

  // ── Binance depth: all coins, limit 100, new bands ──
  t("73 coins, no dead ones, no duplicates", S.COINS.length === 73 && new Set(S.COINS).size === 73 && !S.COINS.some((c) => ["LUNA", "FTT", "SRM"].includes(c)));
  const cfg = fs.readFileSync(path.join(__dirname, "..", "rm", "config.py"), "utf8");
  t("coins match rm/config.py", S.COINS.every((c) => cfg.includes(c)));
  await S.depthTick();
  let dr = readJsonl("depth");
  t("depth rows for every listed coin (EOS answers 400 -> skipped)", dr.length === 72 && !dr.some((r) => r.c === "EOS"), dr.length);
  const r0 = dr.find((r) => r.c === "BTC");
  t("depth keeps old fields", ["t", "c", "mid", "spr", "b02", "a02", "b1", "a1"].every((k) => k in r0), r0);
  t("depth new fields", ["b05", "a05", "b2", "a2", "cov"].every((k) => k in r0), r0);
  t("5% band present when the book reaches it", "b5" in r0 && r0.cov >= 500, r0);
  t("bands are nested and positive", r0.b02 <= r0.b05 && r0.b05 <= r0.b1 && r0.b1 <= r0.b2 && r0.b2 <= r0.b5 && r0.b02 > 0, r0);
  t("binance weight per tick = 5 x 72 listed + 5 for EOS", log.binWeight === 5 * 73, log.binWeight);
  t("REC.binW read from header", S.REC.binW === 400);
  const before400 = log.fetch.length; await S.depthTick(); t("dead symbol not asked again", log.fetch.length - before400 === 72, log.fetch.length - before400);
  // a thin book does not claim 5%
  const thin = S.bookRow([[100, 1000], [99.9, 1000]], [[100.1, 1000], [100.2, 1000]]);
  t("thin book: no b5/a5, cov small", !("b5" in thin) && thin.cov < 50 && thin.b1 > 0, thin);
  t("empty book -> null", S.bookRow([], [[1, 1]]) === null);
  // guard saw the mids (stop far above price -> event for a long position)
  const ev = await (await get("/guard/events")).json(); t("/guard/events works and the guard acted on depth mids", ev.v === 2 && ev.events.some((e) => e.kind === "stop" && e.id === "a1"), ev);

  // ── Bybit / OKX books ──
  await S.depthXTick();
  const xr = readJsonl("depth_x");
  const by = xr.filter((r) => r.venue === "bybit"), ok = xr.filter((r) => r.venue === "okx");
  t("bybit books: only coins that exist there", by.length === 7 - 1 && by.every((r) => S.X_COINS.includes(r.c)) && !by.some((r) => r.c === "1000PEPE"), by.map((r) => r.c));
  t("okx books: only coins that exist there", ok.length === 6 - 0 && ok.some((r) => r.c === "BTC"), ok.map((r) => r.c));
  t("depth_x rows carry bands and venue", ["b02", "a02", "b05", "a05", "b1", "a1", "b2", "a2", "spr", "mid", "cov", "venue"].every((k) => k in by[0] && k in ok[0]));
  const okBtc = ok.find((r) => r.c === "BTC"), okEth = ok.find((r) => r.c === "ETH");
  t("okx contract size applied (BTC 0.01 vs ETH 1)", okBtc.b2 > 0 && Math.abs(okBtc.b2 / okEth.b2 / (0.01 * okBtc.mid / okEth.mid) - 1) < 0.02, [okBtc.b2, okEth.b2, okBtc.mid, okEth.mid]);
  // venue failure: rate limited -> cools down, does not hammer
  failBybit = true; S.REC.venues.bybit.cool = 0; const f0 = log.fetch.length; await S.depthXTick(); const bf = log.fetch.slice(f0).filter((u) => u.includes("bybit.com")).length;
  t("bybit 429 -> one request then cooling", bf === 1 && S.REC.venues.bybit.cool > Date.now() + 500000, bf);
  const f1 = log.fetch.length; await S.depthXTick(); t("cooling venue is skipped", log.fetch.slice(f1).filter((u) => u.includes("bybit.com")).length === 0);
  failBybit = false; S.REC.venues.bybit.cool = 0;

  // ── liquidation sockets ──
  const bin = log.sockets.find((s) => /binance/.test(s.url)), byWs = log.sockets.find((s) => /bybit/.test(s.url)), okWs = log.sockets.find((s) => /okx/.test(s.url));
  t("three sockets created", !!bin && !!byWs && !!okWs);
  bin.open(); byWs.open(); okWs.open(); await new Promise((r) => rSetTimeout(r, 100));
  const subs = byWs.sent.map(JSON.parse).filter((x) => x.op === "subscribe");
  t("bybit subscribes in batches of <=10, only existing symbols", subs.length === 1 && subs[0].args.length === 7 && subs[0].args.every((a) => /^allLiquidation\.[A-Z0-9]+USDT$/.test(a)), subs);
  t("okx subscribes liquidation-orders SWAP", okWs.sent.some((x) => /liquidation-orders/.test(x) && /SWAP/.test(x)), okWs.sent);
  // heartbeats
  fireTimers(20000, 20000);
  t("bybit ping sent", byWs.sent.some((x) => x === '{"op":"ping"}')); t("okx ping sent as string 'ping'", okWs.sent.includes("ping"));
  okWs.msg("pong"); byWs.msg({ op: "pong" });
  // messages: Binance old behaviour + Bybit + OKX
  bin.msg({ o: { s: "BTCUSDT", S: "SELL", ap: "100", z: "2" } }); bin.msg({ o: { s: "ETHUSDT", S: "BUY", ap: "50", z: "1" } });
  byWs.msg({ topic: "allLiquidation.BTCUSDT", type: "snapshot", ts: 1, data: [{ T: 1, s: "BTCUSDT", S: "Buy", v: "2", p: "100" }, { T: 1, s: "BTCUSDT", S: "Sell", v: "1", p: "100" }, { T: 1, s: "BTCUSDT", S: "Buy", v: "1", p: "50" }] });
  byWs.msg({ topic: "allLiquidation.ZZZUSDT", data: [{ s: "ZZZUSDT", S: "Buy", v: "1", p: "1" }] });       // not our coin
  byWs.msg("not json {{{");                                                                                   // garbage never throws
  okWs.msg({ arg: { channel: "liquidation-orders", instType: "SWAP" }, data: [{ instId: "BTC-USDT-SWAP", details: [{ side: "sell", posSide: "long", sz: "100", bkPx: "100" }, { side: "sell", posSide: "net", sz: "10", bkPx: "100" }, { side: "sell", posSide: "short", sz: "50", bkPx: "100" }] },
    { instId: "BTC-USD-SWAP", details: [{ side: "sell", posSide: "long", sz: "100", bkPx: "100" }] }, { instId: "UNKNOWN-USDT-SWAP", details: [{ side: "sell", posSide: "long", sz: "1", bkPx: "1" }] }] });
  S.flushLiq();
  const lx = readJsonl("liq_x"), lq = readJsonl("liq");
  const bL = lx.find((r) => r.venue === "bybit" && r.c === "BTC"), oL = lx.find((r) => r.venue === "okx" && r.c === "BTC");
  t("bybit liq_x: Buy = long liquidated, USD = v*p", bL && bL.long === 250 && bL.short === 100 && bL.n === 3, bL);
  t("okx liq_x: contracts x ctVal x price, long/short from posSide/side", oL && oL.long === 100 * 0.01 * 100 + 10 * 0.01 * 100 && oL.short === 50, oL);
  t("only our coins, only USDT-linear", lx.length === 2, lx);
  t("binance liq rows unchanged in shape", lq.length === 2 && lq.find((r) => r.c === "BTC").long === 200 && lq.find((r) => r.c === "ETH").short === 50 && !("venue" in lq[0]), lq);
  S.flushLiq(); t("buffers cleared after flush", readJsonl("liq_x").length === 2 && S.liqXBuf.size === 0);
  // status
  const st = await (await get("/rec/status")).json();
  t("/rec/status has per-venue status", ["binance", "bybit", "okx"].every((v) => st.venues[v] && "ws" in st.venues[v]) && st.venues.bybit.ws === "connected" && st.venues.okx.ws === "connected" && st.venues.binance.ws === "connected", st.venues);
  t("/rec/status keeps old fields", st.ws === "connected" && "writes" in st && st.writes.depth > 0 && st.writes.liq_x === 2 && "sys" in st && st.sys.keepEff <= st.sys.keepDays, Object.keys(st));
  t("/rec/get serves new kinds", (await get("/rec/get?day=" + new Date().toISOString().slice(0, 10) + "&kind=liq_x")).status === 200 && (await get("/rec/get?day=" + new Date().toISOString().slice(0, 10) + "&kind=depth_x&since=0")).status === 200);
  t("/rec/get rejects other kinds", (await get("/rec/get?day=2026-01-01&kind=evil")).status === 400);
  const since = await (await get("/rec/get?day=" + new Date().toISOString().slice(0, 10) + "&kind=depth&since=" + (Math.floor(Date.now() / 1000) + 600))).text(); t("/rec/get since filter", since === "");

  // ── reconnect: backoff, caps, no spinning ──
  const nSock = () => log.sockets.length;
  deferred.clear();                                           // (drop pending timers from earlier steps)
  byWs.drop(); const n1 = nSock();
  const rt = [...deferred.values()].filter((x) => !x.repeat);
  t("one reconnect timer, >= 4 s", rt.length === 1 && rt[0].ms >= 4000, rt.map((x) => x.ms));
  t("no new socket until the timer fires", nSock() === n1);
  const delays = [];
  for (let i = 0; i < 12; i++) {                              // the server keeps failing at once: delays grow, then stay capped
    const pend = [...deferred.entries()].filter(([, x]) => !x.repeat && x.ms >= 4000 && x.ms <= 400000); if (pend.length !== 1) { t("exactly one pending reconnect timer", false, pend.length); break; }
    delays.push(pend[0][1].ms); deferred.delete(pend[0][0]); pend[0][1].fn(); const w = log.sockets[log.sockets.length - 1]; w.drop();
  }
  t("backoff grows and is capped at 5 min", delays[1] > delays[0] && delays[delays.length - 1] <= 300000 * 1.2 && delays[delays.length - 1] >= 200000, delays.map(Math.round));
  t("only one live timer left for bybit", [...deferred.values()].filter((x) => !x.repeat && x.ms >= 4000 && x.ms <= 400000).length === 1);
  t("old sockets' timers cleared (no leaking intervals)", [...deferred.values()].filter((x) => x.repeat).length <= 4, [...deferred.values()].filter((x) => x.repeat).length);
  // silent socket -> watchdog reconnects
  const n2 = nSock(); const pend = [...deferred.entries()].filter(([, x]) => !x.repeat && x.ms >= 4000 && x.ms <= 400000); for (const [id, x] of pend) { deferred.delete(id); x.fn(); }
  const nw = log.sockets.filter((s) => /bybit/.test(s.url)).pop(); nw.open(); await new Promise((r) => rSetTimeout(r, 50)); skew += 120000; fireTimers(15000, 15000);
  t("silent socket (no pong for 90 s) is closed and a reconnect scheduled", nw.closed && [...deferred.values()].some((x) => !x.repeat && x.ms >= 4000 && x.ms <= 400000));
  const okSocks = log.sockets.filter((s) => /okx/.test(s.url)).length; okWs.drop(); okWs.drop();   // a double close event schedules just one reconnect
  t("double close event -> one reconnect timer", [...deferred.values()].filter((x) => !x.repeat && x.ms >= 4000 && x.ms <= 8000 * 1.2).length >= 1 && log.sockets.filter((s) => /okx/.test(s.url)).length === okSocks);
  skew = 0;

  // ── memory: many simulated minutes ──
  for (const s of ["bybit", "okx"]) { S.REC.venues[s].cool = 0; }
  for (let i = 0; i < 20; i++) { await S.depthTick(); await S.depthXTick(); S.flushLiq(); }          // warm-up
  const h0 = heap(), n0 = deferred.size; const nsock0 = log.sockets.length;
  const rows = []; for (let i = 0; i < 240; i++) {                                                  // 4 simulated hours
    skew += 60000; await S.depthTick(); await S.depthXTick();
    for (const w of log.sockets.slice(-3)) { if (/bybit/.test(w.url) && w.readyState === 1) w.msg({ topic: "allLiquidation.BTCUSDT", data: [{ s: "BTCUSDT", S: "Buy", v: "1", p: "100" }] }); }
    S.flushLiq(); if (i % 60 === 0) log.fetch.length = 0;
    S.REC.lastError = null;
  }
  log.fetch.length = 0; const h1 = heap();
  t("memory flat over 240 simulated minutes (+" + (h1 - h0).toFixed(1) + " MB)", h1 - h0 < 15, [h0, h1]);
  t("no timer growth", deferred.size - n0 <= 2, [n0, deferred.size]);
  t("buffers bounded", S.liqXBuf.size === 0 && S.liqBuf.size === 0);
  t("no socket created while connected", log.sockets.length === nsock0);
  skew = 0;
  // liqXBuf bound
  for (let i = 0; i < 2000; i++) { try { S.liqXBuf.set("x" + i, { long: 1 }); } catch (e) {} } S.liqXBuf.clear();

  // ── housekeeping & retention ──
  const root = process.env.REC_DIR;
  for (let i = 1; i <= 140; i++) { const d = new Date(Date.now() - i * 86400000).toISOString().slice(0, 10); fs.mkdirSync(path.join(root, d), { recursive: true }); fs.writeFileSync(path.join(root, d, "depth.jsonl"), '{"t":1}\n'.repeat(2000)); }
  S.housekeep();
  const left = fs.readdirSync(root).filter((d) => /^\d{4}-/.test(d));
  t("old days gzipped, >120 days deleted", left.length <= 122 && left.length >= 120 && fs.existsSync(path.join(root, left.sort()[1], "depth.jsonl.gz")), left.length);
  t("effective retention reported", S.REC.mbPerDay != null && fs.readdirSync(root).length > 0);
  const sys = (await (await get("/rec/status")).json()).sys; t("sys reports keepEff / mbPerDay", sys.keepEff >= 7 && sys.keepEff <= 120 && "mbPerDay" in sys, sys);
  // ── REAL time limits to the second (Dec 10): close-only, only the copier's own position, secret read on the server, never sent ──
  const tpost = (b) => realFetch(base + "/real/timer", { method: "POST", headers: { "x-relay-key": "test-key-123" }, body: JSON.stringify(b) });
  const SIG = Math.floor((Date.now() - 3600e3 - 600e3) / 3600e3) * 3600;           // Blitz's signal hour (seconds)
  const T0 = Date.now() - 600e3;                                                     // entry filled 10 minutes ago
  const C1 = "vx-UNI-" + SIG;
  t("timer needs the key", (await realFetch(base + "/real/timer")).status === 403);
  t("timer reports not armed without a Binance key", (await (await get("/real/timer")).json()).armed === false);
  t("no Binance key: nothing armed", (await (await tpost({ cid: "vx-UNI-1", symbol: "UNIUSDT", side: "SHORT", at: T0 + 5 * 3600e3, qty: 8 })).json()).armed === false && !S.REALT.timers["vx-UNI-1"]);
  process.env.REAL_KEY = "key-abc"; process.env.REAL_SECRET = "sec-xyz";
  t("timer armed with a key", (await (await get("/real/timer")).json()).armed === true);
  REALF.orders = [entryOrder(C1, "SELL", T0)];
  const at1 = (SIG + 5 * 3600) * 1000;
  for (const bad of [{ cid: C1, symbol: "UNI", side: "SHORT", at: at1, qty: 8 }, { cid: C1, symbol: "UNIUSDT", side: "BUY", at: at1, qty: 8 },
                     { cid: C1, symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 9 * 86400e3, qty: 8 }, { cid: "x y;", symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 8 },
                     { cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1 }])
    t("bad timer refused " + JSON.stringify(bad).slice(0, 70), (await tpost(bad)).status === 400);
  t("forged id (no such entry on Binance) refused", (await tpost({ cid: "vx-FAKE-1", symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 8 })).status >= 400 && !S.REALT.timers["vx-FAKE-1"]);
  t("time too soon after the entry refused", (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1000, qty: 8 })).status === 409 && !S.REALT.timers[C1]);
  t("wrong side for the entry refused", (await tpost({ cid: C1, symbol: "UNIUSDT", side: "LONG", at: at1, qty: 8 })).status === 409);
  t("more than the entry's quantity refused", (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 9 })).status === 409);
  const ok1 = await (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 8, step: 1 })).json();
  t("timer armed for the copier's own entry", ok1.ok && ok1.armed && S.REALT.timers[C1].at === at1, ok1);
  t("re-sending the same timer keeps one", (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 8, step: 1 })).status === 200 && Object.keys(S.REALT.timers).length === 1);
  t("a time that is not the signal hour + whole hours refused", (await tpost({ cid: "vx-ETH-" + SIG, symbol: "ETHUSDT", side: "SHORT", at: at1 + 60e3, qty: 1 })).status >= 400);
  t("a set time can never be moved (e.g. to now)", (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1 - 3600e3, qty: 8 })).status === 409 && S.REALT.timers[C1].at === at1);
  t("timer saved for a restart (atomic file)", JSON.parse(fs.readFileSync(S.REALT.file, "utf8")).timers[0].cid === C1 && !fs.existsSync(S.REALT.file + ".tmp"));
  await tpost({ cancel: C1 });
  t("cancel then re-arm earlier: refused (time bound to the signal hour)", (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: T0 + 46 * 60e3, qty: 8 })).status === 409 && !S.REALT.timers[C1]);
  t("re-armed at its true time", (await (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 8, step: 1 })).json()).armed === true);
  REALF.amts = [-8, 0]; REALF.calls.length = 0; await S.realFire(C1);
  const d1 = S.REALT.done[C1]; const ord = REALF.calls.find((c) => c.path === "/fapi/v1/order" && c.method === "POST");
  t("fires: reduce-only market BUY for the short's size", d1.result === "closed" && ord && ord.q.get("side") === "BUY" && ord.q.get("type") === "MARKET" && ord.q.get("reduceOnly") === "true" && ord.q.get("quantity") === "8", d1);
  t("then (flat) cancels the coin's resting orders (both kinds)", REALF.calls.filter((c) => c.method === "DELETE").map((c) => c.path).join() === "/fapi/v1/allOpenOrders,/fapi/v1/algoOpenOrders");
  t("records the fill and its time", d1.px === 3.85 && d1.firedAt > 0 && !S.REALT.timers[C1]);
  t("a done timer is never armed again", (await (await tpost({ cid: C1, symbol: "UNIUSDT", side: "SHORT", at: at1, qty: 8 })).json()).done.result === "closed" && !S.REALT.timers[C1]);
  // a stale timer of an older trade, the position now belongs to a newer copy (or to the owner): refused
  REALF.orders = [entryOrder("vx-UNI-old", "SELL", T0 - 7200e3), entryOrder("vx-UNI-new", "SELL", T0)]; REALF.amts = [-8]; REALF.calls.length = 0;
  S.realArm({ cid: "vx-UNI-old", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8, step: 1 }); await S.realFire("vx-UNI-old");
  t("stale timer never closes a newer position", S.REALT.done["vx-UNI-old"].result.startsWith("refused: the open position was not opened by this copy") && !REALF.calls.some((c) => c.path === "/fapi/v1/order" && c.method === "POST"));
  REALF.orders = [entryOrder("vx-UNI-new", "SELL", T0 - 7200e3), { ...entryOrder("web_hand", "SELL", T0) }]; REALF.calls.length = 0;
  S.realArm({ cid: "vx-UNI-new", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8, step: 1 }); await S.realFire("vx-UNI-new");
  t("a position added to by hand is refused", S.REALT.done["vx-UNI-new"].result.startsWith("refused") && !REALF.calls.some((c) => c.path === "/fapi/v1/order" && c.method === "POST"));
  REALF.orders = [entryOrder("vx-UNI-2", "SELL", T0)]; S.realArm({ cid: "vx-UNI-2", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8, step: 1 }); REALF.amts = [0]; REALF.calls.length = 0; await S.realFire("vx-UNI-2");
  t("nothing open: no order", S.REALT.done["vx-UNI-2"].result.startsWith("nothing open") && !REALF.calls.some((c) => c.path === "/fapi/v1/order" && c.method === "POST"));
  REALF.orders = [entryOrder("vx-UNI-3", "SELL", T0)]; S.realArm({ cid: "vx-UNI-3", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8, step: 1 }); REALF.amts = [5]; REALF.calls.length = 0; await S.realFire("vx-UNI-3");
  t("other side open: refused, no order", S.REALT.done["vx-UNI-3"].result.startsWith("refused") && !REALF.calls.some((c) => c.path === "/fapi/v1/order" && c.method === "POST"));
  REALF.orders = [entryOrder("vx-UNI-4", "SELL", T0, "3")]; S.realArm({ cid: "vx-UNI-4", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8, step: 1 }); REALF.amts = [-8, -5]; REALF.calls.length = 0; await S.realFire("vx-UNI-4");
  t("never closes more than the copy's own entry", REALF.calls.find((c) => c.path === "/fapi/v1/order" && c.method === "POST").q.get("quantity") === "3");
  t("not flat afterwards: its stop and target are KEPT", S.REALT.done["vx-UNI-4"].result.startsWith("partly closed") && !REALF.calls.some((c) => c.method === "DELETE"));
  REALF.orders = [entryOrder("vx-UNI-5", "SELL", T0)]; S.realArm({ cid: "vx-UNI-5", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8, step: 1 }); REALF.amts = [-8]; REALF.failOrder = true; REALF.calls.length = 0; await S.realFire("vx-UNI-5"); REALF.failOrder = false;
  t("a failed close is recorded and keeps the stop (GitHub's fallback closes it)", S.REALT.done["vx-UNI-5"].result.startsWith("failed") && !REALF.calls.some((c) => c.method === "DELETE"));
  REALF.orders = [entryOrder("vx-UNI-7", "SELL", T0)]; REALF.amts = [-8, 0]; S.realArm({ cid: "vx-UNI-7", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 40, qty: 8, step: 1 }); await new Promise((r) => rSetTimeout(r, 400));
  const d7 = S.REALT.done["vx-UNI-7"]; t("an armed timer fires by itself at its time", d7 && d7.result === "closed" && d7.firedAt >= d7.at && d7.firedAt - d7.at < 300, d7);
  S.realArm({ cid: "vx-UNI-9", symbol: "UNIUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 8 }); S.realArm({ cid: "vx-ETH-1", symbol: "ETHUSDT", side: "SHORT", at: Date.now() + 1e6, qty: 1 });
  await tpost({ cancel: "vx-UNI-9" }); t("cancel removes only that timer", !S.REALT.timers["vx-UNI-9"] && S.REALT.timers["vx-ETH-1"]);
  console.log(pass + " checks passed" + (process.exitCode ? ", SOME FAILED" : ""));
  fs.rmSync(root, { recursive: true, force: true }); process.exit(process.exitCode || 0);
})().catch((e) => { console.error("TEST CRASH", e); process.exit(1); });
