# E. DATA: claimed vs actually collected (audit of state branch, 2026-12-08 ~12:00 UTC)

## Scope covered / not covered
Covered: every parquet/json/jsonl under autopilot-state/collect, archive/, memory.json, seen/families, docs/health.json, overseer promises in memory.json, collector code in rm/, claims in README, ROADMAP, data_wishlist.json, daily.md, FULL_AUDIT 2026-12-06.
NOT covered (SUSPECTED only): raw market data (Binance candles/OI/LS, macro.parquet, fng, cb_BTC, dvol_*, stab, onchain, cz_liq_h/liq days, book, xoi, panel). They live in `data/raw` in an Actions cache (research.yml:47-52, 94-100, key rawdata-<hash>), NOT in git. `gh cache list` returned HTTP 403 via proxy, so rows/gaps for those could not be measured. Findings #3, #4, #5 are therefore confirmed by code only.
Reference time used: 1796730000 (Dec 8 12:00 UTC). All "age" values relative to it.

## Inventory table
| dataset | claimed where | collector | stored where | coverage claimed | coverage actual (measured) | freshness | verdict |
|---|---|---|---|---|---|---|---|
| Binance candles/OI/LS/top-trader | README:5 | fetch.py | Actions cache only (data/raw) | "21 coins" | config.COINS has 54 (config.py:3-6); health: coins 54, relay 73 | archive lag 12.6h (health.json) | ok data, README stale (21 vs 54 vs 73) |
| Order-book depth rec_depth | wishlist, ROADMAP:66 | book.py / own server recorder | state/collect/rec_depth.parquet | live depth | 34,350 rows, 50 coins x 687 h, 11-09 21:00..12-08 11:00, 0 missing hours, 0 dups | 0.7h | ok |
| Funding/premium rec_funding | same | recorder | rec_funding.parquet | same | 35,037 rows, 51 coins x 687 h, 0 gaps | 0.7h | ok |
| Liquidations rec_liq | same | recorder (WS) | rec_liq.parquet | same | 168,681 rows, 776 symbols (junk like NVD, ANUU), 686 h, no whole-hour gap; sparse by design (only hours with events) | 0.7h | ok but see #11 below |
| HL whales hl_whales | wishlist "top 50 accts" | compass/whales | hl_whales.parquet | 50 accounts | 115,931 rows, 176 coins, 684 h since 11-09, 2 missing hours, 4 coins stale >2h | 0.7h | ok |
| Deribit options hourly | wishlist 30 min snapshots; deribit.py:1 "once an hour" | deribit.py | deribit_opt.parquet (+ deribit/<day>.jsonl.gz, 24 files, 472K) | "snapshots every 30 minutes" | 1,084 rows = 542 h x BTC/ETH, 11-15 19:00..12-08 11:00, max gap 2h | 0.7h | ok; wishlist "30 minutes" wrong (hourly); deliberately unused (livew.py KNOWN_COLLECT) = dead-collected-by-design |
| Aggressor flow aggflow | aggflow.py, wishlist n/a | aggflow.py via collect_more | aggflow.parquet | "game-changer", 60 days | 3,072 rows = BTC+ETH only x 1,536 h, 10-05..12-07 23:00, 0 gaps | 12.7h (archive-lag, normal) | ok data; overseer shows BROKEN falsely (finding 1) |
| OKX funding/OI | wishlist | collect_more.venues | ex_okx.parquet | all swaps | 52,354 rows, 192 symbols, 349 h from 11-23 22:00; 150 at newest hour so 40 stale/delisted; 1 missing hour (12-07 18:00); fr NaN = 0 rows | 0.7h | ok |
| CoinGecko dominance | none in wishlist | collect_more.dominance | mk_dominance.parquet | - | 349 rows hourly, src coingecko 347 / coinpaprika 2, 1 missing hour | 0.7h | ok (not in wishlist) |
| Polymarket poly | wishlist | collect_more.polymarket | poly.parquet | rate/election odds | 7,451 rows, 349 h, 296 distinct questions, only 23-24 per hour (8..42), no coin col | 0.7h | partial/misused (finding 5) |
| DefiLlama defi_daily | wishlist | collect_more.defillama | defi_daily.parquet | TVL, DEX vol, stablecoin chains | 4,678 days 2014-02..12-08 daily, but stable_total 29% NaN, tvl_Solana 55%, dex_vol_solana 60% NaN (partial histories); 0 missing days | 11.7h | ok, NaN-heavy history |
| CFTC COT | wishlist | collect_more.cftc | cftc.parquet | weekly | 452 weeks 2018-04..2026-12-04, one market only (CME BTC), 0 NaN | 3.6d (weekly, normal) | ok |
| Spot ETF flows | wishlist "daily" | collect_more.etf (now NewHedge) | etf_flows.parquet | daily | 299 rows = 13 days (11-12..12-01), 23 tickers x 2 assets, old Farside schema (asset,ticker); nothing since 12-01 | 7.5 d | STALE / dead (finding 2) |
| Deribit DVOL, Coinbase cbp, Fear&Greed, stablecoin supply, FRED macro | wishlist/README | fetch_ext.py, collect.py macro | data/raw (cache) | daily/hourly | NOT MEASURABLE | health says macro/onchain fresh | unverified (SUSPECTED per #3-#5 code) |
| Liquidations Coinalyze (daily+hourly) | wishlist | liq.py | cache (cz_liq_*); only liq_state.json in git | since 2020 | state: 2,215 days from 2020-09-11, 2,775 hours | fresh | unverified rows |
| Cross-exch OI/funding xoi | wishlist | xoi.py | cache; xoi_state.json | since 2020 | 2,289 days from 2020-09-01, 189 markets, complete | fresh | unverified rows |
| News headlines | wishlist 9 feeds | news collector | collect/news/<day>.jsonl.gz (30 files, 11M) + seen.txt | 9 feeds | health: 8 feeds, coindesk 429 | 0 d | partial (8 of 9; coindesk blocked) |
| AI digest | wishlist | compass.py | digest.jsonl 164 lines | 4x/day | 164 lines in 27 days (~6/day) | fresh | ok |
| calendar/ipos, hl_top, growth | wishlist | compass | json files | - | calendar 111 events, ipos 30, growth 18 daily rows | fresh | ok |
| Bybit funding/OI | wishlist "OKX only", ROADMAP:175 unchecked, vault.py:9 | none | none | claimed in vault list | no ex_bybit file anywhere | - | claimed-but-not-built (vault references a nonexistent table) |
| Paid datasets (tick book, on-chain suite, social) | wishlist | none | none | "needs owner decision" | none | - | claimed-but-not-built (honest, flagged as pending) |
| Vault branch | vault.py, vault.yml | vault.py | `vault` branch exists (gh api) | append-only day files | not inspected in depth | - | exists |

## Findings

### HIGH
1. **aggflow shown BROKEN and health FAIL permanently; the intended fix is dead code (VERIFIED).** overseer promise: "aggflow ... recording stopped (newest entry 12.6 h ago)" (memory.json overseer.promises; docs/health.json overall FAIL; daily.md "Needs you"). livew.py:265-268 gives aggflow a 3-day allowance, but `stale_after` is called with the AUTO name `"auto-aggflow"` (discover() builds `nm = "auto-" + _slug(p)`, livew.py:~219), so `if name == "aggflow"` never matches and the 4h default applies. The data is actually complete and as fresh as Binance's daily archive allows (0 gaps, newest 12-07 23:00). Result: red health, a daily "needs you", and the witness warm-up path flagged BROKEN, for a healthy dataset.
2. **ETF flows: collection dead since Dec 1-2, and the stored file is a different schema from what the code writes (VERIFIED).** memory.json collect.more.etf = {"error": "NEWHEDGE_KEY is not set; nothing written"}; last row 2026-12-01; overseer BROKEN "recording stopped 7.5 days ago". collect_more.py:140-164 now writes (t, coin, flow_musd) from NewHedge; the existing file has (t, asset, ticker, flow_musd) from the old Farside scrape, so once a key appears `_merge` on ["t","coin"] will mix schemas. The "NEWHEDGE_KEY unset" state means FULL_AUDIT #24 (licence) is moot: nothing is collected. wishlist still says "collecting".
3. **Auto-discovered market-wide tables are averaged across unrelated rows (VERIFIED, code + data).** livew.py (auto_features, market-wide branch) does `d.groupby("t")[num].mean()`. For etf_flows that averages 23 ticker rows x 2 assets per day (a mean of flows, not the total); for poly it averages `yes` across 23-24 unrelated markets whose membership changes hourly (296 distinct questions in 349 h; per-hour mean of yes 0.176..0.191, std across markets 0.28). Confirms Dec 6 #20 as STILL PRESENT. These become witnesses that "join the race by themselves around Dec 14" (daily.md), so noise features get promoted/tested as evidence.

### MEDIUM
4. **Dec 6 #8 (OKX funding NaN) REFUTED by data.** ex_okx.parquet fr: 52,354 non-null of 52,354; health `withFunding 150/150` (memory collect.more.venues.okx). Caveat: fr==0 for 28% of rows (mean 28% of coins per hour); 9 coins are >90% zero (equity/pre-IPO perps such as OPENAI, SPY, AVGO, RKLB, SPCX). 0 can be genuine for those, but the witness treats it as a funding rate. Also 40 of 192 symbols stopped updating (150 at newest hour); stale coins stay in file.
5. **Dec 6 #6 ETF zero rows / partial issuers: PARTLY CONFIRMED.** Old Farside data: 23 tickers present every one of 13 days (no missing issuer), but 0.0 is how "-" was parsed: many tickers show 0 on most days (BRRR/BTCO/BTCW/ETHV/ETHW 12 of 13, EZET/MSSE 13 of 13; even GBTC/ARKB zero on several heavy-outflow days), so real zero vs unreported cannot be distinguished. New NewHedge path (collect_more.py:140-164) still sums only issuers that answered (`got` list, no minimum) so one failed issuer lowers the day total silently; NH_ISSUERS has 11 BTC-only issuers (no ETH flows any more though the old file had them).
6. **Dec 6 #22 dead/unread collection: PARTLY STILL PRESENT.** deribit_opt + deribit/<day>.jsonl.gz: recorded hourly, excluded from use (livew.py KNOWN_COLLECT) by owner choice until January. vault.py:9 lists `ex_bybit` which nothing writes (still true). rec_liq stores 776 symbols although only ~54 coins are traded (junk symbols with 1-12 rows, e.g. NVD, ANUU, DAMD). ex_okx/mk_dominance/poly/cftc/defi/etf/aggflow reach the Arbiter only via auto-discovery (still true).
7. **Dec 6 #11 liquidation zeros: code PRESENT, data effect small.** liq.py:58 `float(h.get("l") or 0)`; liq.py:106 `fillna(0)`. For own-recorder rec_liq: rows exist only for hours/coins with events (168,681 of ~532k possible), absent = 0 when read. Every one of 686 hours has 62-772 coins reporting, so the recorder was never silent for a whole hour; but a WS drop for a subset of symbols is indistinguishable from "no liquidations". liqN is never 0 (0%), liqL 0 in 20%, liqS 0 in 56% of rows.
8. **README promises memory "a few MB forever" (README:19): FALSE (VERIFIED).** Working tree 44 MB (state branch clone .git pack 33 MB, total 77 MB). memory.json 12.3 MB (referee.ledger 8.6 MB, chal 0.5 MB, tests 4.1 MB), seen.txt.gz 9.9 MB (exactly 999,999 lines = SEEN_MAX 1,000,000 cap, run.py:26,48,74, so fingerprint set is already at its cap and old ideas are now being evicted: "nothing is ever retested" is no longer strictly true), families.json.gz 2.8 MB (324,911 families), news 11 MB (30 days, ~0.36 MB/day, unbounded: ~130 MB/yr), ledger archive 0.9 MB, tradefeatures 0.7 MB (4,982 / 236 rows). memory.json grew from ~0 on Nov 1 to 12.3 MB in 37 days (about 0.33 MB/day, now plateauing only for seen). Parquets (7.5 MB total) grow ~0.25 MB/day (rec_* 3.2 MB in 29 days). Projection without caps: news alone +11 MB/month; ex_okx/hl_whales/rec_* are keep-all (no trimming seen in collect code).
9. **Coin count claims inconsistent (VERIFIED).** README:5 "21 coins"; config.COINS = 54; health thisRun relayCoins 73; dashboard text mentions 50/54/73/80 coins in different places; hl_whales 176 coins, rec_depth 50, rec_funding 51. 54 includes LUNA FTT SRM (dead 2022 coins, config.py:6) which have no live data; panel counts 54 coins incl. them. Baseline description in README is not true of the system.

### LOW
10. wishlist says Deribit "snapshots every 30 minutes"; deribit.py:1 and data say hourly (542 h, max gap 2h). Wishlist says news "9 feeds"; health shows 8 feeds and coindesk 429 each run (collector reports OK).
11. Missing hours in state recordings (all tiny): ex_okx/mk/poly/dominance 1 hour (12-07 18:44..20:41, matches health WARN "missed hours 1.9h"); hl_whales 2 hours; deribit_opt max 2 h gap. rec_* none. aggflow none. etf_flows, hl_whales weekends: n/a.
12. defi_daily: tvl_Solana 55%, tvl_Tron 48%, dex_vol_solana 60%, stable_total 30% NaN over history; the 4,678 "days" start 2014-02, but series start later; downstream treats via rolling windows. Full file rewritten every day (collect_more.py:97).
13. cftc: only 1 market (CME Bitcoin) though the table has market column and README/wishlist speak of "institutions"; ETH futures not collected.
14. FULL_AUDIT #3, #4, #5 (Coinbase/DVOL permanent gaps, unlimited ffill of F&G/stablecoin, FRED series silently dropped): code STILL PRESENT at HEAD (fetch_ext.py:36-39 `rows += r.json() if r.ok else []` and resume from max t; fetch_ext.py:76 `reindex(idx, method="ffill")` with no limit for daily series, fng/stab; collect.py:70-76 macro keeps only series that downloaded and overwrites the file). Data not in git so gap counts SUSPECTED; health says "macro fresh" (checks only newest date).

## Dec 6 data findings scorecard
| # | claim | status now | evidence |
|---|---|---|---|
| 3 Coinbase/DVOL gaps | code present (VERIFIED), data unmeasurable (cache) | still present | fetch_ext.py:36-48 |
| 4 stale ffill | code present | still present | fetch_ext.py:76 no limit; fng/stab |
| 5 FRED dropped | code present | still present | collect.py:70-76 |
| 6 ETF zero/partial | partly confirmed (zeros), collection now dead | worse | finding 2, 5 |
| 8 OKX funding NaN | REFUTED | fixed / wrong | 0 NaN of 52,354; withFunding 150/150 |
| 11 liquidation zeros | code present; recorder shows no whole-hour gaps | still present, low impact | liq.py:58,106 |
| 20 poly averaging | confirmed | still present | poly.parquet 296 questions, livew mean |
| 22 dead collection | confirmed in part | still present (deribit by design; ex_bybit ghost) | vault.py:9 |

## Owner questions
1. Should the NewHedge key be set (or the ETF collector reverted to Farside)? Right now ETF flow is dead and shown as a promise broken.
2. Is the "few MB forever" claim to be dropped or enforced (cap news, trim keep-all parquets, shard memory.json)?
3. README "21 coins" vs 54/73: which universe is authoritative, and should LUNA/FTT/SRM stay in the 54?
4. Do you want poly/etf auto-witnesses blocked from auto-joining the race Dec 14 until they are made per-market / summed?
5. Can someone with repo admin run `gh cache list` / download the rawdata cache so the Coinbase/DVOL/FRED/F&G gaps can actually be measured?
