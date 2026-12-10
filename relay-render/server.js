// The live relay (+ on our own server, a minute-by-minute recorder). No dependencies.
// GET /api/live?coins=BTC,ETH&pages=1&kl=72  ->  hourly live data for the research machine
// GET /where -> can Binance be reached from here      GET /rec/status, /rec/get?day=YYYY-MM-DD&kind=depth|funding|liq|depth_x|liq_x  (key needed)
const http = require("http");
const fs = require("fs");
const path = require("path");
const os = require("os");
const zlib = require("zlib");
const readline = require("readline");
const handler = require("./live.js");
const KEY = process.env.RELAY_KEY || "";
// owner, Dec 8: the relay key was rotated while the server could not be reached; the server also accepts the new key,
// known here only by its SHA-256 fingerprint (set by the "relay key fingerprint" workflow from the RM_RELAY_KEY secret)
const KEY_SHA = "11f5388ca6e8ea5fcd65a250c9874ef14eb3693a331a00e08ebea949e3df2daa";
const sha = (x) => require("crypto").createHash("sha256").update(String(x)).digest("hex");
const keyOk = (k) => !!k && (k === KEY || (/^[0-9a-f]{64}$/.test(KEY_SHA) && sha(k) === KEY_SHA));
const okKey = (req, u) => !KEY || keyOk(req.headers["x-relay-key"]) || keyOk(u.searchParams.get("key"));

// ── RECORDER: only on our own server (it has a key); Render/Vercel never run it ─────────────────────────
// Binance gives no free history for liquidations or order books, so we record them ourselves from today on.
// owner, Dec 8 (recorder upgrade): all 73 coins the research machine uses (rm/config.py COINS + WIDE, dead coins left out) at depth 100 with more
// bands; Bybit and OKX order books (top 20) and liquidation streams next to Binance's. Every feature is isolated: one failing never stops the others.
const TEST = !!process.env.RELAY_TEST_OFFLINE;                       // tests only: fakes are injected by the test, no timers start by themselves
const REC = { on: !!KEY, dir: process.env.REC_DIR || path.join(__dirname, "data"), started: Date.now(), writes: { depth: 0, funding: 0, liq: 0, depth_x: 0, liq_x: 0 },
              last: {}, errors: 0, lastError: null, ws: "off", coolUntil: 0, binW: null, depthMs: null,
              venues: { bybit: { ws: "off", msgs: 0, lastMsg: null, reconnects: 0, fails: 0, depthOk: 0, depthErr: 0, lastDepth: null, cool: 0, lastError: null },
                        okx: { ws: "off", msgs: 0, lastMsg: null, reconnects: 0, fails: 0, depthOk: 0, depthErr: 0, lastDepth: null, cool: 0, lastError: null } } };
const COINS = ("BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP SUI APT INJ TIA SEI WLD FET HBAR XLM ALGO ICP VET CRV LDO IMX STX RUNE ZEC 1000PEPE 1000SHIB ORDI WIF JUP ONDO PENDLE KAS ENA TON TAO HYPE " +
               "EOS 1000BONK GALA DYDX APE SAND AXS CHZ MANA CFX GRT THETA ENS MASK 1000FLOKI TRB SNX COMP NEO AR JASMY XTZ").split(" ");   // = rm/config.py COINS + WIDE without the dead (LUNA, FTT, SRM)
