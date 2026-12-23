"""Blitz's own trade: +1.125% before the stop within 8 hours, entries at 00, 08, 16 UTC: does the weather know which trades die on the time limit?"""
from lib import *
from sklearn.linear_model import LogisticRegression as LR
W,v=load(CUT); X=q2(rel(table(W,v,every=8)),W); st=1609459200; s2=st+365*DAY
X["y0"]=np.nan
def lin(X,cols,y,start,step=91):
    t=X.t.values; Z=X[cols].to_numpy(float); out=np.full(len(X),np.nan); F=np.isfinite(Z).all(1)
    for T in range(start,int(t.max())+1,step*DAY):
        te=(t>=T)&(t<T+step*DAY)&F; tr=(t+2*DAY<=T-2*DAY)&np.isfinite(y)&F
        if te.any() and tr.sum()>2000: mu,sd=Z[tr].mean(0),Z[tr].std(0)+1e-9; out[te]=LR(C=.01,max_iter=300).fit((Z[tr]-mu)/sd,y[tr]).predict_proba((Z[te]-mu)/sd)[:,1]
    return out

for h in (1,3): X[f"wf{h}"]=forecast(X,h,st,alpha=A)
X["hr"]=(X.t%DAY//H); X["h8"]=(X.hr==8)*1.; X["h16"]=(X.hr==16)*1.; K=["h8","h16"]; Y={s:barrier(W,X,s,.01125,8) for s in(1,-1)}
S={"known":BASE+["lv6h","lv7"]+K,"known + WEATHER":BASE+["lv6h","lv7","wf1","wf3"]+K,"WEATHER only":["stop","wf1"]+K}
P={n:{s:lin(X,c,Y[s][0],s2) for s in(1,-1)} for n,c in S.items()}; o=np.all([np.isfinite(Y[s][0])&np.isfinite(P[n][s]) for n in S for s in(1,-1)],0)
for n in S: print(f"{n:18s} long {ll(Y[1][0],P[n][1])[o].mean():.5f} short {ll(Y[-1][0],P[n][-1])[o].mean():.5f}")
g=np.mean([(ll(Y[s][0],P["known"][s])-ll(Y[s][0],P["known + WEATHER"][s]))[o] for s in(1,-1)],0); print("gain",[round(float(q),6) for q in boot(X.t[o],g)])
q=pd.qcut(X.wf1[o],6,labels=False); q2_=pd.qcut(X.l_cs24[o],6,labels=False)
for nm,z in (("forecast",q),("last 24 h",q2_)): print(nm,"calm -> wild: wins",[round(np.mean([Y[s][0][o][z==i].mean() for s in(1,-1)]),3) for i in range(6)],"avg ret %",[round(100*np.mean([Y[s][1][o][z==i].mean() for s in(1,-1)]),3) for i in range(6)])
