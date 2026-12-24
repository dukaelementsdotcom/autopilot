"""WHY does the Conductor lose? 2024 only (walk-forward calls, none of them seen in training). Pool = the 3% strongest calls, a coin at most once per 8 h, no limit on open trades (more cases); the real account's trades (1%, 3 open) shown beside it"""
from cond_wf import *
z=np.load("/home/claude/inv/cond_ex.npz"); Y,e,j,nm=z["Y"],z["e"],z["j"],[str(x) for x in z["nm"]]; w=np.load("/home/claude/inv/cond_wf24.npz"); p,Lo,Sh,H_=w["p"],w["Lo"],w["Sh"],(w["hl"],w["hs"]); X=data(idx(2025,1,1)); chk=e>=idx(2024,1,1); P_=np.where(chk,p,np.nan)
pos={(a,b):i for i,(a,b) in enumerate(zip(e,j))}
def pool(pc,mx): t=trade(P_,bar(p,e,pc),e,j,Lo,Sh,H_,mx); return t,np.array([pos[(int(a),int(b))] for a,b in t[:,:2]])
T1,I1=pool(1,3); T3,I3=pool(3,999); f=lambda n:Y[:,nm.index(n)]
print("real trades",len(T1),"| pool",len(T3),"net",round(100*T3[:,3].mean(),3),"on",len(np.unique(T3[:,0]//288)),"days")
# the ten worst days of the real trades
d=(T1[:,0]//288).astype(int); c=X["c"]; b=X["names"].index("BTCUSDT"); S={k:T1[d==k] for k in np.unique(d)}
print("worst days: date, trades, longs, sum %, Bitcoin that day %, widest swing %")
for k in sorted(S,key=lambda k:S[k][:,3].sum())[:12]: t=S[k]; a=k*288; print("  ",time.strftime("%a %Y-%m-%d",time.gmtime(T0+a*300)),len(t),int((t[:,2]>0).sum()),round(100*t[:,3].sum(),1),round(100*(c[a+287,b]/c[a,b]-1),1),round(100*(X["h"][a:a+288,b].max()/X["l"][a:a+288,b].min()-1),1))
print("best 12 days carry",round(100*sum(sorted((v[:,3].sum() for v in S.values()),reverse=True)[:12])),"% of",round(100*T1[:,3].sum()),"% in total; losing days",sum(v[:,3].sum()<0 for v in S.values()),"of",len(S))
# path: did losers ever go our way? how fast did they fail?
def path(t):
    out=[]
    for e_,j_,s,r,h in t:
        e_,j_,h=int(e_),int(j_),int(h); q=X["o"][e_,j_]; hi=X["h"][e_:e_+h,j_]/q-1; lo=X["l"][e_:e_+h,j_]/q-1; mf=(np.nanmax(hi) if s>0 else -np.nanmin(lo)); x=lambda n:s*(c[min(e_+n-1,len(c)-1),j_]/q-1); out.append((mf,x(3),x(6),x(12),h))
    return np.array(out)
M=path(T3); L=T3[:,3]<0
for lab,q in(("losers",L),("winners",~L)): print(lab,int(q.sum()),"best point % median",round(100*np.median(M[q,0]),2),"| after 15 min",round(100*np.median(M[q,1]),2),"30 min",round(100*np.median(M[q,2]),2),"60 min",round(100*np.median(M[q,3]),2),"| held h",round(M[q,4].mean()/12,1))
# what was different at entry: signed readings, thirds
s=T3[:,2]; wk=T3[:,0].astype(int); sg={"trend 24h of the market, our way":s*f("mkt_24h")[I3],"trend 4h of the market, our way":s*f("mkt_4h")[I3],"coin 1h, our way":s*f("ret_1h")[I3],"coin 24h, our way":s*f("ret_24h")[I3],"own move 4h, our way":s*f("own_4h")[I3],"stretched in session, our way":s*f("breath")[I3],"buyers 1h, our way":s*(f("buy_1h")[I3]-.5),"door/losers, our way":s*f("lose")[I3],
 "market wildness":f("mvolup")[I3],"coin wildness":f("volup")[I3],"narrow door":f("narrow")[I3],"positions 4h (market)":f("moi_4h")[I3],"busy":f("busy")[I3],"hour of day":f("tod")[I3],"since extreme":f("since")[I3],"strength of the call":np.abs(p[I3]),"calls in the same half hour":np.array([((T3[:,0]==x)).sum() for x in T3[:,0]]),"share going the same way":np.array([(s[T3[:,0]==x]==y).mean() for x,y in zip(T3[:,0],s)])}
print("reading at entry: net % (won %) in the low, middle, high third | t of high-low by week")
for k,v in sg.items():
    a,b_=np.nanpercentile(v,(33.3,66.7)); G=[v<=a,(v>a)&(v<=b_),v>b_]; R=[T3[q,3] for q in G]
    if min(len(x) for x in R)<50: print("  ",k,"too even"); continue
    u=np.unique(wk//2016); df=np.array([ (T3[G[2]&(wk//2016==x),3].sum()-T3[G[0]&(wk//2016==x),3].sum()) for x in u]); print(f"   {k:34s}"," ".join(f"{100*x.mean():+.2f} ({100*(x>0).mean():.0f})" for x in R),f"| t {df.mean()/df.std(ddof=1)*len(df)**.5:+.1f}")
print("long",round(100*T3[s>0,3].mean(),2),"short",round(100*T3[s<0,3].mean(),2)); dw=((T3[:,0]//288+3)%7).astype(int); print("weekday Mon..Sun",[round(100*T3[dw==k,3].mean(),2) for k in range(7)]); hr=(T3[:,0]%288).astype(int); print("session",[(n,round(100*T3[(hr>=a)&(hr<b2),3].mean(),2),int(((hr>=a)&(hr<b2)).sum())) for n,a,b2 in(("ASIA",0,84),("LONDON",84,156),("NEW YORK",156,252),("LATE",252,288))])