const COINSET = new Set(COINS);
const X_COINS = "BTC ETH SOL XRP BNB DOGE ADA AVAX LINK LTC DOT BCH TRX SUI TON ARB OP APT NEAR HYPE".split(" ");   // Bybit / OKX books: the most liquid ones
const FAPI = "https://fapi.binance.com";
const day = (t) => new Date(t).toISOString().slice(0, 10);
const sleep = (ms) => new Promise((s) => setTimeout(s, TEST ? 0 : ms));        // (tests run the pacing at full speed)
function write(kind, rows) {
  if (!rows.length) return;
  try {
    const d = path.join(REC.dir, day(Date.now())); fs.mkdirSync(d, { recursive: true });
    fs.appendFileSync(path.join(d, kind + ".jsonl"), rows.map((r) => JSON.stringify(r)).join("\n") + "\n");
    REC.writes[kind] = (REC.writes[kind] || 0) + rows.length; REC.last[kind] = Date.now();
  } catch (e) { REC.errors++; REC.lastError = String(e).slice(0, 200); }
}
async function getJSON(p) {
  if (Date.now() < REC.coolUntil) throw new Error("cooling down");
  const ctl = new AbortController(); const tm = setTimeout(() => ctl.abort(), 15000);
  try {
    const r = await fetch(FAPI + p, { signal: ctl.signal });
    try { const w = r.headers && r.headers.get && r.headers.get("x-mbx-used-weight-1m"); if (w) REC.binW = +w; } catch (e) {}   // Binance's own count of this IP's weight in the last minute
    if (r.status === 418 || r.status === 429) { REC.coolUntil = Date.now() + 600000; throw new Error("rate limit " + r.status); }
    if (!r.ok) throw new Error("HTTP " + r.status);
    return await r.json();
  } finally { clearTimeout(tm); }
}
async function getExt(url, ms = 10000) {         // Bybit / OKX public REST (no keys)
  const ctl = new AbortController(); const tm = setTimeout(() => ctl.abort(), ms);
  try {
    const r = await fetch(url, { signal: ctl.signal, headers: { "User-Agent": "research-machine-recorder/1.0" } });
    if (r.status === 403 || r.status === 418 || r.status === 429) { const e = new Error("rate limit " + r.status); e.limit = true; throw e; }
    if (!r.ok) throw new Error("HTTP " + r.status);
    return await r.json();
  } finally { clearTimeout(tm); }
}
// order-book bands from [price, USD] levels: money waiting within 0.2 / 0.5 / 1 / 2% of the mid (and 5% only when the book reaches it).
// cov = how far (basis points) the fetched levels reach on the thinner side: a band wider than cov is cut short by the depth limit (e.g. BTC at depth 100).
function bookRow(bids, asks) {
  if (!bids.length || !asks.length) return null;
  let bb = -Infinity, ba = Infinity; for (const l of bids) if (l[0] > bb) bb = l[0]; for (const l of asks) if (l[0] < ba) ba = l[0];
  const mid = (bb + ba) / 2; if (!(mid > 0)) return null;
  let lo = Infinity, hi = -Infinity; for (const l of bids) if (l[0] < lo) lo = l[0]; for (const l of asks) if (l[0] > hi) hi = l[0];
  const cov = Math.min(1 - lo / mid, hi / mid - 1), within = (side, pct) => { let s = 0; for (const l of side) if (Math.abs(l[0] / mid - 1) <= pct) s += l[1]; return Math.round(s); };
  const o = { mid: +mid.toPrecision(8), spr: +((ba - bb) / mid * 1e4).toFixed(2),
              b02: within(bids, 0.002), a02: within(asks, 0.002), b05: within(bids, 0.005), a05: within(asks, 0.005),
              b1: within(bids, 0.01), a1: within(asks, 0.01), b2: within(bids, 0.02), a2: within(asks, 0.02), cov: Math.max(0, Math.round(cov * 1e4)) };
  if (cov >= 0.05) { o.b5 = within(bids, 0.05); o.a5 = within(asks, 0.05); }
  return o;
}
// order-book depth around the mid price, every minute. Binance /depth limit=100 costs weight 5: 73 coins = 365 of the 2400 per minute (target: stay under ~900 with everything)
const binDead = new Map();                                      // symbols Binance does not list (HTTP 400): not asked again for 6 hours
async function depthTick() {
  const t0 = Date.now(), t = Math.floor(t0 / 60000) * 60; const rows = [];
  for (const c of COINS) {
    if ((binDead.get(c) || 0) > Date.now()) continue;
    if (REC.binW != null && REC.binW > 1800 && Date.now() - t0 > 1000) { REC.lastError = "depth: Binance weight " + REC.binW + " high, rest of tick skipped"; break; }
    try {
      const b = await getJSON(`/fapi/v1/depth?symbol=${c}USDT&limit=100`);
      if (!b || !Array.isArray(b.bids) || !Array.isArray(b.asks)) { binDead.set(c, Date.now() + 6 * 3600000); continue; }   // Dec 9: delisted coin (EOS) answers without a book: skip it for 6 h instead of logging an error every minute
      const r = bookRow(b.bids.map(([p, q]) => [+p, +p * +q]), b.asks.map(([p, q]) => [+p, +p * +q]));
      if (r) rows.push({ t, c, ...r });
    } catch (e) {
      REC.errors++; REC.lastError = `depth ${c}: ${String(e).slice(0, 120)}`;
      if (String(e).includes("HTTP 400")) binDead.set(c, Date.now() + 6 * 3600000);
      if (String(e).includes("rate limit") || String(e).includes("cooling")) break;
    }
    await sleep(120);                                           // spread the requests over ~30 s
  }
  REC.depthMs = Date.now() - t0;
  write("depth", rows);
  try { guardTick(Object.fromEntries(rows.map((r) => [r.c, r.mid]))); } catch (e) { REC.lastError = "guard: " + String(e).slice(0, 120); }
}
// funding rate + mark/index price for every coin, every 5 minutes (one request)
async function fundingTick() {
  try {
    const all = await getJSON("/fapi/v1/premiumIndex"); const t = Math.floor(Date.now() / 60000) * 60; const want = new Set(COINS.map((c) => c + "USDT"));
    write("funding", all.filter((x) => want.has(x.symbol)).map((x) => ({ t, c: x.symbol.slice(0, -4), fr: +x.lastFundingRate, mark: +x.markPrice, index: +x.indexPrice, next: Math.floor(x.nextFundingTime / 1000) })));
  } catch (e) { REC.errors++; REC.lastError = "funding: " + String(e).slice(0, 120); }
}
// ── Bybit and OKX: instrument lists (which symbols exist, OKX contract sizes), refreshed every 12 h ──────────────────────────────
const XI = { bybit: new Set(), okx: new Map(), at: { bybit: 0, okx: 0 } };
const OKX_ALIAS = { PEPE: "1000PEPE", SHIB: "1000SHIB", BONK: "1000BONK", FLOKI: "1000FLOKI" };    // OKX lists these without the 1000 (USD value is the same either way)
async function loadInstruments(v) {
  if (Date.now() - XI.at[v] < (XI[v].size ? 12 * 3600000 : 120000)) return;       // retry a failed load only every 2 min
  XI.at[v] = Date.now();
  try {
    if (v === "bybit") {
      const j = await getExt("https://api.bybit.com/v5/market/instruments-info?category=linear&limit=1000");
      const s = new Set(((j.result && j.result.list) || []).filter((x) => x.quoteCoin === "USDT" && x.status === "Trading" && /^[A-Z0-9]+USDT$/.test(x.symbol)).map((x) => x.symbol));
      if (s.size) XI.bybit = s;
    } else {
      const j = await getExt("https://www.okx.com/api/v5/public/instruments?instType=SWAP");
      const m = new Map(); for (const x of j.data || []) if (x.settleCcy === "USDT" && x.ctType === "linear" && x.state === "live" && +x.ctVal > 0) m.set(x.instId, +x.ctVal);
      if (m.size) XI.okx = m;
    }
  } catch (e) { const V = REC.venues[v]; V.lastError = "instruments: " + String(e).slice(0, 100); }
}
// Bybit names some 1000x coins the other way round (1000SHIB -> SHIB1000USDT; 1000PEPE stays 1000PEPEUSDT). owner, Dec 8: resolve against the venue's list
const bybitSym = (c) => { const a = [c + "USDT"]; if (c.startsWith("1000")) a.push(c.slice(4) + "1000USDT");
  if (!XI.bybit.size) return a[0]; for (const x of a) if (XI.bybit.has(x)) return x; return null; };
