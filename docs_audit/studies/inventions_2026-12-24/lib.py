"""shared code of the six inventions. Data folder = first argument (one .npz per coin from download.py)."""
import numpy as np, os, sys, time, calendar
T0=calendar.timegm((2020,10,1,0,0,0)); T1=calendar.timegm((2026,12,1,0,0,0)); H=3600; D=24
F=("o","h","l","c","v","tb","n")
def day(y,m,d=1): return (calendar.timegm((y,m,d,0,0,0))-T0)//86400
def load(folder, names, upto=None):
    """{field: [hour, coin]} float32 + fund [hour, coin] (paid at that hour) ; upto = last hour index (exclusive): later data is never even loaded"""
    N=(T1-T0)//H if upto is None else upto; X={f:np.full((N,len(names)),np.nan,"float32") for f in F}; X["fund"]=np.zeros((N,len(names)),"float32")
    for j,s in enumerate(names):
        z=np.load(f"{folder}/{s}.npz"); k=z["k"]
        if len(k):
            i=((k[:,0]-T0)//H).astype(int); ok=(i>=0)&(i<N)
            for a,f in enumerate(F): X[f][i[ok],j]=k[ok,a+1]
        g=z["f"]
        if len(g):
            i=np.round((g[:,0]-T0)/H).astype(int); ok=(i>=0)&(i<N); np.add.at(X["fund"],(i[ok],np.full(ok.sum(),j)),g[ok,1])
    return X
def ok_days(X):
    """[day, coin]: may the coin be traded at 00:00 of that day (finished hours only)"""
    nd=len(X["c"])//D; v=X["v"][:nd*D].reshape(nd,D,-1); dv=np.nansum(v,1); have=np.isfinite(X["c"][:nd*D]).reshape(nd,D,-1).sum(1); age=np.cumsum(have,0)
    out=np.zeros_like(dv,bool)
    for d in range(8,nd): out[d]=(np.median(dv[d-7:d],0)>=5e6)&(have[d-7:d].sum(0)>=166)&(age[d-1]>=14*D)
    return out
def rank_book(score, live, q=.1, minn=20):
    """equal-money book: long the best q, short the worst q; [day, coin] weights, each side sums to 0.5"""
    W=np.zeros(score.shape)
    for d in range(len(score)):
        i=np.flatnonzero(live[d]&np.isfinite(score[d]))
        if len(i)<minn: continue
        k=max(3,int(round(q*len(i)))); o=i[np.argsort(score[d,i],kind="stable")]
        W[d,o[-k:]]=.5/k; W[d,o[:k]]=-.5/k
    return W
def hold(W,n):
    """held n days = the average of the last n daily books"""
    if n==1: return W
    c=np.cumsum(np.vstack([np.zeros((1,W.shape[1])),W]),0); return np.array([(c[d+1]-c[max(0,d+1-n)])/n for d in range(len(W))])
def run(W,X,cost=.00125,lag=1):
    """daily net result per dollar of positions (gross 1). Book of day d is filled at the OPEN of hour d*24+lag and kept to the same hour next day.
    A coin that stops trading is closed at its last price."""
    nd=len(W); O=X["o"]; C=X["c"]; r=np.zeros(nd); g=np.zeros(nd); fu=np.zeros(nd); to=np.zeros(nd); prev=np.zeros(W.shape[1])
    for d in range(nd-1):
        w=W[d]; a=d*D+lag; b=a+D
        if b>=len(O): break
        i=np.flatnonzero((w!=0)|(prev!=0)); p0=O[a,i]; p1=O[b,i]
        bad=~np.isfinite(p1)
        for q in np.flatnonzero(bad):
            s=C[a:b,i[q]]; s=s[np.isfinite(s)]; p1[q]=s[-1] if len(s) else p0[q]
        x=np.where(np.isfinite(p0),p1/p0-1,0.); wi=np.where(np.isfinite(p0),w[i],0.)
        turn=np.abs(wi-prev[i]).sum(); g[d]=(wi*x).sum(); fu[d]=-(wi*np.nansum(X["fund"][a+1:b+1,i],0)).sum(); to[d]=turn; r[d]=g[d]+fu[d]-turn*cost
        prev=np.zeros(W.shape[1]); prev[i]=wi*(1+x)
    return {"net":r,"gross":g,"fund":fu,"turn":to}
def stat(P,a,b):
    """weekly t, yearly return per dollar of positions, Sharpe, deepest fall"""
    r=P["net"][a:b]; n=len(r)//7*7; w=r[:n].reshape(-1,7).sum(1); t=w.mean()/(w.std(ddof=1)/len(w)**.5) if w.std()>0 else 0
    e=np.cumsum(r); return dict(t=round(float(t),2),yr=round(float(r.mean()*365*100),1),sh=round(float(r.mean()/(r.std()+1e-12)*365**.5),2),gross=round(float(P["gross"][a:b].mean()*365*100),1),fund=round(float(P["fund"][a:b].mean()*365*100),1),turn=round(float(P["turn"][a:b].mean()),2),fall=round(float((np.maximum.accumulate(e)-e).max()*100),1))
