from movers import *; import requests,io,zipfile,datetime as dt,time,threading; from concurrent.futures import ThreadPoolExecutor
D="/home/claude/op/me/"; L=threading.local()
def one(a):
    s,d=a; f=f"{D}{s}_{d}.npy"
    if os.path.exists(f): return 0
    S=getattr(L,"s",None) or requests.Session(); L.s=S
    for k in range(6):
        try: r=S.get(f"https://data.binance.vision/data/futures/um/daily/metrics/{s}USDT/{s}USDT-metrics-{d}.zip",timeout=40); break
        except Exception: time.sleep(1+2*k)
    else: return 1
    a=np.zeros((0,7),"float64")
    if r.ok:
        z=zipfile.ZipFile(io.BytesIO(r.content)); rows=z.read(z.namelist()[0]).decode().split("\n")[1:]; g=lambda x:float(x) if x not in("",'""') else np.nan
        a=np.array([[pd.Timestamp(q[0]).timestamp()]+[g(x) for x in q[2:8]] for q in (l.strip().split(",") for l in rows) if len(q)>=8]).reshape(-1,7)
    elif r.status_code!=404: return 1
    g=f"{f}.{threading.get_ident()}.npy"; np.save(g,a); os.replace(g,f); return 0
if __name__=="__main__":
    X=load(); n=[str(x) for x in X["names"]]; J=set()
    for i,j,s,m in events(X):
        t=(i+1)*H+T0
        if t>=ts("2022-01-01"):
            for b in(0,86400): J.add((n[j],dt.datetime.fromtimestamp(t-b-60,dt.timezone.utc).strftime("%Y-%m-%d")))
    J=sorted(J,key=lambda a:a[1]); print(len(J),flush=True)
    with ThreadPoolExecutor(32) as p: e=sum(p.map(one,J))
    print("failed",e)