const BYBIT_REV = {};                                                   // Bybit symbol -> our coin name (for liquidation messages)
const xSym = { bybit: (c) => bybitSym(c) || c + "USDT", okx: (c) => c + "-USDT-SWAP" };
async function xBook(v, c) {
  if (v === "bybit") {
    const j = await getExt(`https://api.bybit.com/v5/market/orderbook?category=linear&symbol=${c}USDT&limit=200`);
    if (j.retCode !== 0 || !j.result) throw new Error("retCode " + j.retCode);
    return bookRow(j.result.b.map(([p, q]) => [+p, +p * +q]), j.result.a.map(([p, q]) => [+p, +p * +q]));
  }
  const id = c + "-USDT-SWAP", ct = XI.okx.get(id);
  const j = await getExt(`https://www.okx.com/api/v5/market/books?instId=${id}&sz=400`);
  if (j.code !== "0" || !j.data || !j.data[0]) throw new Error("code " + j.code);
  return bookRow(j.data[0].bids.map(([p, q]) => [+p, +p * +q * ct]), j.data[0].asks.map(([p, q]) => [+p, +p * +q * ct]));   // OKX sizes are in contracts
}
// one snapshot per venue per minute for the top coins. Limits: Bybit 600 requests / 5 s, OKX 20 / 2 s per IP: we send ~4 per second, one venue after the other
async function depthXTick() {
  const t = Math.floor(Date.now() / 60000) * 60;
  for (const v of ["bybit", "okx"]) {
    const V = REC.venues[v]; const rows = [];
    try {
      if (Date.now() < V.cool) continue;
      await loadInstruments(v);
      let streak = 0;
      for (const c of X_COINS) {
        if (v === "bybit" ? !XI.bybit.has(xSym.bybit(c)) : !XI.okx.has(xSym.okx(c))) continue;       // does not exist on this venue (or list not loaded yet)
        try { const r = await xBook(v, c); if (r) { rows.push({ t, c, venue: v, ...r }); V.depthOk++; V.lastDepth = Date.now(); streak = 0; } }
        catch (e) {
          V.depthErr++; streak++; V.lastError = `depth ${c}: ${String(e).slice(0, 100)}`;
          if (e.limit) { V.fails++; V.cool = Date.now() + 600000; break; }
          if (streak >= 5) { V.fails++; V.cool = Date.now() + Math.min(30, 2 ** Math.min(V.fails, 5)) * 60000; break; }   // five misses in a row: back off 2, 4, 8 ... 30 min
        }
        await sleep(250);
      }
      if (rows.length) V.fails = 0;
    } catch (e) { V.lastError = "tick: " + String(e).slice(0, 100); }
    try { write("depth_x", rows); } catch (e) {}
  }
}
// ── live liquidations ─────────────────────────────────────────────────────────────────────────────
// forced liquidations (live stream only on Binance): summed per minute and coin, long vs short
const liqBuf = new Map();
// Bybit / OKX: the same per minute, kept apart per venue (bounded: only our coins, at most 600 keys)
const liqXBuf = new Map();
function addLiqX(venue, coin, usd, isLong) {
  if (!(usd > 0) || !COINSET.has(coin)) return;
  const k = venue + "|" + coin; let e = liqXBuf.get(k);
  if (!e) { if (liqXBuf.size >= 600) return; e = { venue, c: coin, long: 0, short: 0, n: 0 }; liqXBuf.set(k, e); }
  if (isLong) e.long += usd; else e.short += usd; e.n++;
}
// Binance split its futures streams in 2026: liquidations now live under /market (the old /ws address connects but stays silent)
const LIQ_URLS = ["wss://fstream.binance.com/market/ws/!forceOrder@arr", "wss://fstream.binance.com/ws/!forceOrder@arr"];
let liqUrl = 0, liqWs = null;
REC.liqMsgs = 0; REC.liqLastMsg = null; REC.liqUrl = null;
function startLiq() {
  if (typeof WebSocket === "undefined") { REC.ws = "unavailable (Node " + process.version + ")"; return; }
  let ws; const url = LIQ_URLS[liqUrl % LIQ_URLS.length];
  try { ws = new WebSocket(url); liqWs = ws; REC.ws = "connecting"; REC.liqUrl = url; } catch (e) { REC.ws = "error " + String(e).slice(0, 80); setTimeout(startLiq, 60000); return; }
  ws.onopen = () => { REC.ws = "connected"; REC.liqOpened = Date.now(); };
  ws.onmessage = (m) => {
    try {
      REC.liqMsgs++; REC.liqLastMsg = Date.now();
      const o = JSON.parse(typeof m.data === "string" ? m.data : String(m.data)).o; if (!o || !o.s.endsWith("USDT")) return;
      const c = o.s.slice(0, -4), v = +o.ap * +o.z || +o.p * +o.q;
      const e = liqBuf.get(c) || { long: 0, short: 0, n: 0 };
      if (o.S === "SELL") e.long += v; else e.short += v;              // a SELL liquidation closes a long position
      e.n++; liqBuf.set(c, e);
    } catch (e) {}
  };
  ws.onclose = () => { if (liqWs === ws) { REC.ws = "reconnecting"; setTimeout(startLiq, 5000); } };
  ws.onerror = () => { try { ws.close(); } catch (e) {} };
}
// watchdog: a market-wide liquidation stream is never silent for 20 minutes; if it is, reconnect (and try the other address)
function liqWatchdog() {
  if (!REC.on || REC.ws !== "connected") return;
  const quietSince = REC.liqLastMsg || REC.liqOpened || Date.now();
  if (Date.now() - quietSince > 20 * 60000) {
    REC.lastError = "liquidation stream silent 20 min on " + REC.liqUrl + ", switching"; REC.errors++;
    liqUrl++; const old = liqWs; liqWs = null; try { old && old.close(); } catch (e) {} startLiq();
  }
}
// a reconnecting socket with heartbeat, a silence watchdog and capped exponential backoff (5 s ... 5 min, jittered). One socket per venue at a time;
// events of an old socket are ignored (generation counter), timers are cleared on every close, nothing accumulates.
function venueWs(name, cfg) {
  const V = REC.venues[name]; let gen = 0, pending = null, urlIdx = 0;
  function connect() {
    pending = null;
    if (typeof WebSocket === "undefined") { V.ws = "unavailable"; return; }
    const my = ++gen; let ws, pingT = null, wdT = null, done = false;
    const url = cfg.urls[urlIdx % cfg.urls.length];
    const closed = () => {
      if (done || gen !== my) return; done = true; clearInterval(pingT); clearInterval(wdT);
      if (V.opened && Date.now() - V.opened > 60000) V.fails = 0;                        // it was healthy for a while: start the backoff over
      else { V.fails++; if (!V.opened || Date.now() - V.opened < 10000) urlIdx++; }       // died young: next address
      V.ws = "reconnecting"; V.reconnects++;
      const wait = Math.min(300000, 5000 * 2 ** Math.min(Math.max(V.fails - 1, 0), 6)) * (0.8 + Math.random() * 0.4);
      V.nextTryAt = Date.now() + wait; if (!pending) pending = setTimeout(connect, wait);
    };
    V.opened = null;
    try { ws = new WebSocket(url); V.ws = "connecting"; V.url = url; } catch (e) { V.ws = "error"; V.lastError = String(e).slice(0, 80); V.fails++; done = true; if (!pending) pending = setTimeout(connect, 60000); return; }
    cfg.sock = ws;
    ws.onopen = () => {
      if (gen !== my || done) return; V.ws = "connected"; V.opened = Date.now(); V.lastMsg = null;
      try { cfg.onOpen(ws, () => gen === my && !done); } catch (e) { V.lastError = "open: " + String(e).slice(0, 80); }
      pingT = setInterval(() => { try { cfg.ping(ws); } catch (e) {} }, cfg.pingMs);
      wdT = setInterval(() => {                                                          // no frame (pongs count) for deadMs: the socket is dead
        if (Date.now() - (V.lastMsg || V.opened) > cfg.deadMs) { V.lastError = "silent " + Math.round(cfg.deadMs / 1000) + " s, reconnecting"; try { ws.close(); } catch (e) {} closed(); }
      }, 15000);
    };
    ws.onmessage = (m) => {
      if (gen !== my) return;
      try { V.msgs++; V.lastMsg = Date.now(); cfg.onMessage(typeof m.data === "string" ? m.data : String(m.data), V); } catch (e) {}
    };
    ws.onclose = closed;
    ws.onerror = () => { try { ws.close(); } catch (e) {} setTimeout(closed, 1000); };
  }
  connect();
  return { stop() { gen++; if (pending) clearTimeout(pending); try { cfg.sock && cfg.sock.close(); } catch (e) {} } };
}
const BYBIT_LIQ = {
  urls: ["wss://stream.bybit.com/v5/public/linear"], pingMs: 20000, deadMs: 90000,
  async onOpen(ws, alive) {
    await loadInstruments("bybit");
    const syms = []; for (const c of COINS) { const b = bybitSym(c); if (b) { syms.push(b); BYBIT_REV[b] = c; } }
    const per = XI.bybit.size ? 10 : 1;                                   // venue list not loaded: one topic per message, so one unknown name cannot spoil a batch
    for (let i = 0; i < syms.length; i += per) {                                         // topics per subscribe message, spaced out
      if (!alive() || ws.readyState !== 1) return;
      ws.send(JSON.stringify({ op: "subscribe", args: syms.slice(i, i + per).map((s) => "allLiquidation." + s) })); await sleep(per === 1 ? 40 : 150);
    }
  },
  ping(ws) { ws.send(JSON.stringify({ op: "ping" })); },
  onMessage(d, V) {
    const j = JSON.parse(d);
    if (j.op === "subscribe" && j.success === false) { V.lastError = "subscribe: " + String(j.ret_msg).slice(0, 100); return; }
    if (!j.topic || !String(j.topic).startsWith("allLiquidation.") || !Array.isArray(j.data)) return;
    V.liqMsgs = (V.liqMsgs || 0) + 1; V.lastLiq = Date.now();
    for (const x of j.data) {
      if (!x || typeof x.s !== "string" || !x.s.endsWith("USDT")) continue;
      addLiqX("bybit", BYBIT_REV[x.s] || x.s.slice(0, -4), +x.v * +x.p, x.S === "Buy");                    // Bybit: "Buy" = a long position was liquidated; v in coins, p = bankruptcy price
    }
  } };
