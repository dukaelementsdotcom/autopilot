"""Writes the dashboard (docs/index.html — one static page, data embedded) and sends Telegram notes."""
import os, json, html, datetime as dt, requests
from . import config as C

ORDER = {"champion": 0, "validated": 1, "near": 2}

def _summary(mem):
    T = mem["tests"].values()
    pick = lambda st: sorted([t for t in T if t["status"] == st], key=lambda t: -(t.get("val") or {}).get("t", 0))
    fam = sorted(mem["families"].items(), key=lambda kv: -kv[1]["n"])
    status = {}
    for r in mem["runs"]:
        for k, v in r["counts"].items(): status[k] = status.get(k, 0) + v
    slim = lambda t: {k: t.get(k) for k in ("text", "src", "gen", "why", "disc", "val", "hold", "live", "signals", "promotedOn", "proven", "certified", "certChecks", "status", "no", "plain", "twinOf", "evidence", "haircut")}
    by_text = {t["text"]: t for t in mem["tests"].values()}
    ev = [[e, (by_text.get(x) or {}).get("plain") or x, (by_text.get(x) or {}).get("no")] for e, x in mem["events"][:12]]
    return {"born": mem["born"], "total": mem["total_tests"], "runs": mem["runs"][:30], "events": ev, "lessons": mem.get("lessons", []),
            "ai": mem.get("ai", {}), "champions": [slim(t) for t in pick("champion")], "pausedCost": [slim(t) for t in pick("paused_cost")], "validated": [slim(t) for t in pick("validated")][:40],
            "near": [slim(t) for t in pick("near")][:40], "died_live": [slim(t) for t in pick("dead_live")][:20],
            "families": [[k, v["n"], round(v["best"], 2), v["ok"]] for k, v in fam[:80]], "nfam": len(fam), "status": status}

PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Volvox</title><script>try{const t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}catch(e){}</script><style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mute:#6b6a64;--line:#e4e2da;--good:#1f7a4d;--bad:#b23b2e;--warn:#9a6a00;--acc:#2f5fd0;--soft:#efede6}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#121211;--card:#1c1c1a;--ink:#ecebe6;--mute:#9b9a93;--line:#2c2c29;--good:#4cc28a;--bad:#ff7a6b;--warn:#e0b04a;--acc:#7ea2ff;--soft:#242422}}
:root[data-theme=dark]{--bg:#121211;--card:#1c1c1a;--ink:#ecebe6;--mute:#9b9a93;--line:#2c2c29;--good:#4cc28a;--bad:#ff7a6b;--warn:#e0b04a;--acc:#7ea2ff;--soft:#242422}
.themebtn{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:99px;padding:5px 12px;cursor:pointer;font:inherit;font-size:13px}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:1000px;margin:0 auto;padding:18px 16px 60px}h1{font-size:24px;margin:0}h2{font-size:17px;margin:26px 0 8px}h3{font-size:15px;margin:14px 0 6px}
.gwrap{display:grid;grid-template-columns:minmax(220px,300px) 1fr;gap:16px;margin-top:8px;align-items:center}@media(max-width:760px){.gwrap{grid-template-columns:1fr}}
.tipw{border-bottom:1px dotted var(--mute);cursor:help;position:relative}.tipw:hover::after,.tipw:focus::after{content:attr(data-t);position:absolute;left:0;top:100%;margin-top:4px;z-index:30;width:min(290px,78vw);background:var(--card);color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:8px 10px;font-size:12.5px;font-weight:400;line-height:1.4;box-shadow:0 4px 14px rgba(0,0,0,.2);white-space:normal}.tipw:focus{outline:none}
.mute{color:var(--mute)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px}.big{font-size:24px;font-weight:650;font-variant-numeric:tabular-nums}
.rule{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:8px 0}.rule b{font-weight:600}
.tag{display:inline-block;font-size:12px;padding:1px 8px;border-radius:99px;border:1px solid var(--line);margin-right:6px}
.champion{color:var(--good);border-color:var(--good)}.validated{color:var(--acc);border-color:var(--acc)}.near{color:var(--warn);border-color:var(--warn)}.dead{color:var(--bad);border-color:var(--bad)}
.nums{font-size:13px;color:var(--mute);margin-top:4px}table{width:100%;border-collapse:collapse;font-size:13px}td,th{text-align:left;padding:5px 6px;border-bottom:1px solid var(--line);vertical-align:top}
.scroll{overflow-x:auto}details{margin:8px 0}summary{cursor:pointer;color:var(--acc)}ul{padding-left:20px}code{font-size:12px}
.top{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between}
.pill{display:inline-flex;align-items:center;gap:8px;background:var(--card);border:1px solid var(--line);border-radius:99px;padding:6px 14px;font-size:14px}
.dot{width:9px;height:9px;border-radius:50%;background:var(--good)}.cd{font-variant-numeric:tabular-nums;font-weight:650}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin:16px 0 4px;position:sticky;top:0;background:var(--bg);padding:8px 0;z-index:5;border-bottom:1px solid var(--line)}
.tabs button{border:1px solid var(--line);background:var(--card);color:var(--ink);padding:7px 14px;border-radius:99px;cursor:pointer;font:inherit;font-size:14px}
@media(max-width:700px){.tabs{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}.tabs::-webkit-scrollbar{display:none}.tabs button{flex:0 0 auto;white-space:nowrap}}
.more>summary{cursor:pointer;color:var(--acc);font-size:13.5px;margin-top:6px}
.tabs button.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
section[data-tab]{display:none}section[data-tab].on{display:block}
.story{font-size:17px;line-height:1.6}.story b{font-weight:650}
.help{font-size:13px;color:var(--mute);margin:-4px 0 10px}
.mini{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px}
/* exchange-style positions */
.flow{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;counter-reset:st}
.flow .card{position:relative;padding-top:34px}.flow .card:before{counter-increment:st;content:counter(st);position:absolute;top:10px;left:14px;width:20px;height:20px;border-radius:50%;background:var(--acc);color:#fff;font-size:12px;font-weight:700;display:grid;place-items:center}
.flow .card>b{display:block;margin-bottom:4px}.flow .card p{margin:0;font-size:13.5px;color:var(--mute)}
.grades{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}.grades .card{border-top:4px solid var(--gc)}.grades h4{margin:0 0 6px;font-size:16px;color:var(--gc)}
.grades ul,.gl ul{margin:6px 0 0;padding-left:18px;font-size:13.5px}.grades li,.gl li{margin:3px 0}
.gl{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px}.gl .card>b{display:block}.gl .card p{margin:4px 0 0;font-size:13.5px;color:var(--mute)}
.howh{margin:18px 0 8px;font-size:15px}
.cands{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:8px}
.cand{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px}.cand.go{border-color:var(--good)}
.cand .ch{display:flex;align-items:center;gap:6px;flex-wrap:wrap}.cand .ch .odds{margin-left:auto;font-variant-numeric:tabular-nums;font-weight:700}
.cand .ch .odds small{font-weight:400;color:var(--mute);font-size:12px}.cand .lv{font-size:12.5px;color:var(--mute);margin:6px 0 4px;font-variant-numeric:tabular-nums}
.exam{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:8px;margin-top:8px}.exam .card{padding:10px 12px}
.exam .kv{display:grid;grid-template-columns:1fr 1fr;gap:4px 12px;font-size:13.5px;margin-top:6px}.exam .kv span{color:var(--mute)}
.rm h3{margin:16px 0 6px;font-size:15.5px}.rm h3:first-child{margin-top:0}.rm ul{list-style:none;padding-left:0;margin:4px 0}.rm li{padding:4px 0 4px 26px;position:relative;font-size:14px;border-bottom:1px solid var(--line)}
.rm li:before{content:"○";position:absolute;left:4px;color:var(--mute)}.rm li.done:before{content:"✓";color:var(--good);font-weight:700}.rm li.done{color:var(--mute)}.rm p{font-size:13.5px;margin:6px 0}
.xp{background:var(--card);border:1px solid var(--line);border-radius:14px;margin-top:12px;overflow:hidden}
.xbar{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:2px 14px;padding:12px 14px;border-bottom:1px solid var(--line);background:var(--soft)}
.xbar div span{display:block;font-size:11px;color:var(--mute);text-transform:uppercase;letter-spacing:.4px}.xbar div b{font-variant-numeric:tabular-nums;font-size:15px}
.xtabs{display:flex;gap:2px;padding:0 10px;border-bottom:1px solid var(--line);overflow-x:auto}.xtabs button{background:none;border:0;border-bottom:2px solid transparent;padding:10px 10px 8px;font:inherit;font-size:13.5px;color:var(--mute);cursor:pointer;white-space:nowrap}
.xtabs button.on{color:var(--ink);border-bottom-color:var(--acc);font-weight:650}.xbody{padding:4px 12px 12px}.xbody .pos{border-radius:10px}
.pos{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:12px 14px;margin:10px 0;position:relative;overflow:hidden}
.pos:before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--sidec)}
.pos.L{--sidec:var(--good)}.pos.S{--sidec:var(--bad)}
.ph{display:flex;flex-wrap:wrap;align-items:center;gap:6px 8px}.sym{font-weight:700;font-size:16px;letter-spacing:.2px}.sym small{font-weight:500;color:var(--mute);font-size:12px;margin-left:2px}
.bdg{font-size:11.5px;font-weight:650;padding:2px 8px;border-radius:6px;background:var(--soft);color:var(--mute)}
.bdg.L{background:color-mix(in srgb,var(--good) 16%,transparent);color:var(--good)}.bdg.S{background:color-mix(in srgb,var(--bad) 16%,transparent);color:var(--bad)}
.bdg.A{background:color-mix(in srgb,var(--acc) 16%,transparent);color:var(--acc)}
.pnlbox{margin-left:auto;text-align:right;font-variant-numeric:tabular-nums}.pnlbox .v{font-size:19px;font-weight:700;display:block;line-height:1.2}.pnlbox .r{font-size:12.5px;font-weight:600}
.pg{display:grid;grid-template-columns:repeat(auto-fit,minmax(118px,1fr));gap:8px 14px;margin-top:10px}
.pg div span{display:block;font-size:11.5px;color:var(--mute);text-transform:uppercase;letter-spacing:.4px}.pg div b{font-weight:600;font-variant-numeric:tabular-nums;font-size:14px}
.liq b{color:var(--warn)}
.track{margin-top:12px}.rail{position:relative;height:8px;border-radius:99px;background:linear-gradient(90deg,color-mix(in srgb,var(--bad) 35%,transparent),var(--soft) 50%,color-mix(in srgb,var(--good) 35%,transparent))}
.rail .ent{position:absolute;top:-3px;width:2px;height:14px;background:var(--mute)}.rail .mk{position:absolute;top:-4px;width:16px;height:16px;margin-left:-8px;border-radius:50%;background:var(--card);border:3px solid var(--ink);transition:left .6s}
.rail .tk{position:absolute;top:-4px;width:2px;height:16px;margin-left:-1px;background:var(--mute)}.rail .tk.tp{background:color-mix(in srgb,var(--good) 60%,var(--mute))}.rail .tk.done{background:var(--good);width:3px}.rail .tk.sl{background:var(--bad)}.rail .tk.slnow{background:var(--bad);height:20px;top:-6px;width:3px}.rail .tk.end{background:transparent;border-left:2px dashed var(--mute)}
.lad.up{margin:0 0 6px}.lad{position:relative;height:30px;margin-top:6px;font-size:11px;color:var(--mute);line-height:1.25}.lad span{position:absolute;transform:translateX(-50%);text-align:center;white-space:nowrap;max-width:34%;overflow:hidden;text-overflow:ellipsis}.lad span.dn b{color:var(--good)}.lad span.s b{color:var(--bad)}
.lad .pp{font-style:normal}@media(max-width:560px){.lad{font-size:9.5px;height:30px}.lad .pp{display:none}}
.tl{display:flex;justify-content:space-between;font-size:11.5px;color:var(--mute);margin-top:5px;font-variant-numeric:tabular-nums}
.ev{font-size:12.5px;color:var(--mute);margin-top:8px}.ev b{color:var(--ink);font-weight:600}
.hist td,.hist th{white-space:nowrap}.hist th{font-size:11.5px;text-transform:uppercase;letter-spacing:.4px;color:var(--mute);font-weight:600}
.fam{display:inline-block;font-size:11.5px;padding:1px 7px;border-radius:99px;margin:1px 2px;border:1px solid var(--line)}.fam.y{color:var(--good);border-color:var(--good)}.fam.n{color:var(--bad);border-color:var(--bad)}
.meter{height:6px;background:var(--soft);border-radius:99px;position:relative;min-width:90px}.meter i{position:absolute;left:0;top:0;bottom:0;border-radius:99px;background:var(--acc)}.meter u{position:absolute;top:-3px;width:2px;height:12px;background:var(--ink)}
</style></head><body><main>
<div class="top"><button class="themebtn" id="themebtn" style="float:right" title="Light / dark / follow my device"></button><div><h1>Volvox</h1><div class="mute" style="font-size:13px;margin-top:-2px">powered by the Drosophila research engine</div><div class="mute" id="sub" style="font-size:13px"></div></div>
<div class="pill" id="statuspill"><span class="dot" id="sdot"></span><span id="stext"></span><span class="mute">·</span><span>next run in <span class="cd" id="cd">–</span></span></div></div>
<div id="health"></div>
<nav class="tabs" id="tabs"><button data-t="home">Overview</button><button data-t="regime">Regime &amp; Blitz</button><button data-t="accounts">Accounts</button><button data-t="rules">Rules</button><button data-t="research">How it thinks</button><button data-t="data">Trades &amp; data</button><button data-t="roadmap">Build board</button><button data-t="help">Help</button></nav>
<section data-tab="regime">
<h2>Market climate: the next 1, 3 and 7 days</h2>
<p class="help">One model reads the macro picture (stocks, dollar, yields, fear gauges, stablecoins) and the market's own state (trend, leverage, positioning, flows, breadth) and forecasts whether the market will go up, sideways or down, and whether it will be calm or wild. Its track record below is measured only on days it had never seen, against three simple rules. It feeds the Arbiter only once it beats them.</p>
<div id="climatePanel"></div>
<h2 style="margin-top:18px">Shock alarm <span class="tag dead">learning</span></h2>
<p class="help">One alarm from five witnesses: liquidation spikes on Binance, Bybit and OKX; the order book thinning out; sudden price gaps (and how many coins jumped at once); USDT or USDC slipping off $1; and hack, exploit, withdrawal-halt or ban headlines. Each witness learns its own normal and its alarm bar from its history. For now it only records every alarm and what followed: it changes no exits, sizes or odds. An exit rule built on it would be reviewed and sent to you for Approve first.</p>
<div id="shockPanel"></div>
<h2 style="margin-top:18px">Old regime composite <span class="tag dead">unvalidated</span></h2>
<p class="help">The earlier macro and micro vote. Kept for comparison only: it never passed a test on unseen data, so nothing uses it.</p>
<div id="regimePanel"></div>
<h2>Blitz Lab (sizing and exit experiments)</h2>
<p class="help">Searches and live-tests sizing and exits on the entries Blitz sees: a weekly risk search over 576 combinations, then live paper arms (the wide +5% target, your flash scalp, and the search's pick once it proves itself). Nine older arms were retired on Dec 9 (records kept).</p>
<div id="blitzPanel"></div>
</section>

<section data-tab="home">
<div id="growth" style="margin-top:12px"></div>
<div id="glance" style="margin-top:12px"></div>
<div id="arb" style="margin-top:12px"></div>
<div id="obs"></div>
<div id="hcheck"></div>
<div id="oversee"></div>
<div class="grid" style="margin-top:12px" id="kpi"></div>
<h2>The paper accounts</h2>
<div class="mini" id="minis"></div>
<h2>What happened recently</h2><div id="events"></div>
</section>

<section data-tab="accounts">
<h2>Arbiter: one judge, every kind of evidence</h2>
<p class="help">One brain instead of many rules. For each of the ~⟦TOPN⟧ most liquid coins it asks "will this reach +⟦TARGET⟧% before its stop?", long and short. ⟦NFAM⟧ kinds of evidence vote; it trades only when the combined odds are clearly above break-even <b>and</b> at least two kinds agree. <b>This is the CAUTIOUS Arbiter</b> (at most one trade a day; most days it may skip). The new <b>Active Arbiter</b> and the Blitz v2 accounts, which have no such cap, are in the box just below. At +⟦TARGET⟧% half is taken and the rest becomes risk-free; the rest is held while the evidence says the move continues.</p>
<div id="focus"></div>
<div id="rbox"></div>
<div id="v2box"></div>
<h2>Upgrades under test</h2><p class="help">Every new ability is a clone of the referee that differs by exactly one thing. It is scored on the same live candidates and takes over only when it is more accurate, finds at least as many Grade A trades, keeps honest odds and earns at least as much, over at least 40 independent bets (calls made in the same market move count as one).</p><div id="chalbox"></div><div id="chalpos"></div>
<h2>Honest odds: what it predicted vs what happened</h2><div id="calbox"></div>
<h2>Monthly report</h2><div id="monthly"></div>
<h2>REAL money: Blitz copied on your Binance account</h2>
<p class="help">Your own Binance futures account (real money). When Blitz opens a trade, the same coin and side open here with Blitz's leverage and the same share of the account as margin (cross margin: the trade is about 6x the account, liquidation is far beyond Blitz's stops, and every few minutes Volvox asks Binance that the stop and target are still there; a stop that fails or fills past its price could cost more than the margin); Blitz's stop sits on Binance as a trigger and its target as a resting limit order (exact price, the lower maker fee), with a backup trigger just past the target, so Binance closes the trade itself. If Blitz's paper trade ends another way (its time limit), this one is closed at market. One trade at a time; new trades stop if the account falls to half its start. Everything here comes from Binance itself.</p>
<div id="realbox"></div>
<h2>Binance demo account: real orders, a 1:1 copy of the Arbiter</h2>
<p class="help">Every Arbiter trade is placed as a real order on Binance's demo exchange (fake money): the same coin amount, leverage, isolated margin, stop and half-target, closed when the Arbiter closes. Everything here comes from Binance itself (fills, fees, funding), shown next to the Arbiter's paper result, so the gap is the real cost of execution. Check it yourself at demo.binance.com → Futures.</p>
<div id="box"></div>

</section>

<section data-tab="rules">
<div class="card" style="border-left:4px solid var(--warn);margin-bottom:12px"><b>New role (Dec 9):</b> the rule search now works only to prove new measurements for the Arbiter (the "invented" evidence). It no longer creates champion rules: in a month, 9 of the 11 champions made no live trade and the other 2 lost. The champions below finish their records and leave when they stop earning.</div>
<h2>Signals now</h2><p class="help">Entries fired by the champion rules. These are the rules' signals, not the Arbiter's decisions.</p><div id="signals"></div>
<h2>Champions</h2><p class="help">Rules that passed every exam. They are paper-traded and must keep earning to stay.</p><div id="champs"></div>
<h2>Waiting for the final exam</h2><p class="help">Passed the first two exams; they still need to pass the newest ⟦HOLDM⟧ months.</p><div id="val"></div>
<details><summary>Near misses (looked good on old data, not yet on newer data)</summary><div id="near"></div></details>
<details><summary>Twins (near-copies merged into a better champion)</summary><div id="twins"></div></details>
<details><summary>Dropped champions (failed with live trades)</summary><div id="died"></div></details>
</section>

<section data-tab="research">
<h2>How the referee decides</h2><div id="howref"></div>
<h2>The analyst: why winners win, and which merges make sense</h2><div id="analyst"></div>
<h2>Invented building blocks</h2><div id="blocks"></div>
<h2>What it has learned</h2><div id="lessons"></div>
</section>

<section data-tab="data">
<h2>Research trades (every champion rule, separate from the accounts)</h2>
<p class="mute" id="acctnote"></p>
<div class="grid" id="acct"></div>
<h2>What the closed trades show</h2><p class="help">Every closed trade is kept with its entry conditions and exit. Net is the return on margin after fees; a bucket needs 20 trades before it is shown, and a small bucket is not a finding.</p><div id="patterns"></div>
<details class="card" style="margin-top:10px"><summary id="rsum"></summary>
<div style="margin:10px 0" id="filt"></div>
<div class="scroll"><table id="trades"></table></div></details>
<h2>Runs</h2><div class="scroll"><table id="runs"></table></div>
<details><summary>Idea families explored</summary><div class="scroll"><table id="fam"></table></div></details>
</section>

<section data-tab="roadmap"><h2>Build board</h2><p class="mute" id="bdHead">Built from the live state and the handover file every run, so it shows what is true now.</p>
<div id="bdLive"></div><div id="bdLab" class="card" style="margin-top:12px"></div><div id="bdWait" class="card" style="margin-top:12px"></div><div id="bdRace" class="card" style="margin-top:12px"></div><div id="bdNext" class="card" style="margin-top:12px"></div>
<div id="ideaBoard" class="card" style="margin-top:12px"></div><div id="bdRet" class="card" style="margin-top:12px"></div>
<details class="card" style="margin-top:12px"><summary>Archive: the original plan (mid-November, not kept up to date)</summary><div id="roadmap" class="rm" style="margin-top:8px"></div></details></section>
<section data-tab="help">
<h2>How to read this page</h2>
<div class="card">
<p><b>What the machine does:</b> every hour it invents and tests trading ideas on 6 years of hourly data for about 50 coins. Nearly all of them fail. The few that pass become <b>champions</b> and are traded with <b>paper money</b> (never real money).</p>
<p><b>The three exams:</b> (1) <i>discovery</i>: the older years, where ideas may be found; (2) <i>validation</i>: the next year, which the idea must also win, and beat random trading; (3) <i>final exam</i>: the newest ⟦HOLDM⟧ months, used once. Only then is a rule a champion.</p>
<p><b>Live vs exam trades:</b> <i>exam</i> trades happened before a rule was promoted (a test). <i>Live</i> trades happened after: the real proof.</p>
<p><b>"t" numbers:</b> how far a result is from luck. Around 2 is "probably not luck", 3+ is strong. Win rate alone can fool you.</p>
<p><b>Why trades appear a day late:</b> the data comes from Binance's free archive, published once a day. Each trade still uses the real price of the hour it fired, so the results are exact; they just show up later.</p>
<p><b>Twins:</b> two rules that trade almost the same moments; only the better one is kept.</p>
<p><b>Invented building blocks:</b> new measurements and exits the AI designed itself. They're tested like everything else and retired if useless.</p>
<p><b>When to worry:</b> the status at the top turns red if the machine hasn't run for more than 4 hours.</p>
<p class="mute">Paper only. Not financial advice. Most ideas die: that is the machine working honestly.</p></div>
</section>
</main><script>
const D=__DATA__;const $=id=>document.getElementById(id);const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const EVK={expiry_q:"Quarterly options expiry",expiry_m:"Monthly options expiry",unlock:"Token unlock (its coin)",bn_delist:"Binance delisting notice (its coin)",bn_list:"Binance listing notice (its coin)",fomc:"Fed rate decision",cpi:"CPI (inflation)",jobs:"Jobs report",ppi:"PPI",gdp:"GDP",pce:"PCE (inflation)",retail:"Retail sales",jolts:"Job openings",claims:"Jobless claims",earn_mega:"Big-tech earnings",earn_crypto:"Crypto-stock earnings",ipo_big:"$1B+ IPO",other_high:"Other high-impact"};
const EVtab = ev => { const im=(ev&&ev.impact)||{}; const ks=Object.entries(im).sort((a,b)=>(b[1].after4||1)-(a[1].after4||1)); if(!ks.length) return "";
    return `<div class="card" style="margin-top:10px"><b>Scheduled market movers: learned weights</b> <span class="mute">(${ev.stored||0} events since ${esc(ev.historyFrom||"–")}; BTC's moves after each kind vs a normal day at the same hour; few examples are pulled toward "no effect")</span>
     <div class="scroll"><table style="font-size:13px;margin-top:6px"><tr><th>kind</th><th>examples</th><th>first hour</th><th>next 4 h</th><th>next 24 h</th><th>day before</th><th>surprise moves price</th></tr>
     ${ks.map(([k,v])=>`<tr><td>${esc(EVK[k]||k)}</td><td>${v.n}</td><td>×${v.after1}</td><td><b>×${v.after4}</b></td><td>×${v.after24}</td><td>×${v.before24}</td><td>${v.surpriseCorr!=null?(v.surpriseCorr>=0?"+":"")+v.surpriseCorr+" ("+v.nSurprise+")":"–"}</td></tr>`).join("")}</table></div>
     <div class="mute" style="font-size:12.5px;margin-top:4px">×2 = BTC moves twice as much as usual. These weights size the 'events-aware' contestant; the hours to and since each kind also go into the market climate model and the full-data Arbiter, which learn on unseen days whether they help.</div></div>`; };
function evUpcoming(R_){ const ev=(R_||{}).events; if(!ev||!(ev.upcoming||[]).length) return ""; const now=Date.now()/1000;
    return `<h3 style="margin-top:14px">Coming up: scheduled market movers</h3>`+ev.upcoming.filter(x=>x.t>=now-6*3600).slice(0,8).map(x=>`<div class="mute" style="font-size:13px">${new Date(x.t*1000).toISOString().slice(0,16).replace("T"," ")} UTC · ${esc(x.name)} <span class="tag ${x.after4>=1.5?"champion":""}">${x.after4?`learned: moves ×${x.after4} in 4 h`:"weight not learned yet"}</span></div>`).join(""); }
const TIP=(w,d)=>`<span class="tipw" tabindex="0" data-t="${esc(d)}">${w}</span>`;
const st=s=>s&&s.n?`${s.n} trades · avg ${s.mean>0?"+":""}${s.mean}% · win ${s.hit}% · strength ${TIP(s.t,"How far the result is from pure luck, in units of noise (the 't' value). Around 2 is borderline, above 3 is strong.")}${s.avgWin!=null?` · avg win +${s.avgWin}% / avg loss ${s.avgLoss}% (wins are ${s.payoff}× the size of losses)`:""}${s.levMean!=null?` · <b>at ${s.lev}x leverage: ${s.levMean>0?"+":""}${s.levMean}% of margin per trade${s.liq?`, ${s.liq} liquidations`:""}</b>`:""}`:"no trades yet";
$("sub").textContent=(()=>{const de=D.runs[0]?.dataEnd;if(!de)return`Paper trading · running since ${D.born} UTC`;const a=new Date(de.replace(" ","T")+"Z"),b=new Date(a.getTime()+36e5),f=d=>d.toISOString().slice(11,16);
 return `Paper trading · running since ${D.born} UTC · newest complete hour: ${de.slice(0,10)} ${f(a)}–${f(b)} UTC (each hourly run uses the hour that just closed) · page built ${D.built||"?"} UTC`})();
const A1=D.referee&&D.referee.demoAcct,A2=D.referee&&D.referee.acct,fmtUsd=x=>"$"+(x??0).toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2});
const pct=A=>A?100*(A.equity/A.start-1):0, sgn=x=>(x>=0?"+":"")+x.toFixed(1)+"%";
const SS=(D.referee&&D.referee.shadow&&D.referee.shadow.short)||{},CR=(D.referee&&D.referee.callRate)||{};
const AA=(D.referee&&D.referee.acct)||null, BA=((D.referee||{}).focus||{}).blitz||null, bc=(BA&&BA.nClosed)||0, bw=(BA&&BA.nWon)||0;
 const deT=D.runs&&D.runs[0]&&D.runs[0].dataEnd?Date.parse(D.runs[0].dataEnd.replace(" ","T")+"Z"):NaN, ageH=isNaN(deT)?null:Math.round((Date.now()-deT)/36e5);
 const k=[["Arbiter (cautious champion)",AA?fmtUsd(AA.equity):"–",AA?`${sgn(pct(AA))} since start · ${(AA.closed||[]).length} closed trades`:""],
  ["Blitz v2 (graded, one at a time)",BA?fmtUsd(BA.equity):"–",BA?`${sgn(100*(BA.equity/BA.start-1))} since start · ${bc} closed · ${bc?Math.round(100*bw/bc):0}% won`:"not started yet"],
  ["Research pipeline",`${(D.champions||[]).length} champion rule${(D.champions||[]).length==1?"":"s"}`,`${(D.total||0).toLocaleString()} ideas tested · ${Object.values((D.referee&&D.referee.chal)||{}).filter(c=>!c.parked).length} contestants racing`],
  ["Data freshness",ageH!=null?`${ageH} h old`:"–","the newest complete hour the Arbiter has used"],
  ["Open positions now",`${(AA&&AA.open||[]).length} Arbiter · ${(BA&&BA.open||[]).length} Blitz`,`${(((D.referee||{}).demoAcct||{}).open||[]).length} on the Binance demo · counted at the last run`]];
