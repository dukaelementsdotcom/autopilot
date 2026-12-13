# Stablecoin data (Volvox) - owner note, Dec 8
Code: rm/stables.py, runs every hour inside rm.run (budget 25 s). Tests: rm/test_stables.py.

## Sources and files (saved in state/collect)
- stables_daily.parquet - DefiLlama (free, no key). Daily supply of USDT and USDC, each on all chains / Ethereum / Tron / Solana,
  plus all stablecoins per chain (columns usdt_all, usdt_eth, ..., tot_all, tot_tron...). Re-downloaded every 2 h and merged:
  old days are never deleted, a bad/missing/zero/NaN value never replaces a good one, a jump over 2x is ignored, holes are refilled.
- stables_mints.parquet - hourly treasury mints and burns (minted_usd, burned_usd, net_usd, counts) per coin and chain.
  Ethereum USDT/USDC from Etherscan (needs ETHERSCAN_KEY; USDC = transfers from/to the zero address, USDT = zero-address
  transfers plus Tether's own Issue/Redeem events). Tron USDT from TronGrid Issue/Redeem events (free TRONGRID_KEY optional; keyless works but TronGrid rate-limits it: on a 429 the run keeps what it fetched, backs off and resumes from the saved coverage next run, and health says "Tron rate-limited, resumes next run; a free TronGrid key (TRONGRID_KEY secret) removes the limit").
  stables_meta.json remembers, per stream, the first hour covered and the hour up to which we are complete (the next run restarts there).
  First run backfills 7 days; at most 3 pages of 1000 events per request type per run.

## What the witness columns mean (group "flows", all z-scores, always one hour / one day late)
- w_f_usdt1/7/30, w_f_usdc1/7/30: how unusually fast USDT / USDC supply grew over 1, 7, 30 days (new money arriving, or leaving).
- w_f_sheth7, w_f_shtron7, w_f_shsol7: shift of that chain's share of all stablecoins over 7 days (where the money is moving).
- w_f_emint1/6/24: net minted minus burned (USDT+USDC, Ethereum) over the last 1/6/24 h; w_f_tmint6/24: same for USDT on Tron.
- Unknown stays unknown (NaN): hours not yet covered, or before the first backfill, are empty - never zero. Mint columns only
  exist once a key is set and a few days of history exist. The old w_f_stab7/30/90 stay.

## Adding the keys (optional; without them the run just logs a note and skips)
1. Etherscan: sign up free at etherscan.io, open My Profile > API Keys > Add. Copy the key (one key works for the V2 API).
2. TronGrid: sign up free at trongrid.io, create an API key in the dashboard (raises the rate limit; optional).
3. On GitHub: repository > Settings > Secrets and variables > Actions > New repository secret.
   Name ETHERSCAN_KEY, paste the Etherscan key; then name TRONGRID_KEY, paste the free TronGrid key (trongrid.io; the old TRONSCAN_KEY name still works). research.yml already passes both.

## Health
"stablecoin supply table fresh (DefiLlama)" is FAIL if the newest day is over 3 days old. "stablecoin mints / burns" is only WARN
(missing key, or coverage more than 6 h behind).

## Not verified (sandbox has no internet)
Live API shapes were written from the public docs, not tested live: check the first run's log lines "stables daily" / "stables mints"
and the health detail. Tron Issue/Redeem event names should be confirmed on the first run with TronGrid.
