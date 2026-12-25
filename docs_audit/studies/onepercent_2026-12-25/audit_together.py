"""AUDIT Dec 25: Surest First with births only when the crowd holds them (ratio 1.3 or more, the cut of 2022-2024)"""
from captain import *; Z=build(); play.X=XG(); ok=((Z.strat!="birth")|(np.exp(Z.crowd)>=1.3)).values; base=np.where(Z.strat=="sheriff",Z.conf,np.where(Z.strat.isin(["birth","door"]),.02,0.))
for a,b in(("2023-01-01","2025-01-01"),("2025-01-01","2026-01-01"),("2026-01-01","2026-12-01"),("2025-01-01","2026-12-01")): tell2(f"as live now {a[:4]}",Z,play(Z,base,.01,a,b,4,3),a,b); tell2(f"  births x holders",Z,play(Z,np.where(ok,base,0.),.01,a,b,4,3),a,b)
