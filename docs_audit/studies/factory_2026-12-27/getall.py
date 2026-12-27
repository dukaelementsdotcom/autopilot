"""hourly position records of every live coin-day (Binance archive): [hour end, open positions in coins, in $, top accounts, top positions, all accounts, takers of the hour]; what was known 5 minutes before the full hour"""
import sys,os; HERE=os.getcwd(); sys.path[:0]=["../onepercent_2026-12-25","../outside_2026-12-25"]; os.chdir("../onepercent_2026-12-25"); from movers import *; os.chdir(HERE); import requests,io,zipfile,datetime as dt,time,threading; from concurrent.futures import ThreadPoolExecutor
OUT="/home/claude/op/hp/"; ME="/home/claude/op/me/"; L=threading.local(); a0,b0=sys.argv[1:3]; X=load(); n=[str(x) for x in X["names"]]
v=X["v"]; dv=pd.DataFrame(np.nan_to_num(v)).rolling(24,min_periods=1).sum().values[23::24]>=1e7; dv=dv|np.roll(dv,-1,0)|np.roll(dv,-2,0)|np.roll(dv,1,0)
day=lambda k:(dt.date(2021,1,1)+dt.timedelta(int(k))).isoformat(); ka,kb=[(dt.date.fromisoformat(s)-dt.date(2021,1,1)).days for s in(a0,b0)]
def one(s,d):
    f=f"{ME}{s}_{d}.npy"
    if os.path.exists(f): a=np.load(f)
    else:
        S=getattr(L,"s",None) or requests.Session(); L.s=S; r=None
        for k in range(5):
            try: r=S.get(f"https://data.binance.vision/data/futures/um/daily/metrics/{s}USDT/{s}USDT-metrics-{d}.zip",timeout=40); break
            except Exception: time.sleep(1+2*k)
        if r is None or not r.ok: return None
        z=zipfile.ZipFile(io.BytesIO(r.content)); g=lambda x:float(x) if x not in("",'""') else np.nan
        a=np.array([[pd.Timestamp(q[0]).timestamp()]+[g(x) for x in q[2:8]] for q in (l.strip().split(",") for l in z.read(z.namelist()[0]).decode().split("\n")[1:]) if len(q)>=8]).reshape(-1,7)
    if not len(a): return None
    a=a[np.argsort(a[:,0])]; h0=int(pd.Timestamp(d).timestamp()); R=[]
    for h in range(1,25):
        t=h0+h*H; q=a[(a[:,0]>t-H-300)&(a[:,0]<=t-300)]
        if len(q): R.append([t,*q[-1,1:6],np.nanmean(np.log(np.clip(q[:,6],.05,20)))])
    return np.array(R)
if __name__=="__main__":
    t0=time.time(); tot=0
    for j,s in enumerate(n):
        f=f"{OUT}{s}_{a0}.npy"
        if os.path.exists(f): continue
        D=[day(k) for k in range(ka,min(kb,len(dv))) if dv[k,j]]
        if not D: continue
        with ThreadPoolExecutor(40) as ex: R=[r for r in ex.map(lambda d:one(s,d),D) if r is not None and len(r)]
        np.save(f,np.vstack(R) if R else np.zeros((0,7))); tot+=len(D)
        if j%10==0: print(j,s,tot,round(time.time()-t0),"s",flush=True)
    print("DONE",tot,flush=True)
