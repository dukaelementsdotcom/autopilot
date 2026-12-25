"""trying to break it: Binance 1-minute bars, real funding, late entry, bad fills. All openings that passed the liquidity rule (before 2025 and after)"""
from door_explore import *; import requests,io,zipfile,datetime as dt; from concurrent.futures import ThreadPoolExecutor
D="/home/claude/kr/m1/"; os.makedirs(D,exist_ok=True); S=requests.Session(); CUT=ts("2025-01-01")
def day(sym,d):
    f=f"{D}{sym}_{d}.npy"
    if os.path.exists(f): return np.load(f)
    import time as _t
    for k in range(6):
        try: r=S.get(f"https://data.binance.vision/data/futures/um/daily/klines/{sym}/1m/{sym}-1m-{d}.zip",timeout=60); break
        except Exception: _t.sleep(1+2*k)
    a=np.zeros((0,6))
    if r.ok:
        z=zipfile.ZipFile(io.BytesIO(r.content)); L=z.read(z.namelist()[0]).decode().split("\n"); a=np.array([[float(x) for x in l.split(",")[:5]]+[float(l.split(",")[7])] for l in L if l[:1].isdigit()]); a[:,0]//=1000
    elif r.status_code!=404: raise IOError(r.status_code)
    import threading; g=f"{f}.{threading.get_ident()}.npy"; np.save(g,a); os.replace(g,f); return a
def events():
    E=[e for e in EV if ts("2021-06-01")<=e[0]<ts("2026-12-01") and usable(e[0],e[1])]; return sorted(E)
def bars(t,j):
    s=str(X["names"][j])+"USDT"; d0=dt.datetime.fromtimestamp(t-7200,dt.timezone.utc).date(); return np.vstack([day(s,(d0+dt.timedelta(k)).isoformat()) for k in range(3)])
def funding(j):
    f=np.load(f"{F}/z/{X['names'][j]}USDT.npz")["f"]; return f
def short(b,f,t0,tp,sl,hz,slip=.0):
    """short at the open of the first minute at or after t0; stop first; taker 0.05% in, limit 0.02% on target, taker on stop/time; slip on entry, stop and time exits; funding as really charged (shorts pay when negative)"""
    i=np.searchsorted(b[:,0],t0)
    if i>=len(b)-60 or b[i,0]-t0>300: return None
    p=b[i,1]*(1-slip); e=b[i,0]+hz*3600; k=i; r=None
    while k<len(b) and b[k,0]<e:
        if b[k,2]>=p*(1+sl): r=-sl-slip-max(b[k,1]/(p*(1+sl))-1,0)-.001; how="stop"; break
        if b[k,3]<=p*(1-tp): r=tp-.0007; how="target"; break
        k+=1
    if r is None: k=min(k,len(b)-1); r=1-b[k,1]/p-slip-.001; how="time"
    q=(f[:,0]>b[i,0])&(f[:,0]<=b[k,0]); fu=f[q,1].sum(); return r+fu,fu,(b[k,0]-b[i,0])/3600,how,p
if __name__=="__main__":
    E=events()
    with ThreadPoolExecutor(12) as X_: B=list(X_.map(lambda e:bars(e[0],e[1]),E))
    FU={j:funding(j) for j in {e[1] for e in E}}
    def table(tag,start,ex,slip,where,skipdup=False):
        R=[]; last={}
        for e,b in zip(E,B):
            t,j,x,c=e
            if x not in where or len(b)<100: continue
            if skipdup and t-last.get(j,-1e12)<=48*3600: continue
            last[j]=t; s=short(b,FU[j],start(t),*ex,slip)
            if s: R.append((t,j,c,x,*s[:4]))
        d=pd.DataFrame(R,columns=["t","j","c","x","r","fund","h","how"]); 
        for nm_,q in(("old",d.t<CUT),("new",d.t>=CUT)): z=d[q]; w=z.groupby(z.t//604800).r.sum(); print(f"{tag:44s} {nm_} n {len(z):3d} won {100*(z.r>0).mean():.0f}% net {100*z.r.mean():+.2f}% (funding {100*z.fund.mean():+.2f}) t {w.mean()/w.std(ddof=1)*len(w)**.5:+.2f}")
        return d
    full=lambda t:(t//3600+1)*3600; U=("upbit",); Bt=("bithumb",)
    for tag,st in(("frozen: next full hour",full),("next full hour + 5 min",lambda t:full(t)+300),("next full hour + 15 min",lambda t:full(t)+900),("1 min after the door",lambda t:t+60),("5 min after",lambda t:t+300),("10 min after",lambda t:t+600),("20 min after",lambda t:t+1200),("30 min after",lambda t:t+1800),("2 h after",lambda t:t+7200),("4 h after",lambda t:t+14400)): d=table("UPBIT 10/8/24, "+tag,st,(.10,.08,24),.001,U)
    for sl in(.003,.01): table(f"UPBIT 10/8/24, frozen, slippage {100*sl:g}% each side",full,(.10,.08,24),sl,U)
    for ex in((.03,.03,12),(.05,.05,12),(.10,.045,24),(.05,.045,12),(.15,.08,24)): table(f"UPBIT {100*ex[0]:g}/{100*ex[1]:g}/{ex[2]}, frozen entry",full,ex,.001,U)
    for ex in((.05,.05,12),(.10,.08,24)): table(f"BITHUMB {100*ex[0]:g}/{100*ex[1]:g}/{ex[2]}, frozen entry",full,ex,.001,Bt)
    table("ALL 5/5/12, no second opening in 48 h",full,(.05,.05,12),.001,U+Bt,True)
    d=table("UPBIT 10/8/24 frozen",full,(.10,.08,24),.001,U); print(d[d.t>=CUT].how.value_counts().to_dict()); print(d[d.t>=CUT].assign(day=pd.to_datetime(d.t,unit="s").dt.strftime("%y-%m-%d %H:%M"),r=(100*d.r).round(1),f=(100*d.fund).round(2),h=d.h.round(1))[["day","c","r","f","h","how"]].to_string(index=False))
