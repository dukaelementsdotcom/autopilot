"""Settings for the Research Machine. Everything else adapts automatically."""
import os
COINS = ("BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP "
         "SUI APT INJ TIA SEI WLD FET HBAR XLM ALGO ICP VET CRV LDO IMX STX RUNE ZEC 1000PEPE 1000SHIB ORDI WIF JUP ONDO PENDLE KAS "
         "ENA TON TAO HYPE "
         "LUNA FTT SRM").split()   # last 3 collapsed in 2022: kept so rules must survive crashes (no survivorship bias)
START = "2020-09-01"            # positioning data (open interest, long/short ratios) starts here
DATA_DIR = os.environ.get("RM_DATA", "data")       # raw + panel (GitHub cache; rebuilt automatically if lost)
STATE_DIR = os.environ.get("RM_STATE", "state")    # the machine's memory (saved to the 'state' branch, overwritten each run)
DOCS_DIR = os.environ.get("RM_DOCS", "docs")       # the public report page (GitHub Pages)
ARCHIVE = "https://data.binance.vision/data/futures/um"
FEE = 0.0025                    # owner, Dec 8: 0.25% of the position per round trip = 0.10% Binance taker fees (0.05% each side)
                                # + ~0.15% slippage (entry and exit). Was 0.1% (fees only). The 12 demo fills so far: median entry
                                # slippage ~0.11%; rm/costs.py re-measures every hour and health warns if reality is clearly worse.
FEE_TAKER = 0.0005              # Dec 14: Binance USD-M taker commission, 0.05% per side (entry is always a market order; stop / trigger / timer / market exits)
FEE_MAKER = 0.0002              # Dec 14: Binance USD-M maker commission, 0.02% (the exit when the real take-profit LIMIT order filled)
                                # A paper Blitz trade that MIRRORS a real trade (realcopy.sync_paper / _restore_paper) takes the real fill and exit prices, which already
                                # contain the slippage, so it pays only these commissions (taker entry + maker-or-taker exit), not FEE. Paper trades with no real
                                # counterpart keep FEE. Forward only: trades already booked are not re-booked.
COST_FEES = 0.001               # the exchange-fee part of FEE (taker both sides); also the extra cost in the "double costs" stress test
BE_PCT = 0.002                  # break-even stop offset after half is taken (unchanged from before the cost change; was 2 x the old FEE)
COST_CHANGE_DAY = "2026-12-08"  # owner, Dec 8: FEE raised; for 7 days a champion that fails its re-exam is PAUSED (reversible), not killed
# judging windows (they roll forward as data grows)
HOLDOUT_DAYS = 120              # the newest months: hidden final exam, used once per idea
VALID_DAYS = 365                # the year before that: validation
# funnel thresholds
MIN_DISC_TRADES, DISC_T = 40, 2.5
MIN_VAL_TRADES, VAL_T = 20, 2.0
MIN_HOLD_TRADES = 8
MIN_EVIDENCE_DAYS = 20          # a rule is promoted or called 'proven' only from at least this many separate days (not one market move)
MIN_EVIDENCE_T = 1.5           # and a day-clustered t of at least this (per-day averages, so one good day cannot carry it)
LIVE_REVIEW_TRADES = 30         # after this many live paper trades a champion is reviewed
TESTS_PER_RUN = int(os.environ.get("RM_BUDGET", "500"))   # Dec 9: 1500 -> 500; the rule search now only proves new measurements for the Arbiter
RULES_INVENT_ONLY = True   # Dec 9: the 11 champion rules made 2 live-losing trades sets and 9 had no live trade; their signals never fed the Arbiter
LLM_IDEAS_PER_RUN = 10
MAX_GENERATION = 2              # mutations of mutations of … at most this deep (protects against curve-fitting)
KEEP_DETAILED_TESTS = 4000      # older dead tests are folded into family summaries (storage stays small)
EXITS = {                       # exit menu: name -> (target, stop, max hours) ; or ("ret", hours)
    "b1_1_24": (0.01, 0.01, 24), "b2_2_48": (0.02, 0.02, 48), "b1_2_24": (0.01, 0.02, 24),
    "b2_1_24": (0.02, 0.01, 24), "b05_15_24": (0.005, 0.015, 24), "b3_3_72": (0.03, 0.03, 72),
    "r4": ("ret", 4), "r24": ("ret", 24), "r72": ("ret", 72),
}

# paper account shown on the dashboard: every trade uses the same margin and leverage
PAPER_MARGIN = 50.0             # $ margin per trade
LEVERAGE = 10                   # 10x  -> a $50 margin controls a $500 position

# live relay (Vercel function in Frankfurt, see relay/). Empty = archive only (about a day behind).
RELAY_URL = os.environ.get("RM_RELAY_URL", "https://btc-relay-two.vercel.app/api/live")
# several relays may be listed (comma-separated, best first): each batch tries them in order, so one host going down changes nothing
RELAY_URLS = [u.strip() for u in os.environ.get("RM_RELAY_URLS", "").split(",") if u.strip()] or ([os.environ["RM_OWN_RELAY"]] if os.environ.get("RM_OWN_RELAY") else []) + [
    "https://research-machine-relay.onrender.com/api/live",      # Render, Frankfurt, free (main)
    RELAY_URL]                                                    # Vercel, Frankfurt, free (backup)
DEAD = ("LUNA", "FTT", "SRM")       # collapsed coins: history only, nothing live

# ── risk limits and the kill switch (human decisions; the learner cannot change them) ──────────────────────────────────
RISK_TRADE_MAX = 0.08        # hard ceiling: no single trade risks more than 8% of the account at its stop (Arbiter: 4%; the 'bold' contestant: 8%)
KILL_DD = 0.30               # kill switch: the Arbiter's account 30% below its peak -> everything closed, stops, waits for a human
CAL_DRIFT_TOL = 0.05         # kill switch: graded calls winning this far below predicted (and beyond chance) over 30+ separate market moves
KILL_RESET = ""              # human reset: set to the current UTC time ("2026-11-20 09:00") to restart after a kill
RULE_DWELL_H = 168           # best-rule account: a selected rule stays at least a week ...
RULE_DWELL_DD = 0.15         # ... unless the account fell 15% from its peak under it
RULE_REPLACE_PP = 0.10       # a replacement must beat it by 0.10 points per trade on unseen trades ...
RULE_REPLACE_N = 50          # ... over at least 50 unseen trades each

# the Binance demo account is a 1:1 copy of the Arbiter (rm/demo.py): same size, leverage, isolated margin, stop and targets

EVO_DIR = os.environ.get("RM_EVO", "evo_state")   # the evolution engine's archive and staged voters (the 'evo' branch)

# the "wider universe" contestant (rm/wide.py): extra liquid perpetuals, kept OUT of the core panel so nothing existing changes
WIDE = ("EOS 1000BONK GALA DYDX APE SAND AXS CHZ MANA CFX GRT THETA ENS MASK 1000FLOKI TRB SNX COMP NEO AR JASMY XTZ").split()
WIDE_MIN_USD = 3e6           # it trades only those whose median 24h volume over the last 30 days is at least this ($3M/day: ample for a small account's orders)