const OKX_LIQ = {
  urls: ["wss://ws.okx.com:8443/ws/v5/public", "wss://ws.okx.com/ws/v5/public"], pingMs: 20000, deadMs: 90000,
  async onOpen(ws, alive) { await loadInstruments("okx"); if (alive() && ws.readyState === 1) ws.send(JSON.stringify({ op: "subscribe", args: [{ channel: "liquidation-orders", instType: "SWAP" }] })); },
  ping(ws) { ws.send("ping"); },
  onMessage(d, V) {
    if (d === "pong") return;
    const j = JSON.parse(d);
    if (j.event === "error") { V.lastError = "okx: " + String(j.msg).slice(0, 100); return; }
    if (!j.arg || j.arg.channel !== "liquidation-orders" || !Array.isArray(j.data)) return;
    V.liqMsgs = (V.liqMsgs || 0) + 1; V.lastLiq = Date.now();
    for (const it of j.data) {
      if (!it || typeof it.instId !== "string" || !it.instId.endsWith("-USDT-SWAP")) continue;
      const base = it.instId.split("-")[0], coin = OKX_ALIAS[base] || base, ct = XI.okx.get(it.instId);
      if (!ct) { V.noCt = (V.noCt || 0) + 1; continue; }
      for (const x of it.details || []) addLiqX("okx", coin, +x.sz * ct * +x.bkPx, x.posSide === "long" || (x.posSide !== "short" && x.side === "sell"));   // contracts -> coins -> USD
    }
  } };
