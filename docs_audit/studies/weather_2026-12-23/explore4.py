from lib import *
from sklearn.linear_model import LogisticRegression as LR
W,v=load(CUT); X=q2(rel(table(W,v,every=12)),W); st=1609459200; s2=st+365*DAY; f=touch_table()
for h in (1,3): X[f"wf{h}"]=forecast(X,h,st,alpha=A)
stop=np.clip(1.25*X.dvol24.to_numpy(),.015,.04); X["wf2"]=.5*np.log((np.exp(2*X.wf1)+np.exp(2*X.wf3))/2)
for n,s in {"T_day":X.lv1,"T_week":X.lv7,"T_mix":(X.lv1+X.lv7+X.lv30)/3,"T_weather":X.wf2}.items(): ok=np.isfinite(s.to_numpy())&np.isfinite(stop); q=np.full(len(X),np.nan); q[ok]=lg(f(stop[ok],s.to_numpy()[ok])); X[n]=q
def lin(X,cols,y,start,step=91):
    t=X.t.values; Z=X[cols].to_numpy(float); out=np.full(len(X),np.nan); F=np.isfinite(Z).all(1)
    for T in range(start,int(t.max())+1,step*DAY):
        te=(t>=T)&(t<T+step*DAY)&F; tr=(t+2*DAY<=T-2*DAY)&np.isfinite(y)&F
        if te.any() and tr.sum()>2000: mu,sd=Z[tr].mean(0),Z[tr].std(0)+1e-9; out[te]=LR(C=.01,max_iter=300).fit((Z[tr]-mu)/sd,y[tr]).predict_proba((Z[te]-mu)/sd)[:,1]
    return out
S={"no volatility at all":["one"],"stop only":["stop"],"touch chance, last day":["T_day"],"touch chance, last week":["T_week"],"touch chance, day+week+month":["T_mix"],"touch chance, WEATHER":["T_weather"],"all known (linear)":BASE+["T_mix"],"all known + WEATHER":BASE+["T_mix","T_weather"]}; X["one"]=0.
P={}; Y={s:barrier(W,X,s) for s in(1,-1)}
for n,c in S.items(): P[n]={s:lin(X,c,Y[s][0],s2) for s in(1,-1)}
ok={s:np.isfinite(Y[s][0])&np.all([np.isfinite(P[n][s]) for n in S],0) for s in(1,-1)}
for n in S: print(f"{n:30s} long {ll(Y[1][0],P[n][1])[ok[1]].mean():.5f}  short {ll(Y[-1][0],P[n][-1])[ok[-1]].mean():.5f}  both {np.mean([ll(Y[s][0],P[n][s])[ok[s]].mean() for s in(1,-1)]):.5f}")
o=ok[1]&ok[-1]; g=np.mean([(ll(Y[s][0],P["all known (linear)"][s])-ll(Y[s][0],P["all known + WEATHER"][s]))[o] for s in(1,-1)],0); print("gain of weather on top of all known, both sides:",[round(float(q),6) for q in boot(X.t[o],g)])
# symmetric outcome: does the weather know when BOTH sides lose (nothing reaches +2%, or whipsaw)?
b=np.nansum([Y[1][0],Y[-1][0]],0)[o]; q=pd.qcut((X.wf2-X.lv7)[o],5,labels=False); print("sides that reach +2% first, by forecast change:",[(int((q==i).sum()),round(b[q==i].mean(),3)) for i in range(5)]); q=pd.qcut(X.wf2[o],8,labels=False); print("by forecast level:",[(round(float(np.exp(X.wf2[o][q==i]).mean()*np.sqrt(24)*100),1),round(b[q==i].mean(),3),round(100*np.mean([Y[s][1][o][q==i].mean() for s in(1,-1)]),2)) for i in range(8)])
