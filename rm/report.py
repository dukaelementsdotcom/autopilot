"""Writes the dashboard (docs/index.html — one static page, data embedded) and sends Telegram notes."""
import os, time, json, html, datetime as dt, requests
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
.rule{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:8px 0;overflow-wrap:anywhere}.rule b{font-weight:600}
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
.chain{display:grid;gap:10px;margin-top:8px}.chain .card{border-left:4px solid var(--acc)}
.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:10px}
.kv2{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;font-size:14px;margin-top:8px}.kv2 span{color:var(--mute)}
.kv3{display:grid;grid-template-columns:minmax(120px,210px) 1fr;gap:3px 12px;font-size:13.5px;margin-top:6px}.kv3>span{color:var(--mute)}@media(max-width:560px){.kv3{grid-template-columns:1fr}.kv3>span{margin-top:4px}}
</style></head><body><main>

<div class="top"><button class="themebtn" id="themebtn" style="float:right" title="Light / dark / follow my device"></button><div><h1>Volvox</h1><div class="mute" id="sub" style="font-size:13px"></div></div>
<div class="pill" id="statuspill"><span class="dot" id="sdot"></span><span id="stext"></span><span class="mute">·</span><span>next run in <span class="cd" id="cd">–</span></span></div></div>
<div id="health"></div>
<nav class="tabs" id="tabs"><button data-t="now">Now</button><button data-t="accounts">Accounts</button><button data-t="arbiter">Arbiter</button><button data-t="testing">Testing</button><button data-t="needs" id="needsTab">Needs you</button><button data-t="healthtab">Health</button><button data-t="roadmap">Build board</button><button data-t="help">Help</button></nav>

<section data-tab="now">
<div class="grid" style="margin-top:12px" id="tiles"></div>
<div id="nowNeeds"></div>
<h2>Squeeze signals, live <span class="tag dead">paper only</span></h2>
<div id="impNow"></div>
<h2>The 5x Run, live <span class="tag dead">paper only</span></h2>
<div id="fivexBox"></div>
<h2>The 5x Run, liquid <span class="tag dead">paper only</span></h2>
<div id="fivexlBox"></div>
<h2>The Duels, live <span class="tag dead">paper only</span></h2>
<div id="potsBox"></div>
<h2>The Team, live <span class="tag dead">paper only</span></h2>
<div id="teamBox"></div>
<h2>Surest First, live <span class="tag dead">paper only</span></h2>
<div id="sureBox"></div>
<h2>The Draft, live <span class="tag dead">paper only</span></h2>
<div id="draftBox"></div>
<h2>The Draft, liquid <span class="tag dead">paper only</span></h2>
<div id="liquidBox"></div>
<h2>Learning record, live <span class="tag dead">record only</span></h2>
<div id="sitBox"></div>
<h2>Our own inventions, live <span class="tag dead">paper only</span></h2>
<p class="help">Trading ideas designed here (Dec 24) around people who are forced to act and markets that wake up before others. Each has its own $500 paper accounts and an exam after a fixed number of trades. They never touch Blitz, the Arbiter or real money.</p>
<div id="invBox"></div>
<h2>What decides right now</h2>
<p class="help">The path every new trade goes through, in the order the code runs it. Each step can stop a trade. Everything in these steps is what actually executes.</p>
<div class="chain" id="chain"></div>
<h3>Every rule that can stop a trade (the one gatekeeper)</h3>
<p class="help">Safety brakes are hard and may only stop. Judgement gates are evidence: each is judged by what the calls only it stopped would have earned (weekly conflict check). Today the rules are catalogued and every call is recorded; the gates still decide directly. The ones that prove to be evidence will move into the odds one at a time (reviewed), so in the end one bar on one probability decides.</p>
<div id="gateBoard"></div>
<h2>Context <span class="tag">does not trade</span></h2>
<p class="help">Background only. Nothing in this section opens, closes or sizes a trade.</p>
<div id="context"></div>
</section>

<section data-tab="accounts">
<h2>The two accounts that trade</h2>
<p class="help"><b>Blitz</b> (paper money) takes the Arbiter's best graded call, one trade at a time, at a fixed size: 30% of the account as margin at 20x (your rule; it is never tested or changed). <b>Real Binance</b> (your real money) copies Blitz trade by trade: same coin, side, stop and target. Nothing else trades.</p>
<div id="livenote" class="mute" style="font-size:12px"></div>
<div class="two" id="pairCards"></div>
<h2>Same trades, paper vs real</h2>
<p class="help">Every Blitz trade since the real account started, next to what Binance really did with it. Results are on the margin (the money put into the trade).</p>
<div id="pairTable"></div>
<div id="gapBox"></div>
<h2>Blitz (paper) in full</h2><div id="blitzBox"></div>
<h2>Real Binance in full</h2><div id="realBox"></div>
<h2>Month by month</h2><div id="monthly"></div>
</section>

<section data-tab="arbiter">
<h2>The Arbiter: what to trade</h2>
<p class="help">One judge reads every kind of evidence and gives each coin, long and short, its odds of reaching +⟦TARGET⟧% before its stop. It decides what Blitz may trade; it holds no money on this page. These are its records.</p>
<div id="arbNow"></div>
<div class="grid" id="arbTiles"></div>
<div id="arbTracker"></div>
<h2>Honest odds: what it said vs what happened</h2><div id="arbOdds"></div>
<h2>Side switch in detail</h2><div id="arbSides"></div>
<h2>The Arbiter&rsquo;s book: the slow judge, long and short at once <span class="tag">paper only</span></h2><div id="arbFluid"></div>
<h2>Calm trend: the crash arm, racing on its own record too <span class="tag">paper only</span></h2><div id="arbCalm"></div>
<h2>Which voter helps where</h2><div id="arbMap"></div>
<h2>Gates on new trades</h2><div id="arbGates"></div>
<h2>Changes and their before / after records <span class="tag">live at the next hourly run</span></h2>
<p class="help">Every change you approve for the Arbiter goes live at the next hourly run and gets its own before/after record over 7 days on each side. Changes within 7 days of each other are judged together. After 7 days a change may not have lowered the trades a day unless the results a day went up; one that did comes to you as a notice under Needs you.</p>
<div id="releaseBox"></div>
<h2>Who is in charge: settings, promotions and your decisions</h2><div id="arbPromo"></div>
<h2>The voters <span class="tag" id="votersAt"></span></h2>
<p class="help">The brain listens to nine groups of evidence. Each group has a weight (how much the brain trusts it, learned every week) and a real influence (how much it actually moved the odds on recent trades). Open a group to see every measurement inside it. A "push" is how far a group moved the odds on one call: green helps the trade, red is against it. A group that pushed hardest on trades that then lost clearly more often than other groups did is marked EXAMINE: it stays, but how we read it needs a look.</p>
<div id="votersBox"></div>
<h2>How a trade is decided</h2><div id="arbHow"></div>
</section>

<section data-tab="testing">
<h2>Squeeze engine <span class="tag">paper only · every 5 minutes</span></h2>
<p class="help">Watches forced buying and selling (liquidations) on every coin and enters on paper at the live price, at 30% margin, 20x and 15x side by side. Each line is one signal with one exit: micro (+0.6%, 2 h; 04 and 10 mean +0.4% and +1.0%), mid (+2.5%, 48 h), runner (+5% with a profit lock, 72 h; runfix has no lock). A tag means one thing was changed (X6, X15: how strong the burst must be; W15: a 15-minute burst) or newer data had to agree. Hawkes / cool, kyle, fuel, ising and spring are the tape-physics signals: a cascade that feeds itself and its end; small trades that move the price a lot; price drawn to trapped positions; the crowd tipping over while one coin lags; heavy pushing that was absorbed. HTREND and HFADE take a squeeze signal only when the tape is trending or fading. An account that passes its exam comes to Needs you; one that clearly loses is retired with the reason.</p>
<div id="impBox"></div>
<h2>Racing into the Arbiter <span class="tag" id="laneCount"></span></h2>
<p class="help">Contestants in the Arbiter lane: data and ways of weighing the evidence, each judged on the Arbiter's own calls. One can replace part of the Arbiter only with a proven lead AND your Approve. Retired contestants are not counted (their records are kept).</p>
<div id="lane"></div>
<h2>Data families: layered odds <span class="tag">Arbiter lane · add-on test</span></h2>
<p class="help">Every data family has one door into the Arbiter: its own odds for a call. A family races against the WHOLE current Arbiter (walk-forward on the scored calls, one vote per market move); all race at once. A family can pass from 10 judged days, but only under a strict bar: very strict while days are few, easing to the normal bar at 30 days, the gain must hold in most time periods, neighbouring days are treated as alike, and the bar rises with the number of families racing at once. A pass comes to you under Needs you; with your Approve it is stacked as a layer on the Arbiter's odds and recal is refit on top. A family may not lower Grade-A-level calls a day unless it earns more a day. Stacked families are re-checked ("without family X") and offered for removal when they stop adding anything.</p>
<div id="layersBox"></div>
<h2>Arbiter exit and stop tests <span class="tag">Arbiter lane · one flat size</span></h2>
<p class="help">Exits and stops belong to the Arbiter (your rule, Dec 13). Each arm takes exactly the Arbiter's best graded call (the call Blitz trades), all at the same one size (size is never under test), and changes only the exit (target, stop, time limit). Each is compared with <b>blitz_control</b>, today's exits simulated the same way. A winner comes to you under Needs you; with your Approve it becomes the Arbiter's exit rule in a reviewed change, and Blitz and the real account then follow it.</p>
<div id="blitzLab"></div>
<h2>Learning only <span class="tag dead">does not trade</span></h2>
<p class="help">Studies that record and grade themselves. None of them feeds the Arbiter, Blitz or the real account today; any of them would first have to pass a test, race as a contestant and get your Approve.</p>
<h3>Market climate (next 1, 3 and 7 days)</h3><div id="climatePanel"></div>
<h3>Shock alarm and after-shock study</h3><div id="shockPanel"></div>
<h3>Flow lab</h3><div id="flowPanel"></div>
<h2>Research rules <span class="tag">paper only</span></h2>
<p class="help">The rule search proves new measurements for the Arbiter. Its rules are paper-traded for study and never trade money.</p>
<div id="research"></div>
</section>

<section data-tab="needs">
<h2>Needs you</h2><div id="needsFull"></div>
<h2>Your decisions and what became of them</h2><div id="receipts"></div>
<h2>Owner actions from the handover</h2><div id="ownerItems"></div>
</section>

<section data-tab="healthtab">
<h2>Health</h2><div id="hcheck"></div>
<h2>Dashboard truth check</h2><div id="truthBox"></div>
<h2>Data promises and automatic parts</h2><div id="oversee"></div>
<h2>Runs</h2><div class="scroll"><table id="runs"></table></div>
<div id="regradeBox"></div>
<details><summary>Idea families explored by the research engine</summary><div class="scroll"><table id="fam"></table></div></details>
</section>

<section data-tab="roadmap"><h2>Build board</h2><p class="mute" id="bdHead">Built from the live state and the handover file every run, so it shows what is true now.</p>
<div id="bdLive"></div><div id="bdWait" class="card" style="margin-top:12px"></div><div id="bdRace" class="card" style="margin-top:12px"></div><div id="bdNext" class="card" style="margin-top:12px"></div>
<div id="ideaBoard" class="card" style="margin-top:12px"></div>
</section>

