"""only COUNTS on 2025-26 (no result is computed): how often does the disbelief signal come?"""
from look2 import *
X=load(); E=[e for e in events(X) if e[0]*H+T0>=ts("2022-01-01") and e[2]>0]; D=hold(X,E); D["i"]=[e[0] for e in E]; D["j"]=[e[1] for e in E]; D["m"]=[e[3] for e in E]; D.to_pickle("/home/claude/op/hold_all.pkl"); t=D.i.values*H+T0; r=np.exp(D.crowd.values)
for a,b in(("2022-01-01","2023-01-01"),("2023-01-01","2024-01-01"),("2024-01-01","2025-01-01"),("2025-01-01","2026-01-01"),("2026-01-01","2026-12-01")):
    q=(t>=ts(a))&(t<ts(b)); nd=(ts(b)-ts(a))//86400; print(a[:4],"moves",q.sum(),"median ratio %.2f"%np.nanmedian(r[q]),*[f"| below {x}: {(q&(r<x)).sum()} on {7*len(np.unique(t[q&(r<x)]//86400))/nd:.1f} days a week" for x in(.5,.6,.7,.8)],f"| above 2.5: {(q&(r>2.5)).sum()} on {7*len(np.unique(t[q&(r>2.5)]//86400))/nd:.1f}")
