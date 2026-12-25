"""shielded Sheriff (minute prices) with every BIRTH and SEOUL'S DOOR. Is the shield good for the births too? decided before 2025"""
import sys; sys.path[:0]=["../outside_2026-12-25","../night2_2026-12-25"]; from shield import *; import birth as BB, door_minutes as DM, pickle
X=load(); A=fund_panel(X); G=shields(X,A)["ten"]
def births(a,b,sh):
    R=[]
    for x in BB.born():
        if x[4] or len(x[2])<=30 or not ts(a)<=x[0]<ts(b)-4*86400: continue
        s=BB.short(x[2],x[3],24,.15,.05,72)
        if not s: continue
        i=int(x[0]//H*H+24*H-T0)//H-1; e=i+s[1]; g=(np.exp(G[min(e,N-1)]-G[i])-1)-.001 if sh else 0; R.append(((i+1)*H+T0,s[0]+g,s[1],-1))
    return R
def doors(a,b,sh):
    R=[];last={}
    for t,j,x,c in DM.events():
        if t-last.get(j,-1e12)<=48*3600: continue
        last[j]=t
        if not ts(a)<=t<ts(b): continue
        B=DM.bars(t,j); s=DM.short(B,DM.funding(j),(t//3600+1)*3600,.05,.05,12,.001) if len(B)>100 else None
        if s: i=int((t//3600+1)*3600-T0)//H-1; e=i+max(1,int(np.ceil(s[2]))); R.append(((i+1)*H+T0,s[0]+((np.exp(G[e]-G[i])-1)-.001 if sh else 0),s[2],-1))
    return R
def out(tag,L,a,b):
    r=np.array([x[1] for x in L]); t=np.array([x[0] for x in L]).astype(np.int64); m,tt=tw(r,t); nd=(ts(b)-ts(a))/86400; y=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([y.year,(y.month-1)//6]).mean(); print(f"{tag:44s} n {len(r):4d} {7*len(r)/nd:4.1f}/wk on {7*len(np.unique(t//86400))/nd:.1f} days won {100*(r>0).mean():.0f}% {m:+.2f}% sd {100*r.std():.1f} t {tt:+.1f} halves {[float(round(100*v,1)) for v in hy]}",flush=True)
if __name__=="__main__":
    a,b="2022-01-01","2025-01-01"
    for sh in(0,1): out(f"before 2025 births, shield {sh}",births(a,b,sh),a,b); out(f"before 2025 doors, shield {sh}",doors(a,b,sh),a,b)
    a,b="2025-01-01","2026-12-01"
    for sh in(0,1): out(f"2025-26 births, shield {sh}",births(a,b,sh),a,b); out(f"2025-26 doors, shield {sh}",doors(a,b,sh),a,b)
    for late in(300,1200):
        Z=pickle.load(open(f"/home/claude/op/min_{late}.pkl","rb")); S=[((x[0]+1)*H+T0,sum(z),24,x[2],x[5]) for x,z in Z]
        for bar in(.01,.0125,.015): Q=[q for q in S if q[4]>=bar]; out(f"Sheriff minutes {late//60} late, bar {100*bar:g}%",Q,a,b); out("   + births + doors, all shielded",Q+births(a,b,1)+doors(a,b,1),a,b)