<section data-tab="help">
<h2>How to read this page</h2>
<div class="card">
<p><b>What trades:</b> only two accounts. <b>Blitz</b> is paper money: it takes the Arbiter's best graded call, one trade at a time, at 30% margin and 20x. <b>Real Binance</b> copies Blitz with your real money, trade by trade. Everything else is paper-only and never trades money.</p>
<p><b>The Arbiter&rsquo;s book</b> (paper, Arbiter tab) is its slow judge: once a day it holds many small positions, long and short at once. After 30 days it comes to you under Needs you.</p>
<p><b>The Arbiter</b> decides what to trade. It gives every liquid coin, long and short, its odds of reaching +⟦TARGET⟧% before its stop, corrected by what really happened to past calls ("honest odds"). A side is switched on or off by its live record; a call must clear the bar (break-even after costs, plus a margin that one tracker moves with the live record).</p>
<p><b>Now tab:</b> the decision path in the order the code runs it, then what Blitz and Binance hold. <b>Accounts:</b> the two accounts side by side, trade by trade. <b>Arbiter:</b> what is on or off and why, the book, the crash arm, which voter helps in which market, and every rule in detail. <b>Testing:</b> what is racing, the exit tests and the studies (learning only). <b>Needs you:</b> decisions waiting for you, what you approved that is being built, and what became of each. <b>Health:</b> every check of the machine. <b>Build board:</b> what is racing, what comes next and the idea board.</p>
<p><b>"Separate market moves":</b> calls made in the same 6-hour window count as one, because they are not independent. Records are judged on market moves, not on calls.</p>
<p><b>Dashboard truth check:</b> once a day the machine re-computes the page's main claims from what really executed and shows any difference on the Health tab.</p>
<p><b>When to worry:</b> the status at the top turns red if the machine has not run for more than 4 hours or a money check fails.</p>
<p class="mute">Not financial advice. Most ideas fail: that is the machine working honestly.</p></div>
</section>
</main><script>
const D=__DATA__;const $=id=>document.getElementById(id);const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const RF=D.referee||{},CL=RF.claims||{},NW=RF.now||{},BL=RF.blitz||null,X=RF.real||null;
// every panel draws inside its own guard: a broken panel says so on the page (and in the console), the rest still draws
const sec=(id,fn)=>{const el=$(id);if(!el)return;try{const h=fn(el);if(h!=null)el.innerHTML=h}catch(e){console.error("panel "+id+": "+e.message);el.innerHTML=`<div class="card mute">This panel could not be drawn (${esc(e.message)}). Tell Claude.</div>`}};
const TIP=(w,d)=>`<span class="tipw" tabindex="0" data-t="${esc(d)}">${w}</span>`;
const pc=x=>x==null||!isFinite(x)?"–":Math.round(x*100)+"%";
const pts=x=>x==null||!isFinite(x)?"–":(x>=0?"+":"−")+Math.abs(x*100).toFixed(1)+" pts";
const fx=x=>{if(x==null||!isFinite(x))return"–";const a=Math.abs(x);return a>=1000?x.toLocaleString(undefined,{minimumFractionDigits:1,maximumFractionDigits:1}):a>=100?x.toFixed(2):a>=1?x.toFixed(4):(+x.toPrecision(4)).toString()};
const usd=x=>x==null||!isFinite(x)?"–":(x<0?"−":"")+"$"+Math.abs(x).toFixed(2);
const money=x=>x==null||!isFinite(x)?"–":`<span style="color:var(--${x>=0?"good":"bad"})">${x>=0?"+":"−"}$${Math.abs(x).toFixed(2)}</span>`;
const sgn=x=>x==null||!isFinite(x)?"–":(x>=0?"+":"")+x.toFixed(1)+"%";
const colPct=x=>x==null||!isFinite(x)?"–":`<b style="color:var(--${x>=0?"good":"bad"})">${x>=0?"+":""}${(+x).toFixed(1)}%</b>`;
const when=s=>s?new Date(s*1000).toLocaleString("en-GB",{timeZone:"UTC",month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"})+" UTC":"–";
const ago=t=>{const h=(Date.now()/1000-t)/3600;return h<1?Math.max(1,Math.round(h*60))+" min":h<48?h.toFixed(1)+" h":(h/24).toFixed(1)+" days"};
const RGN={"up-calm":"rising and calm","up-wild":"rising and wild","down-calm":"falling and calm","down-wild":"falling and wild"};
const iss=(k,n)=>`https://github.com/dukaelementsdotcom/autopilot/issues/new?title=${encodeURIComponent(k+": "+n)}&body=${encodeURIComponent("Owner decision from the dashboard. Press Submit; the 'owner decision' workflow records it and closes this issue. The next hourly run applies it.")}`;
const btn=(lab,k,n)=>`<a href="${iss(k,n)}" target="_blank" rel="noopener" style="display:inline-block;margin:6px 8px 0 0;padding:5px 14px;border-radius:8px;font-weight:650;text-decoration:none;color:#fff;background:var(--${k=="decline"?"bad":"good"})">${esc(lab)}</a>`;
const card=(t,body,col)=>`<div class="card" style="margin-top:10px${col?`;border-left:4px solid var(--${col})`:""}">${t?`<b>${t}</b>`:""}${body}</div>`;
$("sub").textContent=(()=>{const de=(D.runs||[])[0]?.dataEnd;return `Blitz paper and your real Binance copy · running since ${D.born} UTC${de?` · newest complete hour ${de} UTC`:""} · page built ${D.built||"?"}${D.fastAt?` · accounts refreshed ${D.fastAt}`:""}`})();
// tabs (remembered per browser)
const tabs=[...document.querySelectorAll("#tabs button")];const show=t=>{tabs.forEach(b=>b.classList.toggle("on",b.dataset.t==t));document.querySelectorAll("section[data-tab]").forEach(x=>x.classList.toggle("on",x.dataset.tab==t));try{localStorage.setItem("tab",t)}catch(e){}};
tabs.forEach(b=>b.onclick=()=>{show(b.dataset.t);history.replaceState(null,"","#"+b.dataset.t)});
document.addEventListener("click",e=>{const g=e.target.closest("[data-go]");if(g){e.preventDefault();show(g.dataset.go);window.scrollTo(0,0)}});
let first=location.hash.slice(1);try{first=first||localStorage.getItem("tab")}catch(e){};show(tabs.some(b=>b.dataset.t==first)?first:"now");
// status + countdown to the next run (minute 17 of every hour, UTC)
const builtMs=Date.parse(String(D.built||"").replace(" UTC","Z").replace(" ","T"));
const tick=()=>{const now=Date.now(),ago_=(now-builtMs)/6e4;const n=new Date(now);const nx=new Date(Date.UTC(n.getUTCFullYear(),n.getUTCMonth(),n.getUTCDate(),n.getUTCHours(),17,0));if(nx<=n)nx.setUTCHours(nx.getUTCHours()+1);
 const s=Math.round((nx-n)/1000),late=ago_>70;$("cd").textContent=s>3300&&ago_>8?"running now…":`${Math.floor(s/60)}:${String(s%60).padStart(2,"0")}`;
 const hc=((D.healthSummary||{}).checks||[]),nF=hc.filter(c=>c[1]=="FAIL").length,nW=hc.filter(c=>c[1]=="WARN").length,st=nF?`<b style="color:var(--bad)">${nF} check${nF>1?"s":""} failing</b>`:nW?`<b style="color:var(--warn)">${nW} warning${nW>1?"s":""}</b>`:"Healthy";
 $("stext").innerHTML=isNaN(ago_)?st:late?`<b style="color:var(--bad)">Late</b>: last run ${Math.round(ago_/60*10)/10} h ago`:`${st} · last run ${ago_<1?"just now":Math.round(ago_)+" min ago"}`;
 $("sdot").style.background=`var(--${ago_>240||nF?"bad":late||nW?"warn":"good"})`};tick();setInterval(tick,1000);
sec("health",()=>{const h=(Date.now()-builtMs)/36e5,de=(D.runs||[])[0]?.dataEnd,dd=de?(Date.now()-Date.parse(de.replace(" ","T")+"Z"))/36e5:0,pr=((D.runs||[])[0]||{}).problems||[];
 return h>4?`<div class="card" style="border-color:var(--bad);color:var(--bad);margin-top:12px"><b>⚠ The machine has not run for ${Math.round(h)} hours</b> (it should run every hour). Tell Claude.</div>`
  :dd>72?`<div class="card" style="border-color:var(--warn);color:var(--warn);margin-top:12px"><b>⚠ Market data is ${Math.round(dd/24)} days old</b>. Tell Claude.</div>`
  :pr.length?`<div class="card" style="border-color:var(--warn);margin-top:12px"><b style="color:var(--warn)">⚠ The last run finished, but ${pr.length} part(s) had a problem</b> (the rest worked).<ul class="mute" style="font-size:13px">${pr.map(p=>`<li>${esc(p)}</li>`).join("")}</ul></div>`:""});
const NEEDS=RF.needs||[];if(NEEDS.length)$("needsTab").textContent=`Needs you (${NEEDS.length})`;
// ── exchange-style positions (Blitz paper and the real copy) ──────────
const posOf=(p,lev)=>{const L=p.lev||lev,sd=String(p.side).toUpperCase()=="LONG"?1:-1,avg=p.avgEntry||p.entry||p.fill,notional=p.notional||(p.margin*L);
 return {...p,L,sd,avg,notional,tp:p.target??p.tp,sl:p.stop??p.sl,mark:p.mark||p.livePx||avg,liq:L>1?avg*(1-sd*(1/L-0.005)):null}};
const pnlOf=(q,px)=>Math.max(-q.margin,q.notional*(q.sd*(px/q.avg-1))-q.notional*0.001);
const railPos=(q,px)=>{const lo=q.lo||q.sl,hi=q.hi||q.tp;if(!hi||!lo)return null;const f=q.sd>0?(px-lo)/(hi-lo):(lo-px)/(lo-hi);return Math.max(0,Math.min(1,f))};
const pcs=v=>String(+(v*100).toFixed(3));
const ladderOf=q=>{if(!q.stopPct||!q.avg)return null;const e=q.avg,s=q.sd,t1=q.tgtPct||0.02;
 const L=[{lab:"stop",sub:fx(q.sl||e*(1-s*q.stopPct)),px:q.sl||e*(1-s*q.stopPct),k:"sl"},{lab:"entry",sub:fx(e),px:e,k:"en"}];
 L.push({lab:`target +${pcs(t1)}%`,sub:q.fullExit?"closes all":"half",px:q.tp||e*(1+s*t1),k:"tp",done:!!q.half});return L};
const ladderHTML=(q,L)=>{const lo=L[0].px,hi=L[L.length-1].px,f=px=>Math.max(0,Math.min(1,q.sd>0?(px-lo)/(hi-lo):(lo-px)/(lo-hi)));
 const one=(x,i)=>{const al=i==0?"left:0;transform:none;text-align:left":i==L.length-1?"left:100%;transform:translateX(-100%);text-align:right":`left:${(f(x.px)*100).toFixed(1)}%`;
  return `<span style="${al}" class="${x.k=="sl"?"s":""}"><b>${esc(x.lab)}</b><br>${esc(x.sub)}${x.k=="tp"?`<i class="pp"> · ${fx(x.px)}</i>`:""}</span>`};
 return `<div class="track"><div class="rail">${L.map(x=>`<span class="tk ${x.k}" style="left:${(f(x.px)*100).toFixed(1)}%"></span>`).join("")}<span class="mk" style="left:${(f(q.mark)*100).toFixed(1)}%"></span></div><div class="lad">${L.map(one).join("")}</div></div>`};
const unrOf=(p,lev)=>{if(p.unreal!=null&&isFinite(p.unreal))return +p.unreal;const q=posOf(p,lev);return pnlOf(q,q.mark)};   // the machine's own number when it has one
const posCard=(p,lev,acct)=>{const q=posOf(p,lev),pn=unrOf(p,lev),roe=pn/q.margin*100,c=pn>=0?"good":"bad",LD=ladderOf(q);if(LD){q.lo=LD[0].px;q.hi=LD[LD.length-1].px}
 return `<div class="pos ${q.sd>0?"L":"S"}" data-coin="${esc(q.coin)}" data-sd="${q.sd}" data-avg="${q.avg}" data-notional="${q.notional}" data-margin="${q.margin}" data-acct="${acct}" data-tp="${q.tp||""}" data-sl="${q.sl||""}" data-half="${q.half?1:0}" data-full="${q.fullExit?1:0}" data-lo="${q.lo||""}" data-hi="${q.hi||""}">
 <div class="ph"><span class="sym">${esc(q.coin)}USDT<small>Perp</small></span><span class="bdg ${q.sd>0?"L":"S"}">${q.sd>0?"Long":"Short"} ${q.L}x</span>${q.grade?`<span class="bdg A" title="the Arbiter's honest odds of +⟦TARGET⟧% before the stop when it graded this call">Grade ${esc(q.grade)} · ${pc(q.prob)}</span>`:""}${q.restored?`<span class="bdg" title="${esc(q.restored)}">restored from Binance</span>`:""}
 <span class="pnlbox"><span class="v upnl" style="color:var(--${c})">${pn>=0?"+":""}${usd(pn)}</span><span class="r roe" style="color:var(--${c})">on margin ${roe>=0?"+":""}${roe.toFixed(2)}%</span></span></div>
 <div class="pg"><div><span>Size</span><b>${fx(q.notional/q.avg)} ${esc(q.coin)}</b><div class="mute" style="font-size:12px">${usd(q.notional)}</div></div>
 <div><span>Entry price</span><b>${fx(q.avg)}</b></div><div><span>Mark price</span><b class="mark">${fx(q.mark)}</b></div><div><span>Margin</span><b>${usd(q.margin)}</b></div>
 <div><span>Target / stop</span><b style="color:var(--good)">${fx(q.tp)}</b> <b style="color:var(--bad)">${fx(q.sl)}</b></div><div><span>Open for</span><b>${q.t?ago(q.t):"–"}</b><div class="mute" style="font-size:12px">${q.maxHold?`time limit ${q.maxHold} h`:""}</div></div></div>
 <div class="liveest mute" style="font-size:12px;margin-top:6px"></div>
 ${LD?ladderHTML(q,LD):""}
 ${q.card?`<div class="ev">Why: ${(q.card.for||[]).length?"<b>"+q.card.for.map(esc).join(", ")+"</b> pointed this way":"no single kind of evidence stood out"}${(q.card.against||[]).length?"; against: "+q.card.against.map(esc).join(", "):""}</div>`:""}</div>`};
const stats=a=>{const c=(a||[]).filter(r=>r.usd!=null);const w=c.filter(r=>r.usd>0).length,tot=c.reduce((x,r)=>x+r.usd,0);
 return c.length?`<b>${c.length} trades</b> · ${w} won (${Math.round(100*w/c.length)}%) · total ${money(tot)} · average ${money(tot/c.length)}`:"no trades yet"};
const histTable=(C,lev)=>C.length?`<div class="scroll"><table class="hist"><tr><th>Trade</th><th>Entry → exit</th><th>Result</th><th>On margin</th><th>How it ended</th><th>Opened</th><th>Closed</th></tr>${C.map(r=>{const L=r.lev||lev,sd=String(r.side).toUpperCase()=="LONG"?1:-1,roe=r.margin?r.usd/r.margin*100:null,c=r.usd>=0?"good":"bad";
 return `<tr><td><b>${esc(r.coin)}</b> <span class="bdg ${sd>0?"L":"S"}">${sd>0?"Long":"Short"} ${L}x</span>${r.grade?` <span class="bdg A">${esc(r.grade)}</span>`:""}${r.restored?` <span class="bdg" title="${esc(r.restored)}">restored from Binance</span>`:""}</td><td>${fx(r.avgEntry||r.entry)} → ${fx(r.exitPx??r.exit)}</td><td style="color:var(--${c});font-weight:650">${r.usd>=0?"+":""}${usd(r.usd)}</td><td style="color:var(--${c})">${roe==null?"–":(roe>=0?"+":"")+roe.toFixed(1)+"%"}</td><td>${esc(r.how)}</td><td class="mute">${when(r.t)}</td><td class="mute">${when(r.exitT)}</td></tr>`}).join("")}</table></div>`:'<p class="mute">None yet.</p>';
const curveSvg=A=>{const p=A.curve;if(!p||p.length<2)return'<p class="mute">The equity chart appears after the first closed trade.</p>';
 const W=900,H=180,xs=p.map(q=>q[0]),ys=p.map(q=>q[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys,A.start)*0.98,y1=Math.max(...ys,A.start)*1.02;
 const Xf=x=>((x-x0)/(x1-x0||1))*W,Yf=y=>H-((y-y0)/(y1-y0||1))*H;const d=p.map((q,i)=>(i?"L":"M")+Xf(q[0]).toFixed(1)+","+Yf(q[1]).toFixed(1)).join("");
 return `<svg viewBox="0 0 ${W} ${H}" style="width:100%;height:180px"><line x1="0" x2="${W}" y1="${Yf(A.start)}" y2="${Yf(A.start)}" stroke="var(--line)" stroke-dasharray="4"/><path d="${d}" fill="none" stroke="var(--${A.equity>=A.start?"good":"bad"})" stroke-width="2"/></svg><div class="mute" style="font-size:12px">closed trades only; dashed line = start</div>`};
const exPanel=(A,lev,acct)=>{const unr=A.open.reduce((x,p)=>x+unrOf(p,lev),0),mu=A.open.reduce((x,p)=>x+(p.margin||0),0),eq=A.equity??(A.cash+unr);
 const Cc=A.closed.slice().sort((a,b)=>(b.exitT||0)-(a.exitT||0)),pm=Cc.filter(r=>r.pm);
 const tb=[["pos",`Positions (${A.open.length})`],["hist",`Trade history (${Cc.length})`],...(pm.length?[["pm",`Post-mortems (${pm.length})`]]:[]),["curve","Equity"]];
 return `<div class="xp" id="xp-${acct}"><div class="xbar"><div><span>Total equity</span><b>${usd(eq)}</b></div><div><span>Unrealized</span><b style="color:var(--${unr>=0?"good":"bad"})">${unr>=0?"+":""}${usd(unr)}</b></div><div><span>Margin in use</span><b>${usd(mu)}</b></div><div><span>Realized since start</span><b style="color:var(--${A.cash>=A.start?"good":"bad"})">${A.cash>=A.start?"+":""}${usd(A.cash-A.start)}</b></div>${A.open.length?`<div><span>Live estimate (exchange prices)</span><b class="liveeq mute" data-acct="${acct}" data-cash="${A.cash}">–</b></div>`:""}</div>
 <div class="xtabs">${tb.map(([k,t],i)=>`<button data-x="${k}" class="${i?"":"on"}">${t}</button>`).join("")}</div>
 <div class="xbody" data-xp="pos">${A.open.length?A.open.map(p=>posCard(p,lev,acct)).join(""):'<div class="card mute">No open positions.</div>'}</div>
 <div class="xbody" data-xp="hist" hidden><p class="mute" style="font-size:13px">${stats(A.closed)}</p>${histTable(Cc,lev)}</div>
 ${pm.length?`<div class="xbody" data-xp="pm" hidden>${pm.slice(0,20).map(r=>`<p style="font-size:13.5px"><b>${esc(r.coin)} ${esc(r.side)}</b> <span class="mute">${when(r.t)}</span>: ${esc(r.pm)}</p>`).join("")}</div>`:""}
 <div class="xbody" data-xp="curve" hidden>${curveSvg(A)}</div></div>`};
document.addEventListener("click",e=>{const b=e.target.closest(".xtabs button");if(!b)return;const P=b.closest(".xp");P.querySelectorAll(".xtabs button").forEach(x=>x.classList.toggle("on",x===b));P.querySelectorAll("[data-xp]").forEach(d=>d.hidden=d.dataset.xp!==b.dataset.x)});
const realOpen=()=>Object.values((X||{}).pos||{});
const realPos=p=>`<div style="margin-top:4px"><b>${esc(p.coin)} ${esc(p.side)}</b> ${p.qty} at ${fx(p.fill)} (${p.lev}x, margin ${usd(p.margin)}) · stop ${fx(p.stop)} · target ${fx(p.target)} <span class="mute">(${p.limOff?"take-profit trigger at the target; limit order off: "+esc(p.limOff):"resting limit order at the target, backup trigger just past it"})</span>${p.tEnd?` · time limit <b>${new Date(p.tEnd*1000).toISOString().slice(11,16)} UTC</b> <span class="mute">(${(p.timer||{}).armed?"your server closes it at that exact second":"GitHub closes it within minutes after"})</span>`:""}${p.error?` · <b style="color:var(--bad)">${esc(p.error)}</b>`:""}</div>`;
const FLOOR=RF.realFloor||{};
const moveTxt=()=>`started ${usd(X.start)}, ${FLOOR.deposits||FLOOR.withdrawals?`added ${usd(FLOOR.deposits)}, withdrawn ${usd(FLOOR.withdrawals)}`:"nothing added or withdrawn"}, trading result ${FLOOR.trading==null?"–":money(FLOOR.trading)}`;
const floorTxt=()=>`kill floor <b>${usd(FLOOR.floor)}</b> <span class="mute">(new trades stop below it until you press Resume; half of the money you put in (start + deposits - withdrawals), never below ${usd(FLOOR.codeMin)}, fixed in code${FLOOR.resumed?`; after your Resume ${esc(FLOOR.resumed)}: half the account then, plus half of later deposits`:""})</span>`;
// ── needs you (Now and Needs tabs read the same list) ───────────────
const needsList=full=>NEEDS.length?NEEDS.map(n=>`<div style="padding:8px 0;border-top:1px solid var(--line);font-size:14px">${esc(n.text)}<div>${(n.btn||[]).map(b=>btn(b[0],b[1],b[2])).join("")}</div></div>`).join(""):`<div class="mute">Nothing is waiting for you.</div>`;
const RCP=RF.receipts||{};
const receiptsHTML=()=>`${(RCP.held||[]).length?`<div style="margin-bottom:8px">${RCP.held.map(h=>`<div style="font-size:13.5px;padding:4px 0"><span class="tag near">held</span><b>${esc(h.name)}</b> since ${esc(h.since)}: ${esc(h.why)}</div>`).join("")}</div>`:""}
 ${(RCP.decisions||[]).length?`<div style="margin-bottom:10px"><div class="mute" style="margin-bottom:4px">Every decision you pressed, checked every hour (applied / queued for the next hourly run / reversed / waiting / withdrawn / expired / not picked up). GitHub check: ${esc(RCP.decisionsGithub||"-")}</div><div class="scroll"><table><tr><th>Decision</th><th>You pressed</th><th>State</th><th>Detail</th></tr>${RCP.decisions.map(r=>`<tr><td><b>${esc(r.kind)}: ${esc(r.name)}</b></td><td>${esc(r.at)} UTC</td><td><span class="tag ${r.state==="not picked up"?"far":r.state==="applied"?"validated":""}">${esc(r.state)}</span></td><td class="mute">${esc(r.detail)}</td></tr>`).join("")}</table></div></div>`:""}
 ${(RCP.log||[]).length?`<div class="scroll"><table><tr><th>Contestant</th><th>You decided</th><th>What became of it</th><th>Checked</th></tr>${RCP.log.map(r=>`<tr><td><b>${esc(r.name)}</b></td><td>${esc(r.at)} UTC</td><td>${esc(r.outcome)}</td><td class="mute">${esc(r.checked)} UTC</td></tr>`).join("")}</table></div>`:'<div class="mute">No Approve / Decline recorded yet.</div>'}`;
// ── NOW ─────────────────────────────────────────────────────────────
sec("tiles",()=>{const t=(lab,val,sub,col,go)=>`<div class="card"${go?` data-go="${go}" style="cursor:pointer"`:""}><div class="mute">${lab}</div><div class="big"${col?` style="color:var(--${col})"`:""}>${val}</div><div class="mute" style="font-size:13px">${sub}</div></div>`;
 const bp=CL.blitzStart?(CL.blitzEquity/CL.blitzStart-1)*100:null,rp=CL.realMoneyIn&&CL.realEquity!=null?CL.realEquity-CL.realMoneyIn:null,H_=D.healthSummary||{};
 return t("Blitz (paper)",usd(CL.blitzEquity),`${sgn(bp)} since ${usd(CL.blitzStart)}${CL.blitzFall&&CL.blitzFall.below<-1?` · <b style="color:var(--bad)">${sgn(CL.blitzFall.below)}</b> from its top (${usd(CL.blitzFall.peak)}, ${esc(CL.blitzFall.peakAt.slice(5))})`:""} · ${CL.blitzClosed??0} closed · ${(CL.blitzOpen||[]).length?"open: "+esc(CL.blitzOpen.join(", ")):"nothing open"}`,null,"accounts")
  +t("Real Binance (your money)",usd(CL.realEquity),`${rp==null?"–":money(rp)} since ${usd(CL.realMoneyIn)} put in · ${(CL.realOpen||[]).length?"open: "+esc(CL.realOpen.join(", ")):"nothing open"} · floor ${usd(CL.realFloor)}`,null,"accounts")
  +((RF.fluid||{}).born?t("The Arbiter's book (paper)",usd(RF.fluid.equity),`started ${usd(RF.fluid.start)} on ${esc(RF.fluid.born.slice(0,10))} · ${Object.keys(RF.fluid.hold||{}).length?Object.keys(RF.fluid.hold).length+" positions, long and short":"first positions at 00:00 UTC"}`,null,"arbiter"):"")
  +t("Needs you",NEEDS.length?NEEDS.length+" thing"+(NEEDS.length>1?"s":""):"Nothing",NEEDS.length?"see below":"no decision waiting",NEEDS.length?"bad":"good","needs")
  +t("Health",esc(H_.overall||"–"),`${(H_.checks||[]).filter(c=>c[1]=="OK").length}/${(H_.checks||[]).length} checks OK · ${esc(H_.at||"")} UTC`,{OK:"good",WARN:"warn",FAIL:"bad"}[H_.overall],"healthtab")});
sec("nowNeeds",()=>NEEDS.length?card(`Needs you (${NEEDS.length})`,needsList(),"bad"):"");
sec("chain",()=>{const S=NW.sides||{},B2=NW.bar||{},CA=NW.call||{},step=(t,body)=>`<div class="card"><h3 style="margin:0 0 6px">${t}</h3>${body}</div>`;
 const side=n=>{const v=S[n];if(!v)return"";return `<div style="margin:8px 0 10px"><div style="font-size:15.5px"><b style="color:var(--${v.on&&!v.newPaused?"good":"bad"})">${n=="short"?"Shorts":"Longs"} ${v.on?"ON":"OFF"}</b> · ${esc(v.sentence)}</div>
  <div class="kv3"><span>Exam</span><div>${esc(v.exam)}</div><span>Live record in this market state</span><div>${esc(v.state)}</div><span>Verdict</span><div><b>${esc(v.verdict)}</b></div></div>${(v.gates||[]).length?`<div class="mute" style="font-size:13px;margin-top:4px">Also active on new shorts: ${v.gates.map(esc).join("; ")}</div>`:""}</div>`};
 const bar=n=>{const b=B2[n]||{};return `<div style="margin:6px 0"><b>${n}s</b>: ${esc(b.why||"no live record yet")}${b.warning?` · <b style="color:var(--warn)">warning: ${esc(b.warning)}</b>`:""}<div class="mute" style="font-size:13px">Blitz takes a ${n} call when its honest odds reach break-even + ${pts(b.bAdd)} and two kinds of evidence agree (grade B); grade A needs break-even + ${pts(b.aMargin)}${b.proven?" (half margin: this side has a proven live record)":""}.</div></div>`};
 const calls=(CA.calls||[]).length?`<div class="scroll"><table><tr><th>Coin</th><th>Side</th><th>Grade</th><th>Honest odds</th><th>Bar (B / A)</th></tr>${CA.calls.map(c=>`<tr><td><b>${esc(c.coin)}</b></td><td>${esc(c.side)}</td><td>${esc(c.grade)}</td><td><b>${pc(c.pt)}</b></td><td>${pc(c.needB)} / ${pc(c.needA)}</td></tr>`).join("")}</table></div><div class="mute" style="font-size:12.5px">Graded calls of the hour ${when(CA.t)} (${esc(RGN[CA.regime]||CA.regime||"")} market), best expected value first. Blitz takes the first it can, one trade at a time.</div>`
  :`<div>No graded call in the newest hour${CA.t?` (${when(CA.t)})`:""}.</div>${(CA.near||[]).length?`<div class="mute" style="font-size:13px;margin-top:4px">Closest candidates (approximate: the scan's odds, corrected the same way): ${CA.near.map(x=>`${esc(x.side)} ${esc(x.coin)} ${pc(x.odds)} vs bar ${pc(x.needB)} (${esc(x.why)})`).join(" · ")}</div>`:""}`;
 const bo=(BL&&BL.open)||[],bl=BL?(BL.closed||[]).slice().sort((a,b)=>(b.exitT||0)-(a.exitT||0))[0]:null;
 const blitz=bo.length?bo.map(p=>posCard(p,20,"blitz-now")).join(""):`<div>No trade open.${NW.blitzNow&&NW.blitzNow.at?` <span class="mute">Last look ${esc(NW.blitzNow.at)} UTC.</span>`:""}</div>${bl?`<div class="mute" style="font-size:13px;margin-top:4px">Last trade: ${esc(bl.side)} ${esc(bl.coin)} closed ${when(bl.exitT)}, ${money(bl.usd)} (${esc(bl.how)})${bl.restored?' · <span class="bdg">restored from Binance</span>':""}</div>`:""}`;
 const ro=realOpen();
 const real=!X||!X.mode?`<div class="mute">The real copy is not connected.</div>`:`<div>Account <b>${usd(X.equity)}</b> (${moveTxt()}) · ${floorTxt()}</div>${X.paused?`<div style="color:var(--bad)"><b>Paused:</b> ${esc(X.paused)}</div>`:""}${ro.length?ro.map(realPos).join(""):`<div class="mute" style="margin-top:4px">No open position.</div>`}<div class="mute" style="font-size:12px;margin-top:4px">Checked with Binance ${esc(X.at||"")} UTC.</div>${RF.btcRule?`<div class="mute" style="font-size:12.5px;margin-top:4px">BTC calls are skipped while the real account is too small for a BTC order (${RF.btcRule.need!=null?`needs a wallet of about ${usd(RF.btcRule.need)}; now ${usd(RF.btcRule.wallet)}`:"minimum not known yet"}). It comes back by itself. Skipped in the last 7 days: ${RF.btcRule.n7}.</div>`:""}`;
 return step("1 · Market state",`<div>Bitcoin's trend and temperature: <b>${esc(NW.regimePlain||"–")}</b>. Each side's live record is judged separately in each of the four market states.</div>`)
  +step("2 · Side switch",`<p class="help" style="margin:0">Only one rule switches a side on or off. Its most specific evidence wins: the live record in this market state, then the overall live record, then the exam.</p>${side("short")}${side("long")}`)
  +step("3 · The bar <span class=\"tag\">one tracker: live adjustment (adapt2)</span>",`<p class="help" style="margin:0">Break-even = (stop + costs) ÷ (+⟦TARGET⟧% + stop), costs ${B2.fee??"–"}% a round trip. The live adjustment compares the honest odds with what really happened over the last 30 separate market moves and moves the margin by at most 8 points either way.</p>${bar("short")}${bar("long")}`)
  +step("4 · Latest call",calls)
  +step("5 · What Blitz did",blitz)
  +step("6 · What Binance holds",real)});
sec("context",()=>{const CLm=D.climate||{},f=(((CLm.now||{}).market)||{})["3d"],v=(((CLm.horizons||{})["3d"]||{}).market||{}).verdict,SH=D.shocks||{},LV=["quiet","watch","alarm","severe"],ev=(RF.events||{}).upcoming||[],now=Date.now()/1000,b=RF.brief;
 return `<div class="mini">`+card("Market weather",(()=>{const X=RF.weather||{},M=X.market||{},Q=X.score||{},H3=(CLm.horizons||{})["3d"]||{},D3=H3.market||{},hit=x=>x&&x.hit!=null?pc(x.hit):"–",word=r=>r==null?"":r<.75?"much calmer than the last month":r<.92?"calmer than the last month":r<=1.08?"about as usual":r<=1.3?"wilder than the last month":"much wilder than the last month",
    row=(h,l)=>M[h]?`<tr><td>${l}</td><td><b>${M[h].move}%</b></td><td>${word(M[h].ratio)}</td><td>${(Q[h]||{})["365"]!=null?`${Q[h]["365"]}%`:"–"}</td></tr>`:"";
    const co=Object.entries(X.coins||{}).sort((a,b)=>b[1].ratio-a[1].ratio);
    return `<div style="margin-top:4px"><b>How much will prices move?</b></div>${M["24"]?`<div class="scroll"><table><tr><th>Next</th><th>Usual daily move</th><th></th><th>Error cut*</th></tr>${row("8","8 hours")}${row("24","day")}${row("72","3 days")}</table></div>${co.length>5?`<div class="mute" style="font-size:12.5px">Heating up most: ${co.slice(0,3).map(c=>esc(c[0])).join(", ")}. Calming most: ${co.slice(-3).map(c=>esc(c[0])).join(", ")}.</div>`:""}<div class="mute" style="font-size:12.5px">* Live score, last 12 months: how much smaller its error is than assuming the last week repeats.</div>`:`<div class="mute">First forecast at the next hourly run.</div>`}
    <div style="margin-top:8px"><b>Which way?</b> ${f?`up ${pc(f.up)} · sideways ${pc(f.side)} · down ${pc(f.down)}`:"–"} <span class="tag ${v=="proven"?"champion":"dead"}">${v=="proven"?"passed its test":"not proven"}</span></div><div class="mute" style="font-size:12.5px">Right on ${hit(D3.model)} of ${D3.days||"–"} unseen days (3 days ahead); guessing by frequency: ${hit(D3.climatology)}. Tested again on Dec 23 and failed again, so nothing uses it to pick a side.</div>
    <div class="mute" style="font-size:12.5px;margin-top:8px"><b>What it is for:</b> "how much" races for a place in the Arbiter&rsquo;s odds (Testing tab, data families: weather) and is written next to every squeeze-engine trade. It changes Blitz only if it wins that race and you press Approve.</div>`})())
  +card("Shock alarm",`<div style="margin-top:4px">Now: <b>${SH.now?LV[SH.now.level]:"–"}</b></div><div class="mute" style="font-size:12.5px">Learning only: it records every alarm and what followed; it changes no exit or trade.</div>`)
  +card("Coming up",ev.filter(x=>x.t>=now-6*3600).slice(0,6).map(x=>`<div class="mute" style="font-size:13px">${new Date(x.t*1000).toISOString().slice(0,16).replace("T"," ")} UTC · ${esc(x.name)}</div>`).join("")+`<div class="mute" style="font-size:12.5px;margin-top:4px">Only Fed rate decisions act on trades (no new shorts in the 8 hours before; shown in step 2 when one is near).</div>`)
  +(b&&b.brief?card("AI market brief",`<div style="font-size:13.5px;margin-top:4px">${esc(b.brief)}</div><div class="mute" style="font-size:12.5px">Written ${ago(b.t)} ago from the newest headlines. Does not trade.</div>`):"")+`</div>`});
// ── ACCOUNTS ────────────────────────────────────────────────────────
sec("pairCards",()=>{const bc=(BL&&BL.closed)||[],bw=bc.filter(r=>r.usd>0).length,rc=(X&&X.closed)||[],rw=rc.filter(r=>(r.usd||0)>0).length;
 const kv=rows=>`<div class="kv2">${rows.map(([a,b])=>`<span>${a}</span><b>${b}</b>`).join("")}</div>`;
 return card("Blitz (paper)",BL?kv([["Account now",usd(BL.equity)],["Started",`${usd(BL.start)} on ${esc((BL.born||"").slice(0,10))}`],["Since start",colPct((BL.equity/BL.start-1)*100)],...(CL.blitzFall?[["Highest point",`${usd(CL.blitzFall.peak)} on ${esc(CL.blitzFall.peakAt)}${CL.blitzFall.below<0?` · now ${colPct(CL.blitzFall.below)} from it`:""}`],...(CL.blitzFall.sinceReal!=null?[[`Since your real account started (${esc(CL.blitzFall.realFrom)})`,`${colPct(CL.blitzFall.sinceReal)} (from ${usd(CL.blitzFall.realThen)})`]]:[])]:[]),["Closed trades",`${bc.length} · ${bc.length?Math.round(100*bw/bc.length):0}% won`],["Open",(BL.open||[]).map(p=>esc(p.side+" "+p.coin)).join(", ")||"nothing"],["Size","30% of the account as margin, 20x (fixed)"]]):'<div class="mute">Not started.</div>')
  +card("Real Binance (your money)",X&&X.mode?kv([["Account now",usd(X.equity)],["Started",`${usd(X.start)} on ${esc((X.startedAt||"").slice(0,10))}`],["Added / withdrawn",FLOOR.deposits||FLOOR.withdrawals?`added ${usd(FLOOR.deposits)} · withdrawn ${usd(FLOOR.withdrawals)}`:"none"],["Trading result",FLOOR.trading!=null?`${money(FLOOR.trading)}${FLOOR.moneyIn>0?` (${sgn(FLOOR.trading/FLOOR.moneyIn*100)})`:""}`:"–"],["Closed trades",`${rc.length} · ${rc.length?Math.round(100*rw/rc.length):0}% won`],["Open",realOpen().map(p=>esc(p.side+" "+p.coin)).join(", ")||"nothing"],["Kill floor",`${usd(FLOOR.floor)} (never below ${usd(FLOOR.codeMin)})`]]):`<div class="mute">${X&&X.error?"Problem: "+esc(X.error):"Not connected."}</div>`,X&&(X.paused||X.alarm)?"bad":"warn")});
sec("pairTable",()=>{const P=RF.pairs||[];if(!P.length)return'<p class="mute">No Blitz trade since the real account started.</p>';
 const res=(o,usdOk)=>o?`${o.usd==null?"–":money(o.usd)}${o.roe!=null?` <span class="mute">(${o.roe>=0?"+":""}${o.roe}%)</span>`:""}`:"–";
 const sm=t=>`<div class="mute" style="font-size:12px;white-space:normal">${esc(String(t).replace(/ at None\b/g,""))}</div>`;
 return `<div class="scroll"><table><tr><th>Signal hour</th><th>Trade</th><th>Blitz paper</th><th>Real Binance</th></tr>${P.map(p=>{const a=p.paper,r=p.real;
  return `<tr><td class="mute" style="white-space:nowrap">${p.t?when(p.t):"–"}</td><td style="white-space:nowrap"><b>${esc(p.coin)}</b> ${esc(p.side)}${a&&a.restored?`<div><span class="bdg" title="${esc(a.restored)}">restored from Binance</span></div>`:""}</td><td>${a?(a.open?"open":res(a))+sm(a.open?"still open":a.how||""):"–"}</td><td>${r?(r.closed?res(r):"open")+sm((r.closed?r.how||"":"still open")+(r.delayMin!=null?` · filled ${r.delayMin} min after the signal hour closed`:"")):`<span class="mute">${esc(p.status)}</span>`}</td></tr>`}).join("")}</table></div>`});
sec("gapBox",()=>{const G=RF.gap||{};if(!G.n)return card("Why a real target win is smaller than Blitz's nominal target",`<p class="mute">No trade has closed at its target on both accounts yet.</p>`);
 return card(`Why a real target win lands near ${G.realNet>=0?"+":""}${G.realNet}% and not +${G.nominal}%`,`<p style="font-size:14px;margin:6px 0">Blitz sets its target from the price it read when it decided: +${G.nominal}% on the margin at 20x. The real order fills later, on average <b>${G.delayMin} minutes</b> after the signal hour closed (${G.delayLo}–${G.delayHi} min), at a price that has usually moved part of the way already: measured from the real fill, the same target was only <b>+${G.fromFill}%</b> on the margin away. Binance fees and slippage took about <b>${G.realCost} points</b> more. So a real target win booked <b>${G.realNet>=0?"+":""}${G.realNet}%</b> on average. Blitz's paper books the same win at <b>${G.paperNet==null?"–":(G.paperNet>=0?"+":"")+G.paperNet+"%"}</b> (it takes the real fill and charges its assumed trading cost).</p><div class="mute" style="font-size:12.5px">Measured on ${G.n} trade${G.n==1?"":"s"} that both accounts closed at the target.</div>`,"acc")});
sec("blitzBox",()=>BL?exPanel(BL,20,"blitz"):'<p class="mute">Blitz starts on the next run.</p>');
sec("realBox",()=>{if(!X||!X.mode)return`<div class="card mute">${X&&X.error?"<b>Problem:</b> "+esc(X.error):"Not connected yet."}</div>`;
 const cl=(X.closed||[]).slice().reverse().map(c=>`<tr><td>${esc(c.closedAt)} UTC</td><td>${esc(c.coin)} ${esc(c.side)}</td><td>${fx(c.fill)}</td><td>${fx(c.exit)}</td><td style="font-size:12.5px">${esc(String(c.how||"").replace(/ at None$/,""))}</td><td>${money(c.usd)}${c.margin&&c.usd!=null?` <span class="mute">(${(c.usd/c.margin*100).toFixed(1)}%)</span>`:""}</td></tr>`).join("");
 const sk=Object.values(X.skipped||{}).slice(-6).reverse().map(k=>`<div class="mute" style="font-size:12.5px">${esc(k.at)} UTC ${esc(k.coin)} ${esc(k.side)}: not copied (${esc(k.why)})</div>`).join("");
 return `<div class="card" style="border-left:4px solid var(--${X.paused||X.error||X.alarm?"bad":"good"})"><div>Account <b>${usd(X.equity)}</b> · ${moveTxt()} (start on ${esc(X.startedAt||"")} UTC)${FLOOR.transfersError?` <span class="mute">(deposit check failed: ${esc(FLOOR.transfersError)})</span>`:""} · ${floorTxt()}</div>
  ${X.ownerPaused?`<div style="margin-top:6px"><b>Copying is off:</b> ${esc(X.ownerPaused)}. Paper Blitz goes on; your money stays where it is.</div>`:""}${X.paused?`<div style="margin-top:6px"><b style="color:var(--bad)">Paused:</b> ${esc(X.paused)}</div>`:""}${X.error?`<div style="margin-top:6px"><b style="color:var(--bad)">Problem (${esc(X.errorAt||"")}):</b> ${esc(X.error)}</div>`:""}${X.alarm?`<div style="margin-top:6px"><b style="color:var(--bad)">Alarm:</b> ${esc(X.alarm)}</div>`:""}
  ${(X.unknown||[]).length?`<div style="margin-top:6px;color:var(--bad)">Open on Binance but not opened by Volvox (left alone): ${esc(X.unknown.join(", "))}</div>`:""}
  <h3>Open</h3>${realOpen().length?realOpen().map(realPos).join(""):'<div class="mute">No open trade.</div>'}
  ${cl?`<h3>Closed (results from Binance)</h3><div class="scroll"><table><tr><th>Closed</th><th>Trade</th><th>Entry</th><th>Exit</th><th>How</th><th>Result (on margin)</th></tr>${cl}</table></div>`:""}${sk?`<h3>Not copied</h3>${sk}`:""}
  <p class="mute" style="font-size:12.5px;margin-top:8px">Cross margin: the trade is about 6x the account; Blitz's stop sits on Binance as a trigger and its target as a resting limit order, so Binance closes the trade itself; a trade still open at Blitz's time limit is closed by your server at that second. Everything here comes from Binance. Checked ${esc(X.at||"")} UTC.</p></div>`});
sec("monthly",()=>{const acc={},add=(name,m,u,start)=>{const k=m+"|"+name,o=acc[k]||(acc[k]={m,name,n:0,w:0,usd:0});o.n++;if(u>0)o.w++;o.usd+=u};
 ((BL&&BL.closed)||[]).forEach(r=>{if(r.exitT&&r.usd!=null)add("Blitz (paper)",new Date(r.exitT*1000).toISOString().slice(0,7),r.usd)});
 ((X&&X.closed)||[]).forEach(r=>{if(r.closedAt&&r.usd!=null)add("Real Binance",String(r.closedAt).slice(0,7),r.usd)});
 const rows=Object.values(acc).sort((a,b)=>b.m.localeCompare(a.m)||a.name.localeCompare(b.name));if(!rows.length)return'<p class="mute">The first month appears after the first closed trade.</p>';
 return `<div class="scroll"><table><tr><th>Month</th><th>Account</th><th>Trades</th><th>Won</th><th>Result</th></tr>${rows.map(o=>`<tr><td>${o.m}</td><td>${esc(o.name)}</td><td>${o.n}</td><td>${o.w} (${Math.round(o.w/o.n*100)}%)</td><td>${money(o.usd)}</td></tr>`).join("")}</table></div>`});
// ── ARBITER ─────────────────────────────────────────────────────────
const B2=NW.bar||{},AUC=RF.recal||{},MD=RF.model||{},SS0=RF.shadowStats||{};
sec("arbNow",()=>{const S=NW.sides||{},cr=RF.callRateBySide||{},gr=s=>((cr[s]||{}).A??0)+((cr[s]||{}).B??0),on=["short","long"].filter(s=>(S[s]||{}).on),off=["short","long"].filter(s=>S[s]&&!S[s].on);if(!on.length&&!off.length)return"";
 return card(on.length?`Open for new trades: ${on.map(s=>s+"s").join(" and ")}`:`<span style="color:var(--bad)">Nothing can be traded right now: shorts and longs are both switched off</span>`,
  `<div style="font-size:14px;margin-top:4px">${off.length?off.map(s=>`<p style="margin:6px 0"><b>${s}s off</b>, decided by ${esc({state:"their live record in this market",overall:"their overall live record",changepoint:"the changepoint detector",exam:"the exam of the last weekly training"}[S[s].source]||"their record")}: ${esc(S[s].reason||"")}. ${esc(S[s].back||"")}</p>`).join("")+`<p class="mute" style="margin:6px 0">The Arbiter&rsquo;s book, below, takes longs without this switch.</p>`:"No side is switched off."}</div>`)});
sec("arbTiles",()=>{const t=(lab,val,sub)=>`<div class="card"><div class="mute">${lab}</div><div class="big" style="font-size:20px">${val}</div><div class="mute" style="font-size:12.5px">${sub}</div></div>`,cr=RF.callRateBySide||{},bs=RF.blitzBySide||{};
 const wk=((BL&&BL.closed)||[]).concat((BL&&BL.open)||[]).filter(r=>r.t&&r.t>Date.now()/1000-7*86400);
 return t("Blitz trades a day (last 7 days)",(wk.length/7).toFixed(1),`${wk.filter(r=>String(r.side).toUpperCase()=="SHORT").length} short, ${wk.filter(r=>String(r.side).toUpperCase()=="LONG").length} long: what really traded`)
  +t("Blitz's record by side (all time)",["short","long"].map(s=>bs[s]?`${s}s ${bs[s].won}%`:"").filter(Boolean).join(" · ")||"–",["short","long"].map(s=>bs[s]?`${s}s: ${bs[s].n} trades, average ${bs[s].avgRoe>=0?"+":""}${bs[s].avgRoe}% on the margin, ${money(bs[s].usd)}`:"").filter(Boolean).join("<br>")||"no closed trades")
  +t("Graded calls a day (7 days, before the side switch)",`short ${(((cr.short||{}).A??0)+((cr.short||{}).B??0)).toFixed(1)} · long ${(((cr.long||{}).A??0)+((cr.long||{}).B??0)).toFixed(1)}`,`the Arbiter's own A+B grades in its ledger, one per coin, side and 6 hours (A: short ${(cr.short||{}).A??0}, long ${(cr.long||{}).A??0}). Graded to keep the record growing: a side that is off is NOT traded, and Blitz takes at most one at a time`)
  +t("Ranking power of the odds (30 days)",["short","long"].map(s=>(AUC[s]||{}).auc30!=null?`${s} ${AUC[s].auc30}`:"").filter(Boolean).join(" · ")||"–","0.5 = higher odds do not mean more wins; 1.0 = perfect")});
sec("arbTracker",()=>card(`The one tracker that moves the bar <span class="tag">live adjustment (adapt2)</span>`,`<div class="mute" style="font-size:13px;margin:4px 0 6px">Every familiar candidate near or above break-even is scored 48 hours later, one per coin, side and 6 hours, and compared with the honest odds it was given. Calls hitting less often than predicted raise the margin; more often lower it; at most 8 points either way; judged on the last 30 separate market moves, needs at least 10. Blitz and the real account trade on this bar.</div>
 ${["short","long"].map(s=>{const b=B2[s]||{};return `<div style="margin:4px 0"><b>${s}s</b>: ${b.hit!=null?`hit <b>${pc(b.hit)}</b> vs predicted <b>${pc(b.pred)}</b> over ${b.n} separate market moves → margin ${pts(b.adj)}`:esc(b.why||"no record yet")}${b.warning?` · <b style="color:var(--warn)">warning: ${esc(b.warning)}</b>`:""}</div>`}).join("")}
 <div class="mute" style="font-size:12.5px;margin-top:6px">Two other records exist and are labelled where they act: the overall live record (used only by the side switch, below) and an older adjustment used by the research records. Neither moves Blitz's bar.</div>`));
sec("arbOdds",()=>{const one=s=>{const v=AUC[s]||{},T=v.table||[];return `<div class="card"><b>${s}s</b> <span class="mute" style="font-size:12.5px">${v.moves??"–"} separate market moves${v.version?` · version ${esc(v.version)}`:""}</span>${T.length?`<div class="scroll"><table style="margin-top:6px"><tr><th>Odds before correction</th><th>It predicted</th><th>Really won</th><th>Separate bets</th></tr>${T.map(b=>`<tr><td>${esc(b.bucket)}</td><td>${pc(b.predicted)}</td><td style="color:var(--${b.actual>=b.predicted-0.03?"good":"bad"})">${pc(b.actual)}</td><td>${(+b.n_eff).toFixed(0)}</td></tr>`).join("")}</table></div>`:'<div class="mute">No scored calls yet.</div>'}</div>`};
 return `<p class="help">The brain's raw odds are corrected by what really happened to past calls at each odds level ("recal", promoted Dec 8 with your approval). The table shows why: before correction the odds were off by this much. The odds shown everywhere else on this page are the corrected ones.</p><div class="mini">${one("short")}${one("long")}</div>`});
sec("arbSides",()=>{const S=NW.sides||{},RO=RF.regimeOverride||{},OV=RF.override||{},SS=RF.shadowStats||{};
 return ["short","long"].map(s=>{const v=S[s]||{},ro=RO[s]||{},ss=SS[s],ex=(MD[s]||{}).exam;
  return card(`${s=="short"?"Shorts":"Longs"}: <span style="color:var(--${v.on?"good":"bad"})">${v.on?"ON":"OFF"}</span>`,`<div style="font-size:14px;margin:4px 0">${esc(v.sentence||"")}</div>
   <h3>1. Live record in each market state (decides first)</h3>${Object.keys(ro).length?`<div class="scroll"><table><tr><th>Market state</th><th>Separate moves</th><th>Hit</th><th>Break-even</th><th>Average a call</th><th>Verdict</th></tr>${Object.entries(ro).map(([g,x])=>`<tr><td>${esc(RGN[g]||g)}${g==RF.regimeNow?" <b>(now)</b>":""}</td><td>${x.n}</td><td>${pc(x.hit)}</td><td>${pc(x.be)}</td><td>${x.avg>=0?"+":""}${x.avg}%</td><td><b style="color:var(--${x.live?"good":"bad"})">${x.live?"on":"off"}</b></td></tr>`).join("")}</table></div>`:""}<div class="mute" style="font-size:12.5px">A state gets a verdict at 15 separate market moves (30 to switch a side off). Now: ${esc(v.state||"–")}.</div>
   <h3>2. Overall live record (only when the state has no verdict)</h3><div style="font-size:13.5px">${OV[s]?`<b>${OV[s].live?"on":"off"}</b>: ${esc(OV[s].why)}`:"no verdict (needs 10 separate market moves)"}${ss?`<div class="mute" style="font-size:12.5px">Latest record: ${ss.recentN} calls in ${ss.moves} separate market moves, hit ${pc(ss.hit)} vs break-even ${pc(ss.be)}, average ${ss.avg>=0?"+":""}${ss.avg}%.${OV[s]&&ss.moves>=10&&!((ss.avg>0.15&&ss.hit>=ss.be+0.03&&ss.hitMoves>=ss.be+0.03)||(ss.avg<0&&ss.hit<ss.be))?" Neither clearly good nor clearly bad, so the earlier verdict stands.":""}</div>`:""}</div>
   <h3>3. Exam (only when no live record has a verdict)</h3><div style="font-size:13.5px">${esc(v.exam||"–")}</div>`)}).join("")});
sec("arbFluid",()=>{const S=RF.fluid||{},H=S.history||{},E=S.exam||{},hold=Object.entries(S.hold||{}).sort((a,b)=>b[1]-a[1]),L=hold.filter(x=>x[1]>0),N=hold.filter(x=>x[1]<0).reverse(),sum=x=>x.reduce((a,b)=>a+Math.abs(b[1]),0),sg=v=>`${v>=0?"+":""}${v}%`,day=d=>new Date(d*864e5).toISOString().slice(0,10),names=x=>x.map(([c,w])=>`${esc(c)} ${(Math.abs(w)*100).toFixed(1)}%`).join(", ");
 return `<p class="help">The Arbiter judges in two ways. The fast judge above gives odds of +⟦TARGET⟧% and feeds Blitz one trade at a time. This is its slow judge: every day at 00:00 UTC it gives each of the 24 most traded coins a verdict between short and long and holds them all as one book, so it is in the market on both sides at once and needs no on/off switch. Three arms: longs that fill up with a rising trend and empty without one, pairs (the best-looking coins long against the worst-looking short, about equal money), and the calm-trend shorts for falls.</p>`
 +card(S.born?`Paper account ${usd(S.equity)} <span class="tag">started ${usd(S.start)} on ${esc((S.born||"").slice(0,10))}</span>`:"Starts at the next hourly run",`${S.born?`<div style="font-size:14px;margin-top:4px">${hold.length?`Holding <b>${L.length} longs</b> (${sum(L).toFixed(2)}x of the account) and <b>${N.length+(S.shorts||[]).length} shorts</b> (${(sum(N)+.5*(S.shorts||[]).length).toFixed(2)}x). ${S.ordersADay!=null?`<b>${S.ordersADay} orders a day</b> lately (each a small change, about 1% of the account; Blitz made about 4.4 full trades).`:""} Book ${money(S.bookUsd)}, calm-trend shorts ${money((S.shortUsd||0)+(S.shortOpenUsd||0))} so far.`:"The first positions are set at the next 00:00 UTC."}</div>
 ${L.length?`<div style="font-size:13.5px;margin-top:4px"><b style="color:var(--good)">Long</b> ${names(L)}</div>`:""}${N.length?`<div style="font-size:13.5px;margin-top:2px"><b style="color:var(--bad)">Short</b> ${names(N)}</div>`:""}${(S.shorts||[]).length?`<div style="font-size:13.5px"><b style="color:var(--bad)">Calm-trend shorts</b> ${S.shorts.map(esc).join(", ")}</div>`:""}
 ${(S.orders||[]).length?`<details style="margin-top:6px"><summary class="mute">Last orders</summary><div class="scroll"><table><tr><th>Day</th><th>Coin</th><th>From</th><th>To</th></tr>${[...S.orders].reverse().map(o=>`<tr><td>${day(o[0])}</td><td>${esc(o[1])}</td><td>${(o[2]*100).toFixed(1)}%</td><td>${(o[3]*100).toFixed(1)}%</td></tr>`).join("")}</table></div></details>`:""}`:""}
 <h3>What it did in history, after costs</h3><div class="scroll"><table><tr><th>Years</th><th>Year by year</th><th>Rising market, a year</th><th>Flat</th><th>Falling</th><th>Worst fall</th></tr>${(H.stats||[]).map(e=>`<tr><td><b>${esc(e[0])}</b><div class="mute" style="font-size:12px">${esc(e[1])}</div></td><td>${e[4].map(sg).join(", ")}<div class="mute" style="font-size:12px">${esc(e[5])}</div></td>${[6,7,8].map(i=>`<td style="color:var(--${e[i]>=0?"good":"bad"})">${sg(e[i])}</td>`).join("")}<td>${e[3]}%</td></tr>`).join("")}</table></div>
 <div class="mute" style="font-size:12.5px;margin-top:6px">The pairs arm passed a test fixed in advance on 2017-22. How the arms are joined was chosen after seeing them, so expect less than history shows. About 4 in 10 months lose: a bad one (1 in 20) was -9% to -11%, the worst ever -23%. The calm-trend shorts are not proven yet, and without them 2022 would have been -33%. ${S.day30!=null?`Day-${S.needDays} check: ${sg(S.day30)}, ${E.pass?"passed, see Needs you":"below its normal range, stays on paper"}.`:`Safety check at day ${S.needDays}: not below ${H.floor30}% (now day ${E.days??0}${E.ret!=null?`, ${sg(E.ret)}`:""}). Then it comes to you under Needs you.`} It opens no Blitz or real trade. On Binance it needs its own small-position size and about $1,000, because the smallest order there is $5 to $50 a coin.</div>`)});
sec("arbCalm",()=>{const S=RF.calm||{},E=S.exam||{},H=S.history||{},N=S.need||[],D=t=>new Date(t*1000).toISOString().slice(0,16).replace("T"," ");
 return `<p class="help">Its own trigger, its own exit, its own record. It trades only coins calm enough (daily move up to 2.5%) for a 4% stop to sit outside the daily noise. Long: first close above the coin's 7-day high while Bitcoin is above its 50-day average. Short: first close below the 7-day low while Bitcoin is below it and longs still pay the funding. Stop 4%, trailed 8% behind the best price, 30 days at most. Flat paper size: 2% of its account at the stop.</p>`
 +card(S.born?`Paper account ${usd(S.equity)} <span class="tag">started ${usd(S.start)} on ${esc((S.born||"").slice(0,10))}</span>`:"Starts at the next hourly run",`<div style="font-size:14px;margin-top:4px">${S.btcUp==null?"":S.btcUp?"Bitcoin is above its 50-day average: <b>longs</b> may open.":"Bitcoin is below its 50-day average: <b>shorts</b> may open."} ${S.scanned?`Calm enough now: ${(S.calmNow||[]).length} of ${S.scanned} coins${(S.calmNow||[]).length?` (${S.calmNow.map(esc).join(", ")})`:""}.`:""}</div>
 <div class="scroll"><table style="margin-top:6px"><tr><th>Side</th><th>History test (data it was not chosen on)</th><th>Live paper trades</th><th>Live result a trade</th><th>Verdict</th></tr>${["long","short"].map(s=>{const h=H[s]||{},e=E[s]||{};return `<tr><td><b>${s}s</b></td><td>+${h.mean}% in ${h.n} trades<div class="mute" style="font-size:12px">${esc(h.eras||"")}. Not proven: chance of luck about ${pc(h.p)} after correcting for the tests tried</div></td><td>${e.n??0}</td><td>${e.mean!=null?`${e.mean>=0?"+":""}${e.mean}%`:"–"}</td><td>${e.pass?"<b>passed: see Needs you</b>":`racing: judged every ${N[0]} closed trades; needs ${N[1]}+ separate weeks and a chance of luck of ${pc(N[2])} or less${e.p!=null?` (last look ${pc(e.p)})`:""}`}</td></tr>`}).join("")}</table></div>
 ${(S.open||[]).length?`<h3>Open</h3><div class="scroll"><table><tr><th>Trade</th><th>Since (UTC)</th><th>Entry</th><th>Now</th><th>Stop</th></tr>${S.open.map(p=>`<tr><td>${esc(p.coin)} ${esc(p.side)}</td><td>${D(p.t)}</td><td>${(+p.entry).toPrecision(6)}</td><td>${(+p.mark).toPrecision(6)} (${(p.sd*(p.mark/p.entry-1)*100).toFixed(1)}%)</td><td>${(+p.stop).toPrecision(6)}</td></tr>`).join("")}</table></div>`:""}
 ${(S.closed||[]).length?`<h3>Last closed</h3><div class="scroll"><table><tr><th>Trade</th><th>Opened (UTC)</th><th>How it ended</th><th>Result after costs</th></tr>${[...S.closed].reverse().map(x=>`<tr><td>${esc(x.coin)} ${esc(x.side)}</td><td>${D(x.t)}</td><td>${esc(x.how)}</td><td style="color:var(--${x.ret>=0?"good":"bad"})">${x.ret>=0?"+":""}${(x.ret*100).toFixed(2)}%</td></tr>`).join("")}</table></div>`:""}
 <div class="mute" style="font-size:12.5px;margin-top:6px">It cannot open a Blitz or real trade. In a 2020-26 replay on these coins this rule at Blitz\u2019s size (30% at 20x) fell 99% at its worst, so if it passes it comes with its own size.</div>`)});
sec("arbMap",()=>{const V=RF.voterMap||{},C=V.cells||{},B=V.base||{},ST=["up-calm","up-wild","down-calm","down-wild"];if(!V.at)return'<p class="mute">Filled at the next hourly run.</p>';
 return `<p class="help">Each number: how much more a trade earned (after costs) when the group liked the coin most than when it liked it least, among the coins of the same hour. Above 0 it picks better coins in that market, below 0 it points the wrong way. Bold with "helps" or "hurts" only where luck is an unlikely explanation; luck alone would mark about 1 cell in 10, so trust a pattern across markets more than a single cell. ${new Date(V.from*1000).toISOString().slice(0,10)} to ${new Date(V.to*1000).toISOString().slice(0,10)}, updated ${esc(V.at)} UTC.</p>`+["long","short"].map(s=>card(`${s=="long"?"Longs":"Shorts"}`,`<div class="scroll"><table><tr><th>Group</th>${ST.map(g=>`<th>${esc(RGN[g]||g)}</th>`).join("")}</tr>${(V.fams||[]).map(f=>`<tr><td>${esc(f)}</td>${ST.map(g=>{const c=C[`${f}|${s}|${g}`];return c?`<td>${c.v?`<b style="color:var(--${c.v=="helps"?"good":"bad"})">${c.d>=0?"+":""}${c.d.toFixed(2)}% ${c.v}</b>`:`<span class="mute">${c.d>=0?"+":""}${c.d.toFixed(2)}%</span>`}</td>`:'<td class="mute">–</td>'}).join("")}</tr>`).join("")}<tr><td><b>every candidate, on average</b></td>${ST.map(g=>{const b=B[`${s}|${g}`]||{};return `<td>${b.avg!=null?`<b>${b.avg>=0?"+":""}${b.avg.toFixed(2)}%</b><div class="mute" style="font-size:12px">${b.n} calls, ${b.days} days</div>`:"–"}</td>`}).join("")}</tr></table></div>`)).join("")});
sec("arbGates",()=>{const SQ=RF.squeeze||{},AT=RF.arbiterTests||{},fed=(SQ.fed||[]).map(t=>new Date(t*1000).toISOString().slice(0,16).replace("T"," ")+" UTC");
 return card("Squeeze guard (new shorts)",`<div style="font-size:13.5px;margin-top:4px">${SQ.wave?`<b style="color:var(--bad)">ON: ${esc(SQ.why)}</b>`:`quiet${SQ.liqx!=null?` (short liquidations ${SQ.liqx}x normal, ${pc(SQ.share)} shorts)`:""}`} · no new shorts while short liquidations of the last 3 hours are 4x normal with 75%+ shorts.${SQ.record&&SQ.record.othersAvg!=null?` <span class="mute">Monthly re-test: ${SQ.record.inWave} short calls entered in a wave (${SQ.record.waveAvg??"–"}% each) vs ${SQ.record.others} others (${SQ.record.othersAvg}% each).</span>`:""}</div>`)
  +card("Fed window (new shorts)",`<div style="font-size:13.5px;margin-top:4px">${fed.length?`no new shorts in the 8 hours before ${esc(fed.join(", "))}`:"no Fed rate decision in the next 3 days"}</div>`)
  +card("Agreement rule (every call)",`<div style="font-size:13.5px;margin-top:4px">A call needs at least 2 kinds of evidence for it and at most 1 against, and a situation like ones seen before. Only the ~⟦TOPN⟧ most liquid coins are scanned.</div>`)
  +card("Quick brake (warning only)",`<div style="font-size:13.5px;margin-top:4px">${["short","long"].map(s=>(B2[s]||{}).warning?`<b style="color:var(--warn)">${s}s: ${esc(B2[s].warning)}</b>`:`${s}s: no warning`).join(" · ")}. It warns; it does not block (tested Dec 9: it did not help).</div>`)
  +card("Weekly tests",AT.shape?`<div style="font-size:13.5px;margin-top:4px">${esc(AT.at||"")} UTC, on the brain's unseen exam months: payoff shape: ${esc(AT.shape.verdict||"")}; agreement rules: ${esc((AT.gates||{}).verdict||"")}. A proven result comes to you under Needs you.</div>`:`<div class="mute">${esc(AT.why||"Run after the next weekly retrain.")}</div>`)});
sec("arbPromo",()=>{const ch=RF.champ||{},cfg=ch.cfg||{},J=RF.judge||{};
 const on=Object.entries(cfg).filter(([k,v])=>v&&!(k=="shape"&&v=="fixed"||k=="pace"&&v=="daily1"||k=="risk"&&v=="plain"||k=="size"&&v=="fixed"||k=="trend"&&v=="v1"));
 const nm={odds:"odds",active:"no daily cap (active)",events:"event-sized paper record (events-aware)",relaxedBar:"relaxed bar",climate:"climate may block a side (not proven yet, so it does nothing)"}; const LY_=RF.layers||{};
 const hist=(ch.history||[]).slice(-6).reverse().map(h=>`<div style="font-size:13px;margin-top:4px">${esc(String(h.at).slice(0,16))} UTC: ${h.undone?`<b>${esc(h.undone)}</b> taken back out${h.evidence&&typeof h.evidence=="string"?`: <span class="mute">${esc(h.evidence)}</span>`:""}`:`<b>${esc(h.promoted)}</b> promoted${h.owner?" with your approval":""}: <span class="mute">${esc(h.what||"")}</span>`}</div>`).join("");
 return card("Settings in charge now",`<div style="font-size:13.5px;margin-top:4px">${on.map(([k,v])=>`<span class="tag">${esc(nm[k]||k)}${v===true?"":": "+esc(v)}</span>`).join("")||"the original Arbiter"}${(LY_.live||[]).map(n=>`<span class="tag">layer: ${esc(n)}</span>`).join("")}${Object.entries(LY_.learning||{}).map(([n,v])=>`<span class="tag">layer: ${esc(n)} (learning, ${v.days} of ${v.need} days, changes nothing yet)</span>`).join("")}</div><div class="mute" style="font-size:12.5px;margin-top:4px">The Arbiter makes no sizing decisions (your rule, Dec 13): its paper record trades every call at one flat size (2% of the account at the stop), so it measures the quality of the calls only. Blitz and the real account keep their fixed size (30% at 20x).</div>`)
  +card("Promotions",hist||'<div class="mute">None yet.</div>')
  +card("Your decisions (receipts)",receiptsHTML())
  +card(`The judge's rules are locked · seal ${esc(J.hash||"–")}`,`<div class="mute" style="font-size:13px;margin-top:4px">A contestant must lead by ${J.rule?J.rule.z:3}+ standard errors (the line rises with how many race at once) over at least ${J.rule?J.rule.minBets:40} separate market moves and ${J.rule?J.rule.minDays:10} days, and then needs your Approve. If anyone changes these rules, the seal changes.</div>`,"acc")});
sec("arbHow",()=>{const bt=BL?((BL.open||[]).concat(BL.closed||[]).reverse().find(x=>x.tgtPct)||{}):{},tg=bt.tgtPct?+(bt.tgtPct*100).toFixed(3):null,lv=bt.lev||20;
 const st=(t,d)=>`<div class="card"><b>${t}</b><p>${d}</p></div>`;
 return `<div class="flow">${[
  st("Scan","Every hour, the ~⟦TOPN⟧ most liquid coins, long and short."),
  st("Odds",`⟦NFAM⟧ kinds of evidence each give odds of +⟦TARGET⟧% before the stop; a combiner trained on a separate year weighs them; the result is corrected by what really happened to past calls (honest odds).`),
  st("Side switch","A side switched off by its live record gives no calls (step 2 on the Now tab)."),
  st("Bar","Break-even after costs plus a margin the live adjustment moves (step 3). Squeeze guard and Fed window stop new shorts."),
  st("Grade","B: honest odds at the bar, 2+ kinds for, at most 1 against, familiar situation. A: a higher bar."),
  st("Blitz",`Takes the best graded call, one trade at a time: 30% of the account as margin at 20x (fixed), full exit at ${tg?`+${tg}% price (+${+(tg*lv).toFixed(1)}% on the margin)`:"its target"}, its stop, and a time limit.`),
  st("Real Binance","Copies Blitz's trade on your account with the same stop and target, which sit on Binance itself.")].join("")}</div>
  <details class="card" style="margin-top:10px"><summary>The Active Arbiter v2 rules, in full</summary><p class="mute" style="font-size:13px">${esc(RF.v2Note||"")}</p><p class="mute" style="font-size:13px">Brain trained ${esc(MD.trainedAt||"–")} UTC (weekly). ${esc(RF.trainNote||"")}</p></details>`});
// ── TESTING ─────────────────────────────────────────────────────────
sec("lane",()=>{const L=RF.lane||[];$("laneCount").textContent=`${L.length} racing`;
 const age=b=>{const t=Date.parse(String(b||"").replace(" ","T")+"Z");return isNaN(t)?"–":Math.max(0,Math.round((Date.now()-t)/864e5))+" d"};
 const sc=c=>c.account?`${c.me.trades??0} closed trades, return ${c.me.growth!=null?(c.me.growth>=0?"+":"")+c.me.growth+"%":"–"} (Arbiter record ${c.champion.growth!=null?(c.champion.growth>=0?"+":"")+c.champion.growth+"%":"–"})`:c.me.ll!=null?`odds error ${c.me.ll} vs the Arbiter's ${c.champion.ll ?? "–"} on the same calls (a score: lower is better, not a fault)`:"collecting its first scored calls";
 const stt=c=>c.better&&c.ready?"<b style='color:var(--good)'>waiting for your approval</b>":c.better?"<b style='color:var(--good)'>ahead</b>":esc(c.state||"starting");
 const held=(RCP.held||[]).map(h=>`<div style="font-size:13px"><span class="tag near">held</span><b>${esc(h.name)}</b>: ${esc(h.why)}</div>`).join("");
 const W=Object.entries(RF.witnesses||{}),rj=Object.entries(RF.chalRejected||{});
 return (L.length?`<div class="scroll"><table><tr><th>Contestant</th><th>Running</th><th>Score so far</th><th>State</th></tr>${L.map(c=>`<tr><td><b>${esc(c.name)}</b><div class="mute" style="font-size:12px">${esc(String(c.what||"").slice(0,200))}</div></td><td>${age(c.born)}</td><td style="font-size:13px">${sc(c)}<div class="mute" style="font-size:12px">${c.bets??0} separate market moves${c.lead!=null?` · lead ${c.lead>=0?"+":""}${c.lead} (needs +${c.zNeeded??"–"})`:""}</div></td><td style="font-size:13px">${stt(c)}</td></tr>`).join("")}</table></div>`:'<p class="mute">Nothing is racing right now.</p>')
  +(held?card("Promotions held back",held,"warn"):"")
  +(W.length?`<details class="card" style="margin-top:10px"><summary>Outside-data witnesses (${W.length})</summary>${W.map(([n,w])=>`<div class="mute" style="font-size:13px;margin-top:3px"><b>${esc(n)}</b>: ${esc(w.state||"–")}</div>`).join("")}</details>`:"")
  +(rj.length?`<details class="card" style="margin-top:10px"><summary>Not admitted yet (${rj.length})</summary>${rj.map(([n,w])=>`<div class="mute" style="font-size:13px;margin-top:3px"><b>${esc(n)}</b>: ${esc(w)}</div>`).join("")}</details>`:"")});
sec("votersBox",()=>{const V=RF.voters||{},G=V.groups||[];if(!G.length)return'<p class="mute">The voters board fills on the next hourly run.</p>';
 $("votersAt").textContent=`updated ${V.at||"–"} UTC`;
 const T=V.trades||{},BT=T.byTop||{},IN=V.influence||{},INS=V.influenceBySide||{},pc=x=>x==null?"–":Math.round(x*100)+"%",sg=x=>(x>=0?"+":"")+x.toFixed(3);
 const bar=x=>`<span style="display:inline-block;height:8px;width:${Math.round(Math.min(1,x||0)*120)}px;background:var(--acc,#4a7);border-radius:3px;vertical-align:middle"></span>`;
 const spk=(a,rank)=>{a=(a||[]).filter(x=>x!=null);if(a.length<2)return'<span class="mute">not enough runs yet</span>';const lo=rank?0:Math.min(...a),hi=rank?1:Math.max(...a),ch="▁▂▃▄▅▆▇█";
  return `<span style="font-family:monospace;letter-spacing:1px" title="${esc(a.join(", "))}">${a.map(x=>ch[Math.max(0,Math.min(7,Math.round((hi>lo?(x-lo)/(hi-lo):0.5)*7)))]).join("")}</span> <span class="mute" style="font-size:11px">${a.length} runs</span>`};
 const SIDES=[["short","Short"],["long","Long"]];
 const share=(g,s)=>{const o=(g.sides||{})[s]||{};return o.weight==null?"–":`${sg(o.weight)} <span class="mute">(${pc(o.share)} of all weights)</span>`};
 const grp=G.map(g=>{const s=g.sides.short||{},l=g.sides.long||{},b=BT[g.name],ex=b&&b.examine,ins=INS||{};
  const inf=sd=>{const m=(ins[sd]||{})[g.name];return m==null?"–":m.toFixed(3)};
  return `<tr${ex?' style="background:var(--soft)"':""}><td><b>${esc(g.name)}</b>${ex?' <span class="tag dead">EXAMINE</span>':""}<div class="mute" style="font-size:12px">${esc(g.plain)}</div>
   <details><summary class="mute" style="font-size:12px">how it votes</summary><div class="mute" style="font-size:12px">${esc(g.how)}</div></details></td>
   <td style="font-size:13px">${share(g,"short")}</td><td style="font-size:13px">${share(g,"long")}</td>
   <td style="font-size:13px">${IN[g.name]?`${bar(IN[g.name].share)} ${pc(IN[g.name].share)}`:"–"}<div class="mute" style="font-size:12px">average push: short ${inf("short")} · long ${inf("long")}</div></td>
   <td style="font-size:12px">short: ${spk(s.history)}<br>long: ${spk(l.history)}</td>
   <td style="font-size:13px">${b?(b.n>=5?`${b.n} trades, won ${pc(b.winRate)}${b.othersWin!=null?` <span class="mute">(others ${pc(b.othersWin)})</span>`:""}`:`${b.n} trade${b.n>1?"s":""} (too few to judge)`):"–"}${ex?`<div style="font-size:12px;color:var(--bad)">${esc(b.examine)}</div>`:""}</td>
   <td style="font-size:12.5px">${g.check?`${esc(g.check.verdict||"–")}<div class="mute">${g.check.days??"–"} days · t ${g.check.t??"–"}</div>`:"–"}</td></tr>`}).join("");
 const impc=(o,s)=>o&&o[s]!=null?pc(o[s]):"–";
 const inside=G.map(g=>{const S=g.subs||[],rank=c=>/^(p_|x_)/.test(c)||c==="don20";
  const rows=S.map(x=>`<tr><td style="font-size:13px">${esc(x.name)}<div class="mute" style="font-size:11px">${esc(x.col)}</div></td>
   <td style="font-size:13px">${x.imp?`short ${impc(x.imp,"short")} · long ${impc(x.imp,"long")}`:'<span class="mute">appears after the next weekly retrain</span>'}</td>
   <td style="font-size:13px">${x.live?esc(x.live):'<span class="mute">–</span>'}</td><td style="font-size:12px">${spk(x.hist,rank(x.col))}</td></tr>`).join("");
  return `<details class="card" style="margin-top:6px"><summary><b>${esc(g.name)}</b> <span class="mute">· ${S.length} measurements${g.impNote?" · importance appears after the next weekly retrain":""}</span></summary>
   <div class="scroll"><table><tr><th>Measurement</th><th>How much it matters inside the group</th><th>Right now (${esc(V.liveCoin||"no coin yet")})</th><th>Its last values (one per hourly run)</th></tr>${rows}</table></div></details>`}).join("");
 const IV=V.invented||[],ivRows=IV.map(f=>{const w=f.weight||{};return `<tr><td style="font-size:13px"><b>${esc(f.name)}</b><div class="mute" style="font-size:12px">${esc(f.english||"–")}</div><div class="mute" style="font-size:11.5px">${esc(f.why||"")}</div></td>
   <td style="font-size:13px">${f.share==null?'<span class="mute">appears after the next weekly retrain</span>':pc(f.share)+` of the invented group<div class="mute" style="font-size:12px">weight: short ${w.short==null?"–":sg(w.short)} · long ${w.long==null?"–":sg(w.long)}</div>`}</td>
   <td style="font-size:13px">${esc(f.natural||"–")}<div class="mute" style="font-size:11.5px">from: ${esc((f.inputs||[]).join(", "))}</div></td>
   <td style="font-size:13px">${f.decided?`<b>you approved: ${f.decided.action==="rehome"?"re-home to "+esc(f.decided.group):"remove"}</b><div class="mute" style="font-size:12px">${esc(f.decided.state)}</div>`:esc(f.proposal)}</td></tr>`}).join("");
 const TH=V.themes||[],thm=TH.length?TH.map(t=>`<details class="card" style="margin-top:6px"><summary><b>${esc(t.theme)}</b> <span class="mute">· ${t.items.length} add-on layer${t.items.length>1?"s":""}</span></summary>
   <div class="scroll"><table><tr><th>Add-on layer</th><th>Status</th><th>Days judged (needs 30)</th><th>Verdict</th></tr>${t.items.map(w=>`<tr><td style="font-size:13px"><b>${esc(w.name)}</b><div class="mute" style="font-size:12px">${esc(w.what)}</div></td><td style="font-size:13px">${esc(w.status)}</td><td style="font-size:13px">${w.days??0}</td><td style="font-size:13px">${esc(w.verdictPlain||"–")}${w.t!=null?` <span class="mute">(t ${w.t})</span>`:""}</td></tr>`).join("")}</table></div></details>`).join(""):'<p class="mute">No outside data family is racing.</p>';
 const call=c=>{const P=Object.entries(c.push||{}).sort((a,b)=>b[1]-a[1]),mx=Math.max(1e-9,...P.map(x=>Math.abs(x[1])));
  return `<div class="card" style="margin-top:8px"><b>${esc(c.coin)} ${esc((c.side||"").toUpperCase())}</b> <span class="mute">${esc(c.kind)} · odds ${c.prob??"–"}${c.need!=null?` (needs ${c.need})`:""}${c.off?" · side switched off":""}</span>
   <div style="font-size:12.5px;margin-top:4px">${P.map(([f,v])=>`<div><span style="display:inline-block;width:92px">${esc(f)}${f==c.top?" <b>★</b>":""}</span><span style="display:inline-block;height:8px;width:${Math.round(Math.abs(v)/mx*140)}px;background:var(--${v>=0?"good":"bad"});border-radius:3px;vertical-align:middle"></span> ${sg(v)}</div>`).join("")}</div></div>`};
 const rec=(T.recent||[]).map(r=>`<tr><td>${esc(r.who)}</td><td>${esc(r.coin||"")} ${esc((r.side||"").toUpperCase())}</td><td>${esc(r.top||"–")}</td><td>${(r.against||[]).length?esc(r.against.join(", ")):'<span class="mute">none</span>'}</td><td>${(r.res||(r.won?"won":"lost"))=="won"?'<b style="color:var(--good)">won</b>':(r.res||"")=="even"?'<b>even</b>':'<b style="color:var(--bad)">lost</b>'}${r.pct!=null?` <span class="mute">${r.pct>=0?"+":""}${(+r.pct).toFixed(1)}%</span>`:""}</td></tr>`).join("");
 const D=V.dissent||{},DG=D.groups||{},MIN=D.min||30,cell=(c,lbl)=>{if(!c)return"";if(c.n<MIN)return `<tr><td>${esc(lbl)}</td><td colspan="3" class="mute" style="font-size:12.5px">not enough cases yet (${c.n} of ${MIN})</td></tr>`;
  return `<tr${c.flag?' style="background:var(--soft)"':""}><td>${esc(lbl)}</td><td>${c.n}</td><td>${pc(c.rightRate)} <span class="mute">(a normal call lost ${pc(c.base)})</span></td><td style="font-size:12.5px">${c.flag?`<b style="color:var(--bad)">examine: when ${esc(c._g)} disagrees it is often right</b>`:"–"}</td></tr>`};
 const dis=Object.keys(DG).sort().map(g=>SIDES.map(([sd,sn])=>{const o=(DG[g]||{})[sd];if(!o)return"";const rows=[["all market states",o.all],...Object.entries(o.states||{}).sort().map(([k,c])=>[k,c])].map(([k,c])=>cell(c&&{...c,_g:g},k)).join("");
  return `<details class="card" style="margin-top:6px"><summary><b>${esc(g)}</b> · ${sn} calls <span class="mute">· ${o.all.n} times it disagreed${o.all.flag?' · <b style="color:var(--bad)">examine</b>':""}</span></summary><div class="scroll"><table><tr><th>Market state</th><th>Times it disagreed</th><th>How often it was right (the call lost)</th><th>Flag</th></tr>${rows}</table></div></details>`}).join("")).join("");
 return `<div class="scroll"><table><tr><th>Group</th><th>Short weight</th><th>Long weight</th><th>Real influence (share of what moved the odds)</th><th>Weight over the last retrains</th><th>Trades where it pushed hardest (last ${T.days||90} days)</th><th>"Without it" check</th></tr>${grp}</table></div>
  <div class="mute" style="font-size:12.5px">All ${T.n||0} closed trades of Blitz and the Arbiter's record in the last ${T.days||90} days won ${pc(T.winRate)}. Brain trained ${esc(V.trainedAt||"–")} UTC; trades from before a retrain are explained with today's weights.</div>
  <h3>Inside each group</h3><p class="help">Every measurement a group looks at, in plain words. "Right now" is for the newest call's coin (Blitz's open trade first): high means high compared with that coin's own last 90 days. ${esc(V.subsAbout||"")}</p>${inside}
  <h3>Invented formulas</h3><p class="help">Made up by the old evolution engine, now all in one group called "invented". That is a label for where they came from, not a topic, so each formula gets one proposal: move it to the group its inputs belong to (only if it carries real weight), or remove it (weight about zero). You decide under Needs you. Nothing is removed silently, and nothing changes before its reviewed change.</p>
  ${IV.length?`<div class="scroll"><table><tr><th>Formula, in plain English</th><th>Its weight inside the group</th><th>Natural group</th><th>Proposal</th></tr>${ivRows}</table></div>`:'<p class="mute">No invented formulas.</p>'}
  <h3>Add-on layers by theme</h3><p class="help">Outside data is never mixed into the nine groups. Each one is tested as a separate layer on top of the Arbiter's odds and can pass from 10 judged days, but only under a bar that is very strict while days are few and eases at 30 days.</p>${thm}
  <h3>What is pushing right now (★ = strongest push for the trade)</h3>${(V.calls||[]).slice(0,5).map(call).join("")}
  <h3>Recent trades: who led, who pushed against, how it ended</h3>${rec?`<div class="scroll"><table><tr><th>Account</th><th>Trade</th><th>Led it (strongest push for)</th><th>Pushed against it</th><th>Result</th></tr>${rec}</table></div>`:'<p class="mute">No closed trade yet.</p>'}
  <h3>When a group disagrees with the leader</h3><p class="help">Every graded call of the last ${D.days||90} days counts, not only trades taken (${D.n||0} calls). A group "disagrees" when it pushes clearly against a call that another group leads. It was "right" if the call then lost. Shown only after ${MIN} cases. A flag is only a note to look at how that group is read: nothing changes by itself. Calls from the same day tend to win or lose together, so a flag needs at least 5 separate days.</p>${dis||'<p class="mute">The record fills on the next hourly run.</p>'}`});
sec("releaseBox",()=>{const Z=RF.releases||{},Q=Object.entries(Z.queued||{}),B=(Z.batches||[]).slice().reverse();
 const sl=o=>o?`${(+o.short||0).toFixed(1)} / ${(+o.long||0).toFixed(1)}`:"–",ac=a=>a?`${a.tradesPerDay}/day, ${a.perTrade==null?"–":(a.perTrade>=0?"+$":"-$")+Math.abs(a.perTrade).toFixed(2)} a trade`:"–";
 const row=b=>{const bf=b.before||{},af=b.after;return `<tr><td>${esc(b.at)}<div class="mute" style="font-size:12px">${(b.changes||[]).map(c=>esc(c.what)).join(", ")}${b.together?" · within 7 days of "+esc(b.together.join(", "))+": judged together":""}${b.judgedWith?" · judged with "+esc(b.judgedWith):""}</div></td><td>${sl(bf.aCallsPerDay)} → ${af?sl(af.aCallsPerDay):"(after 7 days)"}</td><td>${ac(bf.arbiter)} → ${af?ac(af.arbiter):"–"}</td><td>${ac(bf.blitz)} → ${af?ac(af.blitz):"–"}</td><td>${bf.hit==null?"–":Math.round(bf.hit*100)+"% vs "+Math.round(bf.predicted*100)+"%"} → ${af&&af.hit!=null?Math.round(af.hit*100)+"% vs "+Math.round(af.predicted*100)+"%":"–"}</td><td>${b.countRule?(b.countRule.ok?'<b style="color:var(--good)">kept</b>':'<b style="color:var(--bad)">broken</b>'):"–"}</td></tr>`};
 return card("Changes waiting",`<div style="font-size:13.5px;margin-top:4px">Goes live at the next hourly run: ${Q.length?Q.map(([k,v])=>`<b>${esc(v.what)}</b> (approved ${esc(v.since)})`).join(", "):"nothing"}</div>`)
  +(B.length?`<div class="scroll"><table><tr><th>Change (live from)</th><th>Grade-A calls a day (short / long)</th><th>Arbiter record</th><th>Blitz</th><th>Hit vs predicted</th><th>Trade-count rule</th></tr>${B.map(row).join("")}</table></div>`:'<p class="mute">No change has gone live under this rule yet.</p>')});
sec("gateBoard",()=>{const G=NW.gates||{},L=G.gates||[];if(!L.length)return'<p class="mute">The gatekeeper writes its first record on the next run.</p>';
 const row=g=>`<tr><td><b>${esc(g.name)}</b><div class="mute" style="font-size:12px">${esc(g.what)}</div></td><td><span class="tag${g.kind=="safety brake"?" near":""}">${esc(g.kind)}</span></td><td style="font-size:13px">${esc(g.state)}<div class="mute" style="font-size:12px">${esc(g.why||"")}</div></td><td class="mute" style="font-size:12px">${esc(g.home)}</td></tr>`;
 return `<div class="scroll"><table><tr><th>Rule</th><th>Class</th><th>Now</th><th>Where it acts (its one place)</th></tr>${L.map(row).join("")}</table></div><div class="mute" style="font-size:12.5px"><b>${esc(G.status||"")}</b></div><div class="mute" style="font-size:12.5px">Record of ${esc(G.at||"–")} UTC${G.error?` · <b style="color:var(--bad)">record failed: ${esc(G.error)}</b>`:""}. Weekly conflict check ${esc(G.conflictAt||"not run yet")}: ${esc(G.conflicts||"–")}</div>`});
sec("layersBox",()=>{const Y=RF.layers||{},T=Y.tests||{},sg=v=>v==null?"–":(v>=0?"+":"")+v,
 row=(n,v,lbl)=>`<tr><td><b>${esc(n)}</b>${lbl?`<div class="mute" style="font-size:12px">${esc(lbl)}</div>`:""}</td><td>${v.moves??0}</td><td>${v.t??"–"}</td><td>${(v.callsPerDay||{}).before??"–"} → ${(v.callsPerDay||{}).after??"–"}</td><td>${sg((v.earnPerDay||{}).before)}% → ${sg((v.earnPerDay||{}).after)}%</td><td>${esc(v.verdict||"–")}</td></tr>`,
 head=`<tr><th>Family</th><th>Market moves judged</th><th>t</th><th>Calls taken a day</th><th>Their results a day</th><th>Verdict</th></tr>`;
 const st=((Y.stack||[]).length||Y.perState)?[...((Y.live||[]).length||Y.perState?[`In the odds now: <b>${[...(Y.live||[]),...(Y.perState?["per-state weights"]:[])].map(esc).join(", ")}</b>`]:[]),...Object.entries(Y.learning||{}).map(([n,v])=>`<b>${esc(n)}</b>: approved, still learning. It changes no odds until ${v.need} days of its own live calls are scored (${v.days} so far)`)].join("<br>"):"Nothing stacked yet: the Arbiter's odds are the brain's odds corrected by recal, exactly as before.";
 const rc=(Y.racing||[]).map(n=>row(n,T[n]||{},"racing")).join(""),q=(Y.queue||[]).length?`<div class="mute" style="font-size:12.5px">Waiting in line: ${Y.queue.map(esc).join(", ")}</div>`:"";
 const wo=Object.entries(Y.without||{}).map(([n,v])=>row(n,v,"stack without it vs with it (positive = it still helps)")).join("");
 const bs=Object.entries(Y.base||{}).map(([n,v])=>row(n,v,"the brain's own family: with vs without (report only; removing one needs a retrain)")).join("");
 const dn=Object.entries(Y.done||{}).map(([n,v])=>`<div class="mute" style="font-size:13px"><b>${esc(n)}</b> (${esc(v.at||"")}): ${esc(v.why||"")}</div>`).join("");
 return card("The stack",`<div style="font-size:13.5px;margin-top:4px">${st}</div>`)+(rc?`<div class="scroll"><table>${head}${rc}</table></div>`:'<p class="mute">No family racing right now.</p>')+q
  +(wo?`<h3>What is layered: "without X" check</h3><div class="scroll"><table>${head}${wo}</table></div>`:"")
  +(bs?`<details class="card" style="margin-top:10px"><summary>The brain's own families (decay check)</summary><div class="scroll"><table>${head}${bs}</table></div></details>`:"")
  +(dn?`<details class="card" style="margin-top:10px"><summary>Left the race (records kept)</summary>${dn}</details>`:"")
  +gridHTML(Y)});
function gridHTML(Y){const G=Y.grid||{},RGN={"up-calm":"rising, calm","up-wild":"rising, wild","down-calm":"falling, calm","down-wild":"falling, wild"};
 const one=s=>{const g=G[s];if(!g)return"";const st=Object.keys(g.states||{}),names=Object.keys(g.all||{});
  const cell=v=>{const c=v>0.05?"good":v<-0.05?"bad":"";return `<td${c?` style="color:var(--${c})"`:""}>${v>=0?"+":""}${v.toFixed(2)}</td>`};
  return `<h3>${s}s</h3><div class="scroll"><table><tr><th>Family</th><th>All states</th>${st.map(x=>`<th>${esc(RGN[x]||x)}<div class="mute" style="font-size:11px">${g.states[x].days} days · trust ${g.states[x].trust}</div></th>`).join("")}</tr>${names.map(n=>`<tr><td>${esc(n)}</td>${cell(g.all[n])}${st.map(x=>cell(g.states[x].w[n])).join("")}</tr>`).join("")}</table></div>`};
 const body=one("short")+one("long");if(!body)return"";
 return `<details class="card" style="margin-top:10px"><summary>Family × market state grid (weights) · per-state weights ${Y.perState?"<b>ON</b> (your Approve)":"off (racing as 'state-weights')"}</summary><p class="mute" style="font-size:12.5px">How much each family's opinion counts in each market state, learned from the scored calls and pulled toward the all-states weight until a state has enough days (trust = days / (days + 20)). Positive = its opinion is followed, negative = it points the wrong way there, near 0 = ignored. Used for trading only after 'state-weights' passes its add-on test and you approve it.</p>${body}</details>`}
sec("blitzLab",()=>{const bl=D.blitz;if(!bl||!bl.arms)return'<div class="card mute">The exit tests start on the next run.</div>';
 const utc=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," ")+" UTC":"–";
 const tpd=a=>{const c=(a&&a.closed)||[];if(!c.length)return null;const t0=Math.min(...c.map(x=>x.t_in)),t1=Math.max(...c.map(x=>x.t_out||x.t_in));return c.length/Math.max(1,(t1-t0)/86400)},CT=tpd(bl.arms.blitz_control);
 const E=Object.entries(bl.arms).map(([k,a])=>{const cl=a.closed||[],w=cl.filter(x=>x.pnl>0);return {k,a,tpd:tpd(a),n:cl.length,ret:(a.equity/(a.start||500)-1)*100,win:cl.length?100*w.length/cl.length:null,per:cl.length?cl.reduce((s,x)=>s+(+x.ret_pct||0),0)/cl.length:null}}).sort((x,y)=>(x.k=="blitz_control"?-1:y.k=="blitz_control"?1:y.ret-x.ret));
 const rows=E.map(e=>`<tr${e.k=="blitz_control"?' style="background:var(--soft)"':""}><td><b>${esc(e.k)}</b><div class="mute" style="font-size:12px">${esc(e.a.label||"")}</div>${e.a.nSkipped!=null?`<div class="mute" style="font-size:12px">skipped by the 15-minute wait: ${e.a.nSkipped} · trades a day: ${e.tpd==null?"–":e.tpd.toFixed(2)} (control ${CT==null?"–":CT.toFixed(2)})</div>`:""}</td><td>$${Number(e.a.equity).toFixed(2)}</td><td>${colPct(e.ret)}</td><td>${e.n}${e.n<20?` <span class="tag dead">${e.n<1?"no closed trade yet":"too few to judge"}</span>`:""}</td><td>${e.win==null?"–":e.win.toFixed(0)+"%"}</td><td>${e.per==null?"–":(e.per>=0?"+":"")+e.per.toFixed(1)+"%"}</td><td>${e.a.maxDD??"–"}%</td><td>${(e.a.open||[]).length}${(e.a.pending||[]).length?` <span class="mute">+${e.a.pending.length} waiting</span>`:""}</td></tr>`).join("");
 const RL=RF.riskLab,cf=c=>c?`target +${(c.roe*100).toFixed(1)}% on margin · stop ${c.stopx}x · ${c.hold} h`:"–",rr=x=>x?`${x.monthlyPct>=0?"+":""}${x.monthlyPct}%/month, ${x.trades} trades, ${x.won??"–"}% won, worst fall ${x.maxDD}%`:"–";
 const rl=!RL?"":RL.why?card("Exit search",`<div class="mute">${esc(RL.why)}</div>`):card(`Exit search: ${RL.n} combinations of target, stop and time limit at 30% / 20x`,`<div class="nums" style="font-size:13px">Picked on the older half of the Arbiter's exam-month calls, graded on the newer half it never saw. Best pick: <b>${cf(RL.pick&&RL.pick.cfg)}</b> → ${rr(RL.pick&&RL.pick.second)}. Blitz's own exits: ${cf(RL.blitz&&RL.blitz.cfg)} → ${rr(RL.blitz&&RL.blitz.second)}. <b>${RL.beatsBlitz?"The pick beat Blitz's exits on unseen months and races as an arm.":"Nothing beat Blitz's own exits on unseen months, so no new arm."}</b> A simplified replay (${esc(RL.at||"")} UTC).</div>`);
 const op=E.flatMap(e=>(e.a.open||[]).map(p=>`<tr><td>${esc(e.k)}</td><td>${esc(p.coin)} ${p.sd>0?"LONG":"SHORT"} ${p.lev}x</td><td>${p.entry}</td><td>$${Number(p.margin).toFixed(2)}</td><td>${utc(p.t)}</td><td>${p.tgt!=null?"+"+(p.tgt*100).toFixed(2)+"%":"–"} / ${p.sl!=null?"−"+(p.sl*100).toFixed(2)+"%":"–"}</td></tr>`)).join("");
 return `<div class="scroll"><table><tr><th>Arm</th><th>Equity</th><th>Return</th><th>Closed</th><th>Won</th><th>Per trade (margin)</th><th>Worst fall</th><th>Open</th></tr>${rows}</table></div><div class="mute" style="font-size:12.5px">An arm is judged after 20 closed trades against blitz_control on the same entries.</div>`+rl
  +(op?`<details class="card" style="margin-top:10px"><summary>Open test positions</summary><div class="scroll"><table><tr><th>Arm</th><th>Position</th><th>Entry</th><th>Margin</th><th>Opened</th><th>Target / stop</th></tr>${op}</table></div></details>`:"")});
const EVK={expiry_q:"Quarterly options expiry",expiry_m:"Monthly options expiry",unlock:"Token unlock (its coin)",bn_delist:"Binance delisting notice (its coin)",bn_list:"Binance listing notice (its coin)",fomc:"Fed rate decision",cpi:"CPI (inflation)",jobs:"Jobs report",ppi:"PPI",gdp:"GDP",pce:"PCE (inflation)",retail:"Retail sales",jolts:"Job openings",claims:"Jobless claims",earn_mega:"Big-tech earnings",earn_crypto:"Crypto-stock earnings",ipo_big:"$1B+ IPO",other_high:"Other high-impact"};
const EVtab=ev=>{const im=(ev&&ev.impact)||{},ks=Object.entries(im).sort((a,b)=>(b[1].after4||1)-(a[1].after4||1));if(!ks.length)return"";
 return `<details class="card" style="margin-top:10px"><summary><b>Scheduled market movers: learned weights</b> <span class="mute">(${ev.stored||0} events since ${esc(ev.historyFrom||"–")})</span></summary><div class="scroll"><table style="font-size:13px;margin-top:6px"><tr><th>Kind</th><th>Examples</th><th>First hour</th><th>Next 4 h</th><th>Next 24 h</th></tr>${ks.map(([k,v])=>`<tr><td>${esc(EVK[k]||k)}</td><td>${v.n}</td><td>×${v.after1}</td><td><b>×${v.after4}</b></td><td>×${v.after24}</td></tr>`).join("")}</table></div>
 <div class="mute" style="font-size:12.5px;margin-top:4px">×2 = BTC moves twice as much as usual. Inputs to the climate model and the full-data contestant. They never change any size (the Arbiter makes no sizing decisions; Blitz is fixed at 30% at 20x).</div></details>`};
sec("climatePanel",()=>{const CLm=D.climate;if(!CLm||!CLm.horizons)return`<div class="card mute">${esc((CLm&&(CLm.why||CLm.status))||"The first fit runs within the next hourly runs.")}</div>`;
 const nm={model:"climate model",climatology:"how often each outcome happened",trend_7d:"7-day trend rule",btc_50d:"BTC above its 50-day average"},fc=(CLm.now||{}).market||{};
 const today=`<div class="grid">${["1d","3d","7d"].map(h=>{const f=fc[h],v=(((CLm.horizons[h]||{}).market)||{}).verdict;return `<div class="card"><div class="mute" style="display:flex;justify-content:space-between;gap:6px"><span>Next ${h.replace("d"," day")}${h=="1d"?"":"s"}</span><span class="tag ${v=="proven"?"champion":"dead"}">${esc(v||"–")}</span></div>${f?`<div class="nums">up <b>${pc(f.up)}</b> · sideways <b>${pc(f.side)}</b> · down <b>${pc(f.down)}</b>${f.wild!=null?` · wild <b>${pc(f.wild)}</b>`:""}</div>`:'<div class="mute">no forecast yet</div>'}</div>`}).join("")}</div>`;
 const rows=["1d","3d","7d"].filter(h=>CLm.horizons[h]).map(h=>{const M=CLm.horizons[h].market||{};const ln=M.model?["model","climatology","trend_7d","btc_50d"].filter(k=>M[k]).map(k=>`<tr><td>${esc(nm[k])}</td><td>${M[k].ll}</td><td>${pc(M[k].hit)}</td></tr>`).join(""):"";
  return `<details class="card" style="margin-top:8px"><summary>Next ${esc(h)}: <b>${esc(M.verdict||"–")}</b> <span class="mute">(${M.days||0} unseen days)</span></summary><div class="mute" style="font-size:13px">${esc(M.why||"")}</div>${ln?`<table style="font-size:13px;margin-top:6px"><tr><th>Forecaster (unseen days)</th><th>Error</th><th>Right</th></tr>${ln}</table>`:""}</details>`}).join("");
 return card(esc(CLm.status||""),`<div class="mute" style="font-size:12.5px;margin-top:3px">Last fit ${esc(CLm.fitAt||"–")} UTC. Judged only on days after each refit. Blitz and the real account never read it. Your Approve of Dec 20 (climate-side) counts only once the 3-day direction is proven twice in a row, and then it may only block a side in the Arbiter&rsquo;s own paper record.</div>`,"warn")+today+rows+EVtab(RF.events)});
sec("shockPanel",()=>{const SH=D.shocks;if(!SH||!SH.now)return`<div class="card mute">${esc((SH&&SH.status)||"The shock alarm starts with the next hourly run.")}</div>`;
 const LV=["quiet","watch","alarm","severe"],col=["good","warn","bad","bad"],N=SH.names||{};
 const ws=Object.entries(SH.now.witnesses||{}).map(([k,w])=>{const b=(SH.bars||{})[k]||{};return `<span class="tag" style="margin:2px">${esc(N[k]||k)}: ${w.score==null?"no data yet":w.score}${b.alarm!=null?` (alarm at ${b.alarm})`:""} · <b>${LV[w.level]}</b></span>`}).join("");
 const sv=Object.entries(SH.study||{}).filter(([k,v])=>v.n||k=="all").map(([k,v])=>`<tr><td>${esc(k=="all"?"all alarms":(N[k]||k))}</td><td>${v.n} (${v.days} days)</td><td>${v.cont4!=null?(v.cont4>=0?"+":"")+v.cont4+"%":"–"}</td><td>${v.cont24!=null?(v.cont24>=0?"+":"")+v.cont24+"%":"–"}</td><td>${esc(v.verdict||"")}</td></tr>`).join("");
 const A=D.aftershock,ash=A&&A.rows?`<h3>After-shock study: bounce or continuation?</h3><div class="mute" style="font-size:12.5px">${A.proven?`${A.proven} situation(s) proven; each keeps a live record before it can come to you.`:"No situation is proven, so nothing is traded on shocks."}</div><div class="scroll"><table><tr><th>Situation</th><th>Hold</th><th>Alarms</th><th>Newer half (unseen), a trade</th><th>Verdict</th></tr>${Object.values(A.rows).map(r=>`<tr><td>${esc(r.label)}</td><td>${r.hold} h</td><td>${r.n}</td><td>${r.netNew!=null?(r.netNew>=0?"+":"")+r.netNew+"%":"–"}</td><td>${esc(r.verdict)}</td></tr>`).join("")}</table></div>`:"";
 return `<div class="card" style="border-left:4px solid var(--${col[SH.now.level]})"><b>Now: ${LV[SH.now.level]}</b> <span class="tag dead">learning only</span><div class="mute" style="font-size:13px;margin-top:4px">${esc(SH.status)}. It records every alarm and what followed; it changes no exits, sizes or odds.</div><div style="margin-top:8px">${ws}</div>
  <h3>What followed past alarms</h3><div class="scroll"><table><tr><th>Alarm</th><th>Episodes</th><th>After 4 h</th><th>After 24 h</th><th>Verdict</th></tr>${sv}</table></div>${ash}</div>`});
sec("flowPanel",()=>{const L=(D.board||{}).lab;if(!L)return'<div class="card mute">The flow lab starts collecting at the next hourly run.</div>';
 const rd=Object.entries(L.ready||{}).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${v.ready?'<b style="color:var(--good)">ready</b>':"collecting"}</td><td>${v.coins} coins, best ${v.days} complete days</td></tr>`).join("");
 const ts=Object.entries(L.tests||{}).map(([k,v])=>`<tr><td>${esc(k)}</td><td>${v.passed?"<b>passed</b>":esc(v.verdict||"")}</td></tr>`).join("");const br=L.bridge;
 return card("Short-horizon trend and order-flow rules on 5-minute data",`<div class="mute" style="font-size:13px;margin-top:4px">Tested once a data source is long enough; a passing rule paper-trades on its own; it never touches the real account. Its only door into the Arbiter is the <b>flow-confirm</b> exam on the Arbiter's own calls: ${br?esc(br.verdict||""):"not run yet"}${L.racing?" (racing now)":" (not racing)"}.</div><div class="scroll"><table style="margin-top:6px"><tr><th>Data</th><th>State</th><th>Length</th></tr>${rd}</table></div>${ts?`<div class="scroll"><table><tr><th>Rule family</th><th>Verdict on unseen days</th></tr>${ts}</table></div>`:""}`,"warn")});
// research rules (paper only)
const st=s=>s&&s.n?`${s.n} trades · avg ${s.mean>0?"+":""}${s.mean}% · win ${s.hit}% · strength ${s.t}`:"no trades yet";
const vline=t=>{const x=(t.live&&t.live.n)?["live paper",t.live]:(t.hold&&t.hold.n)?["final exam",t.hold]:(t.val&&t.val.n)?["validation",t.val]:null;if(!x)return"";return `<div class="mute" style="font-size:13px">${x[0]}: ${x[1].n} trades, average ${x[1].mean>0?"+":""}${x[1].mean}% per trade</div>`};
const rule=t=>`<div class="rule">${t.no?`<span class="tag champion">Rule #${t.no}</span>`:""}<span class="tag">${esc(t.status)}</span><div style="margin-top:4px"><b>${esc(t.plain||t.text)}</b></div>${vline(t)}<details class="more"><summary>numbers</summary><div class="nums">discovery: ${st(t.disc)}<br>validation: ${st(t.val)}${t.hold?`<br>final exam: ${st(t.hold)}`:""}${t.live?`<br>live paper since ${esc(t.promotedOn)}: ${st(t.live)}`:""}</div></details></div>`;
const lst=(a,n=5)=>!a||!a.length?'<p class="mute">None.</p>':a.length<=n?a.map(rule).join(""):a.slice(0,n).map(rule).join("")+`<details><summary class="mute">Show ${a.length-n} more</summary>${a.slice(n).map(rule).join("")}</details>`;
sec("research",()=>{const S=D.signals||[],T=D.trades||[];
 return `<div class="mute" style="font-size:13.5px">${(D.total||0).toLocaleString()} ideas tested so far; ${(D.champions||[]).length} rules passed every exam (paper only).</div>
  <details class="card" style="margin-top:8px"><summary>Rule signals in the last 3 hours (${S.length})</summary><p class="mute" style="font-size:13px">Entries fired by the research rules. They are not the Arbiter's decisions and nothing trades them.</p>${S.length?`<div class="scroll"><table><tr><th>Rule</th><th>Coin</th><th>Side</th><th>Fired</th><th>Entry</th></tr>${S.map(x=>`<tr><td>#${x.no??x.rule}</td><td>${esc(x.coin)}</td><td>${x.side}</td><td>${when(x.t)}</td><td>${fx(x.entry)}</td></tr>`).join("")}</table></div>`:""}</details>
  <details class="card" style="margin-top:8px"><summary>Champion rules (${(D.champions||[]).length})</summary>${lst(D.champions,6)}${(D.pausedCost||[]).length?`<details><summary class="mute">Paused by the cost check (${D.pausedCost.length})</summary>${lst(D.pausedCost)}</details>`:""}</details>
  <details class="card" style="margin-top:8px"><summary>Waiting for the final exam (${(D.validated||[]).length})</summary>${lst(D.validated)}</details>
  <details class="card" style="margin-top:8px"><summary>Near misses, twins and dropped rules</summary><h3>Near misses</h3>${lst(D.near)}<h3>Twins</h3>${(D.twins||[]).map(t=>`<div class="rule"><span class="tag">twin of #${t.of}</span> ${esc(t.text)}</div>`).join("")||'<p class="mute">None.</p>'}<h3>Dropped</h3>${lst(D.died_live)}</details>
  <details class="card" style="margin-top:8px"><summary>Research trades (${T.length})</summary><p class="mute" style="font-size:13px">Every champion rule's paper trades at $${D.margin} margin and ${D.lev}x, for study only.</p>${T.length?`<div class="scroll"><table><tr><th>Rule</th><th>Coin</th><th>Side</th><th>Entered</th><th>Move</th><th>$</th><th></th></tr>${T.slice(0,120).map(r=>`<tr><td>#${String(r.no??"?").replace(/,/g,", #")}</td><td>${esc(r.coin)}</td><td>${r.side}</td><td>${when(r.t)}</td><td>${r.pct>0?"+":""}${r.pct}%</td><td>${money(r.usd)}</td><td>${esc(r.type)}</td></tr>`).join("")}</table></div>`:""}</details>
  <details class="card" style="margin-top:8px"><summary>Invented measurements (${(D.blocks||[]).length} in use)</summary>${(D.blocks||[]).length?`<div class="scroll"><table><tr><th>Name</th><th>Formula</th><th>Tests</th></tr>${D.blocks.map(b=>`<tr><td>${esc(b.name||b.id)}</td><td><code>${esc(b.expr)}</code></td><td>${b.tests||0}</td></tr>`).join("")}</table></div>`:'<p class="mute">None.</p>'}</details>
  ${(D.lessons||[]).length?`<details class="card" style="margin-top:8px"><summary>What the research has learned</summary><ul>${D.lessons.map(l=>`<li>${esc(l)}</li>`).join("")}</ul></details>`:""}`});
// ── NEEDS YOU ───────────────────────────────────────────────────────
const qList=()=>(RF.queued||[]).map(n=>`<div style="padding:8px 0;border-top:1px solid var(--line);font-size:14px"><span class="tag near">approved</span> ${esc(n.text)}</div>`).join(""),
 forceList=()=>(RF.inForce||[]).length?RF.inForce.map(n=>`<div style="padding:8px 0;border-top:1px solid var(--line);font-size:14px">${esc(n.text)}<div>${(n.btn||[]).map(b=>btn(b[0],b[1],b[2])).join("")}</div></div>`).join(""):`<div class="mute">No approved change is in force.</div>`;
sec("needsFull",()=>`<div class="card">${needsList()}</div>${(RF.queued||[]).length?`<div class="card"><b>Approved - goes live at the next hourly run</b>${qList()}</div>`:""}${(RF.building||[]).length?`<div class="card"><b>Approved, being built</b>${RF.building.map(b=>`<div style="padding:8px 0;border-top:1px solid var(--line);font-size:14px">${esc(b.text)} <span class="mute">approved ${esc(b.at)} UTC</span></div>`).join("")}</div>`:""}<div class="card"><b>Your decisions in force</b>${forceList()}</div>`);
sec("receipts",()=>`<div class="card">${receiptsHTML()}</div>`);
sec("ownerItems",()=>{const w=((D.board||{}).waiting)||[];return `<div class="card">${w.length?`<ul style="padding-left:18px">${w.map(i=>`<li style="margin:6px 0;font-size:14px"><span class="mute">${esc(i.no)}.</span> ${esc(i.text)}</li>`).join("")}</ul>`:'<p class="mute">None.</p>'}<div class="mute" style="font-size:12.5px">From the handover's open items that need you (the same list as on the Build board).</div></div>`});
// ── HEALTH ──────────────────────────────────────────────────────────
sec("hcheck",()=>{const H_=D.healthSummary;if(!H_)return'<p class="mute">The first health report appears after the next run.</p>';const col={OK:"good",WARN:"warn",FAIL:"bad"};
 return `<div class="card"><b style="color:var(--${col[H_.overall]})">● Self-check: ${esc(H_.overall)}</b> <span class="mute">${H_.checks.filter(c=>c[1]=="OK").length}/${H_.checks.length} OK at ${esc(H_.at)} UTC</span> <a href="health.json" download style="float:right">⬇ Download health report</a>
  <table style="margin-top:8px">${H_.checks.map(c=>`<tr><td style="color:var(--${col[c[1]]});font-weight:650;width:60px">${c[1]}</td><td><b>${esc(c[0])}</b><div class="mute" style="font-size:12.5px">${esc(c[2])}</div></td></tr>`).join("")}</table></div>`});
sec("truthBox",()=>{const T=D.truthCheck;if(!T)return card("",`<p class="mute">Runs once a day after the page is built: it re-computes the page's main claims (Blitz and the real account, what they hold, contestants racing, Needs you, the side switch, the bar) from what really executed and compares them. The first result appears after the next daily check.</p>`);
 return card(`<span style="color:var(--${T.status=="OK"?"good":"warn"})">● ${esc(T.status)}</span> <span class="mute" style="font-weight:400">checked ${esc(T.at)} UTC</span>`,`${(T.mismatches||[]).length?`<ul>${T.mismatches.map(m=>`<li>${esc(m)}</li>`).join("")}</ul>`:'<p style="font-size:13.5px">Every checked claim matches what executed.</p>'}<div class="mute" style="font-size:12.5px">Checked: ${esc((T.checked||[]).join(", "))}.</div>`,T.status=="OK"?"good":"warn")});
sec("oversee",()=>{const O=D.overseer;if(!O||!O.promises)return'<p class="mute">Not available.</p>';const ic={"in use":"✅","on track":"⏳","BROKEN":"❌","parked":"⏸"};
 return `<details class="card"><summary>${O.promises.filter(p=>p.status=="BROKEN").length} broken data promise(s), ${(O.parts||[]).filter(p=>!p.ok).length} automatic part(s) need a look <span class="mute">${esc(O.at||"")} UTC</span></summary><table>${O.promises.map(p=>`<tr><td style="width:24px">${ic[p.status]||""}</td><td><b>${esc(p.source)}</b><div class="mute" style="font-size:12.5px">${esc(p.user)}: ${esc(p.detail)}</div></td></tr>`).join("")}</table><table style="margin-top:8px">${(O.parts||[]).map(p=>`<tr><td style="width:24px">${p.ok?"✅":p.warn?"⚠️":"❌"}</td><td><b>${esc(p.check)}</b><div class="mute" style="font-size:12.5px">${esc(p.detail)}</div></td></tr>`).join("")}</table></details>`});
sec("runs",()=>"<tr><th>Run (UTC)</th><th>Ideas tested</th><th>New validated</th><th>Seconds</th><th>Problems</th></tr>"+(D.runs||[]).map(r=>`<tr><td>${esc(r.at)}</td><td>${r.tested}</td><td>${r.validated}</td><td>${r.secs}</td><td style="font-size:12.5px">${esc((r.problems||[]).join("; "))}</td></tr>`).join(""));
sec("fam",()=>"<tr><th>Family</th><th>Tests</th><th>Best t</th><th>Survivors</th></tr>"+(D.families||[]).map(f=>`<tr><td>${esc(f[0])}</td><td>${f[1]}</td><td>${f[2]}</td><td>${f[3]}</td></tr>`).join(""));
sec("regradeBox",()=>{const g=(D.board||{}).regrade;if(!g)return"";const rows=Object.entries(g.accounts||{}).filter(([n,v])=>n=="blitz"&&(v.phantom||v.twoPart));
 return rows.length?card("Re-grade of Blitz's past records (Dec 10)",`<p class="mute" style="font-size:13px">Exits booked in a trade's entry hour before its fill were re-checked on 1-minute prices; the ones that never happened were replayed and the account corrected.</p>${rows.map(([n,v])=>`<div style="font-size:13.5px">Blitz: ${v.checked} checked, ${v.phantom} never happened, correction ${money(v.usd)}</div>`).join("")}`):""});
// ── BUILD BOARD (rm/board.py) ───────────────────────────────────────
sec("bdHead",()=>{const B=D.board;return B?`Built ${esc(B.at)} from the live state and the handover file (last updated ${esc(B.handoverUpdated||"?")}).`:null});
(()=>{const B=D.board;if(!B)return;const ago2=d=>d==null?"":d<1?"under a day":d.toFixed(d<10?1:0)+" days";
 const items=(a,empty)=>a&&a.length?`<ul style="padding-left:18px">${a.map(i=>`<li style="margin:6px 0;font-size:14px"><span class="mute">${esc(i.no)}.</span> ${esc(i.text)}</li>`).join("")}</ul>`:`<p class="mute">${empty}</p>`;
 sec("bdLive",()=>`<h3 style="margin:4px 0 8px">Trading now</h3><div class="mini">${(B.live||[]).map(a=>`<div class="card" style="${a.real?"border-left:4px solid var(--warn)":""}"><b>${esc(a.name)}</b><div class="mute" style="font-size:12.5px">${esc(a.note||"")}</div><div style="font-size:20px;margin:6px 0">${usd(a.equity)} ${a.pct==null?"":colPct(a.pct)}</div><div class="mute" style="font-size:12.5px">from ${usd(a.putIn??a.start)}${a.putIn!=null?" put in,":" in"} ${ago2(a.days)}${a.putIn!=null?" ago":""} · ${a.closed} closed, ${a.wins} won · ${a.open.length?"open: "+esc(a.open.join(", ")):"nothing open"}</div></div>`).join("")}</div>`);
 sec("bdWait",()=>`<h3>Waiting for you (${(B.waiting||[]).length})</h3>${items(B.waiting,"Nothing is waiting for you.")}`);
 sec("bdNext",()=>`<h3>Next (approved, in priority order)</h3>${items(B.next,"Nothing queued.")}`);
 sec("bdRace",()=>`${(B.books||[]).length?`<h3>Racing with their own trades, on paper (${B.books.length})</h3><div class="scroll"><table><tr><th>Contestant</th><th>What it does</th><th>Running</th><th>Account</th><th>Test so far</th></tr>${B.books.map(r=>`<tr><td><b>${esc(r.name)}</b></td><td style="font-size:13px">${esc(r.what)}</td><td>${ago2(r.days)}</td><td>${usd(r.equity)}</td><td style="font-size:13px">${esc(r.test)}</td></tr>`).join("")}</table></div>`:""}<h3>Racing into the Arbiter's odds (${(B.racing||[]).length})</h3><div class="scroll"><table><tr><th>Contestant</th><th>Change</th><th>Running</th><th>Test so far</th></tr>${(B.racing||[]).map(r=>`<tr><td><b>${esc(r.name)}</b></td><td style="font-size:13px">${esc(r.what)}</td><td>${ago2(r.days)}</td><td style="font-size:13px">${r.state==null?"starting":esc(r.decision||r.state)}${r.bets!=null?`: ${r.bets} separate market moves`:""}</td></tr>`).join("")}</table></div>`);
 sec("ideaBoard",()=>{const ib=B.ideas;return ib?`<h3>Idea board</h3><p class="mute" style="font-size:13px">${esc(ib.note||"")}</p><div class="scroll"><table><tr><th>Idea</th><th>Needs</th><th>Status now</th></tr>${(ib.ideas||[]).map(i=>`<tr><td><b>${esc(i.name)}</b></td><td class="mute">${esc(i.needs)}</td><td style="font-size:13px">${esc(i.status)}</td></tr>`).join("")}</table></div>`:""});})();
// live prices for open positions, straight from Binance in YOUR browser (display only; Binance and the hourly run book the trades)
(()=>{const note=$("livenote");if(!note)return;const gc=()=>[...document.querySelectorAll(".pos")];if(!gc().length){note.textContent="";return}note.textContent="Live prices: connecting to Binance…";
 async function prices(){for(const url of["https://fapi.binance.com/fapi/v1/ticker/price","https://data-api.binance.vision/api/v3/ticker/price"]){try{const r=await fetch(url,{cache:"no-store"});if(!r.ok)continue;const j=await r.json();const m={};j.forEach(x=>m[x.symbol]=+x.price);return [m,url.includes("fapi")?"Binance futures":"Binance spot"]}catch(e){}}return [null,null]}
 const pick=(m,c)=>m[c+"USDT"]||(c.startsWith("1000")&&m[c.slice(4)+"USDT"]?m[c.slice(4)+"USDT"]*1000:null);
 async function go(){const [m,src]=await prices();if(!m){note.textContent="Live prices unavailable right now (values are from the last update).";return}const tot={};
  gc().forEach(el=>{const px=pick(m,el.dataset.coin);if(!px)return;const q={sd:+el.dataset.sd,avg:+el.dataset.avg,notional:+el.dataset.notional,margin:+el.dataset.margin,lo:+el.dataset.lo||null,hi:+el.dataset.hi||null};
   const pn=pnlOf(q,px),roe=pn/q.margin*100,c=`var(--${pn>=0?"good":"bad"})`;tot[el.dataset.acct]=(tot[el.dataset.acct]||0)+pn;
   const le=el.querySelector(".liveest");      // a SEPARATE, labelled estimate: the stored numbers above are never replaced
   if(le)le.innerHTML=`Live estimate (${src} prices, ${new Date().toLocaleTimeString()}): price ${fx(px)} · <span style="color:${c}">${pn>=0?"+":""}${usd(pn)} (${roe>=0?"+":""}${roe.toFixed(2)}% on margin)</span>. The figures above are the recorded ones.`});
  document.querySelectorAll(".liveeq").forEach(v=>{const u=tot[v.dataset.acct];if(u!=null)v.textContent=usd(+v.dataset.cash+u)});
  note.textContent=`Live estimates from ${src} prices, ${new Date().toLocaleTimeString()} (every 5 s, in your browser), shown separately under each open trade. Account figures are the recorded ones; trades are booked by Binance and the machine, not by this page.`}
 go();setInterval(go,5000)})();
// Dec 23: the squeeze engine's 5-minute paper lane. Drawn from the page's copy, then refreshed from its own branch (public data, read by YOUR browser)
let impHTML=null;(()=>{const I0=RF.impulse||{};let V=I0.view||null,src="the page's copy",off=0;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",nm=s=>esc(String(s||"").replace(/_/g," ").toLowerCase()),pc=(v,d=2)=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(d)}%`,cl=v=>v==null?"":`style="color:var(--${v>=0?"good":"bad"})"`;
 const armNm=a=>{const p=a.split("|");return `${nm(p[0])}${p[1]!="BASE"?` <span class="tag">${esc(p[1])}</span>`:""} · ${esc(p[2].toLowerCase())}`};
 const head=()=>{const age=Math.round((Date.now()/1000-V.at)/60),err=Object.keys(V.errors||{}).length,blind=off&&age>20&&!err,bad=age>20||err;return `<div>${blind?`<b class="mute">○ saved view from ${hm(V.at)} UTC</b> <span class="mute" style="font-size:12.5px">· your browser could not load the live view just now (it tries again every 5 minutes), so this does not say whether the engine is running; the Health tab does</span>`:`<b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>`} <span class="mute" style="font-size:12.5px">· bar ${hm(V.lastBar)} UTC · market ${esc(V.regime||"?")}${V.tape&&V.tape.trending!=null?` · tape: ${V.tape.trending} coins trending, ${V.tape.fading} fading`:""} · ${V.runs24} checks in 24 h, longest pause ${Math.round((V.gap||0)/60)} min · from ${src}</span>${Object.keys(V.errors||{}).length?`<div class="mute" style="font-size:12.5px">Problems: ${esc(JSON.stringify(V.errors))}</div>`:""}</div>`};
 const sigs=n=>{const S=(V.signals||[]).slice(0,n);return S.length?`<div class="scroll"><table><tr><th>Bar closed (UTC)</th><th>Coin</th><th>Signal</th><th>Reading</th><th>What happened</th></tr>${S.map(s=>`<tr><td>${hm(s.t)}</td><td><b>${esc(s.coin)}</b></td><td>${nm(s.trigger)}${s.variant!="BASE"?` <span class="tag">${esc(s.variant)}</span>`:""}</td><td>${s.m&&s.m.x!=null?`${s.m.x.toFixed(1)}x normal, $${Math.round((s.m.liq6||0)/1000)}k`:Object.entries(s.m||{}).filter(e=>typeof e[1]=="number").slice(0,3).map(([k,v])=>`${esc(k)} ${Math.abs(v)>=100?Math.round(v).toLocaleString():+v.toPrecision(2)}`).join(", ")||"–"}</td><td style="font-size:12.5px">${s.why?esc(s.why):`entered ${s.entered} paper account${s.entered==1?"":"s"} ${s.lag}s after the bar`}</td></tr>`).join("")}</table></div>`:`<p class="mute">No signal has fired yet.</p>`};
 const near=()=>(V.near||[]).length?`<p class="nums">Biggest bursts right now: ${V.near.slice(0,4).map(x=>`<b>${esc(x.coin)}</b> ${esc(x.who)} ${x.x}x`).join(" · ")} (size alone is not enough: a signal needs 6x, 10x or 15x and also the right price move, buyers or sellers and order book)</p>`:"";
 const gh=(r,L)=>{const v=(r.gh||{})[L];return r.n&&v!=null?`<td ${cl(v)}>${pc(v,3)}</td>`:"<td>–</td>"};
 const passage=()=>{const T=V.fpt||[];return `<h4 style="margin:14px 0 4px">Does the target come first often enough?</h4><p class="nums">Break-even = how often the target must be reached before the stop to pay all costs. By chance = what a price without direction would do. Trades closed by the time limit count as not reached.</p>${T.length?`<div class="scroll"><table><tr><th>Exit</th><th>Side</th><th>Tape at entry</th><th>Entries</th><th>Target first</th><th>Break-even</th><th>By chance</th><th>Minutes held (by chance)</th></tr>${T.map(x=>`<tr><td>${esc(x.shape.toLowerCase())}</td><td>${esc(x.side.toLowerCase())}</td><td>${esc(x.tape)}</td><td>${x.n}</td><td ${x.n>=30?cl(x.hit-x.be):""}>${x.hit}%${x.n<30?` <span class="mute">few</span>`:""}</td><td>${x.be}%</td><td>${x.walk}%</td><td>${x.min} <span class="mute">(${x.minWalk})</span></td></tr>`).join("")}</table></div>`:`<p class="mute">Fills as new trades close.</p>`}`};
 const fast=()=>{const F=V.fast;if(!F)return"";const bar=(w,e,nd)=>`<div style="background:var(--line);height:6px;border-radius:3px;min-width:70px"><div style="width:${w}%;height:6px;border-radius:3px;background:var(--${w>=100?"good":"acc"})"></div></div><span class="mute" style="font-size:12px">${e>=100?Math.round(e):e} of ${nd}</span>`,lo=Object.entries(F.losing||{});
  return `<h4 style="margin:14px 0 4px">Fast reader: which signal family is really good?</h4><p class="nums">Read every 5 minutes; a verdict can come at any moment. <b>Picks better</b>: its signals against coins drawn by lot at the same moment, same side, over the next 4 hours. <b>Earns</b>: its base accounts after all costs. The number is the evidence: 1 = nothing yet, below 1 = against it. Generation 2 is proven at 80, the week 1 families at ${F.need}. Both must be proven, with at least ${F.floor[0]} signals on ${F.floor[1]} days. The chance that any worthless account ever passes, here or in the 30-trade exam, stays 5% in total.</p><div class="scroll"><table><tr><th>Family</th><th>Signals</th><th>Days</th><th>Better than the lot, a signal</th><th>Picks better</th><th>Earns</th><th>Verdict</th></tr>${F.rows.map(r=>`<tr><td><b>${esc(r.family)}</b></td><td>${r.n} <span class="mute">(${r.long} long, ${r.n-r.long} short)</span></td><td>${r.days}</td><td ${cl(r.edge)}>${pc(r.edge,3)}</td><td>${bar(r.skillWay,r.skill,r.need||F.need)}</td><td>${bar(r.moneyWay,r.money,r.need||F.need)}</td><td style="font-size:12.5px">${r.passed.length?`<b>passed</b>: ${r.passed.map(armNm).join(", ")}`:r.closed?"closed after week 1":r.skillWay>=100?"picks better, money not proven":"open"}</td></tr>`).join("")}</table></div>${lo.length?`<details><summary>Marked as losing (${lo.length}): each mark has at most a 1 in 20 chance of being wrong; the accounts keep running</summary><ul>${lo.map(([a,x])=>`<li>${armNm(a)}: ${pc(x.mean,3)} a trade over ${x.n} trades when it was marked (${hm(x.at)} UTC)</li>`).join("")}</ul></details>`:""}`};
 const board=()=>{const R_=V.rows||[],off_=r=>r.status=="retired"||r.status=="archived",a=R_.filter(r=>!off_(r)),d=R_.filter(off_),row=r=>`<tr><td>${armNm(r.arm)}</td><td>${esc(r.side.toLowerCase())}</td><td>${r.n}${r.open?` <span class="mute">+${r.open} open</span>`:""}</td><td>${r.win==null?"–":r.win+"%"}</td><td ${cl(r.r)}>${pc(r.r,3)}</td>${gh(r,"20")}${gh(r,"15")}<td ${cl(r.eq["20"]-500)}>${usd(r.eq["20"])} <span class="mute">fell ${r.dd["20"]}%</span></td><td ${cl(r.eq["15"]-500)}>${usd(r.eq["15"])} <span class="mute">fell ${r.dd["15"]}%</span></td><td style="font-size:12.5px">${r.status=="passed"?"<b>passed</b>":off_(r)?esc(r.why||r.status):`judged at ${r.next}${r.p!=null?`, last p ${r.p}`:""}`}</td></tr>`,
   h=`<tr><th>Signal · exit</th><th>Side</th><th>Closed</th><th>Won</th><th>A trade, after costs</th><th>Growth an hour, x 20</th><th>x 15</th><th>$500 at 30% x 20</th><th>$500 at 30% x 15</th><th>Exam</th></tr>`;
  return `<p class="nums">${V.armsN} paper accounts registered, ${V.closedN??d.length} closed, ${a.length} running ones have traded, ${V.openN} positions open, ${V.missed} signals missed. Generation 2 (started Dec 30 with $500 each) comes first, then the running accounts of week 1, those with 10 or more closed trades before the rest; each part is ranked by growth per hour (after fees, slippage and funding, counted from the day each account started). The ranking proves nothing until an account passes.</p>${a.length?`<div class="scroll"><table>${h}${a.slice(0,20).map(row).join("")}</table></div>${a.length>20?`<details><summary>${a.length-20} more</summary><div class="scroll"><table>${h}${a.slice(20).map(row).join("")}</table></div></details>`:""}`:""}${d.length?`<details><summary>Retired or closed after week 1, and why (${d.length})</summary><div class="scroll"><table>${h}${d.map(row).join("")}</table></div></details>`:""}`};
 const open_=()=>(V.open||[]).length?`<p class="nums">Open: ${V.open.slice(0,10).map(o=>`<b>${esc(o.coin)}</b> ${esc(o.side.toLowerCase())} <span ${cl(o.now)}>${pc(o.now)}</span>`).join(" · ")}</p>`:"";
 const chairs=()=>{const C=I0.chairs||{},G=C.progress||[];return `<h4 style="margin:14px 0 4px">Chair gate (records only)</h4><p class="nums">Muted now: ${(C.masked||[]).map(esc).join(", ")||"nothing"}. A layer is judged after 300 scored calls over 10 days on a side.</p>${G.length?(()=>{const by={};G.forEach(g=>(by[g.layer]=by[g.layer]||{})[g.side]=g);const c=g=>g?`<td>${g.n} / 300 calls, ${g.days} / 10 days${g.verdict=="waiting"?"":` · <b>${esc(g.verdict)}</b>`}</td>`:"<td>–</td>",f=G.filter(g=>g.verdict=="HELPER"||g.verdict=="REPLACEMENT"),mx=Math.max(...G.map(g=>g.n));return `<p class="nums">${Object.keys(by).length} candidates (racing layers and new data feeds); the furthest has ${mx} of 300 calls. ${f.length?"Earned a verdict: "+f.map(g=>esc(g.layer+" "+g.side+" "+g.verdict)).join(", "):"No verdict yet."}</p><details><summary>Every candidate</summary><div class="scroll"><table><tr><th>Candidate</th><th>Long</th><th>Short</th></tr>${Object.keys(by).map(l=>`<tr><td>${esc(l)}</td>${c(by[l].long)}${c(by[l].short)}</tr>`).join("")}</table></div></details>`})():`<p class="mute">First scored calls appear about 2 days after the start (${hm(C.born)} UTC), when their results are known.</p>`}`};
 const feeds=()=>{const F=I0.feeds||[];return F.length?`<h4 style="margin:14px 0 4px">New data feeds</h4><div class="scroll"><table><tr><th>Feed</th><th>Rows</th><th>Newest (UTC)</th><th>State</th></tr>${F.map(f=>`<tr><td>${esc(f.what)}</td><td>${f.rows==null?"–":f.rows.toLocaleString()}</td><td>${hm(f.newest)}</td><td style="color:var(--${f.ok?"good":"warn"})">${f.ok?"ok":"late"}</td></tr>`).join("")}</table></div>`:""};
 impHTML=()=>{sec("impNow",()=>V&&V.at?card("",head()+sigs(4)+near()+open_()+`<p class="nums"><a href="#testing" data-go="testing">All accounts and results →</a></p>`):card("",`<span class="mute">Starts with its first 5-minute run.</span>`));
  sec("impBox",()=>V&&V.at?card("",head()+`<h4 style="margin:12px 0 4px">Latest signals</h4>`+sigs(12)+near()+open_()+fast()+`<h4 style="margin:14px 0 4px">Accounts</h4>`+board()+passage()+chairs()+feeds()):card("",`<span class="mute">Starts with its first 5-minute run.</span>`+chairs()+feeds()))};
 impHTML();
 // Dec 23: GitHub's API answers one internet address only 60 times an hour (shared by everybody behind it), so the open file address comes first and the API is the spare
 const SRC=[["https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/impulse/live.json",{cache:"no-store"}],["https://api.github.com/repos/dukaelementsdotcom/autopilot/contents/live.json?ref=impulse",{headers:{Accept:"application/vnd.github.raw+json"},cache:"no-store"}]];
 const pull=async()=>{let got=0;for(const [u,o] of SRC){try{const r=await fetch(u,o);if(!r.ok)continue;const x=await r.json();if(!x||!x.at)continue;got=1;if(!V||x.at>=V.at){V=x;src="the live lane"}break}catch(e){}}off=got?0:1;impHTML()};pull();setInterval(pull,300000);setInterval(impHTML,60000)})();
// Dec 25: "Surest First": the page's copy, then refreshed from its own branch by YOUR browser
(()=>{let V=RF.sheriff||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=(v,d=2)=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(d)}%`,cl=v=>v==null?"":`style="color:var(--${v>=0?"good":"bad"})"`,kn={sheriff:"violent move",birth:"newborn contract",door:"Seoul's door"},sd=s=>s>0?"Bought":"Shorted";
 const draw=()=>sec("sureBox",()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length;
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${esc(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div><p class="help">${esc(V.what)}. $500 of its own, 30% margin at 10x, four trades at most. Past: ${pc(V.past[1])} real move a trade over ${V.past[0]} trades; live, expect about ${esc(V.expect)}.</p>
  <p class="nums">Account <b ${cl(V.eq-500)}>${usd(V.eq)}</b>${V.n?` · ${V.n} closed on ${V.days} days a week · won ${V.won}% · <span ${cl(V.r)}>${pc(V.r)}</span> real move a trade = <span ${cl(V.onMargin)}>${pc(V.onMargin,1)}</span> on margin · fell ${V.fall}% at most`:" · no trade closed yet"}${V.eq20!=null?` · at 20x <b ${cl(V.eq20-500)}>${usd(V.eq20)}</b>${V.n?` (fell ${V.fall20}% at most)`:""}`:""}${V.missed?` · ${V.missed} hours missed`:""} · ${V.status=="passed"?"<b>passed: tell Claude</b>":V.status=="retired"?"stopped, it loses":`judged at ${V.next} trades`}</p>
  ${Object.keys(V.by||{}).length?`<p class="nums mute">${Object.entries(V.by).map(b=>`${esc(kn[b[0]]||b[0])}: ${b[1][0]} trades, ${pc(b[1][1])}`).join(" · ")}</p>`:""}${V.read?`<p class="nums mute">Last reading ${hm(V.read[0])} UTC: ${V.read[1]} coins looked at, ${V.read[2]} violent moves, ${V.read[3]} sure enough</p>`:""}
  ${(V.open||[]).map(o=>`<p class="nums">${sd(o.s)} <b>${esc(o.c)}</b> with its shield (${esc(kn[o.kind]||o.kind)}) <span ${cl(o.now)}>${pc(o.now)}</span>, out by ${hm(o.out)} UTC</p>`).join("")}${(V.closed||[]).slice(0,6).map(x=>`<p class="nums mute">${hm(x[3])} ${sd(x[1])} ${esc(x[0])} ${pc(x[4])}, ${esc(x[5])}</p>`).join("")}
  <details><summary>Latest decisions</summary>${(V.notes||[]).map(n=>`<p class="nums">${hm(n.t)} UTC · ${esc(n.text)}</p>`).join("")||'<p class="mute">Nothing yet.</p>'}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/sheriff/live.json",{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)})();
// Dec 27: "The Draft": the page's copy, then refreshed from its own branch by YOUR browser
[["draft","draftBox"],["liquid","liquidBox"]].forEach(([K_,X_])=>{let V=RF[K_]||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=(v,d=2)=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(d)}%`,cl=v=>v==null?"":`style="color:var(--${v>=0?"good":"bad"})"`,kn={sure:"very sure",usual:"sure"},sd=s=>s>0?"Bought":"Shorted";
 const draw=()=>sec(X_,()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length;
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${esc(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div><p class="help">${esc(V.what)}. $500 of its own, 30% margin at 10x, eight trades at most. Past: ${pc(V.past[1])} real move a trade over ${V.past[0]} trades; live, expect about ${esc(V.expect)}.${V.next_?` Next draft ${hm(V.next_)} UTC.`:""}${V.late!=null?` Being late and the spread cost ${V.late}% a trade so far.`:""}${V.sec!=null?` Filled ${V.sec} seconds after the hour on average.`:""}${V.floor?` ${V.floor} coins refused by the floor.`:""}</p>
  <p class="nums">Account <b ${cl(V.eq-500)}>${usd(V.eq)}</b>${V.n?` · ${V.n} closed on ${V.days} days a week · won ${V.won}% · <span ${cl(V.r)}>${pc(V.r)}</span> real move a trade = <span ${cl(V.onMargin)}>${pc(V.onMargin,1)}</span> on margin · fell ${V.fall}% at most`:" · no trade closed yet"}${V.eq20!=null?` · at 20x <b ${cl(V.eq20-500)}>${usd(V.eq20)}</b>${V.n?` (fell ${V.fall20}% at most)`:""}`:""}${V.missed?` · ${V.missed} drafts missed`:""} · ${V.status=="passed"?"<b>passed: tell Claude</b>":V.status=="retired"?"stopped, it loses":`judged at ${V.next} trades`}</p>
  ${Object.keys(V.by||{}).length?`<p class="nums mute">${Object.entries(V.by).map(b=>`${esc(kn[b[0]]||b[0])}: ${b[1][0]} trades, ${pc(b[1][1])}`).join(" · ")}</p>`:""}${V.read?`<p class="nums mute">Last draft ${hm(V.read[0])} UTC: ${V.read[1]} coins looked at, ${V.read[2]} read in full, ${V.read[3]} sure enough</p>`:""}
  ${(V.open||[]).map(o=>`<p class="nums">${sd(o.s)} <b>${esc(o.c)}</b> with its shield (${esc(kn[o.kind]||o.kind)}) <span ${cl(o.now)}>${pc(o.now)}</span>, out by ${hm(o.out)} UTC</p>`).join("")}${(V.closed||[]).slice(0,6).map(x=>`<p class="nums mute">${hm(x[3])} ${sd(x[1])} ${esc(x[0])} ${pc(x[4])}, ${esc(x[5])}</p>`).join("")}
  <details><summary>Latest decisions</summary>${(V.notes||[]).map(n=>`<p class="nums">${hm(n.t)} UTC · ${esc(n.text)}</p>`).join("")||'<p class="mute">Nothing yet.</p>'}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch(`https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/${K_}/live.json`,{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)});
// Dec 29: "The Duels": the page's copy first, then their own branch by YOUR browser
(()=>{let V=RF.pots||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=v=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v)}%`,cl=v=>`style="color:var(--${v>=0?"good":"bad"})"`;
 const draw=()=>sec("potsBox",()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length;
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${esc(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div><p class="help">The surest coin to rise against the surest coin to fall. No stop, 20x, up to three days. The account is split into six pots, one for each duel, so one crazy coin can never take more than its own pot. Past test 2025 to 2026: ${pc(V.past.r)} on margin a duel, about ${V.past.month}x a month, deepest fall ${V.past.fall}%, ${V.past.lost} of ${V.past.n} duels lost their pot. Not proven yet.</p>
  <p class="nums">Account <b ${cl(V.eq-V.start)}>${usd(V.eq)}</b> from ${usd(V.start)} · ${V.n} duels finished${V.n?`, ${V.won}% won, ${pc(V.r)} on margin each, ${V.dead} pots lost`:""} · deepest fall ${V.dd}% · ${(V.open||[]).length} of 6 pots busy</p>
  ${(V.open||[]).map(o=>`<p class="nums">Bought <b>${esc(o.L)}</b>, shorted <b>${esc(o.S)}</b>, ${usd(o.usd)} each: <span ${cl(o.r)}>${pc(o.r)} on margin (${o.gain>=0?"+":"−"}${usd(Math.abs(o.gain))})</span>, until ${hm(o.out)} UTC</p>`).join("")}${(V.closed||[]).map(o=>`<p class="nums mute">${hm(o.exit)}: ${esc(o.L)} against ${esc(o.S)} <span ${cl(o.r)}>${pc(o.r)}</span>, ${esc(o.how)}</p>`).join("")}
  <details><summary>Latest decisions</summary>${(V.log||[]).map(n=>`<p class="nums">${hm(n.t)} UTC · ${esc(n.text)}</p>`).join("")||'<p class="mute">Nothing yet.</p>'}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/pots/live.json",{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)})();
// Dec 28: "The 5x Run": the page's copy first, then its own branch by YOUR browser
// Dec 31: the hedge live: both sides of every open 5x trade, from the entry prices its lane wrote down and Bitget's live prices read by YOUR browser. Display only
const HG=(()=>{const TEN="ETH SOL XRP DOGE ADA AVAX LINK LTC DOT BCH".split(" "),P={},L={sheriff:RF.sheriff,draft:RF.draft,liquid:RF.liquid};let ws=null,last=0,subs="",tried=0;
 const m$=v=>`${v>=0?"+":"−"}$${Math.abs(v).toFixed(2)}`,col=v=>`var(--${v>=0?"good":"bad"})`;
 const row=(t,v,mx)=>{const w=Math.min(50,50*Math.abs(v)/mx);return `<div style="display:grid;grid-template-columns:minmax(120px,1.1fr) 2fr 84px;gap:10px;align-items:center;margin:5px 0"><span>${t}</span><div style="position:relative;height:12px;border-radius:3px;background:var(--line)"><div style="position:absolute;top:0;bottom:0;width:${w}%;${v>=0?"left:50%":"right:50%"};background:${col(v)};border-radius:3px"></div><div style="position:absolute;left:50%;top:-2px;bottom:-2px;width:1px;background:var(--mute,#888)"></div></div><b class="nums" style="text-align:right;color:${col(v)}">${m$(v)}</b></div>`};
 const calc=o=>{const t=((L[o.k]||{}).open||[]).find(x=>x.c===o.c&&x.at===o.at);if(!t||!t.ten||!P[o.c]||TEN.some(c=>!P[c]))return null;const coin=o.usd*o.s*(P[o.c]/t["in"]-1),sh=-o.usd*o.s*TEN.reduce((a,c,i)=>a+P[c]/t.ten[i]-1,0)/10,fee=-o.usd*.0026,late=-o.usd*(o.off||0);return{coin,sh,fee,late,all:coin+sh+fee+late}};
 const foot=(r,w)=>`<p class="nums" style="margin:4px 0 0"><span class="mute">Fees ${m$(r.fee)}${Math.abs(r.late)>=.005?` · ${w} ${m$(r.late)}`:""}</span> · together <b style="color:${col(r.all)}">${m$(r.all)}</b>${Date.now()-last<30000?` <span style="color:var(--good)">● live</span>`:` <span class="mute">price paused</span>`}</p>`;
 const sum=L=>{if(L.length<2)return"";const R=L.map(calc).filter(Boolean),n=R.length;if(!n)return`<span class="mute">Waiting for live prices…</span>`;const t=R.reduce((a,r)=>{for(const k in a)a[k]+=r[k];return a},{coin:0,sh:0,fee:0,late:0,all:0}),mx=Math.max(Math.abs(t.coin),Math.abs(t.sh),1);return`<b>${n<L.length?`${n} of ${L.length} open trades added up (no live price for the rest yet)`:`All ${n} open trades added up`}</b>`+row("The trades",t.coin,mx)+row("Their shields",t.sh,mx)+foot(t,L.some(o=>o.k==="liquid")?"entry price":"joined later")+`<p class="help" style="margin:4px 0 0">The pot above already counts this, as of its last check.</p>`};
 const html=o=>{const r=calc(o);if(!r)return `<span class="mute">Waiting for live prices…</span>`;const mx=Math.max(Math.abs(r.coin),Math.abs(r.sh),1);return row(`${o.s>0?"Bought":"Shorted"} <b>${esc(o.c)}</b>`,r.coin,mx)+row(`Shield: ${o.s>0?"shorted":"bought"} 10 big coins`,r.sh,mx)+foot(r,o.k==="liquid"?"price for its size":"joined later")};
 const paint=()=>document.querySelectorAll("[data-hg]").forEach(e=>{try{e.innerHTML=html(JSON.parse(e.dataset.hg))}catch(x){}})||document.querySelectorAll("[data-hgs]").forEach(e=>{try{e.innerHTML=sum(JSON.parse(e.dataset.hgs))}catch(x){}});
 const want=()=>[...new Set([...TEN,...[...document.querySelectorAll("[data-hg]")].map(e=>JSON.parse(e.dataset.hg).c)])];
 const open=()=>{const W=want();if(W.length===TEN.length){if(ws){ws.onclose=null;ws.close();ws=null}subs="";return}const k=W.join();if(ws&&ws.readyState<2&&k===subs)return;if(Date.now()-tried<5000)return;tried=Date.now();if(ws){ws.onclose=null;ws.close()}subs=k;try{ws=new WebSocket("wss://ws.bitget.com/v2/ws/public")}catch(e){return}
  ws.onopen=()=>ws.send(JSON.stringify({op:"subscribe",args:W.map(c=>({instType:"USDT-FUTURES",channel:"ticker",instId:c+"USDT"}))}));ws.onmessage=e=>{if(e.data==="pong")return;try{for(const x of JSON.parse(e.data).data||[]){const b=+x.bidPr,a=+x.askPr;if(b>0&&a>0){P[x.instId.slice(0,-4)]=(a+b)/2;last=Date.now()}}}catch(x){}};ws.onclose=()=>{ws=null}};
 const pull=()=>Promise.all(Object.keys(L).map(async k=>{try{const r=await fetch(`https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/${k}/live.json`,{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!L[k]||x.at>=L[k].at))L[k]=x}}catch(e){}}));
 pull();setInterval(pull,300000);setInterval(()=>{if(document.hidden)return;open();paint()},1000);setInterval(()=>{if(ws&&ws.readyState===1)ws.send("ping")},25000);return{html,calc,sum,P,L}})();
// Dec 31: one shared, matched shield beside both pots
let NS=RF.netshield||null;const NSpull=async()=>{try{const r=await fetch("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/netshield/live.json",{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!NS||x.at>=NS.at))NS=x}}catch(e){}};NSpull();setInterval(NSpull,300000);
const NSline=k=>{const p=NS&&NS.pots&&NS.pots[k];if(!p||(!p.n&&!p.open.length))return"";const a=p.ahead;return `<p class="help">Test beside it: <b>one shared shield, matched to each coin</b>, is <b style="color:var(--${a>=0?"good":"bad"})">$${Math.abs(a).toFixed(2)} ${a>=0?"ahead of":"behind"}</b> the separate shields so far · deepest fall $${p.dd[1].toFixed(0)} instead of $${p.dd[0].toFixed(0)} · ${p.n} trades finished</p>`};
[["fivex","fivexBox"],["fivexl","fivexlBox"]].forEach(([K_,X_])=>{let V=RF[K_]||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=v=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(2)}%`,cl=v=>`style="color:var(--${v>=0?"good":"bad"})"`,hw={goal:"5x reached",time:"30 days over",gone:"pot gone"};
 const draw=()=>sec(X_,()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length,p=Math.max(0,Math.min(100,100*V.pot/V.goal));
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${esc(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div>${K_=="fivexl"?`<p class="help">The same goal rule, fed by The Draft, liquid and Surest First, and every order pays the real book for its size. Your ladder: a run that reaches 5x starts the next one with $500 more, and the rest is taken out ($500, $1,000, $1,500…); after a failed run it starts again with $500. Past replay with real fills: ${V.past.hit}% of the sprints reached 5x, ${V.past.gone}% lost nearly the whole pot.</p><p class="nums">Taken out <b>${usd(V.vault)}</b> · put in ${usd(V.paid)} · taken out and pot together <b ${cl(V.net)}>${usd(V.total)}</b></p>`:`<p class="help">One pot of ${usd(V.start)} tries to become ${usd(V.goal)} within 30 days, with the trades of Surest First and the Draft at up to 20x. Each trade is sized by how far the goal is and how much time is left. In ${V.past.runs} past runs ${V.past.hit}% reached 5x and ${V.past.gone}% lost nearly the whole pot; live, expect about ${V.past.live}% and ${V.past.liveGone}%.</p>`}
  <p class="nums">Pot <b ${cl(V.pot-V.start)}>${usd(V.pot)}</b> = <b>${V.x}x</b> · ${V.t0?`run ${V.all+1}, until ${hm(V.until)} UTC · ${V.n} trades closed, ${V.won} won · lowest ${usd(V.low)} · margin in use ${V.margin}%`:"waiting for the first trade of the run"}</p><div style="height:8px;border-radius:4px;background:var(--line)"><div style="height:8px;border-radius:4px;width:${p}%;background:var(--good)"></div></div>
  ${(V.open||[]).filter(o=>o.k).length>1?(H=>`<div data-hgs="${esc(JSON.stringify(H))}" style="margin:12px 0 14px;padding:10px 12px;border:1px solid var(--line);border-radius:8px">${HG.sum(H)}</div>`)(V.open.filter(o=>o.k).map(o=>({c:o.c,s:o.s,k:o.k,at:o.at,usd:o.usd,off:o.off}))):""}${(V.open||[]).map(o=>`<p class="nums">${o.s>0?"Bought":"Shorted"} ${usd(o.usd)} of <b>${esc(o.c)}</b> at ${o.lev}x (${esc(o.l)}) <span ${cl(o.r)}>${pc(o.r)}</span></p>${o.k?`<div data-hg="${esc(JSON.stringify({c:o.c,s:o.s,k:o.k,at:o.at,usd:o.usd,off:o.off}))}" style="margin:0 0 12px">${HG.html(o)}</div>`:""}`).join("")+NSline(K_)}${V.all?`<p class="nums"><b>${V.hit} of ${V.all}</b> runs reached 5x</p>`:""}${(V.runs||[]).map(r=>`<p class="nums mute">${hm(r.from)} to ${hm(r.to)}: ${r.x}x, ${esc(hw[r.how]||r.how)}, ${r.n} trades</p>`).join("")}
  <details><summary>Latest decisions</summary>${(V.log||[]).map(n=>`<p class="nums">${hm(n.t)} UTC · ${esc(n.text)}</p>`).join("")||'<p class="mute">Nothing yet.</p>'}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch(`https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/${K_}/live.json`,{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)});
// Dec 27: the team: its strategies in one account; the page's copy first, then its own branch by YOUR browser
(()=>{let V=RF.team||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=v=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(2)}%`,cl=v=>v==null?"":`style="color:var(--${v>=0?"good":"bad"})"`,sd=s=>s>0?"long":"short",
 ac=(n,a,w)=>`<p class="nums"><b>${n}</b>: <b ${cl(a.eq-500)}>${usd(a.eq)}</b>${a.n?` · ${a.n} trades closed · won ${a.won}% · fell ${a.fall}% at most`:` · ${w}`}${a.perDay!=null?` · ${a.perDay} trades a day`:""}${a.month!=null?` · pace <b>${a.month}x a month</b>`:""}</p>`;
 const draw=()=>sec("teamBox",()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length,nm=i=>esc((V.members.find(m=>m.id==i)||{}).name||i);
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${esc(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div><p class="help">${V.members.length} strategies trade side by side in one $500 account: 20x, 15% of the account a trade, six trades at most, three of one strategy. A second account lets a strategy play only after it has passed an entry check: ${V.need} trades on ${V.needDays} days, in profit, with under 3% chance of luck. It is checked again every 10 trades and can lose its place. The pace a month is shown after 14 days.</p>
  ${ac("Everybody plays",V.acc.ALL,"no trade closed yet")}${ac("Only those that passed the check",V.acc.PROVEN,"nobody has passed yet")}
  <div class="scroll"><table><tr><th>Strategy</th><th>Trades</th><th>Days</th><th>Won</th><th>Real move a trade</th><th>Brought</th><th>Entry check</th></tr>${V.members.map(m=>`<tr><td><b>${esc(m.name)}</b></td><td>${m.n}</td><td>${m.days}</td><td>${m.won==null?"–":m.won+"%"}</td><td ${cl(m.r)}>${pc(m.r)}</td><td ${cl(m.usd)}>${m.usd>=0?"+":"−"}${usd(Math.abs(m.usd))}</td><td>${m.proven?'<b style="color:var(--good)">passed, playing</b>':m.n>=V.need&&m.days<V.needDays?`needs ${V.needDays} days`:m.luck!=null?`not yet: ${m.luck}% chance of luck`:`at ${m.next} trades`}</td></tr>`).join("")}</table></div>
  ${(V.acc.ALL.open||[]).map(o=>`<p class="nums">${sd(o[2])} <b>${esc(o[1])}</b> (${nm(o[0])}) <span ${cl(o[4])}>${pc(o[4])}</span></p>`).join("")}<details><summary>Last closed trades</summary>${(V.log||[]).map(x=>`<p class="nums mute">${hm(x[0])} UTC · ${sd(x[3])} ${esc(x[2])} (${nm(x[1])}) ${pc(x[4])}, account ${usd(x[5])}</p>`).join("")||'<p class="mute">Nothing yet.</p>'}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/team/live.json",{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)})();
// Dec 27: the learning record: which conditions are saved and what they have told so far; the page's copy first, then its own branch by YOUR browser
(()=>{let V=RF.situations||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=v=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(2)}%`,cl=v=>v==null?"":`style="color:var(--${v>=0?"good":"bad"})"`,
 st={real:["REAL","good"],suspect:["suspect","warn"],watching:["watching","mute"]},kn={BURST:"liquidation burst",JUMP:"big jump",LOT:"drawn by lot"},wq={ALL:"coin's move",WIN:"signal's result"};
 const draw=()=>sec("sitBox",()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length,miss=(V.lost||0)+(V.late||0)+(V.nopx||0);
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${esc(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div><p class="help">At every signal of the squeeze lab (49 coins), and at every liquidation burst and big jump on all coins, traded or not, ${V.conditions} conditions are saved, and then what the price did over the next 3 days. It never trades. A condition is <b>watching</b> until it stands out over at least 15 days, then a <b>suspect</b>; it becomes <b>REAL</b> only when it works again on new days.</p>
  <p class="nums"><b>${V.n}</b> situations saved · <b>${V.done}</b> with a first result · ${V.waiting} still being followed${miss?` · ${miss} missed`:""} · ${V.status.real||0} real, ${V.status.suspect||0} suspect</p>
  <p class="nums mute">${Object.entries(V.by||{}).sort((a,b)=>b[1]-a[1]).map(b=>`${esc(kn[b[0]]||b[0].toLowerCase().replace("_"," "))} ${b[1]}`).join(" · ")}</p>
  ${(V.top||[]).length?`<details open><summary>What stands out so far (${V.questions} questions asked, so about ${Math.round(V.questions/20)} look good by luck)</summary><div class="scroll"><table><tr><th>Condition</th><th>Measured on</th><th>After</th><th>When high</th><th>When low</th><th>Days</th><th>Chance of luck</th><th>Status</th></tr>${V.top.map(x=>`<tr><td>${esc(x[1])}</td><td class="mute">${wq[x[0]]}</td><td>${x[2]} h</td><td ${cl(x[6])}>${pc(x[6])}</td><td ${cl(x[7])}>${pc(x[7])}</td><td>${x[4]}</td><td>${x[8]<.001?"under 0.1":(100*x[8]).toFixed(1)}%</td><td><b style="color:var(--${st[x[3]][1]})">${st[x[3]][0]}</b></td></tr>`).join("")}</table></div></details>`:`<p class="mute">First comparison after the first finished days. Judged once a day.</p>`}
  <details><summary>All ${V.conditions} conditions and how often each one was filled</summary>${Object.entries(V.groups||{}).map(g=>`<p class="nums"><b>${esc(g[0])}</b>: ${g[1].map(c=>`${esc(c[0])} <span class="mute">${c[1]==null?"–":c[1]+"%"}</span>`).join(" · ")}</p>`).join("")}</details>
  <details><summary>Latest situations</summary>${(V.recent||[]).map(r=>`<p class="nums">${hm(r[0])} UTC · <b>${esc(r[1])}</b> · ${esc((r[2]||[]).map(k=>kn[k]||k.split("|")[0].toLowerCase().replace("_"," ")).filter((k,i,a)=>a.indexOf(k)==i).join(", "))} · ${r[3]} conditions</p>`).join("")}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/situations/live.json",{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)})();
// Dec 24: the inventions' 5-minute paper lane, drawn from the page's copy, then refreshed from its own branch by YOUR browser
(()=>{let V=RF.inventions||null;const hm=t=>t?new Date(t*1000).toISOString().slice(5,16).replace("T"," "):"–",pc=(v,d=2)=>v==null?"–":`${v>=0?"+":"−"}${Math.abs(v).toFixed(d)}%`,cl=v=>v==null?"":`style="color:var(--${v>=0?"good":"bad"})"`,
 ac=(r,L)=>`<td ${cl(r.eq[L]-500)}>${usd(r.eq[L])} <span class="mute">fell ${r.fall[L]}%</span></td>`,nm=i=>esc(((V.rows||[]).find(r=>r.idea==i)||{}).name||i);
 const draw=()=>sec("invBox",()=>{if(!V||!V.at)return card("",`<span class="mute">Starts with its first 5-minute run.</span>`);const age=Math.round((Date.now()/1000-V.at)/60),er=Object.entries(V.errors||{}),bad=age>20||er.length;
  return card("",`<div><b style="color:var(--${bad?"warn":"good"})">${bad?"⚠":"●"} last checked ${age<1?"just now":age+" min ago"}</b>${er.length?` <span class="mute">${er.map(e=>`${nm(e[0])}: ${esc(e[1])}`).join("; ")}</span>`:""}</div>
  <div class="scroll"><table><tr><th>Invention</th><th>Closed</th><th>Won</th><th>A trade, after costs</th><th>In the past (unseen data)</th><th>$500 at 30% x 20</th><th>x 15</th><th>x 5</th><th>Exam</th></tr>${(V.rows||[]).map(r=>`<tr><td><b>${esc(r.name)}</b><div class="mute" style="font-size:12px">${esc(r.what)}</div></td><td>${r.n}${r.open?` <span class="mute">+${r.open} open</span>`:""}</td><td>${r.won==null?"–":r.won+"%"}</td><td ${cl(r.r)}>${pc(r.r)}</td><td class="mute">${pc(r.past[1])} over ${r.past[0]}${r.past[2]?`<div style="font-size:12px">${esc(r.past[2])}</div>`:""}</td>${ac(r,"20")}${ac(r,"15")}${ac(r,"5")}<td style="font-size:12.5px">${r.status=="passed"?"<b>passed: tell Claude</b>":r.status=="retired"?"stopped, it loses":`judged at ${r.next}`}</td></tr>`).join("")}</table></div>
  ${V.seoul?(z=>`<p style="margin-top:14px"><b>${esc(z.name)}</b> <span class="tag">its own $500 at 30% x 10</span></p><p class="help">${esc(z.what)}. Past (data it had never seen): ${pc(z.past[1])} a trade over ${z.past[0]} openings; live, expect ${esc(z.expect||'less')}.</p><p class="nums">Account <b ${cl(z.eq-500)}>${usd(z.eq)}</b>${z.n?` · ${z.n} closed · won ${z.won}% · <span ${cl(z.r)}>${pc(z.r)}</span> a trade · fell ${z.fall}% at most`:" · no opening traded yet"}${z.missed?` · ${z.missed} missed`:""} · watching ${Object.entries(z.markets||{}).map(m=>`${m[1]} coins on ${esc(m[0])}`).join(" and ")||"nothing yet"} · ${z.status=="passed"?"<b>passed: tell Claude</b>":z.status=="retired"?"stopped, it loses":`judged at ${z.next} trades`}</p>${(z.open||[]).map(o=>`<p class="nums">Short <b>${esc(o.c)}</b> (${esc(o.ex)}) <span ${cl(o.now)}>${pc(o.now)}</span>, out by ${hm(o.out)} UTC</p>`).join("")}${(z.waiting||[]).map(w=>`<p class="nums mute">${esc(w.c)} on ${esc(w.ex)}: ${w.t0?`door open since ${hm(w.t0)} UTC`:"door still shut"}</p>`).join("")}${(z.closed||[]).slice(0,5).map(x=>`<p class="nums mute">${hm(x[2])} ${esc(x[0])} (${esc(x[1])}) ${pc(x[3])}, ${esc(x[4])}</p>`).join("")}`)(V.seoul):""}
  ${(V.open||[]).length?`<p class="nums">Open: ${V.open.map(o=>`<b>${nm(o.idea)}</b> ${o.n} contract${o.n==1?"":"s"} <span ${cl(o.now)}>${pc(o.now)}</span> until ${hm(o.out)} UTC`).join(" · ")}</p>`:""}
  <details><summary>Latest readings and decisions</summary>${(V.notes||[]).slice(0,15).map(n=>`<p class="nums">${hm(n.t)} UTC · <b>${nm(n.idea)}</b>: ${esc(n.text)}</p>`).join("")||'<p class="mute">Nothing yet.</p>'}${(V.rows||[]).filter(r=>r.reading).map(r=>`<p class="nums">${esc(r.name)}, last reading ${hm(r.reading[0])} UTC: ${esc(r.reading[1])}</p>`).join("")}</details>`)});
 draw();const pull=async()=>{try{const r=await fetch("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/inventions/live.json",{cache:"no-store"});if(r.ok){const x=await r.json();if(x&&x.at&&(!V||x.at>=V.at))V=x}}catch(e){}draw()};pull();setInterval(pull,300000);setInterval(draw,60000)})();
// light / dark / follow the device
(()=>{const b=$("themebtn"),L={light:"☀︎ Light",dark:"☾ Dark","":"◐ Auto"},nx={"":"light",light:"dark",dark:""};const cur=()=>document.documentElement.dataset.theme||"";b.textContent=L[cur()];
 b.onclick=()=>{const t=nx[cur()];if(t)document.documentElement.dataset.theme=t;else delete document.documentElement.dataset.theme;try{t?localStorage.setItem("theme",t):localStorage.removeItem("theme")}catch(e){};b.textContent=L[t]}})();
// refresh by itself when a newer page is published
setInterval(()=>{fetch("summary.json?"+Date.now()).then(r=>r.json()).then(x=>{if((x.built&&x.built!==D.built)||(x.fastAt&&x.fastAt!==D.fastAt))location.replace(location.pathname+"?b="+Date.now()+location.hash)}).catch(()=>{})},300000);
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


def _tokens(page, mem):
    """numbers written inside the prose come from the real settings, so the text can never drift from what the system does"""
    from . import referee as RF
    fm = lambda x: f"{x:.1f}".rstrip("0").rstrip(".")
    try: nfam = len((((mem.get("referee") or {}).get("model") or {}).get("short") or {}).get("weights") or {}) or 9
    except Exception: nfam = 9
    for k, v in {"⟦TARGET⟧": fm(RF.TARGET * 100), "⟦HOLDM⟧": fm(C.HOLDOUT_DAYS / 30), "⟦TOPN⟧": str(RF.TOP_LIQUID), "⟦RISKA⟧": fm(RF.RISK["A"] * 100), "⟦NFAM⟧": str(nfam)}.items(): page = page.replace(k, v)
    return page


# ── Phase D (owner, Dec 12-13): the page shows ONLY what executes. Everything below is computed from the state the trading code
#    itself reads (Blitz's paper account, the real Binance copy, referee.side_live, adapt2, the recal odds, the v2 bar). Display only:
#    nothing here changes a trade. rm/truth.py re-computes the key claims independently once a day and compares them with the page.
H = 3600
RGP = {"up-calm": "rising and calm", "up-wild": "rising and wild", "down-calm": "falling and calm", "down-wild": "falling and wild"}
SLIM_DROP = ("units", "fams", "row", "sd", "entryFeat", "cfg", "snap", "lastBar")

def _ts(s):
    import calendar, time as _t
    try: return calendar.timegm(_t.strptime(str(s)[:16], "%Y-%m-%d %H:%M"))
    except Exception: return None

def _slim(p): return {k: v for k, v in (p or {}).items() if k not in SLIM_DROP}

def blitz_acct(R):
    """Blitz's paper account: the one the real account copies"""
    return (((R or {}).get("chal") or {}).get("blitz") or {}).get("acct") or None

NOW_MEANS = {"climate-side": "the Arbiter unchanged, except that the market climate's 3-day direction forecast, once proven, may block a side in the Arbiter's own paper record. It can never open one, it is not proven yet, and Blitz and the real account never read it"}     # an approved rule whose working changed after its approval: say what it does TODAY

def blitz_fall(R):
    """Blitz's highest point, how far below it the account is, and its result since the real account started copying it: from the closed trades as
    booked now (the impossible fills found on Dec 10 are already corrected in them)"""
    B = blitz_acct(R) or {}; X = (R or {}).get("real") or {}; eq = B.get("equity"); st = B.get("start")
    tr = sorted([c for c in B.get("closed") or [] if c.get("usd") is not None and c.get("exitT")], key=lambda c: c["exitT"])
    if eq is None or not st or not tr: return None
    run = top = float(st); at = None; t0 = _ts(X.get("startedAt")); then = float(st)
    for c in tr:
        run += float(c["usd"])
        if run > top: top, at = run, c["exitT"]
        if t0 and c["exitT"] <= t0: then = run
    if float(eq) > top: top, at = float(eq), time.time()
    return {"peak": round(top, 2), "peakAt": time.strftime("%Y-%m-%d", time.gmtime(at)) if at else (B.get("born") or "")[:10], "below": round((float(eq) / top - 1) * 100, 1),
            "realFrom": (X.get("startedAt") or "")[:10] or None, "realThen": round(then, 2) if t0 else None, "sinceReal": round((float(eq) / then - 1) * 100, 1) if t0 and then > 0 else None}

def real_floor(X):
    """the real account's kill floor exactly as rm/realcopy.py applies it (it calls realcopy.kill_floor): half the money put in (start +
    deposits - withdrawals), never below KILL_FLOOR ($1.50, in code); after a Resume half the account at that moment plus half of later deposits.
    Also the money-in view: deposits and withdrawals are not trading profit or loss."""
    from . import realcopy as RC
    X = X or {}; floor, _ = RC.kill_floor(X); arch = X.get("transferArch") or {}; lst = X.get("transfers") or []
    dep = round(sum(t.get("usd", 0) for t in lst if t.get("usd", 0) > 0) + float(arch.get("net") or 0) + float(arch.get("out") or 0), 4)
    wd = round(sum(-t.get("usd", 0) for t in lst if t.get("usd", 0) < 0) + float(arch.get("out") or 0), 4)
    mi = RC.money_in(X); eq = X.get("equity")
    return {"floor": round(floor, 2), "codeMin": RC.KILL_FLOOR, "resumed": X.get("resumedAt"), "moneyIn": mi, "netDeposits": round(float(X.get("netDeposits") or 0), 4),
            "deposits": dep, "withdrawals": wd, "trading": round(float(eq) - mi, 4) if eq is not None else None, "transfersError": X.get("transfersError")}

def arbiter_lane(R):
    """contestants racing INTO the Arbiter (rm/lanes.py): retired ones (in R['parked'] or outside a lane) are never counted"""
    from . import lanes as LN
    parked = set((R.get("parked") or {}).keys()); S = R.get("chalScores") or {}; out = []
    for n, c in (R.get("chal") or {}).items():
        if c.get("parked") or n in parked or LN.lane_of(n, c) != "arbiter": continue
        s = S.get(n) or {}; me = s.get("me") or {}; cp = s.get("champion") or {}
        out.append({"name": n, "what": c.get("what"), "kind": c.get("kind"), "born": c.get("born"), "state": s.get("state"), "bets": s.get("bets"),
                    "lead": s.get("lead"), "zNeeded": s.get("zNeeded"), "better": s.get("better"), "ready": s.get("ready"), "account": s.get("account"),
                    "me": {k: me.get(k) for k in ("ll", "aPerDay", "profitPerDay", "growth", "trades")}, "champion": {k: cp.get(k) for k in ("ll", "aPerDay", "profitPerDay", "growth")}})
    return sorted(out, key=lambda x: str(x["born"] or ""))

def _match_real(P, reals, used):
    """the real trade that copied Blitz trade P: by its id (COIN|signal hour), or for records from before ids were kept, the same coin and
    side opened within 6 hours after the signal hour closed"""
    key = f'{P.get("coin")}|{P.get("t")}'
    for i, r in enumerate(reals):
        if i not in used and r.get("pid") == key: used.add(i); return r
    best = None
    for i, r in enumerate(reals):
        if i in used or r.get("pid") or r.get("coin") != P.get("coin") or str(r.get("side")).upper() != str(P.get("side")).upper(): continue
        at = _ts(r.get("at")); t1 = (P.get("t") or 0) + H
        if at is None or not (t1 - 300 <= at <= t1 + 6 * H): continue
        if best is None or abs(at - t1) < abs(_ts(reals[best].get("at")) - t1): best = i
    if best is not None: used.add(best); return reals[best]
    return None

def pairs(R):
    """the same trades side by side: every Blitz paper trade since the real account started, with what the real account did with it"""
    B = blitz_acct(R) or {}; X = R.get("real") or {}
    t0 = _ts(X.get("startedAt"))
    if not B or t0 is None: return []
    reals = [dict(c, closed=True) for c in (X.get("closed") or [])] + [dict(p, closed=False) for p in (X.get("pos") or {}).values()]
    paper = [dict(c, _open=False) for c in (B.get("closed") or [])] + [dict(p, _open=True) for p in (B.get("open") or [])]
    paper = [p for p in paper if p["_open"] or (p.get("exitT") or 0) >= t0]          # every Blitz trade still open when the real account started, or opened since
    used, out = set(), []
    for P in sorted(paper, key=lambda p: p.get("t") or 0):
        r = _match_real(P, reals, used); key = f'{P.get("coin")}|{P.get("t")}'
        m = P.get("margin") or 0
        pp = {"entry": P.get("avgEntry") or P.get("entry"), "target": P.get("target"), "stop": P.get("stop"), "exit": P.get("exitPx", P.get("exit")),
              "how": P.get("how"), "usd": P.get("usd"), "roe": round(P["usd"] / m * 100, 1) if P.get("usd") is not None and m else None,
              "open": P["_open"], "restored": P.get("restored"), "tgtPct": P.get("tgtPct"), "lev": P.get("lev"), "exitT": P.get("exitT"), "grade": P.get("grade")}
        rr = None
        if r:
            rm_ = r.get("margin") or 0; at = _ts(r.get("at"))
            rr = {"fill": r.get("fill"), "exit": r.get("exit"), "how": r.get("how"), "usd": r.get("usd"), "closed": r["closed"], "at": r.get("at"), "closedAt": r.get("closedAt"),
                  "roe": round(r["usd"] / rm_ * 100, 1) if r.get("usd") is not None and rm_ else None, "margin": r.get("margin"), "lev": r.get("lev"),
                  "delayMin": round((at - (P["t"] + H)) / 60) if at is not None and P.get("t") else None}
        sk = (X.get("skipped") or {}).get(key)
        status = ("copied" if rr["closed"] else "open on Binance") if rr else (f'not copied: {sk.get("why")}' if sk else "not copied")
        out.append({"coin": P.get("coin"), "side": P.get("side"), "t": P.get("t"), "paper": pp, "real": rr, "status": status})
    for i, r in enumerate(reals):                           # a real trade with no Blitz record (should not happen; shown, never hidden)
        if i not in used: out.append({"coin": r.get("coin"), "side": r.get("side"), "t": None, "paper": None, "status": "real trade with no Blitz record",
                                      "real": {"fill": r.get("fill"), "exit": r.get("exit"), "how": r.get("how"), "usd": r.get("usd"), "closed": r["closed"], "at": r.get("at"), "closedAt": r.get("closedAt")}})
    return sorted(out, key=lambda x: -(x["t"] or 0))

def target_gap(P):
    """why a real target win lands near +18% on the margin and not Blitz's nominal +22.5% (measured on the trades both accounts closed at the target)"""
    w = [p for p in P if p.get("paper") and p.get("real") and p["real"].get("closed") and str(p["real"].get("how") or "").startswith("target")
         and p["real"].get("fill") and p["paper"].get("target") and p["real"].get("roe") is not None]
    if not w: return {"n": 0}
    import numpy as np
    lev = [float(p["real"].get("lev") or p["paper"].get("lev") or 20) for p in w]
    nominal = [float(p["paper"].get("tgtPct") or 0) * L * 100 for p, L in zip(w, lev)]
    fromfill = [abs(float(p["paper"]["target"]) / float(p["real"]["fill"]) - 1) * L * 100 for p, L in zip(w, lev)]
    net = [float(p["real"]["roe"]) for p in w]; cost = [a - b for a, b in zip(fromfill, net)]
    paper = [float(p["paper"]["roe"]) for p in w if p["paper"].get("roe") is not None and not p["paper"].get("open")]
    dl = [p["real"]["delayMin"] for p in w if p["real"].get("delayMin") is not None]
    r1 = lambda a: round(float(np.mean(a)), 1) if a else None
    return {"n": len(w), "nominal": r1([x for x in nominal if x]), "fromFill": r1(fromfill), "realNet": r1(net), "realCost": r1(cost), "paperNet": r1(paper),
            "delayMin": round(float(np.mean(dl))) if dl else None, "delayLo": min(dl) if dl else None, "delayHi": max(dl) if dl else None}

def _state_moves(R, side, reg):
    """how many separate market moves the side's live record has in this market state (the same evidence referee.adapt counts)"""
    sh = [x for x in (R.get("shadow") or []) if x.get("y") is not None]
    seen = {(x["coin"], x["side"], x["t"] // (6 * H)) for x in sh}; rows = [{"t": x["t"], "side": x["side"], "reg": x.get("reg")} for x in sh]
    for x in (R.get("ledger") or [])[-3000:]:
        if x.get("y") is None or x.get("unf") or x.get("prob", 0) < x.get("need", 1) - 0.10: continue
        k = (x["coin"], x["side"], x["t"] // (6 * H))
        if k in seen: continue
        seen.add(k); rows.append({"t": x["t"], "side": x["side"], "reg": x.get("reg")})
    d = sorted([x for x in rows if x["side"] == side and x.get("reg") == reg], key=lambda x: x["t"])[-150:]
    return len({x["t"] // (6 * H) for x in d})

def side_switch(R):
    """ONE answer per side, from referee.side_live (the only thing that switches a side), with its three inputs labelled"""
    from .referee import side_live, REG_ON_MOVES, REG_OFF_MOVES, RECORD_MOVES, RECORD_MIN, RECORD_FAST
    reg = R.get("regimeNow"); M = R.get("model") or {}; out = {}
    try:
        from .squeeze import blocked_shorts
        t_now = ((R.get("look") or {}).get("t") or (R.get("blitzStream") or {}).get("t"))
        sq_block = bool(blocked_shorts(R, [t_now])[0]) if t_now else False
    except Exception: sq_block = False
    SQ = R.get("squeeze") or {}
    for side in ("short", "long"):
        sd = M.get(side) or {}
        rv = ((R.get("regimeOverride") or {}).get(side) or {}).get(reg) if reg else None
        ov = (R.get("override") or {}).get(side)
        bo = side == "long" and bool((R.get("bocpd") or {}).get("unlocked"))
        on = bool(side_live(R, side, sd, reg)) if sd else False
        src = "state" if rv is not None else "overall" if ov is not None else "changepoint" if bo else "exam"
        ex = sd.get("exam") or {}; exam_ok = bool(sd) and (not sd.get("off")) and sd.get("live", True)
        exam = (f"{'passed' if exam_ok else 'not passed'}" + (f" ({sd.get('why')})" if sd.get("why") else "")
                + (f": {ex.get('trades')} exam trades, {ex.get('win')}% won, {ex.get('monthly')}% a month" if ex else "")) if sd else "no trained brain yet"
        n_here = _state_moves(R, side, reg) if reg else 0
        state = (f"{rv['n']} separate market moves, hit {round(rv['hit'] * 100)}% vs break-even {round(rv['be'] * 100)}%, average {rv['avg']:+.2f}% a call: {'ON' if rv['live'] else 'OFF'}"
                 if rv else f"no verdict yet: needs {REG_ON_MOVES} separate market moves to switch on, {REG_OFF_MOVES} to switch off (has {n_here})")
        why = {"state": f"their live record in a {RGP.get(reg, reg)} market says {'on' if on else 'off'}",
               "overall": f"their overall live record says {'on' if on else 'off'} (this market state has no verdict yet): {(ov or {}).get('why', '')}",
               "changepoint": "the changepoint detector unlocked longs",
               "exam": f"their exam decides (no live record has a verdict yet): {exam}"}[src]
        # the short version for the top of the Arbiter tab: the real reason, and the real ways back (Dec 23: the page used to quote a record that did not decide)
        reason = state.rsplit(":", 1)[0] if src == "state" else (ov or {}).get("why", "") if src == "overall" else "it unlocked longs" if src == "changepoint" else exam
        st_ = (R.get("shadowStats") or {}).get(side) or {}; rate = (R.get("callRateBySide") or {}).get(side) or {}; grows = (rate.get("A") or 0) + (rate.get("B") or 0) > 0
        ways = []
        if rv is not None: ways.append(f"their live record in a {RGP.get(reg, reg)} market both beats break-even and earns on average")
        else:
            if reg: ways.append(f"{REG_ON_MOVES} separate market moves in a {RGP.get(reg, reg)} market beat break-even and earn on average (it has {n_here})")
            now_ = (f" (now {round(st_['hit'] * 100)}% of calls and {round(st_['hitMoves'] * 100)}% of moves against {round(st_['be'] * 100)}%, {st_['avg']:+.2f}% a call, {st_.get('moves')} moves{'' if (st_.get('moves') or 0) >= RECORD_MIN else f'; it counts from {RECORD_MIN} moves'})"
                    if all(st_.get(k) is not None for k in ("hit", "be", "avg", "hitMoves")) else "")
            ways.append(f"the overall record of the last {RECORD_MOVES} moves beats break-even by 3 points, per call and per move, and earns more than 0.15% a call, while the last {RECORD_FAST} moves are not losing{now_}")
        back = "It comes back when " + ", or when ".join(ways) + "." + ("" if grows else " No call on this side has cleared the bar in 7 days, so the overall record is not growing.")
        if src == "exam": back += " The weekly training also gives it a new exam."
        paused = side == "short" and on and sq_block
        gates = []
        if side == "short":
            if SQ.get("wave"): gates.append(f"squeeze guard: {SQ.get('why')}")
            for T in SQ.get("fed") or []: gates.append(f"Fed decision at {__import__('time').strftime('%Y-%m-%d %H:%M', __import__('time').gmtime(T))} UTC: no new shorts in the 8 hours before")
        sentence = (f"{side.capitalize()}s are {'ON' if on else 'OFF'} because {why}." + (" New shorts are paused right now by the squeeze guard / Fed window." if paused else ""))
        out[side] = {"on": on, "reason": reason, "back": "" if on else back, "newPaused": paused, "source": src, "sentence": sentence, "exam": exam, "state": state,
                     "verdict": f"{'ON' if on else 'OFF'}" + (" (new shorts paused now)" if paused else "") + f", decided by {({'state': 'its live record in this market state', 'overall': 'its overall live record', 'changepoint': 'the changepoint detector', 'exam': 'its exam'})[src]}",
                     "gates": gates, "movesHere": n_here}
    return out

def bar(R):
    """the ONE tracker that moves the bar Blitz and the real account trade on (referee.adapt2), and the bar it sets"""
    from .referee import v2_fee, V2_MIN_MARGIN, V2_PROVEN_FACTOR
    fee = v2_fee(R); reg = R.get("regimeNow"); out = {"fee": round(fee * 100, 3)}
    for side in ("short", "long"):
        a = (R.get("adapt2") or {}).get(side) or {}; sd = (R.get("model") or {}).get(side) or {}
        adj = float(a.get("marginAdj", 0.0)); mg = max(0.0, float(sd.get("margin") or 0) + adj)
        proven = bool(((((R.get("regimeOverride") or {}).get(side) or {}).get(reg) or {}).get("live"))) or (((R.get("override") or {}).get(side) or {}).get("live") is True)
        out[side] = {"adj": round(adj, 3), "n": a.get("n"), "hit": a.get("hit"), "pred": a.get("pred"), "why": a.get("why"), "warning": a.get("warning"),
                     "aMargin": round(max(V2_MIN_MARGIN, mg * (V2_PROVEN_FACTOR if proven else 1.0)), 3), "bAdd": round(max(0.0, adj), 3), "proven": proven,
                     "brainMargin": sd.get("margin")}
    return out

def _need(stop, fee, add):
    from .referee import TARGET
    return round((stop + fee) / (TARGET + stop) + add, 3)

def latest_call(R, B2):
    """the newest hour's graded calls exactly as Blitz receives them (R['blitzStream']: the Active Arbiter v2's calls, recal odds), with
    the bar each one had to clear; when there is none, the scan's closest candidates (marked approximate)"""
    from .integrity import recal_prob
    fee = (B2.get("fee") or 0) / 100; S = R.get("blitzStream") or {}; calls = []
    for c in (S.get("calls") or [])[:6]:
        b = B2.get(c["side"]) or {}; stp = float(c.get("stop") or 0.02)
        calls.append({**c, "needB": _need(stp, fee, b.get("bAdd", 0)), "needA": _need(stp, fee, b.get("aMargin", 0))})
    near = []
    if not calls:
        for x in ((R.get("look") or {}).get("rows") or [])[:12]:
            if x.get("off"): continue
            side = str(x["side"]).lower(); b = B2.get(side) or {}; stp = float(x.get("stopPct") or 0.02); p = recal_prob(R, side, float(x["prob"]), fast=True)
            why = ("unfamiliar situation" if x.get("unf") or x.get("unfamiliar") else f"only {len(x.get('for') or [])} kind(s) of evidence for (needs 2)" if len(x.get("for") or []) < 2
                   else f"{len(x.get('against') or [])} kinds against (at most 1)" if len(x.get("against") or []) > 1 else "odds below the bar")
            near.append({"coin": x["coin"], "side": side, "odds": round(p, 3), "needB": _need(stp, fee, b.get("bAdd", 0)), "why": why})
        near = sorted(near, key=lambda r: -(r["odds"] - r["needB"]))[:3]
    return {"t": S.get("t"), "regime": S.get("regime"), "calls": calls, "near": near, "scanT": (R.get("look") or {}).get("t")}

def pend_d(d): return [(k, v) for k, v in (d or {}).items() if isinstance(v, dict)]

def needs(R, mem=None): return _needs(R, mem)[0]

def queued(R, mem=None):
    """owner, Dec 20: approved, not yet applied (goes live at the next hourly run): not a 'Needs you' item, no buttons"""
    return _needs(R, mem)[1]

def _needs(R, mem=None):
    """(decisions and problems waiting for the owner, approvals queued for the next hourly run); each with its own key (rm/truth.py re-derives the keys independently)"""
    from .truth import approved_waiting
    N = []; Q = []; X = R.get("real") or {}
    add = lambda key, text, btn=None: N.append({"key": key, "text": text, "btn": btn or []})
    def card(key, text, btn, name=None, since=""):                     # an approval that is waiting for the next run leaves the list
        if approved_waiting(R, name or key, since): Q.append({"key": key, "text": "Approved - goes live at the next hourly run. " + text[:150].rstrip() + ("..." if len(text) > 150 else "")})
        else: add(key, text, btn)
    from . import killswitch as KS
    if KS.stops(R): add(KS.KEY, KS.card_text(R), [["Resume", "approve", KS.KEY]])          # owner, Dec 21: ONE kill switch, one card
    for pr_ in ((R.get("decisions") or {}).get("problems") or []): add(pr_["key"], "A decision of yours did not go through: " + pr_["text"])
    from .truth import unreversed
    for n_ in unreversed(R): add(f"noreverse:{n_}", f"Your Decline of {n_} could not reverse it automatically: another change came after that promotion. Tell Claude to reverse it in a reviewed change.")
    if X.get("error"): add("real:error", f"REAL account problem ({X.get('errorAt') or ''}): {X['error']}")
    if X.get("alarm"): add("real:alarm", f"REAL account alarm: {X['alarm']}")
    if X.get("unknown"): add("real:unknown", f"Open on Binance but not managed by Volvox (left alone): {', '.join(X['unknown'])}")
    pend = lambda q: [(k, v) for k, v in (R.get(q) or {}).items() if isinstance(v, dict)]      # review: a broken (non-dict) entry is skipped, never a crash
    for n, p in pend("labPending"):
        if p.get("approved"): continue
        add(f"lab:{n}", f"Arbiter exit test {p.get('label') or n} beats today's exits per trade on the Arbiter's own calls ({p.get('perTrade')}% vs {p.get('blitzPerTrade')}% on the margin, {p.get('trades')} vs {p.get('blitzTrades')} trades, since {p.get('since') or ''}).{(' Trades a day: ' + str(p.get('perDay')) + ' vs ' + str(p.get('blitzPerDay')) + ' for Blitz (it must not take fewer); skipped by the 15-minute wait: ' + str(p.get('skipped')) + '.') if p.get('skipped') is not None else ''} Approve = it becomes the Arbiter's exit rule in a reviewed change (Blitz and the real account then follow it; it changes real money); size stays 30% at 20x.",
            [["Approve", "approve", f"lab:{n}"], ["Decline", "decline", f"lab:{n}"]])
    for k, p in pend("arbiterPending"):
        if p.get("approved"): continue
        add(f"arbiter:{k}", f"Arbiter weekly test '{'payoff shape' if str(k).startswith('shape') else {'gates': 'agreement rules'}.get(k, k)}' passed: {p.get('verdict') or ''} (since {p.get('since') or ''}). " + ("Approve = live at the next hourly run on the Arbiter's own record (its target, stop width and time limit); Blitz keeps its exits." if str(k).startswith("shape") else "Approve = built into the Arbiter in a reviewed change."),
            [["Approve", "approve", f"arbiter:{k}"], ["Decline", "decline", f"arbiter:{k}"]])
    for n, p in pend("aftershockPending"):
        if p.get("approved"): continue
        add(f"aftershock:{n}", f"After-shock idea {p.get('label') or n}: {p.get('unseen')}% a trade on {p.get('unseenN')} unseen alarms, {p.get('live')}% on {p.get('liveN')} live ones. Approve = built as a contestant (reviewed change).",
            [["Approve", "approve", f"aftershock:{n}"], ["Decline", "decline", f"aftershock:{n}"]])
    for n, p in pend("fluidPending"):                                 # owner, Dec 22: the fluid account's 30 live days match its history
        if p.get("approved"): continue
        add(f"fluid:{n}", f"The Arbiter's book (the slow judge: longs, pairs and calm-trend shorts held together) finished its {p.get('days')} live paper days at {p.get('ret')}%, inside its history's normal range (a safety check, not proof that it earns). Approve = built for the real side in a reviewed change, with its own small-position size (it is not a Blitz trade).",
            [["Approve", "approve", f"fluid:{n}"], ["Decline", "decline", f"fluid:{n}"]])
    for n, p in pend("impulsePending"):                               # Dec 23: an arm of the squeeze engine passed its forward exam
        if p.get("approved"): continue
        g = p.get("growth") or {}; f_ = p.get("fall") or {}
        add(f"impulse:{n}", f"Squeeze engine: {p.get('label') or n} passed its forward paper exam{" (by " + p["by"] + ": its signals beat coins drawn by lot, and it earned after costs)" if p.get("by") else ""}: {p.get('mean')}% a trade after costs over {p.get('n')} live paper trades in {p.get('weeks')} weeks (corrected p {round(p.get('p') or 0, 4)}). At 30% margin the account grew x{g.get('20')} at 20x (deepest fall {f_.get('20')}%) and x{g.get('15')} at 15x (deepest fall {f_.get('15')}%). Approve = it goes into a separately reviewed build for real trades; no real trade opens from this button alone.",
            [["Approve", "approve", f"impulse:{n}"], ["Decline", "decline", f"impulse:{n}"]])
    for n, p in pend("calmPending"):                                  # owner, Dec 22: the calm-trend contestant passed its live exam on one side
        if p.get("approved"): continue
        add(f"calm:{n}", f"Calm trend ({n}s) passed its live exam: {p.get('mean')}% a trade after costs over {p.get('n')} live paper trades in {p.get('weeks')} separate weeks (p {p.get('p')}). Approve = built into the Arbiter in a reviewed change, with its own size (Blitz's 30% at 20x is far too big for it).",
            [["Approve", "approve", f"calm:{n}"], ["Decline", "decline", f"calm:{n}"]])
    for n, p in (R.get("promotionPending") or {}).items():
        p = p if isinstance(p, dict) else {}
        card(f"promo:{n}", f"Contestant {n} has earned promotion into the Arbiter (since {p.get('since') or ''}): {str(p.get('what') or '')[:160]}. Nothing changes until you decide.",
            [["Approve", "approve", n], ["Decline", "decline", n]], n, p.get("since") or "")
    from .truth import _recent
    LYS = R.get("layers") or {}                                       # phase E: layered odds
    from .layers import LIVE_DAYS as LY_DAYS
    dcl = LYS.get("declined") or {}
    for n, p in pend_d(LYS.get("pending")):
        if _recent(dcl.get(f"layer:{n}")): continue
        e = p.get("evidence") or {}; c = e.get("callsPerDay") or {}; m = e.get("earnPerDay") or {}
        if n == "state-weights":
            w = e.get("vsWhole") or {}; c = w.get("callsPerDay") or c; m = w.get("earnPerDay") or m      # review: before/after vs the CURRENT Arbiter
            card(f"layer:{n}", f"Per-state weights passed their add-on test: letting each family count differently in rising/falling x calm/wild markets "
                f"beats the same families without states on {e.get('moves')} days judged out of sample (t {e.get('t')}), and beats the current Arbiter as a whole (t {w.get('t')}); "
                f"calls the Arbiter would take a day {c.get('before')} -> {c.get('after')}, their results a day {m.get('before')}% -> {m.get('after')}%. "
                "Approve = the Arbiter's odds use per-state weights (recal refit on top). That changes the odds Blitz and the real account trade on.",
                [["Approve", "approve", f"layer:{n}"], ["Decline", "decline", f"layer:{n}"]]); continue
        card(f"layer:{n}", f"Data family {n} passed its add-on test against the whole current Arbiter: better odds on {e.get('moves')} separate days "
            f"judged out of sample (t {e.get('t')}); calls the Arbiter would take a day {c.get('before')} -> {c.get('after')}, their results a day {m.get('before')}% -> {m.get('after')}%. "
            f"Approve = it joins the Arbiter's odds as a layer. It learns first: no odds change until {LY_DAYS} days of its own live calls are scored; after that it changes the odds Blitz and the real account trade on."
            + (" Note: in the test the calls it let through earned LESS a day." if (m.get("after") or 0) < (m.get("before") or 0) else ""),
            [["Approve", "approve", f"layer:{n}"], ["Decline", "decline", f"layer:{n}"]])
    for n, p in pend_d(LYS.get("decayed")):
        if _recent(dcl.get(f"unlayer:{n}")): continue
        e = p.get("evidence") or {}
        card(f"unlayer:{n}", f"Stacked data family {n} adds nothing lately: the Arbiter's odds are no worse without it on {e.get('moves')} recent days (t {e.get('t')}). Approve = remove its layer.",
            [["Approve", "approve", f"unlayer:{n}"], ["Decline", "decline", f"unlayer:{n}"]])
    try:                                                               # owner, Dec 13: invented formulas, one proposal each (rm/voters.py); nothing is applied before its reviewed change
        from . import voters as VT
        for p_ in VT.open_cards(R):
            k_ = VT.card_key(p_); sh_ = f"{p_['share']:.0%}" if p_.get("share") is not None else "about 0%"
            tail = " At the next weekly retrain the brain is trained with and without the change; it stays only if the odds are no worse, and you see the answer under your decisions."
            if p_["action"] == "rehome":
                add(k_, f"Invented formula '{p_['name']}' ({p_.get('english') or p_['expr']}) carries real weight ({sh_} of the invented group). Its inputs belong to {p_['to']}. Approve = it moves into the {p_['to']} group.{tail}",
                    [["Approve", "approve", k_], ["Decline", "decline", k_]])
            else:
                add(k_, f"Invented formula '{p_['name']}' ({p_.get('english') or p_['expr']}) carries almost no weight ({sh_} of the invented group). Approve = it is removed from the brain's inputs.{tail}",
                    [["Approve", "approve", k_], ["Decline", "decline", k_]])
    except Exception as e: add("voters:cards", f"The invented-formula proposals could not be built ({str(e)[:80]}). Tell Claude.")
    try:                                                               # owner decision (handover): the B bar does not really rise; his Approve is standing, live until he Declines (rm/bbar.py)
        from . import bbar as BB
        if BB.open_card(R): add(BB.KEY, BB.card_text(R), [["Approve", "approve", BB.KEY], ["Decline", "decline", BB.KEY]])
        elif BB.on_card(R) and not BB.raise_on(R): Q.append({"key": BB.KEY, "text": "Approved - goes live at the next hourly run. B-bar fix (Blitz's B bar)."})      # live = a decision in force (in_force); pending = queued
    except Exception as e: add("bbar:card", f"The B-bar proposal could not be built ({str(e)[:80]}). Tell Claude.")
    for b in ((R.get("releases") or {}).get("batches") or [])[-4:]:      # phase E (f): a batch that broke the trade-count rule
        cr = b.get("countRule") or {}
        if cr and not cr.get("ok"):
            add(f"release:{b.get('at')}", f"The change that went live at {b.get('at')} UTC ({', '.join(c.get('what', '') for c in b.get('changes') or [])}{'; judged together with the change(s) of ' + ', '.join(b['together']) if b.get('together') else ''}) broke the trade-count rule over its first 7 days: Grade-A calls a day {cr.get('callsBefore')} -> {cr.get('callsAfter')}, the Arbiter record's trades a day {cr.get('tradesBefore')} -> {cr.get('tradesAfter')}, while the Arbiter record's result a day went {cr.get('usdPerDayBefore')} -> {cr.get('usdPerDayAfter')} USD. A notice: undoing it is your call" + (" (ask Claude)." if any(str(c.get("key") or "").startswith(("reverse:", "unlayer:")) for c in b.get("changes") or []) else " (press Reverse under 'Your decisions in force')."))
    mc = next((c for c in ((mem or {}).get("healthSummary") or {}).get("checks") or [] if c[0] == "saved memory size"), None)
    if mc and mc[1] != "OK": add("memory", f"Saved memory is getting big ({str(mc[2])[:90]}); GitHub refuses files over 100 MB: ask Claude to slim it down.")
    return N, Q

def building(R):
    """approved cards that are not live yet, in words (rm/approved.py)"""
    from . import approved as AP
    return [{"text": (x["key"] if " " in x["key"] else plain_key(x["key"]) + ": waits for its reviewed change") + ".", "at": x["at"], "days": x["days"]} for x in AP.waiting(R)]

def live_formulas(R):
    """[(card name, change)] approved formula changes that passed their trial and are in the brain now"""
    from .voters import card_key
    return [(card_key({"id": c.get("id") or f, "action": c.get("action"), "to": c.get("group")}), c) for f, c in (R.get("voterChanges") or {}).items() if isinstance(c, dict) and str(c.get("state") or "").startswith("live since")]

def in_force(R):
    """owner, Dec 20: the approved changes that are live now, one plain line each, with a Reverse button (the existing Decline path, same key)"""
    L = []; champ = R.get("champ") or {}; hist = champ.get("history") or []
    last = next((h for h in reversed(hist) if h.get("promoted") or h.get("undone")), None)
    if last and last.get("promoted") and last.get("owner") and champ.get("prev") and isinstance(last.get("evidence"), dict) and last["evidence"].get("approvedAt"):
        n = last["promoted"]; L.append({"key": n, "since": last.get("at"), "text": f"The Arbiter runs on contestant {n} ({NOW_MEANS.get(n) or str(last.get('what') or '')[:140]}), since {last.get('at')} UTC. Reverse puts back the previous setting at the next hourly run.", "btn": [["Reverse", "decline", n]]})
    try:
        from . import layers as LY
        S = R.get("layers") or {}
        for n in LY.members(R):
            h = next((x for x in reversed(S.get("history") or []) if x.get("added") == n), None)
            if h and h.get("approvedAt"): L.append({"key": f"layer:{n}", "since": h.get("at"), "text": f"Data family {n} is approved as a layer of the Arbiter's odds, since {h.get('at')} UTC. " + (f"It is still learning and changes no odds yet: {S['learning'][n].get('days')} of {S['learning'][n].get('need')} days of its own live calls are scored. " if n in (S.get("learning") or {}) else "It counts in the odds now. ") + "Reverse takes it out again at the next hourly run.", "btn": [["Reverse", "decline", f"layer:{n}"]]})
    except Exception: pass
    sh = R.get("arbiterShape") or {}
    if sh.get("target"):
        from .approved import OLD_EXITS
        k_ = sh.get("key") or "arbiter:shape"; L.append({"key": k_, "since": sh.get("since"), "text": f"Payoff shape: new trades of the Arbiter's own record aim at +{sh['target'] * 100:g}%, stop x{sh['stopx']:g}, at most {sh['hold']} h, since {sh.get('since')} UTC. Blitz keeps its own exits. Reverse goes back to the old exits ({OLD_EXITS}).", "btn": [["Reverse", "decline", k_]]})
    for k_, c_ in live_formulas(R): L.append({"key": k_, "since": c_.get("answeredAt"), "text": f"{plain_key(k_)[:1].upper() + plain_key(k_)[1:]}: live in the brain. Reverse takes effect at the next weekly retrain.", "btn": [["Reverse", "decline", k_]]})
    try:
        from . import bbar as BB
        ch = R.get("bbarChange") or {}
        if BB.raise_on(R): L.append({"key": BB.KEY, "since": ch.get("liveSince"), "text": BB.on_card_text(R).replace("Press Decline to switch it off.", "Reverse switches it off at the next hourly run.").replace("B-bar fix is ON", "B-bar fix is on"), "btn": [["Reverse", "decline", BB.KEY]]})
    except Exception: pass
    return L

def plain_key(k):
    """a decision's name in words"""
    p = str(k or "").split(":")
    if p[0] == "voter" and len(p) > 2:
        import re as _re
        nm = _re.sub(r"_[0-9a-f]{4}$", "", p[2].removeprefix("u_")).replace("_", " "); return f"formula '{nm}' ({p[2][-4:]}): " + (f"move to {p[3]}" if p[1] == "rehome" and len(p) > 3 else "remove")
    if p[0] == "arbiter" and len(p) > 1 and p[1].startswith("shape-"): t = p[1].split("-") + ["", "", ""]; return f"payoff shape of the Arbiter's record: +{t[1]}%, stop x{t[2]}, {t[3]} h"
    return {"arbiter:shape": "payoff shape of the Arbiter's record", "arbiter:gates": "agreement rules", "kill:resume": "kill switch: Resume", "real:resume": "real account: Resume", "bbar:raise": "B-bar fix", "fluid:account": "the Arbiter's book", "calm:long": "calm trend, longs", "calm:short": "calm trend, shorts"}.get(str(k), str(k))

def receipts(R):
    """what became of each Approve / Decline (challengers._receipt) and promotions held back (R['promotionHeld'])"""
    out = [{"name": x.get("name"), "at": x.get("at"), "outcome": x.get("outcome"), "checked": x.get("checked")} for x in (R.get("approvalLog") or []) if isinstance(x, dict)][::-1][:15]
    held = [{"name": n, "since": v.get("since"), "why": v.get("why")} for n, v in (R.get("promotionHeld") or {}).items() if isinstance(v, dict)]
    rows = [x for x in ((R.get("decisions") or {}).get("list") or []) if x.get("state") != "replaced"]                                    # pressed twice = one line, the newest press
    dec = [{"name": plain_key(x.get("name")), "kind": x.get("kind"), "at": x.get("at"), "state": x.get("state"), "detail": x.get("detail")} for x in rows][::-1][:30]
    seen = {(x.get("name"), x.get("at")) for x in rows}; out = [{**x, "name": plain_key(x["name"])} for x in out if (x.get("name"), x.get("at")) not in seen and not str(x.get("outcome") or "").startswith("replaced")]
    return {"log": out, "held": held, "decisions": dec, "decisionsAt": (R.get("decisions") or {}).get("at"), "decisionsGithub": (R.get("decisions") or {}).get("github")}

def blitz_by_side(R):
    """Blitz's own executed record per side (what actually traded)"""
    out = {}
    for c in (blitz_acct(R) or {}).get("closed") or []:
        s = str(c.get("side") or "").lower(); o = out.setdefault(s, {"n": 0, "won": 0, "usd": 0.0, "roe": []})
        o["n"] += 1; o["won"] += 1 if (c.get("usd") or 0) > 0 else 0; o["usd"] += c.get("usd") or 0
        if c.get("usd") is not None and c.get("margin"): o["roe"].append(c["usd"] / c["margin"] * 100)
    return {s: {"n": o["n"], "won": round(o["won"] / o["n"] * 100) if o["n"] else None, "usd": round(o["usd"], 2), "avgRoe": round(sum(o["roe"]) / len(o["roe"]), 1) if o["roe"] else None} for s, o in out.items()}

def claims(R, mem=None):
    """the page's key claims in one place (the Now tab's tiles render these); rm/truth.py checks them against the executed state daily"""
    B = blitz_acct(R) or {}; X = R.get("real") or {}; S = side_switch(R); B2 = bar(R)
    return {"blitzEquity": round(float(B["equity"]), 2) if B.get("equity") is not None else None, "blitzStart": B.get("start"),
            "blitzOpen": sorted(f'{p.get("coin")} {p.get("side")}' for p in B.get("open") or []), "blitzClosed": len(B.get("closed") or []), "blitzFall": blitz_fall(R),
            "realEquity": X.get("equity"), "realStart": X.get("start"), "realMoneyIn": real_floor(X)["moneyIn"], "realTrading": real_floor(X)["trading"], "realOpen": sorted(f'{p.get("coin")} {p.get("side")}' for p in (X.get("pos") or {}).values()),
            "realFloor": real_floor(X)["floor"], "contestants": len(arbiter_lane(R)), "needs": sorted(n["key"] for n in needs(R, mem)),
            "inForce": sorted(x["key"] for x in in_force(R)), "queued": sorted(x["key"] for x in queued(R, mem)),
            "sides": {s: {"on": v["on"], "newPaused": v["newPaused"]} for s, v in S.items()}, "bar": {s: B2[s]["adj"] for s in ("short", "long")},
            "regime": R.get("regimeNow")}

def btc_rule(R):
    """owner rule Dec 14: the one dashboard line about BTC calls skipped while the real account is too small (None when the rule is not active)"""
    r = (R.get("btcRule") or {}).get("BTC") or {}
    if not r.get("on"): return None
    cut = time.time() - 7 * 86400
    return {"need": r.get("need"), "wallet": r.get("wallet"), "reason": r.get("reason"), "n7": sum(1 for x in R.get("blitzSkipReal") or [] if x.get("coin") == "BTC" and (x.get("t") or 0) >= cut)}

def acct_views(R, mem=None):
    """everything account-related on the page: Blitz paper, the real Binance copy, the two side by side, and the claims built from them.
    Shared by the hourly rebuild and the 5-minute fast lane, so a trade closed by the fast lane leaves the page within minutes."""
    B = blitz_acct(R); X = R.get("real") or None; P = pairs(R)
    return {"blitz": ({**{k: B.get(k) for k in ("born", "start", "cash", "equity", "paused", "curve")}, "open": [_slim(p) for p in B.get("open") or []],
                       "closed": [_slim(c) for c in (B.get("closed") or [])[-300:]]} if B else None),
            "real": ({**{k: v for k, v in X.items() if k not in ("log", "copied")}, "log": (X.get("log") or [])[-15:]} if X else None),
            "btcRule": btc_rule(R), "realFloor": real_floor(X), "pairs": P, "gap": target_gap(P), "blitzBySide": blitz_by_side(R),
            "needs": needs(R, mem), "inForce": in_force(R), "queued": queued(R, mem), "receipts": receipts(R), "building": building(R), "claims": claims(R, mem)}

def now_chain(R):
    """'What decides right now': the decision path in the order the code runs it"""
    B2 = bar(R)
    return {"regime": R.get("regimeNow"), "regimePlain": RGP.get(R.get("regimeNow"), R.get("regimeNow")), "sides": side_switch(R), "bar": B2,
            "call": latest_call(R, B2), "blitzNow": (R.get("shortsNow") or {}).get("blitz"), "scanAt": (R.get("look") or {}).get("at"), "gates": _gates(R)}

def _gates(R):
    try:
        from .gatekeeper import board; return board(R)
    except Exception as e: return {"gates": [], "error": str(e)[:100]}

def _v2_note():
    try:
        from .referee import V2_NOTE; return V2_NOTE
    except Exception: return ""

def _recal_tables(R):
    return {s: {k: (v or {}).get(k) for k in ("moves", "nEff", "table", "version", "auc30", "fastTrust")} for s, v in (R.get("recal") or {}).items()}

def referee_view(R, mem):
    """the page's referee block: the decision chain, the two accounts, the Arbiter's scorecard and the Arbiter lane (nothing retired)"""
    M = R.get("model") or {}
    return {**acct_views(R, mem), "now": now_chain(R),
            "model": {"trainedAt": M.get("trainedAt"), **{s: {k: (M.get(s) or {}).get(k) for k in ("exam", "live", "off", "why", "margin", "base")} for s in ("long", "short")}},
            "trainNote": R.get("trainNote"), "regimeNow": R.get("regimeNow"), "regimeOverride": R.get("regimeOverride"), "override": R.get("override"),
            "shadowStats": R.get("shadowStats"), "callRateBySide": R.get("callRateBySide"), "adapt2": R.get("adapt2"), "recal": _recal_tables(R),
            "squeeze": R.get("squeeze"), "arbiterTests": R.get("arbiterTests"), "v2Note": _v2_note(),
            "champ": {**{k: (R.get("champ") or {}).get(k) for k in ("cfg", "since")}, "history": [{**h, "what": NOW_MEANS[h["promoted"]]} if h.get("promoted") in NOW_MEANS else h for h in (R.get("champ") or {}).get("history") or []]}, "judge": (R.get("obs") or {}).get("judge"),
            "lane": arbiter_lane(R), "witnesses": R.get("witnesses"), "chalRejected": {k: v for k, v in (R.get("chalRejected") or {}).items()},
            "riskLab": R.get("riskLab"), "events": R.get("events"), "brief": R.get("brief"), "arbiterRecord": _arbiter_paused(R), "layers": layers_view(R), "releases": _releases(R), "voters": R.get("voters") or {}, "impulse": _impulse_view(R), "inventions": R.get("inventions"), "sheriff": R.get("sheriff"), "draft": R.get("draft"), "fivex": R.get("fivex"), "liquid": R.get("liquid"), "fivexl": R.get("fivexl"), "netshield": R.get("netshield"), "pots": R.get("pots"), "situations": R.get("situations"), "team": R.get("team"), "weather": R.get("weather"), "calm": _calm_view(R), "fluid": _fluid_view(R), "voterMap": R.get("voterMap") or {}}

def _fluid_view(R):
    from . import fluid as FL
    S = R.get("fluid") or {}
    return {**{k: S.get(k) for k in ("born", "at", "start", "equity", "hold", "px", "mark", "arms", "shorts", "shortsClosed", "bookUsd", "shortUsd", "shortOpenUsd", "exam", "day30", "ordersADay", "traded")}, "days": (S.get("days") or [])[-8:], "orders": (S.get("orders") or [])[-14:],
            "curve": (S.get("curve") or [])[-120:], "history": FL.HISTORY, "needDays": FL.NEED_DAYS}

def _impulse_view(R):
    from . import impulse_auto as IA
    return IA.page(R)

def _calm_view(R):
    from . import calmtrend as CT
    S = R.get("calmTrend") or {}
    return {**{k: S.get(k) for k in ("born", "at", "start", "equity", "btcUp", "calmNow", "scanned", "missed", "exam", "open")}, "closed": (S.get("closed") or [])[-12:], "n": len(S.get("closed") or []),
            "history": CT.HISTORY, "need": [CT.NEED_N, CT.NEED_WEEKS, CT.NEED_P]}

def _releases(R):
    from . import releases as RL
    Z = R.get("releases") or {}
    return {"queued": Z.get("queued") or {}, "batches": (Z.get("batches") or [])[-8:]}

def layers_view(R):
    """phase E: what the page shows about layered odds (stack, racing families, decay checks, the brain's own families)"""
    S = R.get("layers") or {}
    keep = lambda v: {k: (v or {}).get(k) for k in ("moves", "gain", "t", "callsPerDay", "earnPerDay", "verdict", "at")}
    return {"stack": S.get("stack") or [], "fit": {s: {k: (f or {}).get(k) for k in ("fams", "coef", "moves", "at")} for s, f in (S.get("fit") or {}).items()},
            "racing": S.get("racing") or [], "queue": S.get("queue") or [], "tests": {n: keep(v) for n, v in (S.get("tests") or {}).items()},
            "done": {n: {"at": v.get("at"), "why": v.get("why")} for n, v in (S.get("done") or {}).items() if isinstance(v, dict)},
            "without": {n: keep(v) for n, v in (S.get("without") or {}).items()}, "base": {n: keep(v) for n, v in (S.get("baseFamilies") or {}).items()},
            "history": (S.get("history") or [])[-10:], "live": S.get("live") or [], "learning": S.get("learning") or {}, "perState": bool(S.get("perState")), "grid": S.get("grid") or {}}

def _arbiter_paused(R):
    A = __import__("rm.lanes", fromlist=["arbiter_acct"]).arbiter_acct(R) or {}
    return {"paused": A.get("paused")}

def write(mem, J=None, log=print):
    os.makedirs(C.DOCS_DIR, exist_ok=True)
    d = _summary(mem); d["built"] = dt.datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")
    try:                                                   # daily snapshots are still stored (stored data is kept); the page no longer draws them
        from . import growth as GR; GR.update(mem)
    except Exception as e: log(f"growth snapshot skipped: {str(e)[:100]}")
    d["trades"] = _trades(mem, J, log) if J is not None else []; d["margin"] = C.PAPER_MARGIN; d["lev"] = C.LEVERAGE
    R = mem.get("referee") or {}
    d["referee"] = referee_view(R, mem)
    d["healthSummary"] = mem.get("healthSummary"); d["truthCheck"] = mem.get("truthCheck")
    d["overseer"] = {k: (mem.get("overseer") or {}).get(k) for k in ("promises", "parts", "at", "lastReport")}
    try:
        from . import board as _board
        d["board"] = _board.build(mem)
    except Exception as e: log(f"build board failed: {e}"); d["board"] = None
    d["live"] = mem.get("live"); d["newest"] = int(J.t.max()) if J is not None else None
    try: d["signals"] = _signals(mem, J) if J is not None else []
    except Exception as e: log(f"signals failed: {e}"); d["signals"] = []
    d["blocks"] = [{k: b.get(k) for k in ("id", "name", "expr", "why", "tests", "best", "at", "by")} for b in mem.get("blocks", [])]
    d["blocksRetired"] = (mem.get("blocks_retired") or [])[::-1][:40]
    d["twins"] = [{"text": t.get("plain") or t["text"], "of": t.get("twinOf")} for t in mem["tests"].values() if t["status"] == "twin"][:40]
    d["climate"] = R.get("climate"); d["shocks"] = mem.get("shocks"); d["aftershock"] = mem.get("aftershock")
    d["blitz"] = mem.get("blitz")
    blob = json.dumps(d, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o)).replace("</", "<\\/")
    with open(f"{C.DOCS_DIR}/index.html", "w", encoding="utf-8") as f: f.write(_tokens(PAGE, mem).replace("__DATA__", blob))
    with open(f"{C.DOCS_DIR}/summary.json", "w", encoding="utf-8") as f: json.dump(d, f, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    log(f"report: {C.DOCS_DIR}/index.html")

def refresh_accounts(d, R, mem):
    """the 5-minute fast lane: the hourly page's data with the accounts, the decision chain and the claims refreshed from the new state"""
    rf = d.get("referee") or {}
    rf.update(acct_views(R, mem)); rf["now"] = now_chain(R); rf["lane"] = arbiter_lane(R); d["referee"] = rf
    return d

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
