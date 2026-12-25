"""every trade of the frozen form on 1-minute prices, entered 5 (and 20) minutes after the hour; the ten coins of the shield on their own minutes; real tolls"""
import sys; sys.path[:0]=["../outside_2026-12-25"]; from shield import *; import door_minutes as DM, datetime as dt, pickle; from concurrent.futures import ThreadPoolExecutor
def days(t,n): d0=dt.datetime.fromtimestamp(t,dt.timezone.utc).date(); return [(d0+dt.timedelta(k)).isoformat() for k in range(n)]
_T={}
def tenday(d):
    """open of every minute of the ten coins of one day, 1440 x 10"""
    if d not in _T:
        M=np.full((1440,10),np.nan); d0=int(pd.Timestamp(d).timestamp())
        for k,s in enumerate(BIG):
            z=DM.day(s+"USDT",d)
            if len(z): i=((z[:,0]-d0)//60).astype(int); q=(i>=0)&(i<1440); M[i[q],k]=z[q,1]
        _T[d]=M
    return _T[d]
def one(x,late,A,names):
    t,j,s=x[:3]; t0=(t+1)*H+T0+late; e=next(e for (ss,e) in [ACTS[x[6]]]); tp,sl,hz=EXS[e]; ds=days(t0,4 if hz==48 else 3); b=np.vstack([DM.day(names[j]+"USDT",d) for d in ds]); i=np.searchsorted(b[:,0],t0)
    if i>=len(b)-60 or b[i,0]-t0>300: return None
    p=b[i,1]; end=(t+1)*H+T0+hz*3600; r=None; m=i
    while m<len(b)-1 and b[m,0]<end:
        o,h,l=b[m,1:4]
        if (s>0 and l<=p*(1-sl)) or (s<0 and h>=p*(1+sl)): q=min(o,p*(1-sl)) if s>0 else max(o,p*(1+sl)); r=s*(q/p-1); break          # a jump through the stop is filled at the jump
        if (s>0 and h>=p*(1+tp)*1.0002) or (s<0 and l<=p*(1-tp)*.9998): r=tp; break
        m+=1
    if r is None: r=s*(b[m,1]/p-1)
    T1=b[m,0]; f=DM.funding(j); g=-s*f[(f[:,0]>b[i,0])&(f[:,0]<=T1),1].sum(); M=np.vstack([tenday(d) for d in ds]); z0=int(pd.Timestamp(ds[0]).timestamp()); u,v=M[int((b[i,0]-z0)//60)],M[min(int((T1-z0)//60),len(M)-1)]; ft=0.
    for bb in BIG: ff=FT[bb]; ft+=ff[(ff[:,0]>b[i,0])&(ff[:,0]<=T1),1].sum()/10
    return r+g-.0025, -s*(np.nanmean(v/u)-1)+s*ft-.001
if __name__=="__main__":
    D=deep(); P=np.load("/home/claude/op/d26_ten.npy"); a,b="2025-01-01","2026-12-01"; R=pick(D,P,"ten",.01,a,b,8,range(6),4); names=[str(x) for x in load()["names"]]; full=names
    key={(int(i),int(j)):n for n,(i,j) in enumerate(zip(D.i,D.j))}; R=[(*x,int(np.nanargmax(P[key[(int(x[0]),int(x[1]))]]))) for x in R]; FT={s:DM.funding(names.index(s)) for s in BIG}
    J=sorted({(names[x[1]]+"USDT",d) for x in R for d in days((x[0]+1)*H+T0,4)}|{(s+"USDT",d) for x in R for d in days((x[0]+1)*H+T0,4) for s in BIG}); print(len(J),"day files",flush=True)
    def dl(q):
        try: DM.day(*q); return 0
        except Exception as e: return 1
    with ThreadPoolExecutor(24) as pool: print("failed",sum(pool.map(dl,J)),flush=True)
    for late in(300,1200):
        Z=[(x,one(x,late,None,names)) for x in R]; Z=[(x,z) for x,z in Z if z]; r=np.array([sum(z) for _,z in Z]); y=np.array([x[4] for x,_ in Z]); t=np.array([x[0] for x,_ in Z])*H+T0; s=np.array([x[2] for x,_ in Z]); m,tt=tw(r,t); yy=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([yy.year,(yy.month-1)//6]).mean()
        print(f"{late//60} minutes late: n {len(r)} minutes {m:+.2f}% (t {tt:+.1f}) | hourly study {100*y.mean():+.2f}% | correlation {np.corrcoef(r,y)[0,1]:.3f} | halves {[float(round(100*v,1)) for v in hy]} long {100*r[s>0].mean():+.2f} short {100*r[s<0].mean():+.2f} | coin leg {100*np.mean([z[0] for _,z in Z]):+.2f} shield {100*np.mean([z[1] for _,z in Z]):+.2f}",flush=True); pickle.dump(Z,open(f"/home/claude/op/min_{late}.pkl","wb"))
