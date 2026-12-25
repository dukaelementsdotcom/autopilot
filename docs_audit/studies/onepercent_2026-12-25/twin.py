from shield import *
D=deep(); X=load(); cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); i,j=D.i.values,D.j.values; D["surge"]=(cv[i,j]-cv[i-24,j])/np.maximum((cv[i-24,j]-cv[i-96,j])/3,1)
COLT=[c for c in COLS if c not in("size","age","toll24","toll8")]
for a,b,e in(("2023-01-01","2025-01-01","2025-01-01"),("2025-01-01","2026-12-01","2027-01-01")):
    d=D[D.t<ts(b)].reset_index(drop=True); P=walk2(d,"ten",a,e,cols=COLT); np.save(f"/home/claude/op/twin_{a[:4]}.npy",P)
    for bar in(.0075,.01,.0125): show(f"LIVE TWIN {a[:4]} bar {100*bar:g}%",pick(d,P,"ten",bar,a,b,8,range(6),4),"ten",a,b,(5,10),8)
