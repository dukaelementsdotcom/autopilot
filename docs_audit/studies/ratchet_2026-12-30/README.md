# The Ratchet: profit sweep + regime brake for any 30% x 15-20x runner (Dec 30 2026)
Written before its test. Paper code only, wired to nothing. The 5x Run is frozen and is NOT changed; Blitz is NOT changed.
RULE
 SWEEP   A runner has a POT (trades) and a BANK (never trades). Each time the pot reaches 2x the money it (re)started from, half of the pot goes to the bank. At the run's goal everything is banked.
 BRAKE   Every signal is always followed on paper at full size (a "shadow", costs included). The pot takes a signal only while the last 20 shadow trades together grew. The first 20 trades of a new runner go at half size.
 FLOOR   Before each trade: if a total loss of the margin would leave pot + bank below 50% of their highest value, the run ends and everything is banked. A new run is a new decision. Needs ISOLATED margin and one trade at a time (or the summed margin of all open trades in the test).
         That makes "never gives back more than half" a matter of arithmetic, not of luck.
TESTS   1) artificial records (Blitz's own trade sizes, reshuffled): steady edge, edge that flips after 60 trades, no edge. 2) Blitz's 153 trades (the case that inspired the rule: an illustration, not proof). 3) every other real paper record of the squeeze lab with 60+ trades.
        Compared with no rule: end value, worst fall from the top, how often the fall is over 77%, and what the rule COSTS when the edge is good. Neighbours 1.5x / 3x sweep, 10 / 40 trades, floor 40 / 60% shown for stability, not to choose the best.

# RESULTS (Dec 30 2026)
WHY BLITZ FELL (postmortem.py; $2,791 after its 63rd closed trade on Dec 9 -> $641 after the 153rd on Dec 30, -77%)
 1 The signals stopped working. First 63 trades: 73% won, +2.78% growth a trade (t 4.7). Last 90: 50% won, -1.61% (t -1.9). Win +14.7% / loss -23.3% of the margin needs 61% wins. All 90 were shorts.
 2 The Arbiter's own odds were below break-even on 150 of 152 graded trades (promised 74% after the top, 80% needed if every loser hits its stop; the target was reached 41% of the time).
 3 Nothing made it smaller. Always 30% x 20 = 6 times the account, winning or losing. The five worst trades alone took 71% of the account and are 86% of the fall.
 4 Costs: 2.4% of the margin a trade, 0.72% of the account; over 90 trades that alone turns $1 into $0.52.
 The new grading of entries went live on Dec 8 21:37 UTC, half a day before the top. The timing fits; it is not proof.
THE 5X RUN: 11 closed, 8 won, average win +9.1% / loss -6.6% of the position (needs 42% wins), 1.1 to 2 times the pot in a trade instead of 6, sized down as the pot nears its goal, market hedged by the shield. But it is 2 days and 11 trades old: its own review expects ~25% of runs to reach 5x and ~55% to lose nearly all. It has not been through a bad week, so it does not prove the better method yet.
THE RULE, AMENDED ONCE after the artificial records: banking half at 2x cuts the chance of 5x (edge that flips after 60 trades: 0% instead of 41%). So with a goal everything is banked AT the goal and nothing before; without a goal half is banked at each doubling.
                                         no rule                              ratchet (no goal: half at each doubling)
 good edge, 150 trades                   x67 (middle), worst fall 19%         x7.0, 10%          <- the price of the rule
 edge flips after 60 trades              x1.24, 81%, over 77% in 63% of runs  x2.69, 20%, never
 dead edge                               x0.10, 93%                           x0.72, 32%, never
 with a 5x goal: reached                 good 100%, flip 68%, dead 0%         98%, 41%, 0%; under 0.3x after a flip at 30 trades: 43% -> 0%
 Blitz's own 153 trades (illustration)   $500 -> top $2,886 -> $680, -76%     half at each doubling: top $1,655 -> $1,277, -23%; with a 5x goal: top $2,367 -> $1,671, -29%
 Other real paper records                only one lab record has 40 trades one at a time: x0.42 -> x0.73. The rule is therefore proven as arithmetic (never more than half given back, 400 random records), hardly on other real data.
It limits what a dead edge costs. It does not create an edge. rm/ratchet.py is wired to nothing.