function flushLiq() {
  const t = Math.floor(Date.now() / 60000) * 60 - 60; const rows = [];
  for (const [c, e] of liqBuf) rows.push({ t, c, long: Math.round(e.long), short: Math.round(e.short), n: e.n });
  liqBuf.clear(); write("liq", rows);
  try {
    const xr = []; for (const e of liqXBuf.values()) xr.push({ t, c: e.c, venue: e.venue, long: Math.round(e.long), short: Math.round(e.short), n: e.n });
    liqXBuf.clear(); write("liq_x", xr);
  } catch (e) { liqXBuf.clear(); }
}
function safeEvery(ms, fn) {           // never overlaps itself, never throws
  let busy = false;
  const run = async () => { if (busy) return; busy = true; try { await fn(); } catch (e) { REC.errors++; REC.lastError = String(e).slice(0, 200); } finally { busy = false; } };
  run(); return setInterval(run, ms);
}
let venueSocks = [];
if (REC.on) {
  try { fs.mkdirSync(REC.dir, { recursive: true }); } catch (e) {}
  if (!TEST) { safeEvery(60000, depthTick); safeEvery(300000, fundingTick); setTimeout(() => safeEvery(60000, depthXTick), 20000); setInterval(flushLiq, 60000); setInterval(liqWatchdog, 60000); }
  try { startLiq(); } catch (e) { REC.lastError = "binance ws: " + String(e).slice(0, 80); }
  try { venueSocks.push(venueWs("bybit", BYBIT_LIQ)); } catch (e) { REC.venues.bybit.lastError = "ws: " + String(e).slice(0, 80); }
  try { venueSocks.push(venueWs("okx", OKX_LIQ)); } catch (e) { REC.venues.okx.lastError = "ws: " + String(e).slice(0, 80); }
}
// ── HOUSEKEEPING: the disk can never fill up ──────────────────────────────────────────────────────────
// finished days are gzipped (~8x smaller), days older than KEEP_DAYS are deleted, and if free space ever drops
// below 2 GB the oldest days go first. GitHub keeps the hourly summaries forever, so nothing important is lost.
const KEEP_DAYS = +(process.env.REC_KEEP_DAYS || 120);
let keepEff = KEEP_DAYS;                  // days actually kept (lower than KEEP_DAYS when the projected volume would not fit)
function dirMB(d) { let s = 0; try { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, f.name); s += f.isDirectory() ? dirMB(p) : fs.statSync(p).size / 1e6; } } catch (e) {} return s; }
function diskFreeGB() { try { const st = fs.statfsSync(REC.dir); return (st.bavail * st.bsize) / 1e9; } catch (e) { return null; } }
function housekeep() {
  try {
    const today = day(Date.now()); const days = fs.readdirSync(REC.dir).filter((d) => /^\d{4}-\d\d-\d\d$/.test(d)).sort();
    for (const d of days) {
      if (d >= today) continue;
      for (const f of fs.readdirSync(path.join(REC.dir, d))) {
        if (!f.endsWith(".jsonl")) continue;
        const p = path.join(REC.dir, d, f);
        fs.writeFileSync(p + ".gz", zlib.gzipSync(fs.readFileSync(p))); fs.unlinkSync(p);
      }
    }
    // owner, Dec 8: retention adapts to the disk. Average size of the last finished (gzipped) days x the days we want must fit in what is free now
    // plus what the recordings already use, minus a 2.5 GB reserve; otherwise fewer days are kept (never fewer than 7). Raw today is ~30 MB, gzipped ~6 MB.
    const done = days.filter((d) => d < today).slice(-7).map((d) => dirMB(path.join(REC.dir, d))).filter((x) => x > 0);
    REC.mbPerDay = done.length ? +(done.reduce((a, b) => a + b, 0) / done.length).toFixed(1) : null;
    const free = diskFreeGB(); keepEff = KEEP_DAYS;
    if (REC.mbPerDay && free != null) keepEff = Math.max(7, Math.min(KEEP_DAYS, Math.floor((dirMB(REC.dir) + free * 1000 - 2500 - 100) / Math.max(REC.mbPerDay, 0.5))));
    const cutoff = day(Date.now() - keepEff * 86400000);
    for (const d of days) if (d < cutoff) fs.rmSync(path.join(REC.dir, d), { recursive: true, force: true });
    let left = fs.readdirSync(REC.dir).filter((d) => /^\d{4}-\d\d-\d\d$/.test(d)).sort();
    while (left.length > 2 && (diskFreeGB() ?? 99) < 2) { fs.rmSync(path.join(REC.dir, left.shift()), { recursive: true, force: true }); }
    REC.housekept = new Date().toISOString().slice(0, 16);
  } catch (e) { REC.errors++; REC.lastError = "housekeeping: " + String(e).slice(0, 150); }
}
if (REC.on && !TEST) { setTimeout(housekeep, 30000); setInterval(housekeep, 6 * 3600000); }
function sysStats() {
  return { diskFreeGB: diskFreeGB() == null ? null : +diskFreeGB().toFixed(2), recMB: +dirMB(REC.dir).toFixed(1), memFreeMB: Math.round(os.freemem() / 1e6),
           memTotalMB: Math.round(os.totalmem() / 1e6), rssMB: Math.round(process.memoryUsage().rss / 1e6), load1: +os.loadavg()[0].toFixed(2),
           load15: +os.loadavg()[2].toFixed(2), cpus: os.cpus().length, keepDays: KEEP_DAYS, keepEff, mbPerDay: REC.mbPerDay || null, housekept: REC.housekept || null };
}

// ── SERVER GUARD: each hourly run hands over the open paper positions and their shock plan; the server watches every minute ──
// (it already reads every coin's order book each minute) and records stop / target touches and shocks with the exact minute and price.
const GUARD = { positions: [], events: [], set: null };
function guardTick(mids) {
  const now = Math.floor(Date.now() / 1000);
  for (const p of GUARD.positions) {
    const m = mids[p.coin]; if (!m || p.done) continue;
    const adv = p.sd > 0 ? (p.entry - m) / p.entry : (m - p.entry) / p.entry;
    p.hist = (p.hist || []).filter((h) => h[0] > now - 3600); p.hist.push([now, m]);
    const ago = p.hist[0][1], fast = p.sd > 0 ? (ago - m) / ago : (m - ago) / ago;          // move against the position within the last hour
    const ev = (kind, extra) => GUARD.events.push({ id: p.id, coin: p.coin, kind, px: m, t: now, adv: +adv.toFixed(4), fast: +fast.toFixed(4), stop: p.stop, half: !!p.half, ...extra });
    // TRADE MANAGEMENT TO THE MINUTE: stop first; at the target half is taken and the stop moves to break-even at once; after that the stop trails the best price
    if ((p.sd > 0 && m <= p.stop) || (p.sd < 0 && m >= p.stop)) { ev("stop"); p.done = true; continue; }
    if (!p.half && ((p.sd > 0 && m >= p.target) || (p.sd < 0 && m <= p.target))) {
      p.half = true; p.best = m; p.stop = p.entry * (1 + p.sd * (p.bePct || 0.001)); ev("target"); continue;
    }
    if (p.half && p.trailPct) {
      p.best = p.best == null ? m : (p.sd > 0 ? Math.max(p.best, m) : Math.min(p.best, m));
      const tr = p.best * (1 - p.sd * p.trailPct); p.stop = p.sd > 0 ? Math.max(p.stop, tr) : Math.min(p.stop, tr);
    }
    if (p.shockPct && fast >= p.shockPct) { ev("shock"); p.done = true; }
  }
  GUARD.events = GUARD.events.filter((e) => e.t > now - 3 * 86400);
}

