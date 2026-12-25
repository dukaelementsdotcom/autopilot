"""Surest First: which leverage GROWS most? past 2025 - Nov 2026, as it is (+0.87% a trade) and with every trade 0.45% worse, which is what the reviewer expects live"""
from captain import *; Z=build(); play.X=XG(); base=np.where(Z.strat=="sheriff",Z.conf,np.where(Z.strat.isin(["birth","door"]),.02,0.))
for worse in(0,.0045):
    Q=Z.copy(); Q["y"]=Z.y-worse
    for a,b in(("2025-01-01","2026-12-01"),("2026-01-01","2026-12-01")):
        for L in(5,10,15,20): k,eq,dd,E=play(Q,base,.01,a,b,4,3,L/2); print(f"{'as in the past' if not worse else 'as the reviewer expects'} {a[:4]}-26 {L}x: ${eq:,.0f}, a month {100*((max(eq,.01)/500)**(30.44/((ts(b)-ts(a))/86400))-1):+.1f}%, fall {100*dd:.0f}%, trades {len(k)}, on margin {100*Q.y.values[k].mean()*L/2:+.1f}% a trade",flush=True)