$("kpi").innerHTML=k.map(([a,b,c])=>`<div class="card"><div class="mute">${a}</div><div class="big">${b}</div><div class="mute" style="font-size:13px">${c}</div></div>`).join("");
(()=>{const c1=A1?A1.closed.length:0,w1=A1?A1.closed.filter(r=>r.usd>0).length:0,o1=A1?A1.open.length:0;
 const lead=A1&&A1.leaderNo?`It is currently trading <b>Rule #${A1.leaderNo}</b>: ${esc(A1.leaderText||"")}`:"It is waiting for a rule with enough of a track record.";
 const lastRun=D.runs[0];
 const RG_={"up-calm":"rising, calm","up-wild":"rising, wild","down-calm":"falling, calm","down-wild":"falling, wild"},rc=A2?A2.closed||[]:[];
 void `The Arbiter is at <b>${A2?fmtUsd(A2.equity):"$500"}</b> (${sgn(pct(A2))}) after <b>${rc.length}</b> closed trade${rc.length==1?"":"s"} (${rc.filter(r=>r.usd>0).length} won)${A2&&A2.open.length?`, ${A2.open.length} open now`:""}. Market now: <b>${esc(RG_[D.referee&&D.referee.regimeNow]||"–")}</b>.
 <br><span style="font-size:15px">Research (Drosophila) has tested <b>${D.total.toLocaleString()}</b> ideas; <b>${D.champions.length}</b> passed every exam. The Binance demo copy (real orders) is at ${A1?fmtUsd(A1.equity):"–"}${A1?` (started with ${fmtUsd(A1.start)})`:""}.</span>
 <div class="mute" style="font-size:13px;margin-top:8px">Last run tested ${lastRun?lastRun.tested.toLocaleString():0} ideas${lastRun&&lastRun.validated?`, ${lastRun.validated} passed validation`:""}. ${c1<30?"Judge the accounts only after 30+ closed trades; early results are mostly luck.":""}</div>`;
 const mini=(A,title)=>{if(!A)return`<div class="card"><b>${title}</b><p class="mute">Starts on the next run.</p></div>`;
  const p=A.curve,W=300,H=60;let path="";if(p.length>1){const xs=p.map(q=>q[0]),ys=p.map(q=>q[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys,A.start),y1=Math.max(...ys,A.start);
   path=p.map((q,i)=>(i?"L":"M")+((q[0]-x0)/(x1-x0||1)*W).toFixed(1)+","+(H-(q[1]-y0)/(y1-y0||1)*H).toFixed(1)).join("")}
  const cl=A.closed,w=cl.filter(r=>r.usd>0).length;
  return `<div class="card"><div style="display:flex;justify-content:space-between"><b>${title}</b><span style="color:var(--${A.equity>=A.start?"good":"bad"})">${sgn(pct(A))}</span></div>
  <div class="big">${fmtUsd(A.equity)}</div><div class="mute" style="font-size:13px">${cl.length} closed · average ${cl.length?(x=>(x>=0?"+$":"−$")+Math.abs(x).toFixed(2))(cl.reduce((a,r)=>a+r.usd,0)/cl.length):"–"} per trade · ${A.open.length} open</div>
  ${path?`<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:60px;margin-top:6px"><path d="${path}" fill="none" stroke="var(--${p[p.length-1][1]>=A.start?"good":"bad"})" stroke-width="2"/></svg><div class="mute" style="font-size:12px">closed trades only${A.open.length?"; open trades are counted in the value above":""}</div>`:'<div class="mute" style="font-size:13px;margin-top:6px">Chart appears after the first closed trade.</div>'}
  <a href="#accounts" data-go="accounts" style="font-size:13px;color:var(--acc)">See trades →</a></div>`};
 $("minis").innerHTML=mini(D.referee&&D.referee.acct,"Arbiter (cautious champion, 10x)")+mini(A1,"Binance demo: real orders (1:1 copy)")})();
(()=>{const fmt=x=>x==null?"–":(x>=100?x.toLocaleString(undefined,{maximumFractionDigits:2}):Number(x.toPrecision(5)));const when=s=>s?new Date(s*1000).toLocaleString("en-GB", {timeZone:"UTC",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})+" UTC":"–";
 const S=D.signals||[],L=D.live||{};const age=D.newest?Math.round((Date.now()/1000-D.newest-3600)/60):null;
 const fresh=L.coins?`Live data from Binance (via our own relay server), newest complete hour closed ${age!=null?Math.max(0,age-60)+" min ago":"?"}. These are signals from the research rules that the best-rule account trades, <b>not</b> the referee's decisions (those are on the Accounts tab).`:`<span style="color:var(--warn)">The live relay is not connected yet: data is about a day behind, so these signals are too late to trade.</span>`;
 $("signals").innerHTML=`<p class="mute" style="font-size:13px">${fresh} Entries fired in the last 3 hours by the rules the accounts are trading. Paper only: this is not financial advice.</p>`+
 (S.length?`<div class="scroll"><table><tr><th>rule</th><th>coin</th><th>side</th><th>fired</th><th>entry</th><th>stop-loss</th><th>take-profit</th><th>max hold</th></tr>`+S.map(x=>`<tr><td>#${x.no??x.rule}</td><td><b>${esc(x.coin)}</b></td><td>${x.side}</td><td>${when(x.t)}</td><td>${fmt(x.entry)}</td><td>${x.sl?fmt(x.sl):(x.trail?"trailing "+(x.trail*100).toFixed(1)+"% below the best price":"time exit only")}</td><td>${x.tp?fmt(x.tp):(x.trail?"none: rides the trail":"none")}</td><td>${x.hold}h${x.flips?' <span class="tag near" title="this rule gave the opposite side on this coin within the last 3 hours">flips</span>':""}</td></tr>`).join("")+"</table></div>":'<p class="mute">No signals in the last 3 hours.</p>')})();
// tabs (remembered per browser)
const tabs=[...document.querySelectorAll("#tabs button")];const show=t=>{tabs.forEach(b=>b.classList.toggle("on",b.dataset.t==t));document.querySelectorAll("section[data-tab]").forEach(x=>x.classList.toggle("on",x.dataset.tab==t));try{localStorage.setItem("tab",t)}catch(e){}};
tabs.forEach(b=>b.onclick=()=>{show(b.dataset.t);history.replaceState(null,"","#"+b.dataset.t)});
document.addEventListener("click",e=>{const g=e.target.closest("[data-go]");if(g){e.preventDefault();show(g.dataset.go);window.scrollTo(0,0)}});
let first=location.hash.slice(1);try{first=first||localStorage.getItem("tab")}catch(e){};show(tabs.some(b=>b.dataset.t==first)?first:"home");const keepTab=()=>{try{const o=document.querySelector("#tabs .on");if(o)$("tabs").scrollLeft=o.offsetLeft-24}catch(e){}};keepTab();$("tabs").addEventListener("click",()=>setTimeout(keepTab,0));
// status + countdown to the next run (runs at minute 17 of every hour, UTC; GitHub may start a few minutes late)
const builtMs=Date.parse(D.built.replace(" UTC","Z").replace(" ","T"));
const tick=()=>{const now=Date.now(),ago=(now-builtMs)/6e4;const n=new Date(now);const nx=new Date(Date.UTC(n.getUTCFullYear(),n.getUTCMonth(),n.getUTCDate(),n.getUTCHours(),17,0));if(nx<=n)nx.setUTCHours(nx.getUTCHours()+1);
 const sec=Math.round((nx-n)/1000),late=ago>70;
 $("cd").textContent=sec>3300&&ago>8?"running now…":`${Math.floor(sec/60)}:${String(sec%60).padStart(2,"0")}`;
 const hc=((D.healthSummary||{}).checks||[]),nF=hc.filter(c=>c[1]=="FAIL").length,nW=hc.filter(c=>c[1]=="WARN").length,st=nF?`<b style="color:var(--bad)">${nF} check${nF>1?"s":""} failing</b>`:nW?`<b style="color:var(--warn)">${nW} warning${nW>1?"s":""}</b>`:"Healthy";
 $("stext").innerHTML=late?`<b style="color:var(--bad)">Late</b>: last run ${Math.round(ago/60*10)/10} h ago`:`${st} · last run ${ago<1?"just now":Math.round(ago)+" min ago"}`;
 $("sdot").style.background=`var(--${ago>240||nF?"bad":late||nW?"warn":"good"})`};tick();setInterval(tick,1000);
const EV={promoted:["became a champion","champion"],demoted:["dropped: lost money live","dead"],"failed re-exam":["dropped: failed a re-exam on newer data","dead"],proven:["proven with live trades","champion"],certified:["passed the undeniable-edge checklist","champion"]};
$("events").innerHTML=D.events.length?D.events.map(e=>`<div class="rule"><span class="tag ${(EV[e[0]]||["",""])[1]}">${esc((EV[e[0]]||[e[0]])[0])}</span>${e[2]?`<b>Rule #${e[2]}</b> · `:""}${esc(e[1])}</div>`).join(""):'<p class="mute">No promotions or drops are recorded yet. Changes appear here when a rule or contestant is promoted or dropped.</p>';
const vline=t=>{const x=(t.live&&t.live.n)?["live",t.live]:(t.hold&&t.hold.n)?["final exam",t.hold]:(t.val&&t.val.n)?["validation",t.val]:null;if(!x)return"";const s=x[1];return `<div style="margin-top:4px;font-size:14px"><b style="color:var(--${s.mean>=0?"good":"bad"})">${x[0]}: ${s.n} trades, average ${s.mean>0?"+":""}${s.mean}% per trade</b><div class="mute" style="font-size:13px">${s.hit}% of trades positive (not a target hit) · average win ${s.avgWin>0?"+":""}${s.avgWin}% · average loss ${s.avgLoss}% · win/loss ratio ${s.payoff}</div></div>`};
const lst=(a,n=5)=>a.length<=n?a.map(rule).join(""):a.slice(0,n).map(rule).join("")+`<details style="margin-top:8px"><summary class="mute" style="cursor:pointer">Show ${a.length-n} more</summary>${a.slice(n).map(rule).join("")}</details>`;
const rule=t=>`<div class="rule">${t.no?`<span class="tag champion">Rule #${t.no}</span>`:""}<span class="tag ${t.status.startsWith("dead")?"dead":t.status}">${esc(t.status)}</span><span class="tag">${esc(t.src)}${t.gen?" · gen "+t.gen:""}</span>${t.proven?'<span class="tag champion">proven live</span>':""}${t.certified?'<span class="tag champion">★ CERTIFIED</span>':""}${t.haircut?`<span class="tag ${t.haircut.admissible?"champion":"dead"}" title="its discovery score is ${t.haircut.rawT}; ${t.haircut.ideasTried} ideas were tried to find rules like it; on ${t.haircut.unseenN} unseen trades its score is ${t.haircut.unseenT}">${t.haircut.admissible?"holds after the luck check":"fails the luck check: study only"}</span>`:""}
<div style="margin-top:6px;font-size:16px"><b>${esc(t.plain||t.text)}</b></div>${t.plain?`<details><summary>exact rule</summary><div class="mute">${esc(t.text)}</div></details>`:""}${vline(t)}<details class="more"><summary>numbers and evidence</summary>${t.why?`<div class="mute">${esc(t.why)}</div>`:""}
<div class="nums">discovery: ${st(t.disc)}<br>validation: ${st(t.val)}${t.val?.p_random!=null?` · random entries beat it ${Math.round(t.val.p_random*100)}% of the time`:""}${t.hold?`<br>final exam: ${st(t.hold)}`:""}${t.live?`<br><b>live paper since ${esc(t.promotedOn)}: ${st(t.live)}</b>`:""}</div>
${t.certChecks?`<details><summary>undeniable-edge checklist</summary><ul>${Object.entries(t.certChecks).map(([a,b])=>`<li>${b?"✔":"✘"} ${esc(a)}</li>`).join("")}</ul></details>`:""}
${t.evidence?`<div class="nums">evidence by year (trades · avg as traded): ${Object.entries(t.evidence).map(([y,v])=>`<span style="color:var(--${v[1]>=0?"good":"bad"})">${y}: ${v[0]} · ${v[1]>0?"+":""}${v[1]}%</span>`).join(" &nbsp; ")}${(()=>{const e=Object.entries(t.evidence),n=e.reduce((a,[,v])=>a+v[0],0),old=e.filter(([y])=>+y<2023).reduce((a,[,v])=>a+v[0],0);return n&&old/n<0.15?' <span class="tag near">young evidence: mostly 2023+</span>':""})()}</div>`:""}
${t.signals?.length?`<div class="nums">recent signals: ${t.signals.map(s=>`${s.side} ${s.coin} @ ${s.px} (${new Date(s.t*1000).toISOString().slice(5,16).replace("T"," ")})`).join(" · ")}</div>`:""}</details></div>`;
const T=D.trades||[];const fmt=x=>x==null?"–":(x>=100?x.toLocaleString(undefined,{maximumFractionDigits:2}):Number(x.toPrecision(5)));
const when=s=>s?new Date(s*1000).toLocaleString("en-GB", {timeZone:"UTC",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})+" UTC":"–";
const sum=a=>a.reduce((x,r)=>x+r.usd,0);
const grp=ty=>{const a=T.filter(r=>r.type==ty);const w=a.filter(r=>r.usd>0).length;return [a.length,w,sum(a)]};
const [ln,lw,lu]=grp("live"),[en,ew,eu]=grp("exam"),[on,,ou]=grp("open");
$("acctnote").innerHTML=`Every trade uses <b>$${D.margin} margin at ${D.lev}x leverage</b> (a $${D.margin*D.lev} position); a loss can never be more than the $${D.margin} margin. Fees included. <b>Live</b> = trades after a rule was promoted. <b>Exam</b> = the last ⟦HOLDM⟧ months before promotion, data the rule never saw while being chosen. Prices come from Binance's public archive, about 1 day behind.`;
const money=x=>`<span style="color:var(--${x>=0?"good":"bad"})">${x>=0?"+":"−"}$${Math.abs(x).toFixed(2)}</span>`;
$("acct").innerHTML=[["Live trades",ln?`${ln} · ${lw} won`:"none yet"],["Live result",ln?money(lu):"–"],["Open now",on?`${on} · ${money(ou)} so far`:"none"],["Exam trades",en?`${en} · ${en?Math.round(100*ew/en):0}% won`:"–"],["Exam result",en?money(eu):"–"]].map(([a,b])=>`<div class="card"><div class="mute">${a}</div><div class="big" style="font-size:20px">${b}</div></div>`).join("");
(()=>{const tp=D.tradePatterns;if(!tp||!tp.n){$("patterns").innerHTML="<p class='mute'>No trade has closed with the new record yet. It fills in as trades close.</p>";return}
const row=(k,v)=>`<tr><td>${esc(k)}</td><td>${v.n}</td><td>${v.meanNet.toFixed(1)}%</td><td>${v.winShare}%</td><td>${v.hitTarget}%</td><td>${v.meanHours}h</td><td>+${v.meanMFE}% / -${v.meanMAE}%</td></tr>`;
const hdr="<tr><th>Bucket</th><th>Trades</th><th>Mean net</th><th>Won</th><th>Hit target</th><th>Mean hours</th><th>Mean best / worst</th></tr>";
let h=`<p class="mute">${tp.n} closed trades · overall ${tp.net?tp.net.meanNet.toFixed(1)+"% mean net, "+tp.net.winShare+"% won":""}</p>`;
for(const [d,g] of Object.entries(tp.by||{})){const ks=Object.keys(g);if(!ks.length)continue;h+=`<h3>By ${esc(d)}</h3><table>${hdr}${ks.map(k=>row(k,g[k])).join("")}</table>`}
const rl=Object.entries(tp.rules||{});if(rl.length){h+=`<h3>By rule that fired</h3><table>${hdr}${rl.map(([k,v])=>row("Rule #"+k,v)).join("")}</table>`}
$("patterns").innerHTML=h})();
const stats=a=>{const c=a.filter(r=>r.usd!=null);const w=c.filter(r=>r.usd>0),l=c.filter(r=>r.usd<=0);const tot=sum(c);
 const best=c.length?Math.max(...c.map(r=>r.usd)):0,worst=c.length?Math.min(...c.map(r=>r.usd)):0;
 return c.length?`<b>${c.length} trades</b> · ${w.length} won · ${l.length} lost · ${Math.round(100*w.length/c.length)}% win · total ${money(tot)} · avg ${money(tot/c.length)} · best ${money(best)} · worst ${money(worst)}`:"no trades yet"};
$("rsum").innerHTML=`Show / hide trades: `+stats(T.filter(r=>r.type!="open"));
// ── exchange-style positions (shared by every account) ─────────────
const fx=x=>{if(x==null||!isFinite(x))return"–";const a=Math.abs(x);return a>=1000?x.toLocaleString(undefined,{minimumFractionDigits:1,maximumFractionDigits:1}):a>=100?x.toFixed(2):a>=1?x.toFixed(4):(+x.toPrecision(4)).toString()};
const usd=x=>(x<0?"−":"")+"$"+Math.abs(x).toFixed(2);
const age=t=>{const h=(Date.now()/1000-t)/3600;return h<1?Math.max(1,Math.round(h*60))+"m":h<48?h.toFixed(1)+"h":(h/24).toFixed(1)+"d"};
const posOf=(p,lev)=>{const L=p.lev||lev,sd=p.side=="LONG"?1:-1,avg=p.avgEntry||p.entry,notional=p.notional||(p.margin*L);
 return {...p,L,sd,avg,notional,tp:p.target??p.tp,sl:p.stop??p.sl,mark:p.mark||p.livePx||avg,liq:L>1?avg*(1-sd*(1/L-0.005)):null}};
const pnlOf=(q,px)=>Math.max(-q.margin,q.notional*(q.sd*(px/q.avg-1))-q.notional*0.001);
const railPos=(q,px)=>{const lo=q.lo||q.sl,hi=q.hi||q.tp;if(!hi||!lo)return null;const f=q.sd>0?(px-lo)/(hi-lo):(lo-px)/(lo-hi);return Math.max(0,Math.min(1,f))};
// the exit plan as a ladder: original stop, entry, then each take-profit step with what the stop does after it (only the plan the trade really uses)
const ladderOf=q=>{if(!q.stopPct||!q.entry)return null;const e=q.entry,s=q.sd,L=[{lab:"SL1",sub:fx(e*(1-s*q.stopPct)),px:e*(1-s*q.stopPct),k:"sl"},{lab:"entry",sub:fx(e),px:e,k:"en"}];
 const t1=q.tgtPct||0.02,pc=v=>(v*100).toFixed(v*100%1?1:0);
 if(q.fullExit){L.push({lab:`TP1 +${pc(t1)}%`,sub:"close all",px:e*(1+s*t1),k:"tp",done:false});return L}
 L.push({lab:`TP1 +${pc(t1)}% · 50%`,sub:"then SL2 = break-even",px:e*(1+s*t1),k:"tp",done:!!q.half});
 if(q.steps){const sl3=q.sl3??0.01;L.push({lab:`TP2 +${pc(q.steps[0])}% · 25%`,sub:`then SL3 = +${pc(sl3)}%`,px:e*(1+s*q.steps[0]),k:"tp",done:(q.stepK||0)>=1});
  L.push({lab:`TP3 +${pc(q.steps[1])}%`,sub:"close all",px:e*(1+s*q.steps[1]),k:"tp",done:false})}
 else L.push({lab:"no TP2",sub:"trailing stop / 72h",px:e*(1+s*(t1+0.015)),k:"end",done:false});
 return L};
const nextTP=q=>{const e=q.entry,s=q.sd;if(!q.half)return `TP1 ${fx(q.tp||e*(1+s*(q.tgtPct||0.02)))}`;if(q.fullExit)return "TP1 ✓";if(!q.steps)return "TP1 ✓ · no TP2";return (q.stepK||0)>=1?`TP3 ${fx(e*(1+s*q.steps[1]))}`:`TP2 ${fx(e*(1+s*q.steps[0]))}`};
const slName=q=>!q.half?"SL1 (original stop)":q.steps&&(q.stepK||0)>=1?"SL3 (locked profit)":"SL2 (break-even + fees)";
const ladderHTML=(q,L,m)=>{const lo=L[0].px,hi=L[L.length-1].px,f=px=>Math.max(0,Math.min(1,q.sd>0?(px-lo)/(hi-lo):(lo-px)/(lo-hi)));
 const sl=q.sl&&L[0].px!==q.sl?`<span class="tk slnow" style="left:${(f(q.sl)*100).toFixed(1)}%" title="stop now ${fx(q.sl)}"></span>`:"";
 const one=(x,i)=>{const p=(f(x.px)*100).toFixed(1),al=i==0?"left:0;transform:none;text-align:left":i==L.length-1?"left:100%;transform:translateX(-100%);text-align:right":`left:${p}%`;
  return `<span style="${al}" class="${x.done?"dn":""}${x.k=="sl"?" s":""}" title="${fx(x.px)}"><b>${x.done?"✓ ":""}${esc(x.lab)}</b><br>${esc(x.sub)}${x.k=="tp"?`<i class="pp"> · ${fx(x.px)}</i>`:""}</span>`};
 const R=L.filter(y=>y.k=="tp"||y.k=="end"),isUp=x=>R.indexOf(x)%2==1,up=L.map((x,i)=>isUp(x)?one(x,i):"").join(""),dn=L.map((x,i)=>isUp(x)?"":one(x,i)).join("");
 return `<div class="track">${up?`<div class="lad up">${up}</div>`:""}<div class="rail">${L.map(x=>`<span class="tk ${x.k}${x.done?" done":""}" style="left:${(f(x.px)*100).toFixed(1)}%"></span>`).join("")}${sl}<span class="mk" style="left:${(f(q.mark)*100).toFixed(1)}%"></span></div><div class="lad">${dn}</div>${q.sl?`<div class="mute" style="font-size:11.5px;margin-top:2px">stop now: <b style="color:var(--bad)">${slName(q)} ${fx(q.sl)}</b> (red tick)</div>`:""}</div>`};
const posCard=(p,lev,acct)=>{const q=posOf(p,lev),pn=pnlOf(q,q.mark),roe=pn/q.margin*100,c=pn>=0?"good":"bad",LD=ladderOf(q);if(LD){q.lo=LD[0].px;q.hi=LD[LD.length-1].px}const m=railPos(q,q.mark),en=railPos(q,q.avg);
 const tpTxt=q.tp?fx(q.tp)+(q.half?" ✓ half taken":""):(q.trail?`trailing ${(q.trail*100).toFixed(1)}%`:"–");
 return `<div class="pos ${q.sd>0?"L":"S"}" data-coin="${esc(q.coin)}" data-sd="${q.sd}" data-avg="${q.avg}" data-notional="${q.notional}" data-margin="${q.margin}" data-acct="${acct}" data-tp="${q.tp||""}" data-sl="${q.sl||""}" data-half="${q.half?1:0}" data-full="${q.fullExit?1:0}" data-lo="${q.lo||""}" data-hi="${q.hi||""}">
 <div class="ph"><span class="sym">${esc(q.coin)}USDT<small>Perp</small></span><span class="bdg ${q.sd>0?"L":"S"}">${q.sd>0?"Long":"Short"} ${q.L}x</span><span class="bdg">${q.L>1?"Isolated":"Spot-like"}</span>${q.grade?`<span class="bdg A" title="model probability of reaching +⟦TARGET⟧% before the stop">Grade ${q.grade} · ${Math.round(q.prob*100)}%</span>`:""}${q.rule?`<span class="bdg" title="the rule that opened this trade; the account may have moved to another rule since">opened by Rule #${esc(q.rule)}</span>`:""}${q.added?'<span class="bdg A">+ added</span>':""}
 <span class="pnlbox"><span class="v upnl" style="color:var(--${c})">${pn>=0?"+":""}${usd(pn)}</span><span class="r roe" style="color:var(--${c})">ROE ${roe>=0?"+":""}${roe.toFixed(2)}%</span></span></div>
 <div class="pg"><div><span>Size</span><b>${fx(q.notional/q.avg)} ${esc(q.coin)}</b><div class="mute" style="font-size:12px">${usd(q.notional)}</div></div>
 <div><span>Entry price</span><b>${fx(q.avg)}</b></div><div><span>Mark price</span><b class="mark">${fx(q.mark)}</b></div>
 <div class="liq"><span>Liq. price</span><b>${q.liq?fx(q.liq):"none"}</b></div><div><span>Margin</span><b>${usd(q.margin)}</b></div>
 <div><span>TP / SL</span>${LD?`<b style="color:var(--good)">${nextTP(q)}</b><br><b style="color:var(--bad)">${slName(q).split(" ")[0]} ${q.sl?fx(q.sl):"–"}</b>`:`<b style="color:var(--good)">${tpTxt}</b> <b style="color:var(--bad)">${q.sl?fx(q.sl):"–"}</b>`}</div><div><span>Open for</span><b>${age(q.t)}</b><div class="mute" style="font-size:12px">${when(q.t)}</div></div></div>
 ${LD?ladderHTML(q,LD,m):m!=null?`<div class="track"><div class="rail"><span class="ent" style="left:${(en*100).toFixed(1)}%" title="entry"></span><span class="mk" style="left:${(m*100).toFixed(1)}%"></span></div><div class="tl"><span>SL ${fx(q.sl)}</span><span>entry ${fx(q.avg)}</span><span>TP ${fx(q.tp)}</span></div></div>`:""}
 ${q.card?`<div class="ev">Why: ${q.card.for.length?"<b>"+q.card.for.map(esc).join(", ")+"</b> pointed this way":"no single family stood out"}${q.card.against.length?"; against: "+q.card.against.map(esc).join(", "):""} · the 50 most similar past moments reached +⟦TARGET⟧% first ${q.card.similar}% of the time${q.card.rules&&q.card.rules.length?" · champion rules firing too: "+q.card.rules.map(esc).join(" "):""}${q.cont!=null?` · <b>exit model now: ${Math.round(q.cont*100)}% chance the move continues</b>`:""}</div>`:""}</div>`};
const exPanel=(A,lev,acct,extra)=>{const unr=A.open.reduce((x,p)=>{const q=posOf(p,lev);return x+pnlOf(q,q.mark)},0),mu=A.open.reduce((x,p)=>x+(p.margin||0),0),eq=A.cash+unr;
 const C=A.closed.slice().sort((a,b)=>(b.exitT||0)-(a.exitT||0)),pm=C.filter(r=>r.pm);
 const tabs=[["pos",`Positions (${A.open.length})`],["hist",`Trade history (${C.length})`],...(pm.length?[["pm",`Post-mortems (${pm.length})`]]:[]),["curve","Equity"]];
 return `<div class="xp" id="xp-${acct}"><div class="xbar"><div><span>Total equity</span><b class="acctval" data-acct="${acct}" data-cash="${A.cash}">${usd(eq)}</b></div><div><span>Unrealized PnL</span><b class="xunr" data-acct="${acct}" style="color:var(--${unr>=0?"good":"bad"})">${unr>=0?"+":""}${usd(unr)}</b></div><div><span>Margin in use</span><b>${usd(mu)}</b></div><div><span>Available</span><b>${usd(A.cash-mu)}</b></div><div><span>Realized (all time)</span><b style="color:var(--${A.cash>=A.start?"good":"bad"})">${A.cash>=A.start?"+":""}${usd(A.cash-A.start)}</b></div></div>
 <div class="xtabs">${tabs.map(([k,t],i)=>`<button data-x="${k}" class="${i?"":"on"}">${t}</button>`).join("")}</div>
 <div class="xbody" data-xp="pos">${posList(A,lev,acct)}</div>
 <div class="xbody" data-xp="hist" hidden><p class="mute" style="font-size:13px">${stats(A.closed)}</p>${histTable(C,lev)}</div>
 ${pm.length?`<div class="xbody" data-xp="pm" hidden>${pm.slice(0,20).map(r=>`<p style="font-size:13.5px"><b>${esc(r.coin)} ${r.side}</b> <span class="mute">${when(r.t)}</span>: ${esc(r.pm)}</p>`).join("")}</div>`:""}
 <div class="xbody" data-xp="curve" hidden>${curveSvg(A)}</div></div>`};
document.addEventListener("click",e=>{const b=e.target.closest(".xtabs button");if(!b)return;const P=b.closest(".xp");P.querySelectorAll(".xtabs button").forEach(x=>x.classList.toggle("on",x===b));P.querySelectorAll("[data-xp]").forEach(d=>d.hidden=d.dataset.xp!==b.dataset.x)});
const posList=(A,lev,acct)=>A.open.length?A.open.map(p=>posCard(p,lev,acct)).join(""):'<div class="card mute">No open positions.</div>';
const histTable=(C,lev)=>C.length?`<div class="scroll"><table class="hist"><tr><th>Symbol</th><th>Entry → Exit</th><th>Size</th><th>Realized PnL</th><th>ROE</th><th>How it ended</th><th>Opened</th><th>Closed</th></tr>${C.map(r=>{const L=r.lev||lev,sd=r.side=="LONG"?1:-1,n=r.notional||(r.margin*L),roe=r.roe??(r.usd/r.margin*100),c=r.usd>=0?"good":"bad";
 return `<tr><td><b>${esc(r.coin)}USDT</b> <span class="bdg ${sd>0?"L":"S"}">${sd>0?"Long":"Short"} ${L}x</span>${r.grade?` <span class="bdg A">${r.grade}</span>`:""}${r.rule?` <span class="mute">#${esc(r.rule)}</span>`:""}</td><td>${fx(r.avgEntry||r.entry)} → ${fx(r.exitPx??r.exit)}</td><td>${usd(n)}</td><td style="color:var(--${c});font-weight:650">${r.usd>=0?"+":""}${usd(r.usd)}</td><td style="color:var(--${c})">${roe>=0?"+":""}${(+roe).toFixed(1)}%</td><td>${esc(r.how)}</td><td class="mute">${when(r.t)}</td><td class="mute">${when(r.exitT)}</td></tr>`}).join("")}</table></div>`:'<p class="mute">None yet.</p>';
const curveSvg=A=>{const p=A.curve;if(!p||p.length<2)return'<p class="mute">The equity chart appears after the first closed trade.</p>';
 const W=900,H=180,xs=p.map(q=>q[0]),ys=p.map(q=>q[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys,A.start)*0.98,y1=Math.max(...ys,A.start)*1.02;
 const X=x=>((x-x0)/(x1-x0||1))*W,Y=y=>H-((y-y0)/(y1-y0||1))*H;const d=p.map((q,i)=>(i?"L":"M")+X(q[0]).toFixed(1)+","+Y(q[1]).toFixed(1)).join("");
 return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:180px"><line x1="0" x2="${W}" y1="${Y(A.start)}" y2="${Y(A.start)}" stroke="var(--line)" stroke-dasharray="4"/><path d="${d}" fill="none" stroke="var(--${A.equity>=A.start?"good":"bad"})" stroke-width="2"/></svg>`};
function renderObs(R){const O=R.obs;if(!O||!$("obs"))return;const e=esc,n=(x,d=2)=>x==null?"–":(+x).toFixed(d),sg=(x,d=2)=>x==null?"–":(x>=0?"+":"")+(+x).toFixed(d),pc=x=>x==null?"–":Math.round(x*100)+"%";
 const Lr=O.learning||{},K=O.risk||{},G=O.regime||{},J=O.judge||{},ks=K.kill||{};
 const byR=s=>Object.entries((s||{}).byRegime||{}).map(([g,b])=>`${e(g)}: <b>${sg(b.returnPct)}%</b> (${b.trades} trade${b.trades==1?"":"s"}, ${sg(b.perTrade)} $ each)`).join(" · ")||"no closed trades yet";
 const card=(t,sub,body)=>`<div class="card" style="margin-top:10px"><b>${t}</b><div class="mute" style="font-size:12.5px;margin:2px 0 8px">${sub}</div>${body}</div>`;
 const acct=(nm,s)=>s?`<div style="margin-top:8px"><b>${nm}</b>: average result per trade <b style="color:var(--${(s.expectancyUsd||0)>=0?"good":"bad"})">${s.expectancyUsd==null?"–":(s.expectancyUsd>=0?"+$":"−$")+Math.abs(s.expectancyUsd).toFixed(2)}</b> (${sg(s.expectancyPct)}% of the account) · deepest drop <b>${n(s.maxDrawdownPct,1)}%</b> · total <b>${sg(s.returnPct)}%</b> over ${s.trades} closed trades${s.avgWin!=null&&s.avgLoss!=null?` · average win +$${n(s.avgWin)} against average loss −$${n(Math.abs(s.avgLoss))} (${s.won} of ${s.trades} won)`:""}<div class="mute" style="font-size:13px">By market state: ${byR(s)}</div></div>`:"";
 const line=(vals,col)=>{const v=vals.filter(x=>x!=null);if(v.length<2)return"";const W=260,H=40,a=Math.min(...v,0),b=Math.max(...v,0);const y=x=>(H-2-(x-a)/((b-a)||1)*(H-4)).toFixed(1);return`<svg viewBox="0 0 ${W} ${H}" style="width:100%;max-width:340px;height:40px"><line x1="0" x2="${W}" y1="${y(0)}" y2="${y(0)}" stroke="var(--line)" stroke-dasharray="3 3"/><path d="${v.map((x,i)=>(i?"L":"M")+(i/(v.length-1)*W).toFixed(1)+","+y(x)).join("")}" fill="none" stroke="var(--${col})" stroke-width="2"/></svg>`};
 const cal=Object.entries(Lr.calibration||{}).map(([sd,c])=>`<div style="margin-top:6px"><b>${e(sd)}s</b> · odds check <span class="mute" style="font-size:12px">(version ${e(c.version)})</span> · ${c.moves} separate market moves${c.trust!=null?` · correction applied at ${Math.round(c.trust*100)}% strength`:""}${c.waiting?`<div class="mute" style="font-size:12.5px">${e(c.waiting)}</div>`:""}${(c.table||[]).length?`<div style="overflow-x:auto"><table style="margin-top:4px"><tr><th>It said</th><th>Really won</th><th>Separate bets</th></tr>${c.table.map(b=>`<tr><td>${pc(b.predicted)}</td><td style="color:var(--${b.actual>=b.predicted-0.03?"good":"bad"})">${pc(b.actual)}</td><td>${n(b.n_eff,0)}</td></tr>`).join("")}</table></div>`:""}</div>`).join("");
 const top=(Lr.top||[]).map(t=>`<div class="mute" style="font-size:13px"><b>${e(t.name)}</b>: ${t.nEff} separate bets, lead ${sg(t.z)} ${TIP("units","Standard errors: the lead measured in units of noise. It must reach the number in brackets, which rises with how many contestants race at once, so that luck promotes none of them.")} (needs +${J.rule?(J.rule.zNow||J.rule.z):3}) · ${e(t.state||"collecting")}</div>`).join("")||'<div class="mute" style="font-size:13px">The first contestants are scored 48 hours after their first candidates.</div>';
 const ed=Lr.edge||[];
 const learn=card("Is it learning?","What to watch: the number of separate bets grows every day; “really won” stays close to “it said”; a contestant's lead climbs toward the line or falls away. Calls made in the same 6-hour market move count as one bet.",
  `<div style="display:grid;grid-template-columns:auto auto;gap:4px 16px;justify-content:start;font-size:14.5px"><span>Separate bets since the last promotion</span><b>${Lr.nEffSincePromotion??0}</b><span>Last promotion</span><b>${e(Lr.lastPromotion||"none yet")}</b></div>
  <h3>Edge over break-even, day by day (graded calls)</h3>${ed.length>1?`${line(ed.map(x=>x.realisedEdge),"good")}<div class="mute" style="font-size:12.5px">Green: how far above break-even the graded calls really won each day (latest ${sg((ed[ed.length-1]||{}).realisedEdge*100,0)} points). It promised ${sg((ed[ed.length-1]||{}).calibratedEdge*100,0)} points. Above the dotted zero line = a real edge that day.</div>`:'<div class="mute" style="font-size:13px">Appears after two days of scored calls.</div>'}
  <h3>Honest odds (reliability)</h3>${cal||'<div class="mute" style="font-size:13px">Appears with the first scored candidates.</div>'}<h3>Closest contestants</h3>${top}`);
 const DM=R.demo||{};
 const dpos=Object.entries(DM.pos||{}).filter(([k,v])=>v&&v.size>0&&v.fill);
 const dlog=(DM.log||[]).slice(-6).reverse().map(x=>{const k=["open","close","half","stop","target","skip","note"].find(k=>x[k]);if(!k)return"";const w={open:"opened",close:"closed",half:"took half",stop:"stop set",target:"half-target set",skip:"skipped",note:"note"}[k];
   return `${e(x.at)} · ${w} ${e(x[k])}${x.fill?` at ${x.fill}`:x.px?` at ${x.px}`:x.at&&k!="open"&&typeof x.at=="number"?"":""}${k=="stop"||k=="target"?"":""}${x.paper?` (Arbiter ${x.paper}${x.slipPct!=null?`, ${x.slipPct>=0?"+":""}${x.slipPct}% vs paper`:""})`:""}${x.paperExit&&x.paperExit.px?` (Arbiter exit ${(+x.paperExit.px).toPrecision(6)})`:""}${x.why?` (${e(x.why)})`:""}`}).filter(Boolean);
 const EV=R.evo;
 const evoCard=EV?card("Drosophila evolution: new ideas, judged strictly","Every night it breeds thousands of strategies and keeps the best one in each niche of behaviour (side · how often it trades · how long it holds · how much it just follows Bitcoin), rejecting anything that copies what the Arbiter already knows. A strategy becomes an Arbiter voter only if it clears a bar that rises with every idea ever tried, then holds on the validation year and the newest unseen months, and passes the causality and future-data checks. Then it races the Arbiter live like every other contestant.",
  `<div style="display:grid;grid-template-columns:auto auto;gap:4px 16px;justify-content:start;font-size:14.5px"><span>Strategies tried, all time</span><b>${(EV.N||0).toLocaleString()}</b><span>Last night</span><b>${(EV.lastNight||{}).evals??0} tried, ${(EV.lastNight||{}).new??0} new niche winners (${e(EV.at||"")} UTC)</b><span>Niches filled</span><b>${EV.filled} of ${EV.cells}</b><span>Bar to be staged</span><b>t ≥ ${EV.bar} (rises with every trial)</b></div>
  ${(EV.staged&&EV.staged.active||[]).length?`<h3>Staged as Arbiter upgrades (racing live)</h3>${EV.staged.active.map(v=>`<div style="font-size:13px;margin-top:3px"><b>${e(v.id)}</b> · ${e(v.what)} <span class="mute">(staged ${e(v.stagedAt)})</span></div>`).join("")}`:'<div class="mute" style="font-size:13px;margin-top:6px">Nothing staged yet: no strategy has cleared every gate.</div>'}
  <h3>Strongest niche winners (discovery years only)</h3><div style="overflow-x:auto"><table><tr><th>Strategy</th><th>Niche</th><th>t</th><th>Per trade</th><th>Checks</th></tr>${(EV.top||[]).slice(0,8).map(x=>`<tr><td style="font-size:12.5px">${e(x.text)}</td><td style="font-size:12.5px">${e(x.cell)}</td><td>${x.fit}</td><td>${x.stats?((x.stats.mean>=0?"+":"")+x.stats.mean+"%"):"–"}</td><td style="font-size:12.5px">${x.checks?(x.checks.passed?"<b style='color:var(--good)'>passed</b>":"failed"+(x.checks.val?` (validation t ${x.checks.val.t}${x.checks.exam?`, newest t ${x.checks.exam.t}`:""})`:"")):"below the bar"}</td></tr>`).join("")}</table></div>`):"";
 const WD=R.wide;
 const wideCard=WD&&WD.acct?card("Wider universe contestant (extra coins)","The Arbiter exactly as it is, but looking only at liquid coins it does not trade today, with its own $500 paper account. The core coins, the Arbiter and the other contestants are untouched. If it clearly beats the Arbiter, adding these coins is your decision.",
  `<div style="display:grid;grid-template-columns:auto auto;gap:4px 16px;justify-content:start;font-size:14.5px"><span>Account</span><b>$${(+(WD.acct.equity??WD.acct.cash)).toFixed(2)} (${(WD.vs||{}).wide>=0?"+":""}${(WD.vs||{}).wide??0}%)</b><span>Arbiter since then</span><b>${(WD.vs||{}).arbiterSinceBirth>=0?"+":""}${(WD.vs||{}).arbiterSinceBirth??0}%</b><span>Trades</span><b>${(WD.acct.closed||[]).length} closed, ${(WD.acct.open||[]).length} open</b><span>Coins it may trade now</span><b style="font-weight:400;font-size:13px">${(WD.coins||[]).join(", ")||"–"}</b></div>
  ${(WD.acct.open||[]).map(q=>`<div class="mute" style="font-size:13px;margin-top:4px">Open: ${e(q.side)} ${e(q.coin)} from ${q.entry} · stop ${(+q.stop).toPrecision(5)} · target ${(+q.target).toPrecision(5)}</div>`).join("")}
  ${(WD.look||[]).length?`<div class="mute" style="font-size:13px;margin-top:6px">Graded now: ${WD.look.map(x=>`${e(x.coin)} ${e(x.side)} ${e(x.grade)} (${Math.round(x.prob*100)}%, needs ${Math.round(x.need*100)}%)`).join(" · ")}</div>`:""}`):"";
 const DA=R.demoAcct,SY=R.demoSync;
 const demoCard=DA?card("Binance demo account: real orders, a 1:1 copy","The same trades as the Arbiter, placed as real orders on Binance's demo exchange. Full panel (positions, history, equity) under Accounts.",
  `${SY?`<div style="font-weight:600;color:var(--${SY.ok?"good":"bad"})">${SY.ok?"✓ In sync":"⚠ Out of sync"}: Arbiter holds ${SY.arbiter.length?SY.arbiter.map(x=>e(x[1].toLowerCase()+" "+x[0])).join(", "):"nothing"}; Binance holds ${SY.demo.length?SY.demo.map(x=>e(x[1].toLowerCase()+" "+x[0])).join(", "):"nothing"}</div>`:""}
  <div style="display:grid;grid-template-columns:auto auto;gap:4px 16px;justify-content:start;font-size:14.5px;margin-top:6px"><span>Demo account</span><b>$${(+DA.equity).toFixed(2)}</b><span>Arbiter (paper)</span><b>$${(+((R.acct||{}).equity??(R.acct||{}).cash)).toFixed(2)}</b><span>Started</span><b>${e(DA.born||"–")} UTC with $${DA.start}</b><span>Finished trades</span><b>${(DA.closed||[]).length}</b></div>
  <a href="#accounts" data-go="accounts" style="font-size:13px;color:var(--acc)">Open the demo account →</a>`):"";
 const risk=card("Risk right now","Risk = what the account loses if every open trade hits its stop. The Arbiter risks up to ⟦RISKA⟧% per Grade A trade; no path in the code can exceed "+n(K.perTradeMaxPct,0)+"% on one trade.",
  `<div style="display:grid;grid-template-columns:auto auto;gap:4px 16px;justify-content:start;font-size:14.5px"><span>Open risk</span><b>${n(K.openRiskPct)}% of the account</b>${(K.positions||[]).map(q=>`<span>${e(q.side)} ${e(q.coin)} (${q.lev}x)</span><b>${n(q.riskPct)}%</b>`).join("")}<span>Kill switch</span><b>${K.killed?"TRIPPED":"armed"}</b><span>Fall from the peak</span><b>${pc(ks.drawdown)} of ${pc(ks.limit)} allowed</b><span>It trips at</span><b>$${n(ks.tripsAt)}</b></div>
  <div class="mute" style="font-size:13px;margin-top:6px">${K.killed?`<b style="color:var(--bad)">${e(K.killed.reason)}</b>. Everything was closed; it restarts only when you say so.`:`What would trip it right now: ${e(K.wouldTrip||"–")}. When it trips, every trade is closed and it stays stopped until you reset it.`}</div>`);
 const sides=Object.entries(G.sides||{}).map(([sd,v])=>`<div style="margin-top:4px"><b>${e(sd)}s: <span style="color:var(--${v.allowed?"good":"bad"})">${v.allowed?"on":"off"}</span></b> <span class="mute" style="font-size:13px">because of ${e(v.why)}</span></div>`).join("");
 const last=(G.last||[]).slice().reverse().map(r=>`<div class="mute" style="font-size:13px">${e(r.from)}${r.to!=r.from?" to "+e(r.to):""}: <b>${e(r.regime||"–")}</b> · account ${r.returnPct==null?"–":sg(r.returnPct)+"%"}</div>`).join("");
 const regime=card("Market state and which sides trade","A side switches on or off by itself from its exam and its own live record in each market state. Nothing here is set by hand.",
  `<div>Now: <b>${e(G.now||"–")}</b> (${e(G.group||"")}) · market climate: <b>${e((()=>{const f=(((D.climate||{}).now||{}).market||{})["3d"];return f?`next 3 days up ${Math.round(f.up*100)}% · sideways ${Math.round(f.side*100)}% · down ${Math.round(f.down*100)}%`:(typeof G.trend=="string"?G.trend:"–")})())}</b></div>${sides}${G.changepoint?`<div class="mute" style="font-size:13px;margin-top:6px">Changepoint watch (the 'bocpd-gate' contestant): chance the market changed character in the last day <b>${Math.round(G.changepoint.pNow*100)}%</b> (alarm at ${Math.round(G.changepoint.threshold*100)}%)${G.changepoint.lastChange?` · last change detected ${new Date(G.changepoint.lastChange*1000).toISOString().slice(0,16).replace("T"," ")} UTC${G.changepoint.longCalls!=null?`, long calls since then: ${G.changepoint.longCalls}${G.changepoint.longHit!=null?` (won ${Math.round(G.changepoint.longHit*100)}%, need ${Math.round(G.changepoint.longBe*100)}%)`:""}`:""}`:""} · longs ${G.changepoint.unlocked?"<b style='color:var(--good)'>unlocked for it</b>":"still locked"}</div>`:""}
  <h3>Latest market states and the account's result in each</h3>${last||'<div class="mute" style="font-size:13px">Fills in day by day.</div>'}`);
 const res=card("Results that cannot be misread","Win rate alone misleads: an account can win most trades and still lose money when the losses are bigger. These are the numbers that decide.",acct("Arbiter",O.arbiter)+acct("Best-rule account",O.bestRule)
  +(O.haircut&&O.haircut.ideasTried?`<div class="mute" style="font-size:13px;margin-top:8px">Research rules: ${O.haircut.ideasTried.toLocaleString()} ideas tried so far. After marking each champion down for that many tries, <b>${O.haircut.admissible} of ${O.haircut.champions}</b> still hold on unseen data; the rest stay for study only.</div>`:""));
 const badge=`<div class="card" style="margin-top:10px;border-left:4px solid var(--acc)"><b>🔒 The judge's rules are locked · seal ${e(J.hash||"–")}</b><div class="mute" style="font-size:13px;margin-top:3px">The rules that decide whether an upgrade may replace the Arbiter are fixed, and the system cannot loosen them for itself. If anyone changes them, this seal changes, so you can see it. The rule: an upgrade must be clearly ahead (a lead of ${J.rule?(J.rule.zNow||J.rule.z):3} ${TIP("standard errors","The lead measured in units of noise. A bigger number means the lead is less likely to be luck.")}: the line rises with the number of upgrades racing at once, now ${J.rule&&J.rule.racing||"–"}, so that luck promotes none of them) over at least ${J.rule?J.rule.minBets:40} separate market moves and ${J.rule?J.rule.minDays:10} days. That keeps the chance of ANY lucky winner, across all of them together, at about 1 in 50. Upgrades that are clearly behind are dropped.</div></div>`;
 $("obs").innerHTML=`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px;margin-top:10px">${risk}${regime}</div>`+demoCard+`<details class="card" style="margin-top:10px"><summary><b>Proof, odds and research detail</b> <span class="mute" style="font-size:13px">(open when you want the numbers behind the picture)</span></summary>${badge+res+learn+wideCard+evoCard}</details>`}
const kpis=(A,box,extra)=>`<div class="grid">${[["Account value",`<span class="acctval" data-acct="${box}" data-cash="${A.cash}">${usd(A.equity??A.cash)}</span>`],["Since start",`<span class="acctret" data-acct="${box}" data-start="${A.start}" style="color:var(--${(A.equity??A.cash)>=A.start?"good":"bad"})">${sgn(100*((A.equity??A.cash)/A.start-1))}</span>`],["Closed trades",A.closed.length?`${A.closed.length} · avg ${(x=>(x>=0?"+$":"−$")+Math.abs(x).toFixed(2))(A.closed.reduce((a,r)=>a+r.usd,0)/A.closed.length)} each`:"none yet"],["Open now",String(A.open.length)],...(extra||[])].map(([a,b])=>`<div class="card"><div class="mute">${a}</div><div class="big" style="font-size:20px">${b}</div></div>`).join("")}</div>`;
const shadowBox=R=>{const S=R.shadow||{},O=R.override||{};const cr=R.callRate,cs=R.callRateBySide||{};
 const rate=cr?`<div class="grid" style="margin-bottom:8px">${[["Grade A calls / day (7 days)",cr.A],["Grade B calls / day (7 days)",cr.B],["A calls: long / short",`${cs.long?.A??0} / ${cs.short?.A??0}`]].map(([a,b])=>`<div class="card"><div class="mute">${a}</div><div class="big" style="font-size:20px">${b}</div></div>`).join("")}</div>`:"";const sides=["long","short"].filter(n=>S[n]||O[n]);
 if(!sides.length)return rate+'<p class="mute">Every grade-A/B call on both sides is scored 48 hours later against what the price really did. The first results appear about two days after the brain is trained. After 25 calls, this live record can switch a side on or off by itself.</p>';
 return rate+`<div class="scroll"><table><tr><th>side</th><th>calls scored</th><th>hit +⟦TARGET⟧% first</th><th>predicted</th><th>break-even</th><th>avg result</th><th>waiting</th><th>live verdict</th></tr>${sides.map(n=>{const x=S[n]||{},o=O[n];
  return `<tr><td><b>${n}</b></td><td>${x.n??0}</td><td style="color:var(--${(x.hit??0)>=(x.be??1)?"good":"bad"});font-weight:650">${x.hit!=null?Math.round(x.hit*100)+"%":"–"}</td><td>${x.pred!=null?Math.round(x.pred*100)+"%":"–"}</td><td>${x.be!=null?Math.round(x.be*100)+"%":"–"}</td><td>${x.avg!=null?(x.avg>0?"+":"")+x.avg+"%":"–"}</td><td>${x.open??0}</td><td>${o?`<span class="tag ${o.live?"champion":"dead"}">${o.live?"switched ON":"switched OFF"}</span> <span class="mute" style="font-size:12px">${esc(o.why)}</span>`:'<span class="mute">needs 25 calls</span>'}</td></tr>`}).join("")}</table></div>
 ${(R.shadowRecent||[]).length?`<details style="margin-top:6px"><summary class="mute">Latest scored calls</summary><table>${R.shadowRecent.map(x=>`<tr><td>${when(x.t)}</td><td><b>${esc(x.coin)}</b> ${x.side}</td><td>grade ${x.grade} · ${Math.round(x.prob*100)}%</td><td class="mute">${x.px?`${fx(x.px)} · SL ${fx(x.px*(1-(x.side=="long"?1:-1)*x.stop))} · TP ${fx(x.px*(1+(x.side=="long"?1:-1)*0.02))}`:""}</td><td style="color:var(--${x.y?"good":"bad"})">${x.y?"reached +⟦TARGET⟧% first":"stop / no target"}</td><td>${x.ret>0?"+":""}${(x.ret*100).toFixed(2)}%</td></tr>`).join("")}</table></details>`:""}`};
const RG={"up-calm":"rising, calm","up-wild":"rising, wild","down-calm":"falling, calm","down-wild":"falling, wild"};
const adaptBox=R=>{const A=R.adapt||{},O=R.regimeOverride||{};const now=R.regimeNow;
 const head=`<p>Market regime now (from Bitcoin): <b>${esc(RG[now]||now||"unknown")}</b>. The referee re-shapes itself every hour from its live record: it raises or relaxes its bar when its odds prove too optimistic or too cautious, sizes up or down with its live edge (0.5x to 1.25x, never above plan), and switches each side on or off <i>separately for each market regime</i> once it has 15 independent market moves there (30 to switch it off). Margin per trade is capped at 20% of the account, easing to 10% as the account grows from 2x to 4x its start.</p>`;
 const rows=["long","short"].map(n=>{const a=A[n];const regs=Object.entries(O[n]||{}).map(([g,v])=>`<span class="fam ${v.live?"y":"n"}" title="${v.n} calls, hit ${Math.round(v.hit*100)}% vs ${Math.round(v.be*100)}%, avg ${v.avg}%">${esc(RG[g]||g)}: ${v.live?"on":"off"}</span>`).join("");
  return `<tr><td><b>${n}</b></td><td>${a?esc(a.why):'<span class="mute">needs 20 scored calls</span>'}</td><td>${regs||'<span class="mute">needs 15 market moves per regime (30 to switch off)</span>'}</td></tr>`}).join("");
 return head+`<div class="scroll"><table><tr><th>side</th><th>self-calibration and size</th><th>on/off by regime</th></tr>${rows}</table></div>`};
const monthly=list=>{const acc={};list.forEach(([name,A])=>{(A?.closed||[]).forEach(r=>{if(!r.exitT)return;const m=new Date(r.exitT*1000).toISOString().slice(0,7);const k=m+"|"+name;
  const o=acc[k]||(acc[k]={m,name,n:0,w:0,usd:0,first:null});o.n++;if(r.usd>0)o.w++;o.usd+=r.usd;if(o.first==null||r.exitT<o.first.exitT)o.first=r})});
 const rows=Object.values(acc).sort((a,b)=>b.m.localeCompare(a.m)||a.name.localeCompare(b.name));if(!rows.length)return'<p class="mute">The first month appears after the first closed trade.</p>';
 return `<div class="scroll"><table><tr><th>month</th><th>account</th><th>trades</th><th>won</th><th>result</th><th>month return</th></tr>${rows.map(o=>{const startEq=(o.first.after??0)-(o.first.usd??0),ret=startEq>0?o.usd/startEq*100:null;
  return `<tr><td>${o.m}</td><td>${esc(o.name)}</td><td>${o.n}</td><td>${o.w} (${Math.round(o.w/o.n*100)}%)</td><td style="color:var(--${o.usd>=0?"good":"bad"})">${o.usd>=0?"+":""}${usd(o.usd)}</td><td style="color:var(--${(ret??0)>=0?"good":"bad"});font-weight:650">${ret!=null?(ret>=0?"+":"")+ret.toFixed(1)+"%":"–"}</td></tr>`}).join("")}</table></div><p class="mute" style="font-size:12.5px">Goal for comparison: about +20% a month.</p>`};
// ── the referee ────────────────────────────────────────────────────
(()=>{const R=D.referee||{},A=R.acct,M=R.model;if(!A){$("rbox").innerHTML='<p class="mute">The referee starts on the next run.</p>';return}
 const ex=(n,s)=>s?`<div class="card"><div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><b style="font-size:16px">${n}</b>${s.live===false||s.off?'<span class="tag dead">watching only</span>':'<span class="tag champion">trading</span>'}<span style="margin-left:auto;font-weight:700;color:var(--${(s.exam?.monthly??0)>=0?"good":"bad"})">${s.exam?.monthly!=null?(s.exam.monthly>0?"+":"")+s.exam.monthly+"% / month":"–"}</span></div>
 ${s.live===false||s.off?`<div class="mute" style="font-size:12.5px;margin-top:4px">${esc(s.why||"no edge on the validation year")}</div>`:""}
 <div class="kv"><span>Exam trades</span><b>${s.exam?.trades??0}</b><span>Win rate</span><b>${s.exam?.win??"–"}%</b><span>Avg move per trade</span><b>${s.exam?.avg!=null?(s.exam.avg>0?"+":"")+s.exam.avg+"%":"–"}</b><span>Trades per month</span><b>${s.exam?.perMonth??"–"}</b><span>Normal hit rate</span><b>${Math.round((s.base||0)*100)}%</b><span>Safety margin</span><b>+${Math.round((s.margin||0)*100)} pts</b></div></div>`:"";
 const W=M?Object.entries(M.long?.weights||{}).map(([f,w])=>`${esc(f)} ${w>0?"+":""}${w}`).join(" · "):"";
 const look=R.look,lk=look&&look.rows?.length?`<div class="cands">${look.rows.map(x=>{const why=x.off?"side watching only":x.unfamiliar?"unfamiliar situation":x.grade?"Grade "+x.grade:x.prob<x.need?"odds too low":"not enough agreement";
  const sd=x.side=="LONG"?1:-1,lv=x.px&&x.stopPct?`price then ${fx(x.px)} · SL ${fx(x.px*(1-sd*x.stopPct))} (−${(x.stopPct*100).toFixed(1)}%) · TP ${fx(x.px*(1+sd*0.02))} (+⟦TARGET⟧%)`:"";
  return `<div class="cand ${x.grade&&!x.off?"go":""}" data-coin="${esc(x.coin)}" data-sd="${sd}" data-px="${x.px||""}" data-stop="${x.stopPct||""}" data-ok="${x.grade&&!x.off?1:0}" data-off="${x.off?1:0}"><div class="ch"><b>${esc(x.coin)}</b><span class="bdg ${sd>0?"L":"S"}">${sd>0?"Long":"Short"}</span>${x.grade&&!x.off?`<span class="tag champion">${why}</span>`:`<span class="mute" style="font-size:12.5px">${why}</span>`}<span class="odds">${Math.round(x.prob*100)}% <small>needs ${Math.round(x.need*100)}%</small></span></div>
  <div class="meter" style="margin:7px 0 2px"><i style="width:${Math.min(100,x.prob*100)}%"></i><u style="left:${Math.min(100,x.need*100)}%"></u></div>${lv?`<div class="lv">${lv}</div>`:""}<div class="cv" style="font-size:13px;font-weight:600;margin:3px 0 5px"></div>
  <div>${x.for.map(f=>`<span class="fam y">${esc(f)}</span>`).join("")}${x.against.map(f=>`<span class="fam n">${esc(f)}</span>`).join("")}</div></div>`}).join("")}</div>`:'<p class="mute">Appears after the next run with a trained model.</p>';
 $("rbox").innerHTML=kpis(A,"rbox",[["Brain",M?`<span style="font-size:13.5px;font-weight:500">Deep training weekly: last ${esc(M.trainedAt.slice(5,10))}, next ~${esc(new Date(new Date(M.trainedAt.replace(" ","T")+"Z").getTime()+7*864e5).toISOString().slice(5,10))}<br>Live learning: every hour</span>`:'<span style="font-size:14px" class="mute">not trained yet</span>']])+
 (A.paused?`<div class="card" style="border-color:var(--bad);margin-top:10px;color:var(--bad)"><b>Kill switch:</b> ${esc(A.paused)}</div>`:"")+exPanel(A,10,"rbox")+
 `<div class="card" style="margin-top:10px"><b>Its honest final exam</b> <span class="mute" style="font-size:13px">(the newest ⟦HOLDM⟧ months, which it never saw while learning; one trade a day, sized by risk, simple exits)</span>
  ${M?`<div class="exam">${ex("Long",M.long)}${ex("Short",M.short)}</div><div class="mute" style="font-size:12.5px;margin-top:6px">How much it trusts each kind of evidence (long side): ${W}. Retrained weekly on the newest data. ${esc(R.trainNote||"")}</div>`:`<p class="mute">${esc(R.trainNote||"The first training happens on the next run with enough time (about 10-20 minutes).")}</p>`}</div>
 <h3>What it sees right now ${look?`<span class="mute" style="font-weight:400;font-size:13px">(${look.scanned} coins scanned; prices as of ${when(look.t)}, <b>${Math.max(0,Math.round((Date.now()/1000-look.t)/60))} min ago</b>; each card is re-checked live against the current price, see the line under it; a real trade is filled at the live price when the decision is made, with stop and target set from that price)</span>`:""}</h3>${lk}
 <h3>Live scorecard: every A/B call, traded or not</h3>${shadowBox(R)}
 <h3>How it is adapting right now</h3>${adaptBox(R)}
`})();
// ── the $500 account ─────────────────────────────────────────────
const renderAcct=(A,box,isTeam)=>{if(!A){$(box).innerHTML='<p class="mute">The account starts on the next run.</p>';return}
 const ret=100*(A.equity/A.start-1);const C=A.closed;
 $(box).innerHTML=kpis(A,box)+`
 <div class="card" style="margin-top:10px">${isTeam?`<div class="mute">Team now: ${A.teamRules.length?A.teamRules.map(r=>`<div style="margin-top:4px"><b>Rule #${r.no}</b>: ${esc(r.text)}</div>`).join(""):"no team yet"}</div>
 <div class="mute" style="margin-top:6px;font-size:13px">Started ${esc(A.born)} UTC with $${A.start}. Each signal uses 5% of the account as margin at ${D.lev}x; when 2-3 team rules agree on the same trade, the position grows (up to 15%). Max 6 trades at once, profits compound. The team is re-picked every run.</div>`:
 `<div class="mute">Trading now: ${A.leaderNo?`<b>Rule #${A.leaderNo}</b>`:"no rule yet (waiting for a champion with 30+ trades after its exams)"}</div>${A.leaderText?`<div style="margin-top:4px">${esc(A.leaderText)}</div>`:""}
 <div class="mute" style="margin-top:6px;font-size:13px">Started ${esc(A.born)} UTC with $${A.start}. ${A.lev==1?"The whole account goes into one trade at a time, no leverage, profits compound.":`Each trade uses 10% of the account as margin at ${A.lev||D.lev}x leverage, max 3 trades at once, profits compound.`} The best rule is re-picked every run from the newest results, and only used for hours that come after it was picked.</div>`}</div>
 ${exPanel(A,A.lev||D.lev,box)}
 <details class="card" style="margin-top:10px"><summary>Rule changes: ${A.leaders.length}</summary><ul>${A.leaders.map(l=>`<li>${esc(l.at)} → <b>${isTeam?"":"Rule #"}${esc(l.rule)}</b>: ${esc(l.why)}<br><span class=mute>${esc(l.text)}</span></li>`).join("")||"<li class=mute>none</li>"}</ul></details>`};
(()=>{const R=D.referee||{},b=document.getElementById("v2box");if(!b)return;   // owner, Dec 9: Active Arbiter v2
 const e=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])),A2=R.adapt2||{},AU=R.recalAuc||{};
 const SQ=R.squeeze||{},fed=(SQ.fed||[]).map(t=>new Date(t*1000).toISOString().slice(5,16).replace("T"," ")+" UTC");
 const sqL=`<div style="margin-top:6px;font-size:13px"><b>Squeeze guard:</b> ${SQ.wave?`<b style="color:var(--bad)">${e(SQ.why)}</b>`:`quiet${SQ.liqx!=null?` (short liquidations ${SQ.liqx}x normal, ${Math.round((SQ.share||0)*100)}% shorts)`:""}`}${SQ.note?` · ${e(SQ.note)}`:""}${SQ.fundingMedian!=null?` · median funding ${SQ.fundingMedian}%${SQ.crowded?" (shorts crowded)":""}`:""} · <b>Fed window:</b> ${fed.length?`no new shorts in the 8 h before ${e(fed.join(", "))}`:"no Fed decision in the next 3 days"}${SQ.record&&SQ.record.waveAvg!=null?` · record (newest 30 days, re-tested monthly): shorts entered after a wave ${SQ.record.waveAvg}% (${SQ.record.inWave} calls, ${SQ.record.waveDays} days) vs ${SQ.record.othersAvg}% others`:""}</div>`;
 const side=n=>`<div><b>${n}s</b>: ${A2[n]?e(A2[n].why):"starts with the next run"}${A2[n]&&A2[n].warning?` · <b style="color:var(--warn)">warning: ${e(A2[n].warning)}</b>`:""}${AU[n]&&AU[n].auc30!=null?` · ranking power of the odds (last 30 days): <b>${AU[n].auc30}</b> (0.5 = higher odds do not mean more wins, 1.0 = perfect)`:""}</div>`;
 const AT=R.arbiterTests||{};const tl=AT.shape?`<div style="margin-top:6px;font-size:13px"><b>Weekly tests</b> (${e(AT.at||"")}, on the brain's unseen exam months): payoff shape - ${e(AT.shape.verdict||"")}; agreement rules - ${e((AT.gates||{}).verdict||"")}</div>`:(AT.why?`<div class="mute" style="margin-top:6px;font-size:13px">Weekly tests: ${e(AT.why)}</div>`:`<div class="mute" style="margin-top:6px;font-size:13px">Weekly tests (payoff shape, agreement rules) run after the next weekly retrain.</div>`);
 b.innerHTML=`<div class="card" style="margin-top:10px"><b>Active Arbiter v2</b> <span class="tag">live since Dec 9</span><div class="mute" style="font-size:13px;margin-top:4px">${e(R.v2Note||"")}</div><div style="margin-top:6px;font-size:13px">${side("short")}${side("long")}</div>${sqL}${tl}</div>`;})();
(()=>{const X=(D.referee||{}).real,b=document.getElementById("realbox");if(!b)return;   // owner, Dec 9: real Blitz copy
 const e=s=>String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])),u=x=>x==null?"–":"$"+Number(x).toFixed(2);
 if(!X||!X.mode){b.innerHTML=`<div class="card mute">${X&&X.error?"<b>Problem:</b> "+e(X.error):"Not connected yet: it starts once the BINANCE_REAL_KEY and BINANCE_REAL_SECRET secrets are added and the server knows the /real/fwd route."}</div>`;return}
 const pl=X.start!=null&&X.equity!=null?X.equity-X.start:null,P=Object.values(X.pos||{});
 const open=P.length?P.map(p=>`<div><b>${e(p.coin)} ${e(p.side)}</b> ${p.qty} at ${p.fill} (${p.lev}x, margin ${u(p.margin)}) · stop ${p.stop} · target ${p.target} <span class="mute">(${p.limOff?"take-profit trigger at the target; limit order off: "+e(p.limOff):"resting limit order at the target, maker fee; backup trigger just past it"})</span>${p.tEnd?` · time limit <b>${new Date(p.tEnd*1000).toISOString().slice(11,19)} UTC</b> <span class="mute">(${(p.timer||{}).armed?"your server closes it at that exact second":"GitHub closes it within minutes after: "+e((p.timer||{}).why||"the server has no Binance key yet")})</span>`:""}${p.paperClosed?' <span class="mute">· the paper copy already exited; the real orders on Binance close this one</span>':""}${p.error?` · <b style="color:var(--bad)">${e(p.error)}</b>`:""}</div>`).join(""):`<div class="mute">No open trade.</div>`;
 const cl=(X.closed||[]).slice(-10).reverse().map(c=>`<tr><td>${e(c.closedAt)}</td><td>${e(c.coin)} ${e(c.side)}</td><td>${c.fill??"–"}</td><td>${c.exit??"–"}</td><td>${e(String(c.how||"").replace(/ at None$/,""))}</td><td style="color:var(--${(c.usd||0)>=0?"good":"bad"})">${c.usd==null?"–":(c.usd>=0?"+":"")+u(c.usd).replace("$-","-$")}</td></tr>`).join("");
 const sk=Object.values(X.skipped||{}).slice(-5).reverse().map(k=>`<div class="mute" style="font-size:12.5px">${e(k.at)} ${e(k.coin)} ${e(k.side)}: not copied (${e(k.why)})</div>`).join("");
 b.innerHTML=`<div class="card" style="border-left:4px solid var(--${X.paused||X.error?"bad":"good"})"><div class="grid"><div><div class="mute">Account now</div><div class="big">${u(X.equity)}</div></div><div><div class="mute">Started with</div><div class="big">${u(X.start)}</div><div class="mute">${e(X.startedAt||"")}</div></div><div><div class="mute">Result</div><div class="big" style="color:var(--${(pl||0)>=0?"good":"bad"})">${pl==null?"–":(pl>=0?"+":"-")+"$"+Math.abs(pl).toFixed(2)}</div></div></div>
  ${X.waiting?`<div style="margin-top:8px"><b>Waiting:</b> ${e(X.waiting)}</div>`:""}${X.paused?`<div style="margin-top:8px"><b style="color:var(--bad)">Paused:</b> ${e(X.paused)}</div>`:""}${X.error?`<div style="margin-top:8px"><b style="color:var(--bad)">Problem (${e(X.errorAt||"")}):</b> ${e(X.error)}</div>`:""}${X.alarm?`<div style="margin-top:8px"><b style="color:var(--bad)">Alarm:</b> ${e(X.alarm)}</div>`:""}
  ${(X.unknown||[]).length?`<div class="mute" style="margin-top:6px">Positions Volvox did not open (left alone): ${e(X.unknown.join(", "))}</div>`:""}
  <h3 style="margin-top:10px">Open</h3>${open}${cl?`<h3 style="margin-top:10px">Closed</h3><table><tr><th>Closed (UTC)</th><th>Trade</th><th>Entry</th><th>Exit</th><th>How</th><th>Result (Binance)</th></tr>${cl}</table>`:""}${sk?`<h3 style="margin-top:10px">Not copied</h3>${sk}`:""}
  <div class="mute" style="font-size:12px;margin-top:6px">Checked ${e(X.at||"")}</div></div>`;})();
(()=>{const DA=D.referee&&D.referee.demoAcct,SY=D.referee&&D.referee.demoSync;if(!DA){$("box").innerHTML='<p class="mute">The demo account appears after the next run.</p>';return}
 const syn=SY?`<div class="card" style="margin-bottom:10px;border-left:4px solid var(--${SY.ok?"good":"bad"})"><b style="color:var(--${SY.ok?"good":"bad"})">${SY.ok?"✓ In sync with the Arbiter":"⚠ Out of sync"}</b> <span class="mute" style="font-size:13px">(${esc(SY.at)}) · Arbiter holds ${SY.arbiter.length?SY.arbiter.map(x=>esc(x[1].toLowerCase()+" "+x[0])).join(", "):"nothing"} · Binance holds ${SY.demo.length?SY.demo.map(x=>esc(x[1].toLowerCase()+" "+x[0])).join(", "):"nothing"}${SY.ok?"":" · the next 5-minute check corrects it"}</span></div>`:"";
 const gap=(DA.closed||[]).filter(r=>r.paperUsd!=null);const gapTxt=gap.length?`<p class="mute" style="font-size:13px">Real vs paper on ${gap.length} finished trade${gap.length==1?"":"s"}: Binance ${(x=>(x>=0?"+$":"−$")+Math.abs(x).toFixed(2))(gap.reduce((a,r)=>a+r.usd,0))}, Arbiter ${(x=>(x>=0?"+$":"−$")+Math.abs(x).toFixed(2))(gap.reduce((a,r)=>a+r.paperUsd,0))}.</p>`:"";
 $("box").innerHTML=syn+gapTxt+exPanel(DA,10,"box")})();
// live prices for open positions, straight from Binance in YOUR browser, every 5 seconds (display only; the books update hourly)
(()=>{const gc=()=>[...document.querySelectorAll(".pos")];     // looked up fresh each time: cards drawn later (new accounts, contestants) get live prices too
 const note=document.createElement("div");note.className="mute";note.style.fontSize="12px";note.textContent="Live prices: connecting to Binance…";
 const anchor=$("rbox")||$("box");anchor.parentNode.insertBefore(note,anchor);
 async function prices(){for(const url of["https://fapi.binance.com/fapi/v1/ticker/price","https://data-api.binance.vision/api/v3/ticker/price"]){
   try{const r=await fetch(url,{cache:"no-store"});if(!r.ok)continue;const j=await r.json();const m={};j.forEach(x=>m[x.symbol]=+x.price);return [m,url.includes("fapi")?"Binance futures":"Binance spot"]}catch(e){}}return [null,null]}
 const pick=(m,c)=>m[c+"USDT"]||(c.startsWith("1000")&&m[c.slice(4)+"USDT"]?m[c.slice(4)+"USDT"]*1000:null);
 const T0=(D.newest||0)*1000+36e5,ext={};          // each coin's high and low, minute by minute, since the hour the last run booked
 async function kl(){for(const c of [...new Set(gc().map(el=>el.dataset.coin))]){try{const r=await fetch(`https://fapi.binance.com/fapi/v1/klines?symbol=${c}USDT&interval=1m&limit=240`,{cache:"no-store"});if(!r.ok)continue;const j=(await r.json()).filter(k=>k[0]>=T0);if(j.length)ext[c]={hi:Math.max(...j.map(k=>+k[2])),lo:Math.min(...j.map(k=>+k[3]))}}catch(e){}}}
 kl();setInterval(kl,60000);
 async function tick(){const [m,src]=await prices();if(!m){note.textContent="Live prices unavailable right now (values below are from the last hourly run).";return}
  const tot={};gc().forEach(el=>{const px=pick(m,el.dataset.coin);if(!px)return;const q={sd:+el.dataset.sd,avg:+el.dataset.avg,notional:+el.dataset.notional,margin:+el.dataset.margin,tp:+el.dataset.tp||null,sl:+el.dataset.sl||null,lo:+el.dataset.lo||null,hi:+el.dataset.hi||null};
   const pn=pnlOf(q,px),roe=pn/q.margin*100,c=`var(--${pn>=0?"good":"bad"})`;tot[el.dataset.acct]=(tot[el.dataset.acct]||0)+pn;
   const u=el.querySelector(".upnl"),r=el.querySelector(".roe"),mk=el.querySelector(".mark"),dot=el.querySelector(".mk");
   u.textContent=(pn>=0?"+":"")+usd(pn);u.style.color=c;r.textContent=`ROE ${roe>=0?"+":""}${roe.toFixed(2)}%`;r.style.color=c;mk.textContent=fx(px);
   const f=railPos(q,px);if(dot&&f!=null)dot.style.left=(f*100).toFixed(1)+"%";
   const x=ext[el.dataset.coin]||{hi:px,lo:px},hi=Math.max(x.hi,px),lo=Math.min(x.lo,px);
   const hitT=q.tp&&el.dataset.half!="1"&&(q.sd>0?hi>=q.tp:lo<=q.tp),hitS=q.sl&&(q.sd>0?lo<=q.sl:hi>=q.sl);let b=el.querySelector(".livehit");
   if(hitT||hitS){if(!b){b=document.createElement("div");b.className="livehit";b.style.cssText="margin-top:6px;font-size:13px;font-weight:600";el.appendChild(b)}
    b.style.color=`var(--${hitS&&!hitT?"bad":"good"})`;b.textContent=hitS&&hitT?"Both the stop and the target were touched since the last hourly run; the run decides which came first.":hitT?(el.dataset.full=="1"?"✓ Target reached (seen live, minute by minute). The whole trade closes at this target (full exit) at the next run.":"✓ Target reached (seen live, minute by minute). Half is booked as profit at the next hourly run; the rest keeps running with its stop at break-even."):"✗ Stop reached (seen live). The trade is closed at the next hourly run."}else if(b)b.remove()});
  document.querySelectorAll(".xunr").forEach(v=>{const u=tot[v.dataset.acct];if(u==null)return;v.textContent=(u>=0?"+":"")+usd(u);v.style.color=`var(--${u>=0?"good":"bad"})`});
  const eqs={};document.querySelectorAll(".acctval").forEach(v=>{if(tot[v.dataset.acct]!=null){eqs[v.dataset.acct]=+v.dataset.cash+tot[v.dataset.acct];v.textContent=usd(eqs[v.dataset.acct])}});
  document.querySelectorAll(".acctret").forEach(v=>{const e=eqs[v.dataset.acct];if(e==null)return;const r=100*(e/+v.dataset.start-1);v.textContent=sgn(r);v.style.color=`var(--${r>=0?"good":"bad"})`});
  note.textContent=`Live prices from ${src}, updated ${new Date().toLocaleTimeString()} (every 5 s, in your browser). Trades are booked by the hourly run.`}
 tick();setInterval(tick,5000)})();

// is each candidate still worth entering? checked live in the browser: the price now, and every minute's high and low since the reading
(()=>{const look=(D.referee||{}).look;const cards=[...document.querySelectorAll(".cand[data-px]")].filter(el=>+el.dataset.px>0);if(!look||!cards.length)return;
 const T0=look.t*1000,ext={},fx=v=>v>=1000?v.toFixed(1):v>=10?v.toFixed(2):v>=1?v.toFixed(4):v.toPrecision(4);
 const sym=c=>c+"USDT";
 async function prices(){for(const url of["https://fapi.binance.com/fapi/v1/ticker/price","https://data-api.binance.vision/api/v3/ticker/price"]){try{const r=await fetch(url,{cache:"no-store"});if(!r.ok)continue;const j=await r.json();const m={};j.forEach(x=>m[x.symbol]=+x.price);return m}catch(e){}}return null}
 const pick=(m,c)=>m[sym(c)]||(c.startsWith("1000")&&m[c.slice(4)+"USDT"]?m[c.slice(4)+"USDT"]*1000:null);
 async function kl(){for(const c of [...new Set(cards.map(el=>el.dataset.coin))]){for(const base of["https://fapi.binance.com/fapi/v1/klines","https://data-api.binance.vision/api/v3/klines"]){try{const k=c.startsWith("1000")&&base.includes("data-api")?c.slice(4):c,mul=k==c?1:1000;
    const r=await fetch(`${base}?symbol=${k}USDT&interval=1m&startTime=${T0}&limit=1000`,{cache:"no-store"});if(!r.ok)continue;const j=await r.json();if(j.length){ext[c]={hi:Math.max(...j.map(q=>+q[2]))*mul,lo:Math.min(...j.map(q=>+q[3]))*mul};break}}catch(e){}}}}
 async function tick(){const m=await prices();if(!m)return;const age=Math.round((Date.now()-T0)/6e4);
  cards.forEach(el=>{const now=pick(m,el.dataset.coin);if(!now)return;const sd=+el.dataset.sd,px=+el.dataset.px,st=+el.dataset.stop,x=ext[el.dataset.coin]||{hi:now,lo:now};
   const hi=Math.max(x.hi,now),lo=Math.min(x.lo,now),fav=sd*(now/px-1),best=sd>0?hi/px-1:1-lo/px,worst=sd>0?1-lo/px:hi/px-1;let t,c,dead=false;
   if(best>=0.02){t=`✗ No longer valid: the +⟦TARGET⟧% target was already reached after this reading.`;c="bad";dead=true}
   else if(st&&worst>=st){t=`✗ No longer valid: the price went through the stop after this reading.`;c="bad";dead=true}
   else if(fav>=0.01){t=`⚠ Late: ${(fav*100).toFixed(1)}% of the 2% move has already happened. Entering now is chasing.`;c="warn"}
   else if(st&&fav<=-0.5*st){t=`⚠ Weaker: it has moved ${(-fav*100).toFixed(1)}% against the call, more than halfway to the stop.`;c="warn"}
   else if(fav<=-0.003){t=`✓ Still valid, at a better price: ${(-fav*100).toFixed(1)}% better than at the reading.`;c="good"}
   else{t=`✓ Still valid: the price is within ${(Math.abs(fav)*100).toFixed(1)}% of the reading.`;c="good"}
   if(!dead&&age>150){t=`⚠ Old reading (${age} min). `+t.replace(/^[✓⚠] /,"");c="warn"}
   const v=el.querySelector(".cv");v.style.color=`var(--${c})`;
   v.innerHTML=`${t}<div class="mute" style="font-weight:400;font-size:12.5px">Now ${fx(now)}${dead?"":` · entered now: SL ${fx(now*(1-sd*st))} · TP ${fx(now*(1+sd*0.02))}`}</div>`;
   el.style.opacity=dead?"0.5":"1";el.classList.toggle("go",!dead&&el.dataset.ok=="1"&&c!="warn");el.dataset.rank=(el.dataset.off=="1"?3:dead?2:c=="warn"?1:0)});
  // order: still-valid first, then late / weaker, then expired; inside each group the strongest evidence first (the order the Arbiter gave them)
  const box=cards[0].parentNode,ord=cards.map((el,i)=>[+(el.dataset.rank||0),i,el]).sort((a,b)=>a[0]-b[0]||a[1]-b[1]);
  if(ord.some((o,i)=>box.children[i]!==o[2]))ord.forEach(o=>box.appendChild(o[2]));
  let k=0;ord.forEach(o=>{let n=o[2].querySelector(".rk");if(!n){n=document.createElement("span");n.className="rk mute";n.style.cssText="font-size:12px;margin-right:6px";o[2].querySelector(".ch").prepend(n)}n.textContent=o[0]<2?"#"+(++k):""})}
 kl().then(tick);setInterval(kl,60000);setInterval(tick,5000)})();

// the demo copy, live: positions from the last sync, prices from Binance every 5 seconds
function demoLive(){const box=document.getElementById("demolive");if(!box)return;let P=[];try{P=JSON.parse(box.dataset.pos||"[]")}catch(e){}const W=+box.dataset.w||0;if(!P.length)return;
 const fx=v=>v>=1000?v.toFixed(1):v>=10?v.toFixed(2):v>=1?v.toFixed(4):v.toPrecision(4);
 async function go(){let m=null;for(const u of["https://fapi.binance.com/fapi/v1/ticker/price","https://data-api.binance.vision/api/v3/ticker/price"]){try{const r=await fetch(u,{cache:"no-store"});if(r.ok){m={};(await r.json()).forEach(x=>m[x.symbol]=+x.price);break}}catch(e){}}if(!m)return;
  let up=0;const rows=P.map(q=>{const px=m[q.sym]||(q.sym.startsWith("1000")?m[q.sym.slice(4)]*1000:null)||q.fill,pnl=q.sd*(px-q.fill)*q.size,mg=q.fill*q.size/(q.lev||1),liq=q.fill*(1-q.sd*(1/(q.lev||1)-0.005));up+=pnl;
   return `<div class="card" style="margin-top:6px;padding:10px 12px"><b>${q.coin}USDT</b> <span class="bdg" style="color:var(--${q.sd>0?"good":"bad"})">${q.sd>0?"Long":"Short"} ${q.lev}x</span> <span class="bdg">Isolated</span>${q.grade?` <span class="bdg">Grade ${q.grade}</span>`:""}
    <b style="float:right;color:var(--${pnl>=0?"good":"bad"})">${pnl>=0?"+":"−"}$${Math.abs(pnl).toFixed(2)} <span style="font-size:12px">(ROE ${(pnl/mg*100).toFixed(1)}%)</span></b>
    <div class="mute" style="font-size:13px;margin-top:4px">Size ${q.size} ${q.coin} · entry ${fx(q.fill)} · mark ${fx(px)} · margin $${mg.toFixed(2)} · liq ${fx(liq)} · SL ${q.stop?fx(+q.stop):"–"} · TP ${q.tp?fx(+q.tp):"–"}</div></div>`}).join("");
  box.querySelector(".dl-rows").innerHTML=rows;box.querySelector(".dl-eq").innerHTML=`${(W+up).toFixed(2)} USDT <span class="mute" style="font-weight:400">(${up>=0?"+":"−"}$${Math.abs(up).toFixed(2)} open)</span>`}
 go();setInterval(go,5000)}
// health warnings (only shown when something is wrong)
(()=>{const h=(Date.now()-builtMs)/36e5;const de=D.runs[0]?.dataEnd;const dd=de?(Date.now()-Date.parse(de.replace(" ","T")+"Z"))/36e5:0;
 $("health").innerHTML=h>4?`<div class="card" style="border-color:var(--bad);color:var(--bad);margin-top:12px"><b>⚠ The machine has not run for ${Math.round(h)} hours</b> (it should run every hour). Something may be stuck: tell Claude.</div>`:
 dd>72?`<div class="card" style="border-color:var(--warn);color:var(--warn);margin-top:12px"><b>⚠ Market data is ${Math.round(dd/24)} days old</b>: the data source may have changed. Tell Claude.</div>`:
 (D.runs[0]?.problems||[]).length?`<div class="card" style="border-color:var(--warn);margin-top:12px"><b style="color:var(--warn)">⚠ The last run finished, but ${D.runs[0].problems.length} part(s) had a problem</b> (the rest worked). If this stays for a day, tell Claude.<ul class="mute" style="font-size:13px">${D.runs[0].problems.map(p=>`<li>${esc(p)}</li>`).join("")}</ul></div>`:""})();



// light / dark / follow the device (remembered in this browser)
(()=>{const b=$("themebtn"),L={light:"☀︎ Light",dark:"☾ Dark","":"◐ Auto"},nx={"":"light",light:"dark",dark:""};
 const cur=()=>document.documentElement.dataset.theme||"";b.textContent=L[cur()];
 b.onclick=()=>{const t=nx[cur()];if(t)document.documentElement.dataset.theme=t;else delete document.documentElement.dataset.theme;try{t?localStorage.setItem("theme",t):localStorage.removeItem("theme")}catch(e){};b.textContent=L[t]}})();
// ── ARBITER: the trading judge (overview) ───────────────────────────
(()=>{const R=D.referee||{},A=R.acct,J=R.journal||[],S=(R.shadow||{}).short||{},sc=R.chalScores||{},ch=R.champ||{},L=(R.look||{}).rows||[];if(!A)return;
 const RG={"up-calm":"rising and calm","up-wild":"rising and wild","down-calm":"falling and calm","down-wild":"falling and wild"};
 const usd=x=>"$"+(x??0).toFixed(2),p=x=>x==null?"–":Math.round(x*100)+"%";
 const spark=(vals,col,fmt)=>{const v=vals.filter(x=>x!=null);if(v.length<2)return"";const W=260,H=44,a=Math.min(...v),b=Math.max(...v);return`<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:44px"><path d="${v.map((y,i)=>(i?"L":"M")+(i/(v.length-1)*W).toFixed(1)+","+(H-4-(y-a)/(b-a||1)*(H-8)).toFixed(1)).join("")}" fill="none" stroke="var(--${col})" stroke-width="2"/></svg>${fmt?`<div class="mute" style="display:flex;justify-content:space-between;font-size:11.5px;margin-top:-2px"><span>oldest ${fmt(v[0])}</span><span>low ${fmt(a)} · high ${fmt(b)}</span><span>now ${fmt(v[v.length-1])}</span></div>`:""}`};
 const best=L.filter(x=>!x.off)[0];
 const reasonOff=sd=>{const ov=((R.regimeOverride||{})[sd]||{})[R.regimeNow];if(ov&&ov.live===false)return `its live record in this market state is ${ov.n} calls, ${Math.round(ov.hit*100)}% right, and it needs ${Math.round(ov.be*100)}%`;const o=(R.override||{})[sd];if(o&&o.live===false)return o.why||"its live record";return (((R.model||{})[sd])||{}).why||"its exams"};
 const offRows=L.filter(x=>x.off);
 const waitWhy=(!A.open.length&&!best&&offRows.length)?`No trade open, on purpose. The best candidates (${offRows.slice(0,3).map(x=>x.side+" "+x.coin+" "+p(x.prob)).join(", ")}) score well, but ${offRows[0].side.toLowerCase()}s are switched off in a ${RG[R.regimeNow]||"this"} market: ${reasonOff(offRows[0].side.toLowerCase())}. They switch back on by themselves when that record recovers or the market changes.`:null;
 const now=A.open.length?`Holding ${A.open.map(o=>`<b>${o.side} ${o.coin}</b> (${o.unreal>=0?"+":""}${usd(o.unreal)})`).join(", ")}.`
  :best?`No trade open. Best candidate now: <b>${best.side} ${best.coin}</b> at ${p(best.prob)} odds; it needs ${p(best.need)} and at least two witnesses agreeing${best.grade?` (qualifies as Grade ${best.grade})`:", so it waits"}.`:waitWhy?waitWhy:"No trade open; scanning every hour.";
 const hist=ch.history||[];const stack=["the original Arbiter"];hist.forEach(h=>{if(h.undone){const i=stack.lastIndexOf(h.undone);if(i>0)stack.splice(i,1)}else if(h.promoted)stack.push(h.promoted)});const champName=stack[stack.length-1];
 const ev=[];hist.forEach(h=>{if(h.undone){const j=ev.map(e=>e.promoted).lastIndexOf(h.undone);const pr=j>=0?ev.splice(j,1)[0]:null;ev.push({undone:h.undone,at:h.at,from:pr&&pr.at})}else ev.push(h)});
 const promo=ev.slice(-3).reverse().map(h=>h.undone?`<div style="margin-top:4px">↩️ ${esc(h.at.slice(0,10))}: <b>${esc(h.undone)}</b> ${h.from?`was promoted on ${esc(h.from.slice(0,10))} and `:"was "}taken back out of charge (owner's decision: it races as a contestant and is judged on live results). The Arbiter is on ${stack.length>1?esc(champName):"its original plan"}.</div>`:`<div style="margin-top:4px">📈 ${esc(h.at.slice(0,10))}: <b>${esc(h.promoted)}</b> took over (${esc(h.what)}). ${h.owner?"You approved it (owner's decision). The version it replaced keeps racing as \"previous\", so you can switch back if it does worse.":"It beat the previous version on live candidates: more accurate odds, at least as many Grade A trades, at least as much profit."}</div>`).join("")||`<div class="mute">No promotions yet: an upgrade must first be clearly ahead over at least 40 separate market moves and 10 days.</div>`;
 const race=Object.entries(sc).filter(([n])=>n!="champion"&&(R.chal||{})[n]&&!R.chal[n].parked).map(([n,s])=>({n,s,prog:Math.min(1,(s.bets||0)/(n in (R.chal||{})&&(R.chal[n].kind=="policy")&&s.me&&s.me.trades!=null?15:40))})).sort((a,b)=>(b.s.better-a.s.better)||(b.prog-a.prog)).slice(0,4);
 const raceH=race.length?race.map(r=>`<div style="display:flex;align-items:center;gap:8px;margin-top:5px"><div style="width:150px;font-size:13px"><b>${esc(r.n)}</b></div><div style="flex:1;height:8px;background:var(--soft);border-radius:4px"><div style="width:${Math.round(r.prog*100)}%;height:8px;border-radius:4px;background:var(--${r.s.better?"good":"acc"})"></div></div><div style="width:120px;font-size:12.5px" class="mute">sample ${Math.round(r.prog*100)}% in · ${r.prog<0.25?"too early to tell":r.s.better?"ahead of the Arbiter so far":"behind the Arbiter so far"}</div></div>`).join("")
  :`<div class="mute">${Object.keys(R.chal||{}).length} upgrades are being scored; the race board fills in as candidates are scored (48 hours after they are seen).</div>`;
 const jl=J[J.length-1]||{},j0=J.length>7?J[J.length-8]:J[0]||{};
 const sharp=jl.calErr!=null?`Its odds are off by <b>${Math.round(jl.calErr*100)} points</b> on average${j0.calErr!=null&&J.length>1?` (${jl.calErr<=j0.calErr?"sharper":"less sharp"} than a week ago: ${Math.round(j0.calErr*100)})`:""}.`:"Its honesty score (predicted odds vs what really happened) appears once the first candidates are scored.";
 try{renderObs(R);demoLive()}catch(err){console.log(err)}
 try{const G0=((R.obs||{}).regime||{}).sides||{},K0=(R.obs||{}).risk||{},needs=[];
  if(K0.killed)needs.push("Kill switch tripped: "+esc(K0.killed.reason));
  if(R.demoSync&&R.demoSync.ok===false)needs.push("The Binance demo is out of sync with the Arbiter");
  {const iss=(k,n)=>`https://github.com/dukaelementsdotcom/autopilot/issues/new?title=${encodeURIComponent(k+": "+n)}&body=${encodeURIComponent("Owner decision from the dashboard. Press Submit; the 'owner decision' workflow records it and closes this issue. The next hourly run applies it.")}`,
    btn=(href,lab,col)=>`<a href="${href}" target="_blank" rel="noopener" style="display:inline-block;margin:6px 8px 0 0;padding:5px 14px;border-radius:8px;font-weight:650;text-decoration:none;color:#fff;background:var(--${col})">${lab}</a>`;
   Object.entries(R.labPending||{}).forEach(([n,p])=>needs.push(p.approved?`Blitz Lab arm <b>${esc(p.label||n)}</b>: you approved it (${esc(p.approved)}). Switching Blitz to it is done as a reviewed change in the next work session.`:`Blitz Lab arm <b>${esc(p.label||n)}</b> beats Blitz per trade (${p.perTrade>=0?"+":""}${p.perTrade}% vs ${p.blitzPerTrade>=0?"+":""}${p.blitzPerTrade}% on the margin, ${p.trades} vs ${p.blitzTrades} trades, since ${esc(p.since||"")}). Approve = it is proposed as Blitz's sizing and exit; the switch itself is a reviewed change, nothing changes by itself. <a href="https://github.com/dukaelementsdotcom/autopilot/issues/new?title=approve%3A%20lab%3A${encodeURIComponent(n)}&body=Owner%20decision" target="_blank">Approve</a> · <a href="https://github.com/dukaelementsdotcom/autopilot/issues/new?title=decline%3A%20lab%3A${encodeURIComponent(n)}&body=Owner%20decision" target="_blank">Decline</a>`));
   Object.entries(R.arbiterPending||{}).forEach(([k,p])=>needs.push(p.approved?`Active Arbiter test <b>${k=="shape"?"payoff shape":"agreement rules"}</b>: you approved it (${esc(p.approved)}). It is built in a reviewed change in the next work session.`:`Active Arbiter test <b>${k=="shape"?"payoff shape":"agreement rules"}</b>: ${esc(p.verdict||"")} (since ${esc(p.since||"")}). Approve = it is built into the Active Arbiter (reviewed change); nothing changes by itself.<br>${btn(iss("approve","arbiter:"+k),"Approve","good")}${btn(iss("decline","arbiter:"+k),"Decline","bad")}`));
   if(R.real&&R.real.paused)needs.push(`REAL account paused: ${esc(R.real.paused)}<br>${btn(iss("approve","real:resume"),"Resume","good")}`);
   if(R.real&&R.real.error)needs.push(`REAL account problem (${esc(R.real.errorAt||"")}): ${esc(R.real.error)}`);
   if(R.real&&R.real.alarm)needs.push(`REAL account alarm: ${esc(R.real.alarm)}`);
   Object.entries(R.aftershockPending||{}).forEach(([n,p])=>needs.push(p.approved?`After-shock idea <b>${esc(p.label||n)}</b> (${esc(p.side)} for ${p.hold} h): you approved it (${esc(p.approved)}). It is built as a contestant in a reviewed change in the next work session.`:`After-shock idea <b>${esc(p.label||n)}</b>: ${p.side=="fade"?"betting on the bounce":"betting on the move continuing"} for ${p.hold} h made ${p.unseen>=0?"+":""}${p.unseen}% a trade after costs on ${p.unseenN} past alarms it was never fitted on, and ${p.live>=0?"+":""}${p.live}% on ${p.liveN} alarms caught live (since ${esc(p.since||"")}). Approve = it is built as a contestant (a reviewed change); nothing trades by itself.<br>${btn(iss("approve","aftershock:"+n),"Approve","good")}${btn(iss("decline","aftershock:"+n),"Decline","bad")}`));
   Object.entries(R.promotionPending||{}).forEach(([n,p])=>needs.push(`Contestant <b>${esc(n)}</b> has earned promotion to Arbiter (since ${esc(p.since||"")}): ${esc(String(p.what||"").slice(0,120))}. Nothing changes until you decide.<br>${btn(iss("approve",n),"Approve","good")}${btn(iss("decline",n),"Decline","bad")}`));}
  {const mc=((D.healthSummary||{}).checks||[]).find(c=>c[0]=="saved memory size");if(mc&&mc[1]!="OK")needs.push("Saved memory is getting big ("+esc(String(mc[2]||"").slice(0,90))+"). GitHub refuses files over 100 MB: ask Claude to slim it down");}
  const watch=[];((D.runs||[])[0]||{}).problems&&D.runs[0].problems.forEach(x=>watch.push("Last run: "+esc(x)));
  const tile=(lab,val,sub,col)=>`<div class="card" style="padding:12px 14px;margin:0"><div class="mute" style="font-size:12.5px">${lab}</div><div style="font-size:19px;font-weight:700;margin-top:2px${col?`;color:var(--${col})`:""}">${val}</div><div class="mute" style="font-size:13px;margin-top:3px">${sub}</div></div>`;
  const sd=["short","long"].filter(k=>G0[k]).map(k=>{const on=G0[k].allowed&&!(waitWhy&&offRows.some(x=>x.side.toLowerCase()==k));return `${k}s <b style="color:var(--${on?"good":"bad"})">${on?"ON":"OFF"}</b>`}).join(" · ");
  const hold=A.open.length?A.open.map(o=>`${o.side} ${o.coin}`).join(", "):"No trade open";
  const holdSub=A.open.length?A.open.map(o=>`${o.unreal>=0?"+":"−"}${usd(Math.abs(o.unreal))} so far`).join(", "):(waitWhy?"waiting on purpose: see why below":best?`best candidate ${best.side} ${best.coin}, ${p(best.prob)} (needs ${p(best.need)})`:"scanning every hour");
  $("glance").innerHTML=`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px">`
   +tile("Paper account",usd(A.equity??A.cash),`${((A.equity??A.cash)/A.start*100-100).toFixed(1)}% since ${esc((A.born||"").slice(0,10))} · ${A.closed.length} closed trades`)
   +tile("Right now",esc(hold),holdSub)
   +tile("Market and sides",esc(RG[R.regimeNow]||"–"),sd||"–")
   +(needs.length?tile("Needs you",needs.length+" thing"+(needs.length>1?"s":""),needs.join("<br>"),"bad")
     :watch.length?tile("Worth a look","Nothing urgent",watch.join("<br>")+" (usually an outside data feed; it retries by itself)","warn")
     :tile("Needs you","Nothing","all parts running, no decision waiting","good"))
   +`</div>`}catch(err){console.log("glance",err)}
 $("arb").innerHTML=`<div class="card"><div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:6px"><div><span style="font-size:20px;font-weight:700">Arbiter</span> <span class="mute">· the trading judge</span></div><div class="mute" style="font-size:13px">Market: <b>${esc(RG[R.regimeNow]||"–")}</b></div></div>
 <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-top:10px">
  <div><div class="mute" style="font-size:13px">Paper account</div><div class="big">${usd(A.equity??A.cash)}</div><div class="mute" style="font-size:13px">${((A.equity??A.cash)/A.start*100-100).toFixed(1)}% since ${esc((A.born||"").slice(0,10))} · ${A.closed.length} closed trades${R.obs&&R.obs.arbiter&&R.obs.arbiter.expectancyUsd!=null?` · average ${R.obs.arbiter.expectancyUsd>=0?"+$":"−$"}${Math.abs(R.obs.arbiter.expectancyUsd).toFixed(2)} per trade · deepest drop ${R.obs.arbiter.maxDrawdownPct}%`:""}</div><div class="mute" style="font-size:12px">What it means: money the paper account holds now, and what one trade earns on average.</div>${spark(J.map(x=>x.equity),"good",usd)}</div>
  <div><div class="mute" style="font-size:13px">Live calls (shorts)</div><div class="big">${p(S.hit)}</div><div class="mute" style="font-size:13px">of its calls reached +⟦TARGET⟧% before the stop, vs ${p(S.pred)} predicted · ${S.n||0} calls scored${S.moves?` (${S.moves} separate market moves)`:""}</div>${spark(J.map(x=>x.hit),"acc",p)}</div>
  <div><div class="mute" style="font-size:13px">Version in charge</div><div style="font-size:17px;font-weight:650;margin-top:4px">${esc(champName)}</div><div class="mute" style="font-size:13px">${Object.keys(R.chal||{}).length} upgrades competing to replace it</div></div></div>
 <div style="margin-top:12px">${now}</div><div class="mute" style="margin-top:4px;font-size:14px">${sharp}</div>
 <div class="mute" style="margin-top:6px;font-size:14px">Compass trend reader (many views): <b>${esc(R.trend2Now||"–")}</b>${R.trendAcc&&R.trendAcc[(R.trend2Now||"").replace(" wild","")]?` · historically the next week averaged ${R.trendAcc[(R.trend2Now||"").replace(" wild","")]["7d"].avg}% for Bitcoin`:""}</div>${R.readerContest?`<div class="mute" style="margin-top:8px;font-size:13px"><b>Market-type contest</b> (each reader's up/down call, graded 48h later on what the average coin did):${Object.entries(R.readerContest).filter(([k])=>k!="note").map(([k,v])=>`<br>${esc(k)}: ${v.calls?`now <b>${v.now>0?"up":v.now<0?"down":"neutral"}</b> · right ${v.right}% · wrong way ${v.wrongWay}% · ${v.calls} calls`:"no graded calls yet"}`).join("")}</div>`:""}
 ${R.brief?`<h3 style="margin-top:14px">Market brief (Compass: the AI reads the newest headlines up to 8 times a day) · ${(()=>{const m=Math.round((Date.now()/1000-R.brief.t)/60);return m>480?`<span style="color:var(--warn)">written ${Math.round(m/60)} h ago: stale</span>`:(m<60?m+" min":Math.round(m/60)+" h")+" ago"})()}</h3><div style="font-size:14.5px">${esc(R.brief.brief)}</div><div class="mute" style="font-size:12.5px;margin-top:3px">Risk mood: <b>${["very fearful","fearful","neutral","confident","very confident"][(R.brief.risk||0)+2]}</b> · ${esc(new Date(R.brief.t*1000).toISOString().slice(0,16).replace("T"," "))} UTC${(R.brief.events||[]).length?" · watching: "+R.brief.events.slice(0,3).map(e=>esc(String(e.title).slice(0,70))).join("; "):""}</div>`:""}
 ${(typeof evUpcoming=="function"&&evUpcoming(R))||((R.upcoming||[]).filter(e=>{const d=new Date(String(e.when).slice(0,10));return isNaN(d)||d>=new Date(Date.now()-864e5)}).length?`<h3 style="margin-top:14px">Coming up</h3>${R.upcoming.filter(e=>{const d=new Date(String(e.when).slice(0,10));return isNaN(d)||d>=new Date(Date.now()-864e5)}).slice(0,6).map(e=>`<div class="mute" style="font-size:13px">${esc(e.when)} · ${esc(e.what)}</div>`).join("")}`:"")}
 <h3 style="margin-top:14px">Who is in charge, and why</h3>${promo}
 <h3>Closest challengers (bar = how much of the sample is in, not performance)</h3>${raceH}
 <div class="mute" style="font-size:12.5px;margin-top:10px">Updated every hour (this page refreshes itself). Details: <a href="#accounts" data-go="accounts" style="color:var(--acc)">Accounts → Upgrades under test</a>. The Drosophila research engine and its best-rule testing ground are summarised below.</div></div>`})();
// refresh by itself when a newer run is published
setInterval(()=>{fetch("summary.json?"+Date.now()).then(r=>r.json()).then(x=>{if(x.built&&x.built!==D.built)location.replace(location.pathname+"?b="+String(x.built).replace(/\W/g,"")+location.hash)}).catch(()=>{})},300000);

// ── the Active Arbiter and Blitz v2: open positions and closed trades, up front
(()=>{const F=(D.referee||{}).focus||{},PK=(D.referee||{}).parked||{};if(!$("focus"))return;
 const tt=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," ")+" UTC":"–",nm={"active":"Active Arbiter (no daily cap, 30% margin budget)","blitz":"Blitz v2 (graded entries, one at a time)","blitz-rotate":"Blitz v2 + rotation"};
 const openTable=()=>{const src=[["Cautious Arbiter",(D.referee||{}).acct],["Active Arbiter",F.active],["Blitz v2",F.blitz],["Blitz v2 + rotation",F["blitz-rotate"]],["Blitz smart exits",F["blitz-smart"]]];
  const seenT={};
  const rows=src.flatMap(([n,a])=>((a&&a.open)||[]).map(p=>{const q=posOf(p,10),pn=pnlOf(q,q.mark),tk=q.coin+"|"+q.sd+"|"+q.avg+"|"+q.margin;const dup=seenT[tk];seenT[tk]=n;if(dup)return `<tr class="mute"><td><b>${esc(n)}</b></td><td colspan="7">same trade as ${esc(dup)} (${esc(q.coin)} ${q.sd>0?"LONG":"SHORT"} at ${q.avg})</td></tr>`;return `<tr><td><b>${esc(n)}</b></td><td>${esc(q.coin)}</td><td>${q.sd>0?"LONG":"SHORT"}</td><td>${q.L}x</td><td>$${Number(q.margin).toFixed(2)}</td><td>${q.avg!=null?+Number(q.avg).toPrecision(6):"–"}</td><td>${q.mark!=null?+Number(q.mark).toPrecision(6):"–"}</td><td style="color:var(--${pn>=0?"good":"bad"})">${pn>=0?"+":""}${usd(pn)}</td></tr>`}));
  return `<div class="card" style="margin:10px 0"><h3 style="margin:0 0 6px">Every open trade, by account (${rows.length} in total)</h3>${rows.length?`<div class="scroll"><table style="font-size:12.5px"><tr><th>account</th><th>coin</th><th>side</th><th>leverage</th><th>margin</th><th>entry</th><th>mark</th><th>P/L</th></tr>${rows.join("")}</table></div>`:'<div class="mute">No open trades right now.</div>'}</div>`};
 function guide(){         // Dec 9 (owner: "so many accounts, some I am confused of"): one plain map of every account on this tab
  const R=D.referee||{},C=R.chal||{},race=Object.entries(C).filter(([n,c])=>!c.parked),pol=race.filter(([n,c])=>c.acct&&n!="blitz"),odds=race.filter(([n,c])=>!c.acct),park=Object.keys(R.retired||{}).filter(n=>!C[n]).length;
  const eq=a=>a&&a.equity!=null&&a.start?` · ${usd(a.equity)} (${a.equity>=a.start?"+":""}${((a.equity/a.start-1)*100).toFixed(1)}%)`:"";
  const row=(who,what,where)=>`<tr><td><b>${who}</b></td><td>${what}</td><td class="mute">${where}</td></tr>`;
  return `<div class="card" style="margin:10px 0"><h3 style="margin:0 0 6px">Which account is what</h3><div class="scroll"><table style="font-size:13px">
   <tr><th>account</th><th>what it is</th><th>where on this tab</th></tr>
   ${row("Arbiter"+eq(R.acct),"The champion. The only one that decides what Volvox trades. Paper money, started with $500.","“Live learning” below")}
   ${row("Binance demo","Real orders on Binance's demo exchange, a 1:1 copy of the Arbiter's trades. Shows what fills and fees really look like.","at the bottom")}
   ${row("Blitz v2"+eq((F.blitz)||{}),"Your own risk-management system: one graded trade at a time, bigger size. Runs next to the Arbiter, never replaces it.","shown in full below")}
   ${row(`Contestants with money (${pol.length})`,"Paper copies of the Arbiter with one change each (more trades, different sizing, a safety guard...). If one clearly beats the Arbiter, it asks for your Approve. "+pol.map(([n])=>esc(n)).join(", "),"“Upgrades under test”")}
   ${row(`Odds contestants (${odds.length})`,"No money and no trades: each offers the Arbiter different odds using one extra data source, and is scored on how close its odds come to what happened. "+odds.map(([n])=>esc(n)).join(", "),"“Upgrades under test”")}
   ${row(`Retired (${park})`,"Ideas that lost or added nothing. Their records are kept, not deleted.","“Retired or parked” and “Parked records”")}
  </table></div></div>`}
 $("focus").innerHTML=openTable()+guide()+`<div class="card" style="margin:10px 0"><h3 style="margin:0 0 6px">Shown in full: Blitz and the Active Arbiter (paper only)</h3>`+["blitz","active"].filter(k=>F[k]).map(k=>{const a=F[k];
  const mu=a.open.reduce((x,p)=>x+(p.margin||0),0),g=((a.equity/a.start-1)*100).toFixed(2);
  return `<div style="margin:12px 0;padding-top:8px;border-top:1px solid var(--line,#333)"><b>${nm[k]}</b> <span class="mute">· equity ${usd(a.equity)} (${g>=0?"+":""}${g}%) · ${a.open.length} open · margin in use ${usd(mu)} · ${a.closed.length} closed</span>`+
   (a.open.length?a.open.map(p=>posCard(p,10,"chal-"+k)).join(""):`<div class="mute" style="font-size:13px;margin:6px 0">No open position right now.</div>`)+
   (a.closed.length?`<table style="font-size:12.5px;margin-top:6px"><tr><th>coin</th><th>side</th><th>opened</th><th>closed</th><th>result</th><th>on margin</th><th>market state</th><th>how it ended</th></tr>${a.closed.map(x=>`<tr><td>${esc(x.coin)}</td><td>${esc(x.side)}</td><td>${tt(x.t)}</td><td>${tt(x.exitT)}</td><td style="color:var(--${x.usd>=0?"good":"bad"})">${usd(x.usd)}</td><td>${x.roe!=null?x.roe+"%":"–"}</td><td>${esc(x.regime||"–")}</td><td>${esc(x.how||"")}</td></tr>`).join("")}</table>`:"")+`</div>`}).join("")+
  (Object.keys(PK).length?`<details style="margin-top:8px"><summary class="mute">Parked records (kept, not deleted)</summary>${Object.entries(PK).map(([k,v])=>`<div class="mute" style="font-size:12.5px;margin-top:6px"><b>${esc(k)}</b>: parked ${esc(v.parkedAt)} · ended at ${usd(v.equity)} from ${usd(v.start)} · ${(v.closed||[]).length} trades${(()=>{const tr=(v.closed||[]).reduce((x,c)=>x+(c.usd||0),0),gap=(v.equity||0)-(v.start||0)-tr;return Math.abs(gap)>1?` (trades listed: ${usd(tr)}; ${usd(gap)} is carried over from an earlier restored record or open trades, not from these trades)`:""})()}</div>`).join("")}</details>`:"")+`</div>`})();
// ── upgrades under test + honest odds ───────────────────────────────
(()=>{const O=(D.referee||{}).chalOpen||{},ks=Object.keys(O);if(!ks.length||!$("chalpos"))return;          // contestants' open positions (shadow accounts), with each one's real exit plan
 $("chalpos").innerHTML=`<details class="card" style="margin-top:10px"><summary><b>Contestants' open positions</b> <span class="mute">(${ks.reduce((a,k)=>a+O[k].length,0)} in ${ks.length} shadow accounts; paper only)</span></summary>${ks.map(k=>`<div style="margin-top:10px"><div class="mute" style="font-size:12.5px"><b>${esc(k)}</b></div>${O[k].map(p=>posCard(p,10,"chal-"+k)).join("")}</div>`).join("")}</details>`})();
(()=>{const R=D.referee||{},C=R.chal||{},S=R.chalScores||{},rej=R.chalRejected||{},W=R.witnesses||{},ch=R.champ||{},f2=x=>x==null?"–":x;
 const retired=Object.entries(R.retired||{}).filter(([n])=>!(C[n]&&!C[n].parked)).map(([n,w])=>[n,{parked:w}]);
 const rows=Object.entries(C).filter(([n,c])=>!c.parked).map(([n,c])=>{const s=S[n]||{},me=s.me||{},cp=s.champion||{};
  const few=(s.bets||0)<10, ax=((D.referee||{}).focus||{})[n];
  const gr=ax&&ax.start?Number(((ax.equity/ax.start-1)*100).toFixed(2)):me.growth;                 // the same equity as this account's card above
  const score=c.kind==="policy"&&gr!=null?`return since start ${gr>=0?"+":""}${gr}% (champion ${cp.growth>=0?"+":""}${cp.growth}%) · ${me.trades} closed trade${me.trades==1?"":"s"}`
   :me.ll!=null&&!few?`odds error ${me.ll} (champion ${cp.ll}) · Grade A calls/day ${me.aPerDay} (champion ${cp.aPerDay}) · profit/day ${me.profitPerDay}% (champion ${cp.profitPerDay}%)`
   :me.ll!=null?`too few bets to compare yet (${s.bets||0} of 10)`:"collecting its first scored candidates";
  const age=c.born?Math.max(0,Math.round((Date.now()-Date.parse(c.born.replace(" ","T")+"Z"))/864e5)):null;
  const stt=(s.better&&s.ready?"<b style='color:var(--good)'>waiting for your approval</b> (see Needs you)":s.better?"<b style='color:var(--good)'>ahead</b> (goes to you for approval once it has enough evidence; nothing switches by itself)":esc(s.state||(!s.bets?"just started":"collecting")))+`<div class="mute" style="font-size:12px">${s.account?`${s.bets||0} of 20 trades`:`${s.bets||0} separate bets${s.lead!=null?` · lead ${s.lead>=0?"+":""}${s.lead} (needs +${s.zNeeded||3})`:""}`}${age!=null?` · ${age} day${age==1?"":"s"} old`:""}</div>`;
  return `<tr><td><b>${esc(n)}</b><div class="mute" style="font-size:12.5px">${esc(c.what)}</div></td><td style="font-size:13px">${score}</td><td style="font-size:13px">${stt}</td></tr>`}).join("");
 const hist=(ch.history||[]).slice(-5).reverse().map(h=>`<div class="mute" style="font-size:13px">${esc(h.at)} UTC: <b>${esc(h.promoted||"a rule (name not recorded)")}</b> promoted${h.owner?" by you":""} (${esc(h.what)})</div>`).join("");
 const rj=Object.entries(rej).map(([n,w])=>`<div class="mute" style="font-size:13px"><b>${esc(n)}</b>: ${esc(w)}</div>`).join("");
 const WM=((R.model||{}).long||{}).weights||{}, WE=Object.entries(W), stOf=w=>(w.state||"").toLowerCase();
 const inB=WE.filter(([n])=>n in WM), live=WE.filter(([n,w])=>!(n in WM)&&stOf(w).startsWith("challenger")), rec=WE.filter(([n,w])=>!(n in WM)&&stOf(w).startsWith("recording")), rest=WE.filter(([n,w])=>!(n in WM)&&!stOf(w).startsWith("challenger")&&!stOf(w).startsWith("recording"));
 const wl=(t,list)=>list.length?`<h3>${t} (${list.length})</h3>`+list.map(([n,w])=>`<div class="mute" style="font-size:13px"><b>${esc(n)}</b>: ${esc(w.state||"–")}</div>`).join(""):"";
 const wBlock=`<h3>Outside-data witnesses</h3><div class="mute" style="font-size:13px">Inside the Arbiter's brain now: ${inB.length?inB.map(([n])=>esc(n)).join(", "):"<b>none</b>. Trades use only the price and market families above."}</div>`+wl("Being scored live, not trading",live)+wl("Recording, not yet scored",rec)+wl("Not admitted",rest);
 const se=R.shapeExam||{};const sx=Object.entries(se).map(([n,v])=>`${n}s: ${f2(v.exam&&v.exam.monthly)}%/month (fixed +⟦TARGET⟧%: ${f2(v.fixedExam&&v.fixedExam.monthly)}%/month)`).join(" · ");
 $("chalbox").innerHTML=`<div class="card"><div class="mute" style="font-size:13px">Champion now: ${esc(Object.entries(ch.cfg||{}).filter(([k,v])=>v&&!(k=="shape"&&v=="fixed"||k=="pace"&&v=="daily1"||k=="risk"&&v=="plain"||k=="size"&&v=="fixed"||k=="odds"&&v=="weekly"||k=="shock"&&!v)).map(([k,v])=>k+": "+v).join(", ")||"the original referee")}. Independent bets so far: correlation between calls made together ${f2((R.chalStats||{}).icc)}.</div>
 <div style="overflow-x:auto"><table style="width:100%;margin-top:8px"><tr><th>Challenger</th><th>Live score (lower odds error is better)</th><th>Status</th></tr>${rows||"<tr><td colspan=3 class=mute>Starting.</td></tr>"}</table></div>
 ${wBlock}${hist?`<h3>Promotions</h3>${hist}`:""}${rj?`<h3>Not admitted yet</h3>${rj}`:""}${retired.length?`<details style="margin-top:8px"><summary><b>Retired or parked contestants (${retired.length})</b> <span class="mute">: no new trades; their records are kept, not deleted</span></summary>${retired.map(([n,c])=>`<div class="mute" style="font-size:13px;margin-top:4px"><b>${esc(n)}</b>: ${esc(c.parked)}</div>`).join("")}</details>`:""}${R.stateBar&&R.stateBar.exam?`<div class="mute" style="font-size:13px;margin-top:6px">Bar per trend state, final exam (newest months): ${R.stateBar.exam.perWeek} trades/week, ${R.stateBar.exam.win}% won, ${R.stateBar.exam.monthly}%/month, deepest drop ${R.stateBar.exam.maxDrop}% · today's single bar scored the same way: ${R.stateBar.todayExam?`${R.stateBar.todayExam.perWeek} trades/week, ${R.stateBar.todayExam.monthly}%/month`:"–"}. Plan: ${esc(Object.entries(R.stateBar.plan||{}).map(([k,v])=>k.replace("|"," in ")+" +"+Math.round(v*100)).join(", "))}</div>`:""}${sx?`<div class="mute" style="font-size:13px;margin-top:6px">Trade-shape backtest (newest months): ${esc(sx)}</div>`:""}
 ${R.crash?`<h3>Crash rehearsal (the current policy replayed through past shocks)</h3>${Object.entries(R.crash).map(([n,c])=>`<div class="mute" style="font-size:13px"><b>${esc(n)}</b>: ${c.trades?`${c.trades} trades, ${c.won} won, ${c.result>=0?"+":""}${c.result}%, worst trade ${c.worstTrade}%, deepest drop ${c.maxDrop}%`:"stayed out"}${c.inTraining?" (inside its training years: optimistic)":""}</div>`).join("")}`:""}
 ${R.attrib&&Object.keys(R.attrib).length?`<h3>Which witness misled most (scored candidates)</h3><div class="mute" style="font-size:13px">${Object.entries(R.attrib).sort((a,b)=>b[1]-a[1]).map(([f,v])=>`${esc(f)} ${v>0?"+":""}${v}`).join(" · ")} (above 0: pushed the odds the wrong way on average)</div>`:""}
 ${R.drift&&Object.values(R.drift).some(v=>(v.misleading||[]).length)?`<h3>Measurements pointing the wrong way right now</h3>${Object.entries(R.drift).filter(([n,v])=>(v.misleading||[]).length).map(([n,v])=>`<div class="mute" style="font-size:13px"><b>${esc(n)}s</b> (${v.n} scored): ${v.misleading.map(m=>`${esc(m.measurement)} (live ${m.live}, learned ${m.learned})`).join(" · ")}</div>`).join("")}`:""}
 ${R.ruleTrust&&Object.keys(R.ruleTrust).length?`<h3>Research rules by live record</h3>${Object.entries(R.ruleTrust).map(([no,rg])=>`<div class="mute" style="font-size:13px">Rule #${esc(no)}: ${Object.entries(rg).map(([g,v])=>`${esc(g)}: <b>${v.state}</b> (${Math.round(v.hit*100)}% vs ${Math.round(v.base*100)}% normal, ${v.n} calls${v.last30&&v.last30.n?`; last 30 days ${Math.round(v.last30.hit*100)}% on ${v.last30.n}`:""})`).join(" · ")}</div>`).join("")}`:""}${R.ruleLog&&R.ruleLog.length?`<h3>Recent rule state changes (why and when)</h3>${R.ruleLog.slice().reverse().map(e=>`<div class="mute" style="font-size:13px">${new Date(e.t*1000).toISOString().slice(0,16)} UTC · Rule #${esc(e.rule)} in ${esc(e.regime)}: ${esc(e.from)} → <b>${esc(e.to)}</b> (${Math.round(e.hit*100)}% vs ${Math.round(e.base*100)}% normal on ${e.n} calls${e.last30n?`; last 30 days ${Math.round(e.last30hit*100)}% on ${e.last30n}`:""})</div>`).join("")}`:""}</div>`;
 const K=R.calibration||{},B=K.bands||[],V=R.review||{},T=V.types||{};
 $("calbox").innerHTML=`<div class="card">${B.length?`<table style="width:100%"><tr><th>Referee said</th><th>Candidates</th><th>Actually won</th><th>Avg result</th></tr>${B.map(b=>`<tr><td>${b.band}</td><td>${b.n}</td><td><b style="color:var(--${Math.abs(b.hit-b.pred)<0.07?"good":"warn"})">${Math.round(b.hit*100)}%</b> <span class="mute">(said ${Math.round(b.pred*100)}%)</span></td><td>${b.avg>0?"+":""}${b.avg}%</td></tr>`).join("")}</table>`:`<p class="mute">Every scanned candidate is recorded with its odds and scored 48 hours later (${K.recorded||0} recorded so far). This table fills in as they are scored.</p>`}
 ${V.types?`<div class="mute" style="font-size:13px;margin-top:8px">How the misses went: ${Object.entries(T).map(([k,v])=>`${k} ${v}`).join(" · ")}. Just below the bar: ${V.nearMiss&&V.nearMiss.n?`${V.nearMiss.n} candidates, won ${Math.round(V.nearMiss.hit*100)}%, avg ${V.nearMiss.avg}%`:"–"}${V.cautionCosts?" · <b>caution is costing money</b>":""}.</div>`:""}</div>`})();
try{$("monthly").innerHTML=monthly([["Referee",D.referee?.acct],["Binance demo",D.referee?.demoAcct]])}catch(e){}
// how the referee decides (structured explainer, live numbers where available)
(()=>{const M=D.referee?.model||{},L=M.long||{},S=M.short||{},pts=x=>x!=null?"+"+Math.round(x*100)+" pts":"learned";
 const step=(t,d)=>`<div class="card"><b>${t}</b><p>${d}</p></div>`;
 const gl=(t,d)=>`<div class="card"><b>${t}</b><p>${d}</p></div>`;
 $("howref").innerHTML=`<p class="mute">Every hour it looks at the ~40 most liquid coins, both directions, and asks one question: <b>"will this reach +⟦TARGET⟧% before its stop?"</b></p>
 <h3 class="howh">The decision, step by step</h3>
 <div class="flow">${[
  step("Shape the trade","Target is always +⟦TARGET⟧%. The stop sits outside the coin's normal noise: 1.25× its usual daily move, kept between 1.5% and 4%."),
  step("Work out break-even","The win rate needed to not lose money with that shape: (stop + fees) ÷ (2% + stop). A 2% stop needs ~52%; a 3% stop ~62%."),
  step("Ask each kind of evidence","Positioning, flow, trend, volatility, leverage, real money, mood, invented measurements and similar past moments each give their own odds."),
  step("Combine them","A small combiner, trained on a separate year, decides how much to trust each kind. Result: the <b>odds</b> you see on the Accounts tab."),
  step("Raise the bar","<b>Needed = break-even + safety margin.</b> The margin is learned, not hand-set (now: long "+pts(L.margin)+", short "+pts(S.margin)+"), and moves with live results."),
  step("Grade and pick one","A, B or skip (below). It takes the first qualifying trade of the UTC day: at most one trade a day.")].join("")}</div>
 <h3 class="howh">What the grades mean</h3>
 <div class="grades">
  <div class="card" style="--gc:var(--good)"><h4>Grade A: full size</h4><ul><li>Odds ≥ needed</li><li>At least 2 kinds of evidence <b>for</b></li><li>At most 1 kind <b>against</b></li><li>Risk: a full loss costs ~4% of the account</li></ul></div>
  <div class="card" style="--gc:var(--acc)"><h4>Grade B: half size</h4><ul><li>Odds ≥ break-even + half the margin</li><li>At least 2 for, at most 2 against</li><li>Only after 18:00 UTC, if no A came that day</li><li>Risk: ~2% of the account</li></ul></div>
  <div class="card" style="--gc:var(--mute)"><h4>Skip</h4><ul><li>Odds too low, or not enough agreement</li><li>The side is "watching only"</li><li>Situation unlike anything in 6 years</li><li>Already traded today</li></ul></div></div>
 <p class="mute" style="font-size:13px">A kind of evidence counts <b>for</b> when its own odds are at least 3 points above normal, and <b>against</b> when at least 3 points below.</p>
 <h3 class="howh">Once a trade is open</h3>
 <div class="flow">${[
  step("Hard stop","Always set at entry. Isolated 10x: liquidation is ~9.5% away, far beyond the stop."),
  step("Half at +⟦TARGET⟧%","Half the position is closed at the target and the stop moves to break-even: the rest is risk-free."),
  step("Let the rest run","An exit model asks every hour: '+1% more before −1%?' It holds and trails while yes, and closes when the move fades."),
  step("One add-on","If the trade is up 1% and the evidence strongly says it continues, it adds once and moves the stop to the entry.")].join("")}</div>
 <h3 class="howh">How it keeps itself honest</h3>
 <div class="gl">${[
  gl("Three exams","Learns on the older years, tunes on the next year, then is graded once on the newest ⟦HOLDM⟧ months it never saw. A side that fails becomes <i>watching only</i>."),
  gl("Live scorecard","Every A/B call, traded or not, is scored 48 hours later against what the price really did."),
  gl("Self-calibration","If its calls hit less often than predicted, it raises its own bar; if more often, it relaxes a little. Size moves 0.5×–1.25× with the live edge."),
  gl("Regime switch","Market regime from Bitcoin: rising or falling × calm or wild. Each side is switched on or off separately per regime: 15 independent market moves to switch it on, 30 to switch it off."),
  gl("Kill switch","After 20 trades, if live hits fall far below what it predicted, it pauses itself until retrained."),
  gl("Weekly retraining","Retrains every week on the newest data, and whenever a new kind of evidence becomes available.")].join("")}</div>
 <details class="card" style="margin-top:10px"><summary>The kinds of evidence, in plain words</summary><div class="gl" style="margin-top:8px">${[
  gl("Positioning","How the crowd and the top traders are betting (long/short ratios, open interest)."),
  gl("Flow","Who is aggressively buying or selling right now (taker volume)."),
  gl("Trend","Where the price sits versus its recent ranges and averages."),
  gl("Volatility","How wild the coin is moving versus normal."),
  gl("Leverage","Futures vs spot price gap, and Hyperliquid's on-chain premium and funding: is leverage paying up?"),
  gl("Real money","Spot market's share of trading and spot buyers vs sellers: is the move backed by real buyers?"),
  gl("Mood","Bitcoin's move, Fear & Greed, Coinbase premium, options fear gauge, stablecoin inflows, time of day."),
  gl("Invented","Measurements the AI designed itself, kept only while they prove useful."),
  gl("Similar moments","The 50 most similar situations in 6 years: how often did they reach +⟦TARGET⟧% first?")].join("")}</div></details>`})();
try{$("roadmap").innerHTML=D.roadmap||'<p class="mute">Not available.</p>'}catch(e){}
// self-check panel + downloadable health report
(()=>{const H=D.healthSummary;if(!H)return;const col={OK:"good",WARN:"warn",FAIL:"bad"},n=H.checks.filter(c=>c[1]=="OK").length;
 $("hcheck").innerHTML=`<details class="card" style="margin-top:10px" ${H.overall!="OK"?"open":""}><summary><b style="color:var(--${col[H.overall]})">● Self-check: ${H.overall}</b> <span class="mute">${n}/${H.checks.length} checks OK at ${esc(H.at)} UTC</span>
  <a href="health.json" download="health-${esc(H.at.replace(/[ :]/g,"-"))}.json" style="float:right" onclick="event.stopPropagation()">⬇ Download health report</a></summary>
  <table style="margin-top:8px">${H.checks.map(c=>`<tr><td style="color:var(--${col[c[1]]});font-weight:650;width:60px">${c[1]}</td><td><b>${esc(c[0])}</b><div class="mute" style="font-size:12.5px">${esc(c[2])}</div></td></tr>`).join("")}</table>
  <p class="mute" style="font-size:12.5px">The health report holds the last ~4 days of runs (timing, memory, data freshness per coin, relay and AI answers, problems, accounts). After a night away, download it and send it to Claude to check.</p></details>`})();
// overseer: data promises and the automatic parts
(()=>{const O=D.overseer;if(!O||!O.promises)return;const ic={"in use":"✅","on track":"⏳","BROKEN":"❌","parked":"⏸"},br=O.promises.filter(p=>p.status=="BROKEN").length,pb=(O.parts||[]).filter(p=>!p.ok).length;
 $("oversee").innerHTML=`<details class="card" style="margin-top:10px" ${br||pb?"open":""}><summary><b style="color:var(--${br?"bad":pb?"warn":"good"})">● Overseer: ${br?br+" data promise(s) broken":pb?pb+" automatic part(s) need a look":"every data source is used when due; every automatic part ran"}</b> <span class="mute">${esc(O.at||"")} UTC${O.lastReport?` · daily report: ${esc(O.lastReport.at)}`:""}</span></summary>
  <p class="mute" style="font-size:12.5px">Every source of evidence says who uses it and from when; the overseer checks every hour that it really happens, repairs what it safely can, and sends a daily report (to Telegram if it is set up, otherwise as a GitHub issue that GitHub e-mails).</p>
  <table>${O.promises.map(p=>`<tr><td style="width:24px">${ic[p.status]||""}</td><td><b>${esc(p.source)}</b><div class="mute" style="font-size:12.5px">${esc(p.user)}: ${esc(p.detail)}</div></td></tr>`).join("")}</table>
  <table style="margin-top:8px">${(O.parts||[]).map(p=>`<tr><td style="width:24px">${p.ok?"✅":p.warn?"⚠️":"❌"}</td><td><b>${esc(p.check)}</b><div class="mute" style="font-size:12.5px">${esc(p.detail)}</div></td></tr>`).join("")}</table></details>`})();
// analyst
(()=>{const A=D.analyst;if(!A){$("analyst").innerHTML='<p class="mute">The analyst starts once there are at least 2 winning rules.</p>';return}
 $("analyst").innerHTML=`<div class="card"><div class="mute">Written ${esc(A.at)} UTC by ${esc(A.model)}</div>
 ${A.why?.length?"<h3 style='font-size:15px;margin:10px 0 4px'>Why the winners might win</h3><ul>"+A.why.map(w=>`<li><b>${esc(w.rule)}</b>: ${esc(w.reason)}</li>`).join("")+"</ul>":""}
 ${A.merges?.length?"<h3 style='font-size:15px;margin:10px 0 4px'>Merges it proposed (each is tested like any other idea)</h3><ul>"+A.merges.map(m=>`<li>${esc(m.why)}${m.valid?"":" <span class=mute>(could not be built, skipped)</span>"}</li>`).join("")+"</ul>":"<p class=mute>No merge made sense this time.</p>"}
 ${A.wild?.length?"<h3 style='font-size:15px;margin:10px 0 4px'>Wild ideas (gambling concepts, sentiment extremes)</h3><ul>"+A.wild.map(m=>`<li>${esc(m.why)}${m.valid?"":" <span class=mute>(could not be built, skipped)</span>"}</li>`).join("")+"</ul>":""}</div>`})();
(()=>{const B=D.blocks||[],R=D.blocksRetired||[];
 $("blocks").innerHTML=`<p class="mute">The AI writes new measurements as small formulas (it can't run code). The machine checks and computes each one, tests it in up to 40 standard ways, keeps the ones that produce good rules and retires the useless ones after 60 tests. Exits are invented the same way: take-profit, stop-loss, trailing stop and holding time are dials the machine sets itself.</p>
 <details class="card" open><summary>In use: <b>${B.length}</b></summary>${B.length?"<div class=scroll><table><tr><th>name</th><th>formula</th><th>why</th><th>tests</th><th>best result</th></tr>"+B.map(b=>`<tr><td>${esc(b.name||b.id)}</td><td><code>${esc(b.expr)}</code></td><td>${esc(b.why)}</td><td>${b.tests||0}</td><td>${esc(b.best||"-")}</td></tr>`).join("")+"</table></div>":'<p class="mute">None yet: the first ones are invented at the next run.</p>'}</details>
 <details class="card" style="margin-top:10px"><summary>Retired: ${R.length}</summary>${R.map(b=>`<div class="nums"><code>${esc(b.expr)}</code> · ${b.tests} tests · best: ${esc(b.best)}</div>`).join("")}</details>`})();
$("twins").innerHTML=(D.twins||[]).map(t=>`<div class="rule"><span class="tag">twin of #${t.of}</span> ${esc(t.text)}</div>`).join("")||'<p class="mute">None.</p>';
let F="all";const draw=()=>{const a=T.filter(r=>F=="all"||r.type==F).slice(0,200);
$("trades").innerHTML=a.length?"<tr><th>rule</th><th>coin</th><th>side</th><th>entered</th><th>entry</th><th>take-profit</th><th>stop-loss</th><th>exit</th><th>how it ended</th><th>move</th><th>$ at "+D.lev+"x</th><th></th></tr>"+a.map(r=>`<tr><td>#${String(r.no??"?").replace(/,/g,", #")}</td><td>${esc(r.coin)}</td><td>${r.side}</td><td>${when(r.t)}</td><td>${fmt(r.entry)}</td>${r.tp==null?`<td colspan=2 class=mute>none, exits on time</td>`:`<td>${fmt(r.tp)}</td><td>${fmt(r.sl)}</td>`}<td>${r.how=="open"?"now "+fmt(r.exitPx):fmt(r.exitPx)+"<br><span class=mute>"+when(r.exitT)+"</span>"}</td><td>${esc(r.how)}</td><td>${r.pct>0?"+":""}${r.pct}%</td><td>${money(r.usd)}</td><td><span class="tag ${r.type=="live"?"champion":r.type=="open"?"validated":""}">${r.type}</span></td></tr>`).join(""):'<tr><td class="mute">No trades yet. Trades appear here as soon as a rule becomes a champion.</td></tr>'};
$("filt").innerHTML=["all","live","open","exam"].map(f=>`<button data-f="${f}" style="margin-right:6px;padding:4px 10px;border-radius:99px;border:1px solid var(--line);background:var(--card);color:var(--ink);cursor:pointer">${f}</button>`).join("");
document.querySelectorAll("#filt button").forEach(b=>b.onclick=()=>{F=b.dataset.f;draw()});draw();
$("champs").innerHTML=(D.champions.length?lst(D.champions,6):'<p class="mute">None yet.</p>')+((D.pausedCost||[]).length?`<details style="margin-top:10px"><summary class="mute"><b>Paused by the realistic-cost check (${D.pausedCost.length})</b>: these champions lose money at today's measured trading costs, so they do not trade. They keep their seat and come back by themselves if they pass at the new costs.</summary>${lst(D.pausedCost)}</details>`:"");
$("val").innerHTML='<p class="mute"><b>Validated rules are not trading.</b> They passed the search and wait for the final exam and a free place among the 30 champions. Only champions nudge the Arbiter.</p>'+(D.validated.length?lst(D.validated):'<p class="mute">None yet.</p>');
$("near").innerHTML=lst(D.near)||'<p class="mute">None.</p>';
$("died").innerHTML=lst(D.died_live)||'<p class="mute">None.</p>';
$("lessons").innerHTML=D.lessons.length?"<ul>"+D.lessons.map(l=>`<li>${esc(l)}</li>`).join("")+"</ul>":'<p class="mute">The AI researcher writes lessons once a week (needs the GROQ_API_KEY secret).</p>';
$("fam").innerHTML="<tr><th>family</th><th>tests</th><th>best t</th><th>survivors</th></tr>"+D.families.map(f=>`<tr><td>${esc(f[0])}</td><td>${f[1]}</td><td>${f[2]}</td><td>${f[3]}</td></tr>`).join("");
$("runs").innerHTML="<tr><th>run (UTC)</th><th>tested</th><th>result</th><th>new validated</th><th>secs</th></tr>"+D.runs.map(r=>`<tr><td>${esc(r.at)}</td><td>${r.tested}</td><td>${esc(Object.entries(r.counts).map(([a,b])=>a+" "+b).join(", "))}</td><td>${r.validated}</td><td>${r.secs}</td></tr>`).join("");
// Idea board: strategy ideas waiting to be tested (rm/idea_board.json)
// Build board (Dec 10): generated from the live state (rm/board.py); nothing on it is typed by hand
(()=>{const B=D.board; if(!B) return; const set=(id,h)=>{const el=$(id); if(el) el.innerHTML=h};
  const money=v=>v==null?"–":"$"+(Math.abs(v)<100?v.toFixed(2):Math.round(v).toLocaleString());
  const pc=v=>v==null?"":`<b style="color:var(--${v>=0?"good":"bad"})">${v>=0?"+":""}${v.toFixed(1)}%</b>`;
  const ago=d=>d==null?"":d<1?"under a day":d.toFixed(d<10?1:0)+" days";
  set("bdHead",`Built ${esc(B.at)} from the live state, and from the handover file (last updated ${esc(B.handoverUpdated||"?")}). Nothing here is typed by hand, so it cannot go out of date.`);
  set("bdLive",`<h3 style="margin:4px 0 8px">Live now</h3><div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px">${(B.live||[]).map(a=>`<div class="card" style="${a.real?"border-left:4px solid var(--warn)":""}"><b>${esc(a.name)}</b><div class="mute" style="font-size:12.5px">${esc(a.note||"")}</div>
    <div style="font-size:20px;margin:6px 0">${money(a.equity)} ${pc(a.pct)}</div><div class="mute" style="font-size:12.5px">from ${money(a.start)} in ${ago(a.days)} · ${a.closed} closed, ${a.wins} won · ${a.open.length?"open: "+esc(a.open.join(", ")):"nothing open"}</div></div>`).join("")}</div>
    ${(()=>{const g=B.regrade; if(!g) return `<p class="mute" style="font-size:12.5px">Since Dec 10 a trade's entry hour is judged only on the minute prices after its fill.</p>`;
      const rows=Object.entries(g.accounts||{}).filter(([n,v])=>v.phantom||v.twoPart).sort((a,b)=>a[1].usd-b[1].usd);
      const nm=n=>n==="champion"?"Arbiter (main)":n==="blitz"?"Blitz":n==="active"?"Active Arbiter":n;
      return `<div class="card" style="margin-top:10px"><b>Re-grade of past records (Dec 10)</b> <span class="mute">${g.finished?"finished "+esc(g.finished):"in progress: "+(g.pending||0)+" trades left"}</span>
      <p class="mute" style="font-size:13px;margin:4px 0">Until Dec 10 a trade's entry hour was judged on the whole hour, including minutes before a live entry, so some stops and targets were booked that never happened. Every full exit (stop, or target with full exit) booked in its entry hour was checked against 1-minute prices after the fill; the ones that never happened were replayed (stop, target or time limit) and the account corrected. Two-part exits (half at the target, the rest later) could not be re-graded, because when the half was booked is not recorded; they are counted below. Trades already moved to the archive were not checked. Since Dec 10 the live code only uses prices after the fill.</p>
      ${rows.length?`<div class="scroll"><table><thead><tr><th>Account</th><th>Checked</th><th>Never happened</th><th>Two-part exits, not re-graded</th><th>Correction</th></tr></thead><tbody>${rows.map(([n,v])=>`<tr><td>${esc(nm(n))}</td><td>${v.checked}</td><td>${v.phantom}</td><td>${v.twoPart||0}</td><td><b style="color:var(--${v.usd>=0?"good":"bad"})">${v.usd>=0?"+":"−"}${money(Math.abs(v.usd))}</b></td></tr>`).join("")}</tbody></table></div>`:'<p class="mute">No corrections yet.</p>'}</div>`})()}`);
  const items=(a,empty)=>a&&a.length?`<ul style="padding-left:18px">${a.map(i=>`<li style="margin:6px 0;font-size:14px"><span class="mute">${esc(i.no)}.</span> ${esc(i.text)}</li>`).join("")}</ul>`:`<p class="mute">${empty}</p>`;
  // flow lab: starts testing by itself when its data is long enough, and paper-trades what passes (rm/flowlab.py)
  (()=>{const L=B.lab; if(!L){set("bdLab",`<h3>Flow lab</h3><p class="mute">Starts collecting at the next hourly run.</p>`);return}
    const src={read:"hourly readings, every coin the Arbiter scans (the bridge)",kl:"Binance candles + aggressive buying (12 coins)",book:"order book (own server)",liq:"liquidations (own server)",prem:"futures premium (own server)"};
    const rd=Object.entries(L.ready||{}).map(([k,v])=>`<tr><td>${esc(src[k]||k)}</td><td>${v.ready?'<b style="color:var(--good)">ready</b>':"collecting"}</td><td>${v.coins} coins ready, best ${v.days} complete days</td><td class="mute">${esc(v.need||"")}</td></tr>`).join("");
    const ts=Object.entries(L.tests||{}).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${v.passed?'<b style="color:var(--good)">passed</b>':esc(v.verdict||"")}</td><td>${v.test?(v.test.trades+" trades, "+(v.test.avgPct==null?"–":(v.test.avgPct>=0?"+":"")+v.test.avgPct+"%")+" each after costs"):""}</td></tr>`).join("");
    const rl=(L.rules||[]).map(r=>`<tr><td>${esc(r.family)}</td><td>${r.retired?"retired: "+esc(r.retired):"paper trading since "+esc(r.passedAt)}</td><td>$${(r.equity||0).toFixed(2)} from $${r.start}</td><td>${r.trades} trades, ${r.won} won${r.open.length?" · open: "+esc(r.open.join(", ")):""}</td></tr>`).join("");
    const br=L.bridge; const bridge=`<div class="card" style="margin:8px 0;border-left:4px solid var(--${L.racing?"good":"warn"})"><b>Path into the Arbiter</b>
      <p style="font-size:13px;margin:4px 0">Every flow reading is examined as a <b>confirmation of the Arbiter's own calls</b>: on the Arbiter's past scored calls, would skipping the ones the short-term flow pointed clearly against have done better on the same day? (Setting chosen on older days, judged once on unseen days.) A pass admits the contestant <b>flow-confirm</b> to the normal race; the race's promotion test and your Approve decide whether it becomes the Arbiter. A failed re-exam takes it out.</p>
      ${br?`<p class="mute" style="font-size:13px;margin:4px 0">Exam ${esc(br.at||"")}: ${esc(br.verdict||"")}${br.rule?` · reading: ${esc(br.rule.what)} (skip at ${br.rule.thr} against)`:""}${br.test?` · unseen days: ${br.test.kept} calls kept, ${br.test.skipped} skipped, ${br.test.gainPct>=0?"+":""}${br.test.gainPct}% per call`:""}</p>`:`<p class="mute">Exam not run yet.</p>`}
      <p style="font-size:13px;margin:4px 0">${L.racing?"<b>Racing now</b> (see Racing below).":"Not racing: "+esc(L.why||"")}</p></div>`;
    set("bdLab",`<h3>Flow lab (runs by itself)</h3><p class="mute" style="font-size:13px">Short-horizon trend and order-flow rules on 5-minute data. When a data source has 30 complete days for 8 coins, a battery of rules written down in advance is tested: the setting is chosen on the older two thirds of the days and judged once on the newest third, after costs. A rule that passes starts paper trading on the fast lane; one that loses over 40 trades retires itself. It never touches the real account. Last collected ${esc(L.collected||"–")}, last tested ${esc(L.testedAt||"not yet")}.</p>
      ${bridge}<div class="scroll"><table><thead><tr><th>Data</th><th>State</th><th>Length</th><th>Needed</th></tr></thead><tbody>${rd}</tbody></table></div>
      ${ts?`<div class="scroll"><table><thead><tr><th>Rule family</th><th>Verdict on unseen days</th><th>Unseen days</th></tr></thead><tbody>${ts}</tbody></table></div>`:""}
      ${rl?`<div class="scroll"><table><thead><tr><th>Promoted rule</th><th>State</th><th>Paper account</th><th>Trades</th></tr></thead><tbody>${rl}</tbody></table></div>`:""}`)})();
  set("bdWait",`<h3>Waiting for you (${(B.waiting||[]).length})</h3>${items(B.waiting,"Nothing is waiting for you.")}`);
  set("bdNext",`<h3>Next (approved, in priority order)</h3>${items(B.next,"Nothing queued.")}`);
  const st=r=>r.state==null?"starting":r.decision?esc(r.decision):r.bets!=null?`${esc(r.state)}: ${r.bets} separate market moves${r.lead!=null&&r.zNeeded?`, lead ${r.lead>=0?"+":""}${r.lead.toFixed(2)} of ${r.zNeeded.toFixed(2)} needed`:""}`:esc(r.state);
  set("bdRace",`<h3>Racing (${(B.racing||[]).length})</h3><p class="mute" style="font-size:13px">Each one is the Arbiter with one change, scored on the same live cases. It takes over only after a proven lead; one that falls clearly behind is retired.</p>
    <div class="scroll"><table><thead><tr><th>Contestant</th><th>Change</th><th>Running</th><th>Test so far</th><th>Paper account</th></tr></thead><tbody>${(B.racing||[]).map(r=>`<tr><td><b>${esc(r.name)}</b></td><td style="font-size:13px">${esc(r.what)}</td><td>${ago(r.days)}</td><td style="font-size:13px">${st(r)}</td><td>${r.equity!=null?money(r.equity)+" "+pc((r.equity/r.start-1)*100)+` <span class="mute">${r.trades} trade${r.trades==1?"":"s"}</span>`:'<span class="mute">odds only</span>'}</td></tr>`).join("")}</tbody></table></div>`);
  const ib=B.ideas; if(ib) set("ideaBoard",`<h3>Idea board</h3><p class="mute" style="font-size:13px">${esc(ib.note||"")} The status column is worked out from the contestants.</p><div class="scroll"><table><thead><tr><th>Idea</th><th>Needs</th><th>Status now</th><th>Rule</th></tr></thead><tbody>${(ib.ideas||[]).map(i=>`<tr><td><b>${esc(i.name)}</b></td><td class="mute">${esc(i.needs)}</td><td style="font-size:13px">${esc(i.status)}</td><td style="font-size:13px">${esc(i.rule)}</td></tr>`).join("")}</tbody></table></div>`);
  const R=B.retired||[]; const row=r=>`<tr><td><b>${esc(r.name)}</b></td><td>${esc((r.at||"").slice(0,10)||(r.rejected?"failed its test":""))}</td><td style="font-size:13px">${esc(r.why)}</td><td>${r.start&&r.equity!=null?pc((r.equity/r.start-1)*100)+` <span class="mute">${r.trades} trades</span>`:""}</td></tr>`;
  set("bdRet",`<details><summary><b>Retired (${R.length})</b>: parked or failed, newest first, with the reason</summary><div class="scroll"><table><thead><tr><th>Contestant</th><th>When</th><th>Why</th><th>Result</th></tr></thead><tbody>${R.map(row).join("")}</tbody></table></div></details>`);
})();

// Regime & Blitz renderer (redesigned Nov 28: every number says what it is and whether it has been tested)
(function(){
  const esc2 = s => String(s==null?"":s).replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
  const utc = t => t ? new Date(t*1000).toISOString().slice(5,16).replace("T"," ")+" UTC" : "–";
  const bt = D.regimeBacktest;
  const V = (bt && bt.versions) || {};
  const corr = k => (V[k] && V[k].vsBTCnext24h) || null;
  const band = (bt && bt.versions && V.ic_weighted && V.ic_weighted.vsBTCnext24h) ? V.ic_weighted.vsBTCnext24h["ci95Daily(+-)"] : null;
  const cp = $("climatePanel");

  if(cp){
    const CLm = D.climate;
    if(!CLm || !CLm.horizons){ cp.innerHTML = `<div class="card mute">${esc2((CLm&&(CLm.why||CLm.status))||"The first fit runs within the next hourly runs (it needs about a minute).")}</div>`; }
    else {
      const pc = x => x==null ? "–" : Math.round(x*100)+"%";
      const nm = {model:"climate model", climatology:"how often each outcome happened", trend_7d:"7-day trend rule", btc_50d:"BTC above its 50-day average"};
      const tr = o => o&&o.trade&&o.trade.avgPct!=null ? `${o.trade.avgPct>=0?"+":""}${o.trade.avgPct}% a trade (${o.trade.trades} trades)` : "–";
      const fc = (CLm.now||{}).market||{};
      const today = `<div class="grid" style="margin-top:10px">${["1d","3d","7d"].map(h=>{const f=fc[h];const v=((CLm.horizons[h]||{}).market||{}).verdict;
        return `<div class="card"><div class="mute" style="display:flex;justify-content:space-between;gap:6px"><span>Next ${h.replace("d"," day")}${h=="1d"?"":"s"}, whole market</span><span class="tag ${v=="proven"?"champion":"dead"}">${esc2(v||"–")}</span></div>
        ${f?`<div class="nums" style="margin-top:4px">up <b>${pc(f.up)}</b> · sideways <b>${pc(f.side)}</b> · down <b>${pc(f.down)}</b>${f.wild!=null?` · wild <b>${pc(f.wild)}</b>`:""}</div>`:`<div class="mute">no forecast yet</div>`}</div>`}).join("")}</div>`;
      const rows = ["1d","3d","7d"].filter(h=>CLm.horizons[h]).map(h=>{const v=CLm.horizons[h],M=v.market||{},W=v.marketWild||{},Cc=v.coin||{};
        const lines = M.model ? ["model","climatology","trend_7d","btc_50d"].filter(k=>M[k]).map(k=>`<tr><td>${esc2(nm[k]||k)}</td><td>${M[k].ll}</td><td>${pc(M[k].hit)}</td><td>${tr(M[k])}</td></tr>`).join("") : "";
        return `<div class="card" style="margin-top:10px"><b>Next ${esc2(h)}</b> <span class="tag ${M.verdict=="proven"?"champion":"dead"}">${esc2(M.verdict||"–")}</span>
          <div class="mute" style="font-size:13px;margin-top:3px">${esc2(M.why||"")} · ${M.days||0} unseen days scored${v.oosFrom?` since ${esc2(v.oosFrom)}`:""}${M.slicesWon!=null?` · better in ${M.slicesWon} of 4 time slices`:""}</div>
          ${lines?`<div class="scroll"><table style="font-size:13px;margin-top:6px"><tr><th>forecaster (unseen days)</th><th>error ${TIP("log loss","How surprised the forecaster was by what really happened. Lower is better.")}</th><th>right</th><th>trading test after costs</th></tr>${lines}</table></div>`:""}
          <div class="mute" style="font-size:12.5px;margin-top:4px">Per coin: ${esc2(Cc.verdict||"–")}${Cc.model?` (error ${Cc.model.ll} vs ${Cc.climatology?Cc.climatology.ll:"–"})`:""} · Calm or wild: ${esc2(W.verdict||"–")}${W.model?` (error ${W.model.ll} vs ${W.persistence?W.persistence.ll:"–"} for "same as the last 7 days")`:""}</div></div>`}).join("");
      const coins = Object.entries((CLm.now||{}).coins||{}).map(([c,v])=>{const f=v["3d"]||{};return `<span class="tag" style="margin:2px">${esc2(c)} ${f.up!=null?`↑${pc(f.up)} ↓${pc(f.down)}`:""}</span>`}).join("");
      const side = CLm.side ? `<div class="mute" style="font-size:13px;margin-top:6px">Climate-side contestant today: longs <b>${CLm.side.long?"allowed":"off"}</b>, shorts <b>${CLm.side.short?"allowed":"off"}</b> (3-day lean ${CLm.side.edge>=0?"+":""}${Math.round(CLm.side.edge*100)} points).</div>` : `<div class="mute" style="font-size:13px;margin-top:6px">Climate-side contestant: trades exactly like the Arbiter until the 3-day forecast is proven.</div>`;
      cp.innerHTML = `<div class="card" style="border-left:4px solid var(--${CLm.fed?"good":"warn"})"><b>${esc2(CLm.status||"")}</b><div class="mute" style="font-size:12.5px;margin-top:3px">Last fit ${esc2(CLm.fitAt||"–")} UTC (${CLm.secs??"–"} s). Refit every 30 days of history and judged only on the days after each refit; one sample a day. Trading costs ${CLm.feePct??"–"}% per round trip. A forecast feeds the Arbiter only after it is proven in two refits in a row.</div>${side}</div>`
        + today + rows + EVtab((D.referee||{}).events) + (coins?`<div class="card" style="margin-top:10px"><b>Next 3 days, coins with the strongest lean</b><div style="margin-top:6px">${coins}</div></div>`:"");
    }
  }
  const ASH = A => {     // Dec 9, step 3: what each kind of alarm usually leads to
    if(!A || !A.rows) return "";
    const pc = x => x==null?"–":(x>=0?"+":"")+x+"%";
    const rows = Object.entries(A.rows).map(([k,r])=>{const f=(A.forward||{})[k];
      return `<tr><td>${esc2(r.label)}</td><td>${r.hold} h</td><td>${r.n} (${r.nOld} older / ${r.nNew} newer)</td><td>${r.side?(r.side=="fade"?"bet on the bounce":"bet on it continuing"):"–"}</td><td>${pc(r.netOld)}</td><td>${pc(r.netNew)}</td><td>${r.proven?`<b style="color:var(--good)">${esc2(r.verdict)}</b>${f?` · live record: ${f.trades} trades${f.netPerTrade!=null?`, ${pc(f.netPerTrade)} each`:""}`:""}`:esc2(r.verdict)}</td></tr>`;}).join("");
    return `<h3 style="margin-top:12px">After-shock study: bounce or continuation? <span class="tag dead">learning only</span></h3>
      <div class="mute" style="font-size:12.5px">Each situation's side is picked on alarms before ${A.split?new Date(A.split*1000).toISOString().slice(0,10):"the middle"} and then graded on the later alarms it never saw, after ${A.cost}% costs a trade, with a correction for testing ${A.tests} ideas at once. ${A.proven?`<b>${A.proven} proven</b>: each now keeps a record on alarms caught live; with 10 live trades on 8 days and a profit it comes to you under "Needs you".`:"None is proven yet, so nothing is traded on shocks. A situation is graded again every hour as alarms arrive."}</div>
      <table><tr><th>Situation</th><th>Hold</th><th>Alarms</th><th>Side (picked on the older half)</th><th>Older half, a trade</th><th>Newer half (unseen), a trade</th><th>Verdict</th></tr>${rows}</table>`;
  };
  const sp = $("shockPanel");
  if(sp){
    const SH = D.shocks;
    if(!SH || !SH.now){ sp.innerHTML = `<div class="card mute">${esc2((SH&&SH.status)||"The shock alarm starts with the next hourly run.")}</div>`; }
    else {
      const LV = ["quiet","watch","alarm","severe"], col = ["good","warn","bad","bad"], N = SH.names||{};
      const ws = Object.entries(SH.now.witnesses||{}).map(([k,w])=>{const b=(SH.bars||{})[k]||{};
        return `<span class="tag" style="margin:2px">${esc2(N[k]||k)}: ${w.score==null?"no data yet":`${w.score}${k=="stable"?" bp":""}`}${b.alarm!=null?` (alarm at ${b.alarm})`:" (learning its normal)"} · <b>${LV[w.level]}</b></span>`;}).join("");
      const st = SH.study||{}, sv = Object.entries(st).filter(([k,v])=>v.n||k=="all").map(([k,v])=>`<tr><td>${esc2(k=="all"?"all alarms":(N[k]||k))}</td><td>${v.n} (${v.days} days, ${v.live||0} caught live)</td><td>${v.cont4!=null?(v.cont4>=0?"+":"")+v.cont4+"%":"–"}</td><td>${v.cont24!=null?(v.cont24>=0?"+":"")+v.cont24+"%":"–"}</td><td>${v.bounce24!=null?Math.round(v.bounce24*100)+"%":"–"}</td><td>${esc2(v.verdict||"")}</td></tr>`).join("");
      const rec = (SH.recent||[]).map(e=>`<tr><td>${new Date(e.h*1000).toISOString().slice(5,16).replace("T"," ")}</td><td>${LV[e.level]||e.level}</td><td>${esc2((e.kinds||"").split(",").map(k=>N[k]||k).join(" + "))}</td><td>${e.dir>0?"up":e.dir<0?"down":"–"}</td><td>${e.cont24!=null?(e.cont24>=0?"+":"")+(e.cont24*100).toFixed(2)+"%":"waiting"}</td><td>${e.live?"live":"found in history"}</td></tr>`).join("");
      sp.innerHTML = `<div class="card" style="border-left:4px solid var(--${col[SH.now.level]})"><b>Now: ${LV[SH.now.level]}</b> <span class="tag dead">learning only</span>
        <div class="mute" style="font-size:13px;margin-top:4px">${esc2(SH.status)}. Last 72 hours: ${(SH.last72||[]).filter(x=>x>=2).length} alarm hours.</div>
        <div style="margin-top:8px">${ws}</div>
        <h3 style="margin-top:12px">What followed past alarms (+ = the move kept going, so exiting a trade it hit would have saved money; − = it bounced)</h3>
        <table><tr><th>Alarm</th><th>Episodes</th><th>after 4 h</th><th>after 24 h</th><th>bounced</th><th>Verdict</th></tr>${sv}</table>
        ${ASH(D.aftershock)}
        ${rec?`<h3 style="margin-top:12px">Latest alarms</h3><table><tr><th>Hour (UTC)</th><th>Level</th><th>What fired</th><th>Shock</th><th>24 h later</th><th></th></tr>${rec}</table>`:""}</div>`;
    }
  }
  const rp = $("regimePanel");
  if(rp){
    const rv = D.regimeVotes;
    const head = `<div class="card" style="border-left:4px solid var(--warn)">
      <b>Unvalidated. Shown for transparency, not used to size or gate trades.</b>
      <div class="nums" style="margin-top:4px">${bt
        ? `Backtest ${esc2(bt.from)} to ${esc2(bt.to)} (${Number(bt.hours).toLocaleString()} hours). Correlation of the composite with BTC's next 24h move: <b>${corr("ic_weighted")?corr("ic_weighted").spearmanDaily:"–"}</b>, noise band ±${band!=null?band:"–"}, so it is indistinguishable from zero. A plain "BTC above its 50-day average" rule scored ${corr("btc_50d")?corr("btc_50d").spearmanDaily:"–"} over the same days.`
        : "Backtest not published yet."}</div></div>`;
    if(!rv){
      rp.innerHTML = head + `<div class="card mute" style="margin-top:10px">Waiting for the first regime vote run...</div>`;
    } else {
      const tile = (label, pct, key, note) => {
        const bk = corr(key);
        return `<div class="card"><div class="mute" style="display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap"><span>${label}</span><span class="tag dead">unvalidated</span></div>
          <div class="big">${pct==null?"–":pct+"%"}</div>
          <div class="nums">${note}${bk?` · backtest corr ${bk.spearmanDaily}`:""}</div></div>`;
      };
      const tiles = `<div class="grid" style="margin-top:10px">
        ${tile("Composite (macro 45% + micro 55%)", rv.composite_bull_pct, "ic_weighted", "Bullish share of the weighted vote. 50% is neutral.")}
        ${tile("Macro half", rv.macro_bull_pct, "ic_weighted_macroOnly", "Liquidity, FX, rates, equities, sectors.")}
        ${tile("Micro half", rv.micro_bull_pct, "ic_weighted_microOnly", "Orderbook, CVD, OI, whales, liquidations.")}</div>`;
      const allF = rv.factors||[];
      const mainF = allF.filter(f => (f.weight_pct||0) >= 0.1), zeroF = allF.filter(f => (f.weight_pct||0) < 0.1);
      const SL = {SURGING:"weight up", DECAYING:"weight down", ACTIVE:"steady"};
      const rowOf = f => {
        const v = Number(f.vote)||0, w = Math.min(50, Math.abs(v)*50);
        const bar = `<div style="position:relative;height:10px;background:var(--line,#eee);border-radius:5px;min-width:120px">
          <div style="position:absolute;top:0;bottom:0;left:50%;width:1px;background:var(--mute,#999)"></div>
          <div style="position:absolute;top:0;bottom:0;${v>=0?"left":"right"}:50%;width:${w}%;background:${v>=0?"var(--good)":"var(--bad)"};border-radius:5px"></div></div>
          <div class="mute" style="font-size:12px">${v>0?"+":""}${v.toFixed(2)}</div>`;
        const ic = f.ic==null ? "–" : Number(f.ic).toFixed(2);
        const stateTitle = {SURGING:"its share of the vote rose more than 0.25 points in 24h","DECAYING":"its share of the vote fell more than 0.25 points in 24h",ACTIVE:"its share barely moved"}[f.status]||"";
        return `<tr><td><b>${esc2(f.name)}</b> <span class="mute">(${esc2(f.cluster)})</span></td><td><span class="tag">${esc2(String(f.category||"").toUpperCase())}</span></td><td>${bar}</td><td><b>${f.weight_pct}%</b></td><td>${f.delta_24h>0?"+":""}${f.delta_24h}%</td><td title="30-day correlation with the next 24h BTC return. In-sample: it is measured on the same recent window that sets the weight.">${ic}</td><td title="${esc2(stateTitle)}">${esc2(SL[f.status]||f.status)}</td></tr>`;
      };
      const rows = mainF.map(rowOf).join("");
      const zrows = zeroF.map(rowOf).join("");
      rp.innerHTML = head + tiles + `
        <details class="card" open style="margin-top:10px">
          <summary><b>${mainF.length} factors carry weight, largest first</b></summary>
          <p class="mute" style="font-size:13px;margin:8px 0">Vote: −1 bearish to +1 bullish. Weight: share of the composite. IC: 30-day correlation with the next 24h BTC return, measured in-sample. SURGING / DECAYING only say the weight share moved in 24h; they do not say the factor works.</p>
          <div class="scroll"><table><thead><tr><th>Factor</th><th>Tier</th><th>Vote</th><th>Weight</th><th>24h Δ weight</th><th>IC</th><th>Status</th></tr></thead><tbody>${rows}</tbody></table></div>
          ${zeroF.length ? `<details style="margin-top:8px"><summary class="mute">${zeroF.length} factors with weight under 0.1% (effectively off)</summary><div class="scroll"><table><tbody>${zrows}</tbody></table></div></details>` : ""}
        </details>`;
    }
  }
  const bp = $("blitzPanel");
  const bl = D.blitz;
  if(bp){
    if(!bl || !bl.arms){ bp.innerHTML = `<div class="card mute">Blitz Lab initializing on next run...</div>`; return; }
    const entries = Object.entries(bl.arms).map(([k, a]) => {
      const cl = a.closed||[], ncl = cl.length, wins = cl.filter(x=>x.pnl>0), losses = cl.filter(x=>x.pnl<=0);
      const avg = xs => xs.length ? (xs.reduce((s,x)=>s+x.pnl,0)/xs.length) : null;
      const ret = (a.equity/(a.start||500)-1)*100;
      return {k, a, ncl, ret, win: ncl ? 100*wins.length/ncl : null, aw: avg(wins), al: avg(losses), sig: cl.map(x=>x.t_in+":"+x.coin+":"+x.side).join("|")};
    });
    entries.sort((x,y)=>y.ret-x.ret);
    const firstBy = {};
    const rowsHtml = entries.map(e => {
      const dup = e.ncl && firstBy[e.sig] ? `same trades as ${esc2(firstBy[e.sig])}` : "";
      if(e.ncl && !firstBy[e.sig]) firstBy[e.sig] = e.a.label||e.k;
      const few = e.ncl < 10 ? `<span class="tag dead">${e.ncl} closed: too few to rank</span>` : "";
      const rc = e.ret>=0 ? "var(--good)" : "var(--bad)";
      const money = v => v==null ? "–" : `${v>=0?"+":""}$${v.toFixed(2)}`;
      return `<tr style="${e.ncl<10?"opacity:.75":""}">
        <td><b>${esc2(e.a.label||e.k)}</b><div class="mute" style="font-size:12px">${few} ${dup}</div></td>
        <td>$${Number(e.a.equity).toFixed(2)}</td>
        <td style="color:${rc};font-weight:650">${e.ret>=0?"+":""}${e.ret.toFixed(2)}%</td>
        <td>${e.ncl}</td>
        <td>${e.win==null?"–":e.win.toFixed(0)+"%"}</td>
        <td>${money(e.aw)}</td><td>${money(e.al)}</td>
        <td>${e.a.maxDD}%</td><td>${(e.a.open||[]).length}</td></tr>`;
    }).join("");
    const openRows = entries.flatMap(e => (e.a.open||[]).map(p => `<tr><td>${esc2(e.a.label||e.k)}</td><td>${esc2(p.coin)} ${p.sd>0?"LONG":"SHORT"} ${p.lev}x</td><td>${p.entry}</td><td>$${Number(p.margin).toFixed(2)}</td><td>${utc(p.t)}</td><td>${p.tgt!=null?"+"+(p.tgt*100).toFixed(2)+"% price":"–"} / stop ${p.sl!=null?"−"+(p.sl*100).toFixed(2)+"%":"–"}</td></tr>`)).join("");
    const closed = entries.flatMap(e => (e.a.closed||[]).map(c => ({...c, arm: e.a.label||e.k}))).sort((x,y)=>(y.t_out||0)-(x.t_out||0)).slice(0,40);
    const closedRows = closed.map(c => `<tr><td>${utc(c.t_out)}</td><td>${esc2(c.arm)}</td><td>${esc2(c.coin)} ${esc2(c.side)} ${c.lev}x</td><td>$${Number(c.margin).toFixed(2)}</td><td style="color:${c.pnl>=0?"var(--good)":"var(--bad)"}">${c.pnl>=0?"+":""}$${Number(c.pnl).toFixed(2)} (${c.ret_pct}%)</td><td>${esc2(c.why)}</td></tr>`).join("");
    const RL=(D.referee||{}).riskLab, cf=c=>c?`${Math.round(c.margin*100)}% margin · ${c.lev}x · target +${(c.roe*100).toFixed(1)}% on margin · stop ${c.stopx}x · ${c.hold}h`:"–";
    const rr=x=>x?`${x.monthlyPct>=0?"+":""}${x.monthlyPct}%/month, ${x.trades} trades, ${x.won??"–"}% won, worst fall ${x.maxDD}%`:"–";
    const rlBox = !RL ? `<div class="card mute" style="margin-bottom:10px"><b>Risk search</b>: runs once a week after the Arbiter's brain retrains; the first result appears after the next retrain.</div>`
      : RL.why ? `<div class="card mute" style="margin-bottom:10px"><b>Risk search</b>: ${esc2(RL.why)}</div>`
      : `<div class="card" style="margin-bottom:10px;border-left:4px solid var(--${RL.beatsBlitz?"good":"warn"})"><b>Risk search: ${RL.n} combinations of margin, leverage, target, stop and hold</b> <span class="mute">(${RL.at} UTC, ${RL.calls} of the Arbiter's graded calls from its exam months, which its brain never trained on)</span>
        <div class="nums" style="margin-top:6px;font-size:13.5px">Picked on the older half, graded on the newer half it never saw.<br>
        Best pick: <b>${cf(RL.pick&&RL.pick.cfg)}</b> → unseen half ${rr(RL.pick&&RL.pick.second)}<br>
        Blitz's own settings: ${cf(RL.blitz&&RL.blitz.cfg)} → unseen half ${rr(RL.blitz&&RL.blitz.second)}<br>
        Overfit check: ${RL.overfitShare??"–"}% of the older half's top 20 fell below the middle on the newer half (50% = the search found nothing real).<br>
        <b>${RL.beatsBlitz?"The pick beat Blitz's settings on unseen months: it now races live as the “Search best” arm.":"Nothing beat Blitz's own settings on unseen months, so no new arm."}</b> A simplified replay: it has no rotation or smart exits.</div></div>`;
    bp.innerHTML = rlBox + `
      <div class="card" style="border-left:4px solid var(--warn)">
        <b>What the lab already settled (Dec 9)</b>
        <div class="nums" style="margin-top:4px">Bigger margin on the same trades only magnifies the result: the +2% exit made +1% at 20% margin and lost 59% at 90%, so sizing is left to the Kelly and Blitz accounts. The quick +1.12% exit lost at every size: it won 77% of the time, but each loss ate about four wins. The funding fade won 30% and lost money. Still being tested: the wide +5% exit and your flash scalp. Graduation: any arm with 20 closed trades that beats Blitz per trade (on the margin) without a deeper drop goes under "Needs you" with Approve / Decline; Blitz's own settings never change without your say.</div>
      </div>
      <div class="scroll" style="margin-top:10px"><table>
        <thead><tr><th>Arm</th><th>Equity</th><th>Return</th><th>Closed</th><th>Win rate</th><th>Avg win</th><th>Avg loss</th><th>Max DD</th><th>Open</th></tr></thead>
        <tbody>${rowsHtml}</tbody></table></div>
      <details class="card" style="margin-top:10px"><summary><b>Open positions (${openRows ? (entries.reduce((s,e)=>s+(e.a.open||[]).length,0)) : 0})</b></summary>
        <div class="scroll" style="margin-top:8px"><table><thead><tr><th>Arm</th><th>Position</th><th>Entry</th><th>Margin</th><th>Opened</th><th>Target / stop</th></tr></thead><tbody>${openRows || '<tr><td colspan="6" class="mute">Nothing open right now.</td></tr>'}</tbody></table></div></details>
      <details class="card" style="margin-top:10px"><summary><b>Latest closed trades (up to 40, all arms)</b></summary>
        <div class="scroll" style="margin-top:8px"><table><thead><tr><th>Closed</th><th>Arm</th><th>Trade</th><th>Margin</th><th>Result</th><th>How it ended</th></tr></thead><tbody>${closedRows || '<tr><td colspan="6" class="mute">No closed trades yet.</td></tr>'}</tbody></table></div></details>`;
  }
})();
(()=>{try{const host=$("growth");if(!host)return;
const R=D.referee||{},A=R.acct||{},G=D.growth||[],GO=(D.goals||{}).ladder||[],WL=(D.wishlist||{}).items||[],PR=D.proposals||[],PL=D.plan||null;
const num=x=>typeof x==="number"&&isFinite(x);
const RGN={"down-wild":"falling and wild","down-calm":"falling and calm","up-wild":"rising and wild","up-calm":"rising and calm","flat-calm":"sideways and calm","flat-wild":"sideways and wild"};
// ---- the cells: every one is a real part of the system
const cells=[];
((D.overseer||{}).promises||[]).forEach(x=>cells.push({s:x.status==="in use"?"good":x.status==="parked"?"park":x.status==="BROKEN"?"bad":"wait",l:x.source,t:x.detail||""}));
const racingNow=k=>(R.chal||{})[k]&&!R.chal[k].parked;     // Dec 9: retired contestants keep their old scores; they are not in the race
const cs=Object.fromEntries(Object.entries(R.chalScores||{}).filter(([k])=>racingNow(k)));Object.keys(cs).forEach(k=>cells.push({s:"race",l:k,t:"a contestant racing the Arbiter"}));
const rc=R.readerContest||{};Object.keys(rc).filter(k=>rc[k]&&typeof rc[k]==="object").forEach(k=>cells.push({s:rc[k].calls?"good":"wait",l:"market reader: "+k,t:rc[k].calls?`right ${rc[k].right}% over ${rc[k].calls} graded calls`:"waiting for its first graded calls"}));
const hs0=s=>{let h=0;for(const ch of s)h=(h*31+ch.charCodeAt(0))>>>0;return h};cells.sort((a,b)=>hs0(a.l)-hs0(b.l));
const col={good:"var(--good)",wait:"var(--warn)",race:"var(--acc)",park:"var(--mute)",bad:"var(--bad)"};
// ---- mood, from facts
const open=A.open||[],lk=((R.look||{}).rows||[]),off=lk.filter(x=>x.off),reg=RGN[R.regimeNow]||R.regimeNow||"unclear";
const longs=Object.keys(cs).filter(k=>racingNow(k)).filter(k=>/long|pullback|tide|confluence|plumbing/.test(k));
let mood=open.length?`Riding ${open.map(o=>o.side+" "+o.coin).join(", ")}`:off.length?`Waiting patiently: ${off[0].side.toLowerCase()}s are switched off in a ${reg} market`:"Scanning every hour";
if(longs.length)mood+=` · hunting a long edge with ${longs.length} idea${longs.length>1?"s":""}`;
// ---- goal ladder: the state comes from live data, the wording from rm/goals.json
const best=Object.entries(rc).filter(([k,v])=>v&&v.calls).sort((a,b)=>b[1].right-a[1].right)[0],rcalls=Object.values(rc).reduce((s,v)=>s+((v&&v.calls)||0),0);
const ov=R.override||{},hs=D.healthSummary||{},closed=(A.closed||[]).length,eq=A.equity??A.cash,pct=A.start?(eq/A.start*100-100):0;
const ST={on:["On track","good"],build:["Building","warn"],none:["Not started","mute"],you:["Waiting for you","acc"]};
const judge={
 shorts:()=>ov.short&&ov.short.live?["on",ov.short.why||"live record above break-even"]:["build","live record is not yet above break-even"],
 longs:()=>ov.long&&ov.long.live?["on",ov.long.why||"a long idea is live"]:longs.length?["build",`${longs.length} long idea${longs.length>1?"s":""} racing (${longs.join(", ")}); none ahead of the Arbiter on live results yet`]:["none","no long idea racing yet"],
 reader:()=>{const cl=D.climate;if(cl&&cl.horizons){const hz=Object.entries(cl.horizons),pv=(cl.proven||[]);
   if(pv.length&&cl.fed)return ["on",`market climate model proven on unseen days for ${pv.join(", ")} and feeding the Arbiter`];
   const w=hz.filter(([h,v])=>(v.marketWild||{}).verdict=="proven").map(([h])=>h);
   return ["build",`market climate model: direction not proven yet on ${((hz[0]||[])[1]||{}).market?.days||0} unseen days (no better than the simple rules so far)${w.length?`; calm/wild forecast proven for ${w.join(", ")}`:""}`];}
  return best?(rcalls>=20&&best[1].right>=55?["on",`best reader ${best[0]}: right ${best[1].right}% over ${best[1].calls} calls`]:["build",`best so far ${best[0]}: right ${best[1].right}% over ${best[1].calls} graded calls (about 20+ needed to judge)`]):["none","the first calls are graded 48 hours after they are made"];},
 compound:()=>closed>=40&&pct>0?["on",`${pct.toFixed(1)}% after ${closed} closed trades`]:["build",`${pct>=0?"+":""}${pct.toFixed(1)}% after ${closed} closed trades (about 40 needed to judge)`],
 unattended:()=>{const bad=(hs.checks||[]).filter(c=>c[1]!="OK");return !bad.length?["on","every self-check OK"]:["build",`${bad.length} self-check${bad.length>1?"s":""} not OK: ${bad.map(c=>c[0]+(c[1]=="FAIL"?" (failing)":"")).join("; ")}`]},
};
const ladder=GO.map(g=>{let r;if(g.manual)r=["you",g.manual];else{try{r=(judge[g.id]||(()=>["none","not measured yet"]))()}catch(e){r=["none","not measured yet"]}}
 const [lab,c]=ST[r[0]];return `<div style="display:flex;gap:10px;align-items:flex-start;padding:7px 0;border-top:1px solid var(--line)"><span style="flex:0 0 auto;min-width:104px;font-size:12px;font-weight:700;color:var(--${c});border:1px solid var(--${c});border-radius:999px;padding:2px 9px;text-align:center">${lab}</span><div style="font-size:14px"><b>${esc(g.label)}</b><div class="mute" style="font-size:12.5px;margin-top:1px">${esc(r[1])}</div></div></div>`}).join("");
// ---- learning curves from the daily snapshots
const curve=(label,key,fmt,note)=>{const v=G.map(x=>x[key]).filter(num);if(v.length<5)return `<div style="flex:1 1 150px"><div class="mute" style="font-size:12.5px">${label}</div><div style="font-size:13px;margin-top:4px">collecting history: day ${v.length} of 5 needed</div><div class="mute" style="font-size:11.5px">${note}</div></div>`;
 const a=Math.min(...v),b=Math.max(...v),W=150,Hh=36,pt=v.map((y,i)=>`${(i/(v.length-1)*W).toFixed(1)},${(Hh-(b>a?(y-a)/(b-a)*Hh:Hh/2)).toFixed(1)}`).join(" ");
 return `<div style="flex:1 1 150px"><div class="mute" style="font-size:12.5px">${label}</div><svg viewBox="0 -3 ${W} ${Hh+6}" style="width:100%;height:42px"><polyline points="${pt}" fill="none" stroke="var(--acc)" stroke-width="2"/></svg><div style="font-size:12.5px"><b>${fmt(v[v.length-1])}</b> now <span class="mute">(from ${fmt(v[0])})</span></div><div class="mute" style="font-size:11.5px">range ${fmt(a)} to ${fmt(b)}</div><div class="mute" style="font-size:11.5px">${note}</div></div>`};
const pc=x=>(x*100).toFixed(0)+"%";
const curves=`<div style="display:flex;flex-wrap:wrap;gap:14px;margin-top:8px">`
 +curve("Odds vs reality (gap, lower is better)","oddsGap",x=>x.toFixed(1)+" pts","how far its stated odds are from what really happened")
 +curve("Live calls scored","scored",x=>String(Math.round(x)),"more scored calls means the odds can be trusted more")
 +curve("Short calls actually right","shortHit",pc,"live hit rate of recent short calls")
 +curve("Days of recordings kept","recordedDays",x=>x.toFixed(0)+" d","the long-term pattern mine, backed up daily")+`</div>`;
// ---- wishlist and proposals
const order={"collecting":0,"planned":1,"needs owner decision":2},chip=c=>`<span style="font-size:11px;border:1px solid var(--line);border-radius:999px;padding:1px 7px;color:var(--${/^free/.test(c)?"good":"warn"})">${esc(c)}</span>`;
const wl=[...WL].sort((a,b)=>(order[a.status]??9)-(order[b.status]??9)).map(w=>`<div style="padding:6px 0;border-top:1px solid var(--line);font-size:13.5px"><b>${esc(w.name)}</b> ${chip(w.cost)} <span class="mute" style="font-size:12px">${esc(w.status)}</span><div class="mute" style="font-size:12.5px">${esc(w.why)}</div></div>`).join("");
const pr=[...PR].reverse().map(x=>`<div style="padding:6px 0;border-top:1px solid var(--line);font-size:13.5px"><b>${esc(x.rule_name||"idea")}</b> <span style="font-size:11px;font-weight:700;color:var(--${x.verdict==="PASS"?"good":"bad"})">${esc(x.verdict||"?")}</span> <span class="mute" style="font-size:12px">${x.avgMonthly==null?"":`avg ${x.avgMonthly}%/month, positive in ${esc(x.positive||"?")} windows`} · proposed ${esc(String(x.at||"").slice(0,10))}</span><div class="mute" style="font-size:12.5px">${esc(x.description||"")}</div></div>`).join("");
const nCol=WL.filter(w=>String(w.status||"").startsWith("collecting")).length;
host.innerHTML=`<div class="card" style="padding:14px 16px"><div style="display:flex;align-items:baseline;justify-content:space-between;flex-wrap:wrap;gap:6px"><h2 style="margin:0">Volvox is growing</h2><span class="mute" style="font-size:12.5px">each dot is one real part (data source, market reader or racing contestant) with its live status; where a dot sits means nothing</span></div>
<div class="gwrap"><div><svg id="gsph" viewBox="-115 -115 230 230" style="width:100%;max-width:290px;display:block;margin:auto" role="img" aria-label="A turning ball of ${cells.length} cells: data sources, market readers and contestants"></svg><div id="gcap" class="mute" style="text-align:center;font-size:12.5px;min-height:2.8em;margin-top:2px">${cells.length} cells · tap one</div>
<div class="mute" style="text-align:center;font-size:11.5px"><span style="color:var(--good)">●</span> working <span style="color:var(--warn)">●</span> waiting <span style="color:var(--acc)">●</span> contestant <span style="color:var(--bad)">●</span> broken <span style="color:var(--mute)">●</span> parked</div></div>
<div><div style="font-size:16px;font-weight:700">${esc(mood)}</div><div class="mute" style="font-size:13px;margin:2px 0 8px">How far from the goals: each stage is judged from live data, never a made-up score.</div>${ladder}</div></div>
<h3 style="font-size:14.5px;margin:14px 0 0">Is it learning? Real curves from daily snapshots</h3>${curves}
<details class="more" style="margin-top:12px"><summary>Data it uses and data it wants (${nCol} collecting now, ${WL.length-nCol} more on the list)</summary>${wl||'<div class="mute">no list yet</div>'}<div class="mute" style="font-size:12px;margin-top:6px">Paid sources show "price: to check" on purpose: nothing is decided or priced from memory.</div></details>
${PL&&PL.items&&PL.items.length?`<details class="more" open><summary>This week's plan: what to test next</summary><div style="font-size:13.5px;margin:6px 0 4px">${esc(PL.headline||"")}</div>${PL.items.map((x,i)=>`<div style="padding:6px 0;border-top:1px solid var(--line);font-size:13.5px"><b>${i+1}. ${esc(x.title)}</b> <span class="mute" style="font-size:11.5px">${esc(x.cost||"")}</span><div class="mute" style="font-size:12.5px">${esc(x.why)} <i>How: ${esc(x.how)}</i></div></div>`).join("")}<div class="mute" style="font-size:12px;margin-top:6px">Written by one AI call each Sunday (${esc(PL.at||"")}). A suggestion list only: it changes no setting and places no trade.</div></details>`:""}<details class="more"><summary>Build ideas it has proposed (${PR.length})</summary>${pr||'<div class="mute" style="padding:6px 0">none yet: the agent team runs every Sunday</div>'}<div class="mute" style="font-size:12px;margin-top:6px">${PR.length?`Newest proposal: ${esc(String(PR[PR.length-1].at||"").slice(0,10))}. `:""}A PASS only means worth racing as a contestant. Nothing here changes the Arbiter; the live race and you decide.</div></details></div>`;
// ---- the turning sphere (still when the viewer prefers reduced motion; paused when hidden)
const svg=$("gsph"),cap=$("gcap"),N=cells.length,ga=Math.PI*(3-Math.sqrt(5)),pts=cells.map((c,i)=>{const y=1-(i+.5)/N*2,r=Math.sqrt(1-y*y),th=ga*i;return{x:Math.cos(th)*r,y,z:Math.sin(th)*r}});
const NS="http://www.w3.org/2000/svg",els=cells.map((c,i)=>{const e=document.createElementNS(NS,"circle");e.setAttribute("fill",col[c.s]);e.style.cursor="pointer";e.setAttribute("tabindex","0");const t=document.createElementNS(NS,"title");t.textContent=c.l+": "+c.t;e.appendChild(t);
 const show=()=>{cap.innerHTML=`<b style="color:var(--ink)">${esc(c.l)}</b><br>${esc(c.t)}`};e.addEventListener("click",show);e.addEventListener("mouseenter",show);e.addEventListener("focus",show);svg.appendChild(e);return e});
const draw=a=>{const ca=Math.cos(a),sa=Math.sin(a),br=1+.012*Math.sin(a*3);pts.forEach((q,i)=>{const x=ca*q.x+sa*q.z,z=-sa*q.x+ca*q.z,k=(z+1)/2,e=els[i];e.setAttribute("cx",(x*100*br).toFixed(1));e.setAttribute("cy",(q.y*100*br).toFixed(1));e.setAttribute("r",(3.2+3.6*k).toFixed(1));e.setAttribute("opacity",(cells[i].s==="wait"?.25:.4)+.6*k*(cells[i].s==="wait"?.6:1))})};
const reduce=matchMedia("(prefers-reduced-motion: reduce)").matches;let ang=.6,last=0,vis=true;draw(ang);
if(!reduce){try{new IntersectionObserver(en=>{vis=en[0].isIntersecting}).observe(svg)}catch(e){}
 const tick=t=>{if(vis&&!document.hidden&&t-last>33){ang+=.006;last=t;draw(ang)}requestAnimationFrame(tick)};requestAnimationFrame(tick)}
}catch(err){console.log("growth",err)}})();
// times written as "YYYY-MM-DD HH:MM UTC" are shown in the viewer's own time zone
try{const re=/(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::\d{2})? UTC/g;const t1=new RegExp(re.source);const tz=(new Intl.DateTimeFormat(undefined,{timeZoneName:"short"}).formatToParts(new Date()).find(x=>x.type==="timeZoneName")||{}).value||"";
 const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT,{acceptNode:n=>/^(SCRIPT|STYLE)$/.test(n.parentNode.nodeName)?NodeFilter.FILTER_REJECT:t1.test(n.nodeValue)?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_SKIP});const ns=[];while(w.nextNode())ns.push(w.currentNode);
 ns.forEach(n=>{n.nodeValue=n.nodeValue.replace(re,(m,y,mo,d,h,mi)=>new Date(Date.UTC(+y,+mo-1,+d,+h,+mi)).toLocaleString("en-GB",{timeZone:"UTC",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit",hour12:false})+" UTC")})}catch(e){console.log("localtime",e)}
</script></body></html>"""

def _trades(mem, J, log=print):
    """every trade each champion took: 'exam' = the last 4 months before it was promoted (data it never saw while being chosen),
       'live' = after promotion. Paper account: $MARGIN per trade at LEVERAGE x; a loss can never exceed the margin (liquidation)."""
    rows = []
    for t in mem["tests"].values():
        if t["status"] != "champion": continue
        try: log_ = J.trade_log(t["h"], J.hold0, limit=80)
        except Exception as e: log(f"trade log failed: {e}"); continue
        for x in log_:
            usd = max(-C.PAPER_MARGIN, C.PAPER_MARGIN * C.LEVERAGE * x["ret"])
            rows.append({**x, "no": t.get("no"), "type": "open" if x["how"] == "open" else ("live" if x["t"] > t.get("promotedAt", 0) else "exam"),
                         "pct": round(x["ret"] * 100, 2), "usd": round(usd, 2)})
    # several champions are often near-copies of one idea and fire the same trade: count it once, list all its rules
    merged = {}
    for r in rows:
        key = (r["coin"], r["t"], r["side"], r.get("exitT"), round(r["ret"], 6))
        if key in merged: merged[key]["no"] = f'{merged[key]["no"]},{r["no"]}'
        else: merged[key] = dict(r)
    rows = sorted(merged.values(), key=lambda r: -r["t"])
    return rows[:500]

def _signals(mem, J, hours=3):
    """entries the best rule and the team rules fired in the newest hours, with the exact levels to use"""
    from .judge import scale_exit
    newest = int(J.t.max()); keys = []
    for k in [(mem.get("account") or {}).get("leader")] + list((mem.get("team") or {}).get("team") or []):
        if k and k in mem["tests"] and k not in keys and mem["tests"][k]["status"] == "champion": keys.append(k)
    out, seen_ = [], set()
    for k in keys:
        t = mem["tests"][k]
        for i, sd, ex in J.raw_entries(t["h"], t_lo=newest - hours * 3600):
            key = (str(J.coin[i]), int(J.t[i]), sd)
            if key in seen_: continue
            seen_.add(key); e = float(J.O[i])
            d = scale_exit(ex, J.dvol[i]) if isinstance(ex, dict) else ({"hold": C.EXITS[ex][1]} if C.EXITS[ex][0] == "ret" else {"tp": C.EXITS[ex][0], "sl": C.EXITS[ex][1], "hold": C.EXITS[ex][2]})
            if d is None: continue
            out.append({"rule": t.get("no"), "coin": key[0], "side": "LONG" if sd > 0 else "SHORT", "t": key[1], "entry": e,
                        "tp": e * (1 + sd * d["tp"]) if d.get("tp") else None, "sl": e * (1 - sd * d["sl"]) if d.get("sl") else None,
                        "trail": d.get("trail"), "hold": d["hold"], "plain": (t.get("plain") or t["text"])[:200]})
    out.sort(key=lambda x: -x["t"]); newest, sides = {}, {}
    for x in out: sides.setdefault((x["rule"], x["coin"]), set()).add(x["side"])
    for x in out:
        k = (x["rule"], x["coin"])
        if k not in newest: x["flips"] = len(sides[k]) > 1; newest[k] = x
    return list(newest.values())[:20]

def _roadmap():
    """ROADMAP.md -> small safe HTML (headings, check-list items, bold)"""
    import html as _h, re as _re
    try: lines = open("ROADMAP.md", encoding="utf-8").read().splitlines()
    except Exception: return ""
    out, inlist = [], False
    b = lambda t: _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", _h.escape(t))
    for ln in lines:
        if ln.startswith("- "):
            if not inlist: out.append("<ul>"); inlist = True
            t = ln[2:]; done = t.startswith("[x]"); t = t[3:].strip() if t[:3] in ("[x]", "[ ]") else t
            out.append(f'<li class="{"done" if done else ""}">{b(t)}</li>'); continue
        if inlist: out.append("</ul>"); inlist = False
        if ln.startswith("## "): out.append(f"<h3>{b(ln[3:])}</h3>")
        elif ln.startswith("# ") or not ln.strip(): continue
        else: out.append(f"<p>{b(ln)}</p>")
    if inlist: out.append("</ul>")
    return "".join(out)

def _evo_summary():
    try:
        d = json.load(open(os.path.join(C.EVO_DIR, "summary.json")))
        d["staged"] = {"active": [{k: v.get(k) for k in ("id", "what", "stagedAt", "fit")} for v in d.get("staged", {}).get("active", [])], "retired": len(d.get("staged", {}).get("retired", []))}
        return d
    except Exception: return None

def _tokens(page, mem):
    """numbers written inside the prose come from the real settings, so the text can never drift from what the system does"""
    from . import referee as RF
    fm = lambda x: f"{x:.1f}".rstrip("0").rstrip(".")
    try: nfam = len((((mem.get("referee") or {}).get("model") or {}).get("short") or {}).get("weights") or {}) or 9
    except Exception: nfam = 9
    for k, v in {"⟦TARGET⟧": fm(RF.TARGET * 100), "⟦HOLDM⟧": fm(C.HOLDOUT_DAYS / 30), "⟦TOPN⟧": str(RF.TOP_LIQUID), "⟦RISKA⟧": fm(RF.RISK["A"] * 100), "⟦NFAM⟧": str(nfam)}.items(): page = page.replace(k, v)
    return page

def _retired():
    """every retired contestant with the reason (they leave R['chal']; their money records stay in R['parked'])"""
    try:
        from .challengers import PARKED
        return {n: (w if isinstance(w, str) else str(w))[:300] for n, w in PARKED.items()}
    except Exception: return {}

def acct_views(R):
    """the dashboard's view of every account: the main account plus each contestant's balance, open trades and recent closes.
    Shared by the hourly rebuild and the 5-minute fast lane (owner, Dec 8: a trade closed at its target must leave the page within
    minutes, not wait for the next hourly run)."""
    A = R.get("acct") or __import__("rm.lanes", fromlist=["arbiter_acct"]).arbiter_acct(R) or {}     # Dec 12: the one-a-day account is removed -> the one Arbiter's record
    chal = R.get("chal") or {}
    return {
        "acct": {**{k: A.get(k) for k in ("born", "start", "cash", "equity", "paused", "curve")}, "open": [{k: v for k, v in p.items() if k not in ("units", "fams", "row")} for p in A.get("open", [])],
                 "closed": A.get("closed", [])[-300:], "decisions": A.get("decisions", [])[-30:]},
        "chal": {n: {"what": c.get("what"), "kind": c.get("kind"), "born": c.get("born"), "parked": c.get("parked"), **({"acct": {k: c["acct"].get(k) for k in ("cash", "equity", "start")}} if c.get("acct") else {})} for n, c in chal.items()},
        "retired": _retired(),
        "chalOpen": {n: [{k: v for k, v in p.items() if k not in ("units", "fams", "row", "sd")} for p in (c.get("acct") or {}).get("open", [])]
                     for n, c in chal.items() if (c.get("acct") or {}).get("open")},
        "focus": {n: {"cash": c["acct"].get("cash"), "equity": c["acct"].get("equity"), "start": c["acct"].get("start"), "born": c.get("born"),
                      "nClosed": len(c["acct"].get("closed", [])), "nWon": sum(1 for x in c["acct"].get("closed", []) if (x.get("usd") or 0) > 0),
                      "open": [{k: v for k, v in p.items() if k not in ("units", "fams", "row", "sd")} for p in c["acct"].get("open", [])],
                      "closed": [{k: x.get(k) for k in ("coin", "side", "t", "exitT", "how", "usd", "roe", "pct", "regime", "grade", "margin")} for x in c["acct"].get("closed", [])[-15:]][::-1]}
                  for n, c in chal.items() if n in ("active", "blitz", "blitz-rotate", "blitz-smart") and c.get("acct") and not c.get("parked")},
    }

def _v2_note():
    try:
        from .referee import V2_NOTE; return V2_NOTE
    except Exception: return ""

def write(mem, J=None, log=print):
    os.makedirs(C.DOCS_DIR, exist_ok=True)
    d = _summary(mem); d["built"] = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    try:
        from . import growth as GR
        d["growth"] = GR.update(mem)
    except Exception as e: d["growth"] = []; log(f"growth snapshot skipped: {str(e)[:100]}")
    for nm, key in (("data_wishlist.json", "wishlist"), ("goals.json", "goals")):
        try: d[key] = json.load(open(os.path.join(os.path.dirname(__file__), nm)))
        except Exception: d[key] = None
    try:
        import glob as _g
        d["proposals"] = [{k: j.get(k) for k in ("at", "rule_name", "description", "rule_expr")} | {"verdict": (j.get("result") or {}).get("summary", {}).get("verdict"), "avgMonthly": (j.get("result") or {}).get("summary", {}).get("avgMonthly"), "positive": (j.get("result") or {}).get("summary", {}).get("positiveWindows")}
                          for j in (json.load(open(f)) for f in sorted(_g.glob(os.path.join(os.path.dirname(__file__), "agent_ideas", "*.json"))))][-12:]
    except Exception: d["proposals"] = []
    try: d["plan"] = json.load(open(os.path.join(os.path.dirname(__file__), "plans", "plan.json")))
    except Exception: d["plan"] = None
    d["trades"] = _trades(mem, J, log) if J is not None else []; d["margin"] = C.PAPER_MARGIN; d["lev"] = C.LEVERAGE
    for key in ("account",):
        A = mem.get(key)
        if not A: continue
        lead = mem["tests"].get(A.get("leader") or "", {})
        tm = [mem["tests"][k] for k in (A.get("team") or []) if k in mem["tests"]]
        d[key] = {"teamRules": [{"no": t.get("no"), "text": t.get("plain") or t["text"]} for t in tm],"born": A["born"], "t0": A["t0"], "cash": A["cash"], "equity": A.get("equity", A["cash"]), "start": A.get("start", 500.0), "lev": A.get("lev", 10),
                        "open": [{k: v for k, v in p.items() if k not in ("sd", "_w")} for p in A["open"]], "closed": A["closed"][::-1][:300],
                        "curve": A["curve"], "leaders": A["leaders"][::-1], "leaderNo": lead.get("no"), "leaderText": lead.get("plain") or lead.get("text")}
    R = mem.get("referee") or {}
    A = R.get("acct") or __import__("rm.lanes", fromlist=["arbiter_acct"]).arbiter_acct(R)          # Dec 12: falls back to the one Arbiter's record once the one-a-day account is archived
    if A:
        d["referee"] = {"acct": {**{k: A.get(k) for k in ("born", "start", "cash", "equity", "paused", "curve")}, "open": [{k: v for k, v in p.items() if k not in ("units", "fams", "row")} for p in A["open"]],
                                 "closed": A["closed"][-300:], "decisions": A.get("decisions", [])[-30:]}, "model": R.get("model"), "look": R.get("look"), "trainNote": R.get("trainNote"),
                         "shadow": R.get("shadowStats"), "override": R.get("override"), "adapt": R.get("adapt"), "regimeOverride": R.get("regimeOverride"), "regimeNow": R.get("regimeNow"), "callRate": R.get("callRate"), "callRateBySide": R.get("callRateBySide"), "shadowRecent": [x for x in (R.get("shadow") or []) if x.get("y") is not None][-15:][::-1],
                         **acct_views(R),
                         "parked": R.get("parked"), "promotionPending": R.get("promotionPending"), "riskLab": R.get("riskLab"), "labPending": R.get("labPending"), "approvalLog": R.get("approvalLog"), "acctRetired": R.get("acctRetired"), "promotionHeld": R.get("promotionHeld"), "real": R.get("real"), "adapt2": R.get("adapt2"), "squeeze": R.get("squeeze"), "arbiterTests": R.get("arbiterTests"), "arbiterPending": R.get("arbiterPending"), "v2Note": _v2_note(), "recalAuc": {k: {"auc30": (v or {}).get("auc30"), "fastTrust": (v or {}).get("fastTrust")} for k, v in (R.get("recal") or {}).items()}, "aftershockPending": R.get("aftershockPending"), "events": R.get("events"),
                         "chalScores": R.get("chalScores"), "chalStats": R.get("chalStats"), "chalRejected": R.get("chalRejected"), "champ": {k: (R.get("champ") or {}).get(k) for k in ("cfg", "since", "history")},
                         "calibration": R.get("calibration"), "review": R.get("review"), "shapeExam": R.get("shapeExam"), "witnesses": R.get("witnesses"), "journal": (R.get("journal") or [])[-60:], "trend2Now": R.get("trend2Now"), "readerContest": R.get("readerContest"), "tideNow": R.get("tideNow"), "brief": R.get("brief"), "obs": R.get("obs"), "demoAcct": (R.get("demo") or {}).get("acct"), "demoSync": (R.get("demo") or {}).get("sync"), "wide": {k: (R.get("wide") or {}).get(k) for k in ("vs", "coins", "look")} | {"acct": {k: ((R.get("wide") or {}).get("acct") or {}).get(k) for k in ("equity", "cash", "start", "born", "open", "closed")}} if R.get("wide") else None, "evo": _evo_summary(), "demo": {k: (R.get("demo") or {}).get(k) for k in ("wallet", "holding", "at", "log", "error", "pos", "start", "startedAt", "arbiterCash", "gap")}, "drift": R.get("drift"), "stateBar": R.get("stateBar"), "trendAcc": R.get("trendAcc"), "upcoming": R.get("upcoming"), "crash": R.get("crash"), "attrib": R.get("attrib"), "coinTrust": R.get("coinTrust"),
                         "ruleTrust": {no: {rg: v for rg, v in regs.items() if v["state"] != "learning"} for no, regs in (R.get("ruleTrust") or {}).items() if any(v["state"] != "learning" for v in regs.values())},
                         "ruleLog": (R.get("ruleLog") or [])[-25:], "tradePatterns": R.get("tradePatterns")}
    d["healthSummary"] = mem.get("healthSummary")
    d["overseer"] = {k: (mem.get("overseer") or {}).get(k) for k in ("promises", "parts", "at", "lastReport")}
    d["roadmap"] = _roadmap()
    try:
        from . import board as _board
        d["board"] = _board.build(mem)
    except Exception as e: log(f"build board failed: {e}"); d["board"] = None
    d["analyst"] = mem.get("analyst")
    d["live"] = mem.get("live"); d["newest"] = int(J.t.max()) if J is not None else None
    try: d["signals"] = _signals(mem, J) if J is not None else []
    except Exception as e: log(f"signals failed: {e}"); d["signals"] = []
    d["blocks"] = [{k: b.get(k) for k in ("id", "name", "expr", "why", "tests", "best", "at", "by")} for b in mem.get("blocks", [])]
    d["blocksRetired"] = (mem.get("blocks_retired") or [])[::-1][:40]
    d["twins"] = [{"text": t.get("plain") or t["text"], "of": t.get("twinOf")} for t in mem["tests"].values() if t["status"] == "twin"][:40]
    d["regimeVotes"] = mem.get("regimeVotes"); d["climate"] = (mem.get("referee") or {}).get("climate"); d["shocks"] = mem.get("shocks"); d["aftershock"] = mem.get("aftershock"); d["tradePatterns"] = (mem.get("referee") or {}).get("tradePatterns")     # Dec 9: was computed every run but never sent to the page
    d["blitz"] = mem.get("blitz")
    try:
        import json as _jj, os as _oo
        d["ideaBoard"] = _jj.load(open(_oo.path.join(_oo.path.dirname(__file__), "idea_board.json")))  # strategy ideas waiting to be tested
    except Exception: d["ideaBoard"] = None
    try:                                                   # the regime composite's backtest (rm/regime_backtest.py): shown next to it, always
        import json as _j, os as _o
        d["regimeBacktest"] = _j.load(open(_o.path.join(_o.path.dirname(__file__), "studies", "regime_backtest.json")))
    except Exception: d["regimeBacktest"] = None
    blob = json.dumps(d, separators=(",", ":")).replace("</", "<\\/")
    with open(f"{C.DOCS_DIR}/index.html", "w", encoding="utf-8") as f: f.write(_tokens(PAGE, mem).replace("__DATA__", blob))
    with open(f"{C.DOCS_DIR}/summary.json", "w", encoding="utf-8") as f: json.dump(d, f)
    log(f"report: {C.DOCS_DIR}/index.html")

def write_minimal(mem, problems):
    """fallback page if the full dashboard ever fails to build: the machine is still visible"""
    os.makedirs(C.DOCS_DIR, exist_ok=True); r = (mem.get("runs") or [{}])[0]
    body = "".join(f"<li>{html.escape(p)}</li>" for p in problems)
    with open(f"{C.DOCS_DIR}/index.html", "w", encoding="utf-8") as f:
        f.write(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Volvox</title><body style='font-family:system-ui;max-width:800px;margin:30px auto;padding:0 16px'>"
                f"<h1>Research Machine</h1><p>The machine ran at {html.escape(str(r.get('at')))} UTC and tested {r.get('tested')} ideas, but the full dashboard could not be built:</p><ul>{body}</ul><p>Tell Claude.</p>")

def _send(text, log=print):
    tok, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if not tok or not chat: return
    try:
        r = requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", timeout=30,
                          json={"chat_id": chat, "text": text[:4000], "parse_mode": "HTML", "disable_web_page_preview": True})
        if not r.ok: log(f"telegram: HTTP {r.status_code}")
    except Exception as e: log(f"telegram: {e}")

def alert(certified, log=print):
    """the ONLY message this machine ever sends: a rule passed the undeniable bar"""
    url = os.environ.get("RM_PAGE_URL", "")
    for t in certified:
        L = t.get("live") or {}
        msg = (f"🟢 <b>Research Machine: a rule passed every test</b>\n\n{html.escape(t['text'])}\n\n"
               f"Live paper record: {L.get('n')} trades, avg {L.get('mean')}% per trade, win {L.get('hit')}%, t {L.get('t')}\n\n"
               + "\n".join("✔ " + html.escape(c) for c in t.get("certChecks", {})) + (f"\n\n{url}" if url else ""))
        _send(msg, log)