// ---- REAL account time limits to the second (owner, Dec 10: "in sync to the second", "nothing outside our control") ----------
// GitHub's schedule runs minutes late, so Blitz's session time limit is executed HERE, at the exact second. The Binance secret is read
// from this server's own root-only environment (REAL_KEY / REAL_SECRET in /etc/relay.env); it is never sent over the network.
// Safety (review Dec 10): this code can ONLY CLOSE, and only a position that the copier itself opened:
//   - at firing, the newest FILLED entry order of that coin (not reduce-only, on the timer's side) must carry the timer's id;
//     a stale timer, a forged timer or a position opened by hand is refused
//   - it closes at most the timer's quantity, reduce-only; it removes the stop and target only after re-reading a flat position
//   - a timer's time can never be moved once set, and must be 45 minutes to 15 hours after its entry order (Blitz holds 4-12 hours from its signal hour; the entry comes up to 3 hours after it)
const REALT = { timers: {}, done: {}, firing: new Set(), file: process.env.REAL_TIMER_FILE || "/var/lib/volvox/real_timers.json", saveError: null };
function realCreds() {
  const k = process.env.REAL_KEY || "", s = process.env.REAL_SECRET || "";
  return k && s ? { k, s } : null;
}
function realSave() {
  try { fs.mkdirSync(path.dirname(REALT.file), { recursive: true }); const tmp = REALT.file + ".tmp";
    fs.writeFileSync(tmp, JSON.stringify({ timers: Object.values(REALT.timers).map(({ h, ...t }) => t), done: REALT.done })); fs.renameSync(tmp, REALT.file); REALT.saveError = null; }
  catch (e) { REALT.saveError = String(e).slice(0, 160); }
}
async function realSigned(method, p, params) {
  const c = realCreds(); if (!c) throw new Error("no Binance key on this server");
  const q = new URLSearchParams({ ...params, recvWindow: "10000", timestamp: String(Date.now()) }).toString();
  const sig = require("crypto").createHmac("sha256", c.s).update(q).digest("hex");
  const r = await fetch(`https://fapi.binance.com${p}?${q}&signature=${sig}`, { method, headers: { "X-MBX-APIKEY": c.k }, signal: AbortSignal.timeout(15000) });
  const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(`${r.status} ${p}: ${JSON.stringify(j).slice(0, 160)}`); return j;
}
const qtyFmt = (q, step) => { const d = Math.max(0, Math.round(-Math.log10(step))); return (Math.floor(q / step + 1e-9) * step).toFixed(d); };
async function realOwner(t) {
  // the newest filled order that OPENED (or added to) a position on the timer's side in this coin: it must be the copier's own entry
  const want = t.side === "SHORT" ? "SELL" : "BUY";
  const orders = await realSigned("GET", "/fapi/v1/allOrders", { symbol: t.symbol, limit: "50" });
  const opens = (orders || []).filter((o) => o.status === "FILLED" && !o.reduceOnly && !o.closePosition && o.side === want).sort((a, b) => (+a.updateTime || 0) - (+b.updateTime || 0));
  return opens.length ? opens[opens.length - 1] : null;
}
async function realFire(cid) {
  const t = REALT.timers[cid]; if (!t || REALT.firing.has(cid)) return; REALT.firing.add(cid); delete REALT.timers[cid];
  const out = { cid, symbol: t.symbol, at: t.at, firedAt: Date.now() };
  try {
    const own = await realOwner(t);
    const pos = (await realSigned("GET", "/fapi/v2/positionRisk", { symbol: t.symbol })).find((x) => x.symbol === t.symbol) || {};
    const amt = +pos.positionAmt || 0, want = t.side === "SHORT" ? -1 : 1;
    if (!amt) out.result = "nothing open (already closed by its stop or target)";
    else if (Math.sign(amt) !== want) out.result = "refused: the open position is on the other side";
    else if (!own || own.clientOrderId !== cid) out.result = "refused: the open position was not opened by this copy (" + (own ? own.clientOrderId : "no entry order") + ")";
    else {
      const q = Math.min(Math.abs(amt), +t.qty, +own.executedQty || 0);
      const o = await realSigned("POST", "/fapi/v1/order", { symbol: t.symbol, side: want < 0 ? "BUY" : "SELL", type: "MARKET", quantity: qtyFmt(q, +t.step || 0.001), reduceOnly: "true", newOrderRespType: "RESULT" });
      out.px = +o.avgPrice || null; out.qty = +o.executedQty || 0; out.orderId = o.orderId; out.status = o.status;
      const after = (await realSigned("GET", "/fapi/v2/positionRisk", { symbol: t.symbol })).find((x) => x.symbol === t.symbol) || {};
      if (!(+after.positionAmt)) {
        out.result = "closed";
        for (const p2 of ["/fapi/v1/allOpenOrders", "/fapi/v1/algoOpenOrders"]) { try { await realSigned("DELETE", p2, { symbol: t.symbol }); } catch (e) { out.cancelError = String(e).slice(0, 100); } }
      } else out.result = "partly closed: " + after.positionAmt + " still open, its stop and target kept (GitHub closes the rest)";
    }
  } catch (e) { out.result = "failed: " + String(e).slice(0, 200); }
  REALT.firing.delete(cid); REALT.done[cid] = out; const keys = Object.keys(REALT.done); if (keys.length > 50) delete REALT.done[keys[0]]; realSave();
}
function realArm(t) {
  const old = REALT.timers[t.cid]; if (old && old.h) clearTimeout(old.h);
  REALT.timers[t.cid] = { ...t, h: setTimeout(() => realFire(t.cid), Math.max(0, t.at - Date.now())) };
}
async function realArmChecked(j) {
  // a new timer: its entry order must exist on Binance, be filled, on the timer's side, and the time 3.5-13 hours after it
  const o = await realSigned("GET", "/fapi/v1/order", { symbol: j.symbol, origClientOrderId: j.cid });
  const want = j.side === "SHORT" ? "SELL" : "BUY";
  if (!o || o.status !== "FILLED" || o.side !== want || o.reduceOnly) return "its entry order is not a filled " + want + " on Binance";
  const t0 = +o.updateTime || +o.time || 0;
  if (!(j.at >= t0 + 0.75 * 3600e3 && j.at <= t0 + 15 * 3600e3)) return "its time is not 45 minutes to 15 hours after the entry";
  const sig = /-(\d{9,11})$/.exec(j.cid);                                  // the id ends with Blitz's signal hour: the limit is that hour + 4..12 whole hours
  const k = sig ? (j.at / 1000 - +sig[1]) / 3600 : NaN;
  if (!(Number.isInteger(k) && k >= 4 && k <= 12)) return "its time is not its signal hour plus 4-12 whole hours";
  if (!(+j.qty > 0 && +j.qty <= (+o.executedQty || 0) * 1.0001)) return "its quantity is missing or larger than the entry";
  realArm({ cid: j.cid, symbol: j.symbol, side: j.side, at: +j.at, qty: +j.qty, step: +j.step || 0.001, entryAt: t0 }); realSave(); return null;
}
if (!TEST) { try { const j = JSON.parse(fs.readFileSync(REALT.file, "utf8")); REALT.done = j.done || {};       // a restart re-arms; one due within the last hour fires at once
  for (const t of j.timers || []) if (t.at > Date.now() - 3600e3) realArm(t); } catch (e) {} }

process.on("unhandledRejection", (e) => { REC.errors++; REC.lastError = "unhandled: " + String(e).slice(0, 150); });
process.on("uncaughtException", (e) => { REC.errors++; REC.lastError = "uncaught: " + String(e).slice(0, 150); });

