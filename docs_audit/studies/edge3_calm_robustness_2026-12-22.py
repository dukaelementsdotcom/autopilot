import sys,numpy as np,importlib.util
B="/home/claude/autopilot/docs_audit/studies/";sp=importlib.util.spec_from_file_location("lib",B+"long_edge2_lib_2026-12-22.py");X=importlib.util.module_from_spec(sp);sp.loader.exec_module(X)
S,Z,FR,F8,rk=X.load(sys.argv[1],40)
import pandas as pd
for s in("LONG","SHORT"):
    z=np.load(f"{sys.argv[2]}/calm_{s}.npy"); d=z[:,1].astype(int); r=z[:,3]; nm=np.array([S[int(i)][:-4] for i in z[:,0]]); oil=np.isin(nm,["BZ","CL"]); k=~oil; mid=X.hr("2023-01-01")
    f=lambda m:f"n={m.sum()} mean={r[m].mean()*100:+.2f}% p={X.boot(r[m],d[m]//24,5000,28)[0]:.4f}"
    print(s,"all",f(k|oil),"| no oil",f(k),"| T",f(k&(d<mid)),"| N",f(k&(d>=mid)),"| oil",oil.sum())
    b=d//24//28; best=max(np.unique(b[k]),key=lambda q:r[k&(b==q)].sum()); m=k&(b!=best); print("  best 28-day block",pd.Timestamp(X.T0+best*28*86400,unit="s").date(),"n",(k&(b==best)).sum(),"share of profit",round(r[k&(b==best)].sum()/r[k].sum(),2),"| without it",f(m),"| blocks",len(np.unique(b[k])),"positive",sum(r[k&(b==q)].sum()>0 for q in np.unique(b[k])))