const httpServer = http.createServer(async (req, res) => {
  const u = new URL(req.url, "http://x");
  if (u.pathname === "/health") { res.end("ok"); return; }
  if (u.pathname === "/where") {
    try { const r = await fetch(FAPI + "/fapi/v1/time"); const g = await fetch("https://ipinfo.io/json").then((x) => x.json()).catch(() => ({}));
      res.end(JSON.stringify({ binance: r.status, country: g.country, city: g.city, org: g.org, node: process.version, recorder: REC.on })); }
    catch (e) { res.end(JSON.stringify({ error: String(e) })); }
    return;
  }
  if (!okKey(req, u)) { res.statusCode = 403; res.end("forbidden"); return; }    // everything below needs the key (on our own server)
  if (u.pathname === "/ann") {             // owner, Dec 9: Binance's announcement list (delistings 161 / new listings 48) for the event engine; GitHub's US machines may be refused
    res.setHeader("content-type", "application/json");
    const cat = +u.searchParams.get("cat"), page = +u.searchParams.get("page") || 1;
    if (![48, 161].includes(cat) || !(page >= 1 && page <= 10)) { res.statusCode = 400; res.end("{}"); return; }
    try {
      const r = await fetch(`https://www.binance.com/bapi/composite/v1/public/cms/article/list/query?type=1&catalogId=${cat}&pageNo=${page}&pageSize=50`,
                            { headers: { "User-Agent": "Mozilla/5.0" }, signal: AbortSignal.timeout(15000) });
      res.statusCode = r.status; res.end(await r.text());
    } catch (e) { res.statusCode = 502; res.end(JSON.stringify({ error: String(e).slice(0, 120) })); }
    return;
  }
  if (u.pathname === "/aws/identity") {    // owner, Dec 8: read-only; reports which AWS account and region this server runs in (for account recovery)
    res.setHeader("content-type", "application/json");
    try {
      const md = "http://169.254.169.254/latest";
      const tok = await fetch(md + "/api/token", { method: "PUT", headers: { "X-aws-ec2-metadata-token-ttl-seconds": "60" }, signal: AbortSignal.timeout(2000) }).then((x) => x.text());
      const d = await fetch(md + "/dynamic/instance-identity/document", { headers: { "X-aws-ec2-metadata-token": tok }, signal: AbortSignal.timeout(2000) }).then((x) => x.json());
      res.end(JSON.stringify({ accountId: d.accountId, region: d.region, zone: d.availabilityZone, instanceId: d.instanceId, instanceType: d.instanceType, launched: d.pendingTime, imageId: d.imageId }));
    } catch (e) { res.end(JSON.stringify({ error: "not on EC2 or metadata unavailable: " + String(e).slice(0, 120) })); }
    return;
  }
  if (u.pathname === "/rec/status") {
    let days = []; try { days = fs.readdirSync(REC.dir).sort(); } catch (e) {}
    res.setHeader("content-type", "application/json");
    const venues = { binance: { ws: REC.ws, msgs: REC.liqMsgs, lastMsg: REC.liqLastMsg, url: REC.liqUrl, depthLastWrite: REC.last.depth || null }, ...REC.venues };   // per-venue status (Binance's mirrors the existing fields)
    res.end(JSON.stringify({ ...REC, venues, dir: undefined, days, node: process.version, uptimeMin: Math.round((Date.now() - REC.started) / 60000), sys: sysStats() })); return;
  }
  if (u.pathname === "/rec/get") {
    const d = u.searchParams.get("day") || "", kind = u.searchParams.get("kind") || "";
    if (!/^\d{4}-\d\d-\d\d$/.test(d) || !["depth", "funding", "liq", "depth_x", "liq_x"].includes(kind)) { res.statusCode = 400; res.end("bad request"); return; }
    const since = +(u.searchParams.get("since") || 0);
    const f = path.join(REC.dir, d, kind + ".jsonl"), fz = f + ".gz";
    const src = fs.existsSync(f) ? fs.createReadStream(f) : fs.existsSync(fz) ? fs.createReadStream(fz).pipe(zlib.createGunzip()) : null;
    if (!src) { res.statusCode = 404; res.end("none"); return; }
    // only rows newer than `since`, compressed on the way out (keeps data transfer tiny)
    const gz = /gzip/.test(req.headers["accept-encoding"] || "");
    res.setHeader("content-type", "application/x-ndjson"); if (gz) res.setHeader("content-encoding", "gzip");
    const out = gz ? zlib.createGzip() : res; if (gz) out.pipe(res);
    const rl = readline.createInterface({ input: src, crlfDelay: Infinity });
    rl.on("line", (l) => { if (!since) { out.write(l + "\n"); return; } const m = /"t":(\d+)/.exec(l); if (m && +m[1] >= since) out.write(l + "\n"); });
    rl.on("close", () => out.end()); src.on("error", () => out.end());
    return;
  }
  if (u.pathname === "/guard/set" && req.method === "POST") {
    let body = ""; req.on("data", (c) => { body += c; if (body.length > 1e6) req.destroy(); });
    req.on("end", () => { try { const j = JSON.parse(body); const old = new Map(GUARD.positions.map((p) => [p.id, p]));
      GUARD.positions = (j.positions || []).slice(0, 400).map((p) => { const o = old.get(p.id) || {}; const q = { ...p, hist: o.hist, done: o.done };
        if (o.half || p.half) { q.half = true; q.best = o.best != null ? o.best : p.best;                 // what the server already did stays done; the tighter stop wins
          if (o.half && o.stop != null) q.stop = p.sd > 0 ? Math.max(o.stop, p.stop) : Math.min(o.stop, p.stop); }
        return q; }); GUARD.set = Date.now();
      res.setHeader("content-type", "application/json"); res.end(JSON.stringify({ ok: true, watching: GUARD.positions.length })); } catch (e) { res.statusCode = 400; res.end("bad json"); } });
    return;
  }
  if (u.pathname === "/guard/events") {
    const since = +(u.searchParams.get("since") || 0); res.setHeader("content-type", "application/json");
    res.end(JSON.stringify({ events: GUARD.events.filter((e) => e.t > since), watching: GUARD.positions.length, set: GUARD.set, v: 2,
      stops: Object.fromEntries(GUARD.positions.filter((p) => p.half && !p.done).map((p) => [p.id, { stop: p.stop, best: p.best }])) })); return;
  }
  if (u.pathname === "/demo/fwd" && req.method === "POST") {      // forwards an already-signed request to Binance's DEMO futures only (the secret never comes here)
    let body = ""; req.on("data", (c) => { body += c; if (body.length > 1e5) req.destroy(); });
    req.on("end", () => { let j; try { j = JSON.parse(body); } catch (e) { res.statusCode = 400; res.end("bad json"); return; }
      if (!/^\/fapi\/v[1-3]\/[A-Za-z\/]+$/.test(j.path || "") || !["GET", "POST", "DELETE"].includes(j.method)) { res.statusCode = 400; res.end("bad path"); return; }
      const r2 = require("https").request({ host: "demo-fapi.binance.com", path: j.path + "?" + (j.query || ""), method: j.method, headers: { "X-MBX-APIKEY": j.key || "" }, timeout: 20000 }, (r3) => {
        let out = ""; r3.on("data", (c) => (out += c)); r3.on("end", () => { res.statusCode = r3.statusCode; res.setHeader("content-type", "application/json"); res.end(out); }); });
      r2.on("error", (e) => { res.statusCode = 502; res.end(JSON.stringify({ msg: String(e) })); }); r2.on("timeout", () => r2.destroy(new Error("timeout"))); r2.end(); });
    return;
  }
  if (u.pathname === "/real/timer") {               // owner, Dec 10: arm / cancel / read the exact-second time limits (close-only; see realFire)
    res.setHeader("content-type", "application/json");
    if (!process.env.RELAY_KEY) { res.statusCode = 403; res.end(JSON.stringify({ msg: "this server has no relay key: timers refused" })); return; }
    if (req.method === "GET") { res.end(JSON.stringify({ armed: !!realCreds(), now: Date.now(), timers: Object.values(REALT.timers).map(({ h, ...t }) => t), firing: [...REALT.firing], done: REALT.done, saveError: REALT.saveError })); return; }
    let body = ""; req.on("data", (c) => { body += c; if (body.length > 1e4) req.destroy(); });
    req.on("end", async () => { let j; try { j = JSON.parse(body); } catch (e) { res.statusCode = 400; res.end("{}"); return; }
      if (j.cancel) { const t = REALT.timers[j.cancel]; if (t && t.h) clearTimeout(t.h); delete REALT.timers[j.cancel]; realSave(); res.end(JSON.stringify({ ok: true })); return; }
      if (!/^[A-Z0-9]{2,20}USDT$/.test(j.symbol || "") || !["LONG", "SHORT"].includes(j.side) || !(+j.at > Date.now() - 3600e3 && +j.at < Date.now() + 2 * 86400e3) || !/^[\w|-]{3,40}$/.test(j.cid || "") || !(+j.qty > 0)) {
        res.statusCode = 400; res.end(JSON.stringify({ msg: "bad timer" })); return; }
      if (!realCreds()) { res.end(JSON.stringify({ ok: true, armed: false })); return; }
      const cur = REALT.timers[j.cid];
      if (REALT.done[j.cid] || REALT.firing.has(j.cid)) { res.end(JSON.stringify({ ok: true, armed: true, done: REALT.done[j.cid] || { result: "firing" } })); return; }
      if (cur) { const same = cur.at === +j.at && cur.symbol === j.symbol && cur.side === j.side;          // a set time is never moved
        res.statusCode = same ? 200 : 409; res.end(JSON.stringify({ ok: same, armed: same, msg: same ? undefined : "a timer with this id is already set for another time" })); return; }
      try { const why = await realArmChecked(j);
        if (why) { res.statusCode = 409; res.end(JSON.stringify({ ok: false, armed: false, msg: why })); return; }
        res.end(JSON.stringify({ ok: true, armed: true })); }
      catch (e) { res.statusCode = 502; res.end(JSON.stringify({ ok: false, armed: false, msg: String(e).slice(0, 160) })); } });
    return;
  }
  if (u.pathname === "/real/fwd" && req.method === "POST") {      // owner, Dec 9: REAL futures, Blitz copy. Forwards an already-signed request (the secret never comes here);
    // the Binance key accepts only this server's address. Only the futures endpoints the copier uses are allowed (no transfers, no withdrawals).
    const OK = new Set(["GET /fapi/v2/account", "GET /fapi/v1/positionSide/dual", "GET /fapi/v1/exchangeInfo", "GET /fapi/v1/premiumIndex", "GET /fapi/v1/income", "GET /fapi/v1/order", "GET /fapi/v1/openOrders", "GET /fapi/v1/openAlgoOrders", "GET /fapi/v1/multiAssetsMargin", "GET /fapi/v1/allOrders",   // Dec 11: read-only order history (re-adoption proof)
      "POST /fapi/v1/order", "POST /fapi/v1/algoOrder", "POST /fapi/v1/marginType", "POST /fapi/v1/leverage", "DELETE /fapi/v1/allOpenOrders", "DELETE /fapi/v1/algoOpenOrders"]);
    let body = ""; req.on("data", (c) => { body += c; if (body.length > 1e5) req.destroy(); });
    req.on("end", () => { let j; try { j = JSON.parse(body); } catch (e) { res.statusCode = 400; res.end("bad json"); return; }
      if (!OK.has(`${j.method} ${j.path}`)) { res.statusCode = 400; res.end(JSON.stringify({ msg: "path not allowed" })); return; }
      const r2 = require("https").request({ host: "fapi.binance.com", path: j.path + "?" + (j.query || ""), method: j.method, headers: { "X-MBX-APIKEY": j.key || "" }, timeout: 20000 }, (r3) => {
        let out = ""; r3.on("data", (c) => (out += c)); r3.on("end", () => { res.statusCode = r3.statusCode; res.setHeader("content-type", "application/json"); res.end(out); }); });
      r2.on("error", (e) => { res.statusCode = 502; res.end(JSON.stringify({ msg: String(e) })); }); r2.on("timeout", () => r2.destroy(new Error("timeout"))); r2.end(); });
    return;
  }
  if (u.pathname !== "/api/live") { res.statusCode = 404; res.end("not found"); return; }
  req.query = Object.fromEntries(u.searchParams);
  try { await handler(req, res); } catch (e) { res.statusCode = 500; res.end(JSON.stringify({ error: String(e) })); }
});
const server = httpServer.listen(process.env.PORT || 10000);
if (TEST) module.exports = { REALT, realArm, realFire, realCreds, realArmChecked, REC, COINS, X_COINS, depthTick, depthXTick, flushLiq, housekeep, fundingTick, liqXBuf, liqBuf, venueSocks, server, bookRow, guardTick, XI };   // tests only
