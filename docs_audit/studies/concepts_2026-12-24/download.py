"""5-minute bars, positioning (metrics) and order-book depth of the coins Volvox trades; one .npz per coin on a 5-minute grid from 2022-12-01"""
import io,os,sys,time,zipfile,calendar,numpy as np,polars as pl,concurrent.futures as cf; from dl import get,ls,rows,B
sys.path.insert(0,"/home/claude/autopilot"); from rm import config as C
T0=calendar.timegm((2022,12,1,0,0,0)); T1=calendar.timegm((2026,12,24,0,0,0)); N=(T1-T0)//300; DAYS=[time.strftime("%Y-%m-%d",time.gmtime(T0+86400*i)) for i in range((T1-T0)//86400)]
S=[c+"USDT" for c in C.COINS if c not in("LUNA","FTT","SRM")]
def rd(b): z=zipfile.ZipFile(io.BytesIO(b)); return z.read(z.namelist()[0])
def bars(s):
    f=f"k5/{s}.npy"
    if os.path.exists(f): return
    X=np.full((N,7),np.nan,"float32")
    for k in [k for k in ls(f"data/futures/um/monthly/klines/{s}/5m/",False) if k.endswith(".zip") and k[-11:-4]>="2022-12"]+[f"data/futures/um/daily/klines/{s}/5m/{s}-5m-{d}.zip" for d in DAYS if d>="2026-12"]:
        b=get(B+k)
        if b:
            for r in rows(b):
                t=int(r[0])//1000 if len(r[0])<15 else int(r[0])//10**6; i=(t-T0)//300
                if 0<=i<N: X[i]=[float(r[j]) for j in(1,2,3,4,7,10,8)]
    np.save(f,X)
def metrics(s):
    f=f"me/{s}.npy"
    if os.path.exists(f): return
    X=np.full((N,5),np.nan,"float32")
    def one(d): return get(B+f"data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip")
    with cf.ThreadPoolExecutor(24) as ex:
        for b in ex.map(one,DAYS):
            if not b: continue
            for l in rd(b).decode().splitlines()[1:]:
                r=l.replace('"','').split(","); 
                try: i=(calendar.timegm(time.strptime(r[0],"%Y-%m-%d %H:%M:%S"))-T0)//300; 
                except ValueError: continue
                if 0<=i<N: X[i]=[float(v) if v not in("","\\N") else np.nan for v in(r[2],r[4],r[5],r[6],r[7])]
    np.save(f,X)
def book_day(s,k,d):
    b=get(B+f"data/futures/um/daily/bookDepth/{s}/{s}-bookDepth-{d}.zip")
    if not b: return k,None
    q=pl.read_csv(rd(b),schema_overrides={"timestamp":pl.String,"percentage":pl.Float64,"depth":pl.Float64,"notional":pl.Float64},ignore_errors=True)
    ts=q["timestamp"].str.slice(11,8); m=(ts.str.slice(0,2).cast(pl.Int32)*60+ts.str.slice(3,2).cast(pl.Int32)).to_numpy()//5; p=q["percentage"].to_numpy(); v=q["depth"].to_numpy(); X=np.full((288,10),np.nan,"float32")
    for j,w in enumerate((-5,-4,-3,-2,-1,1,2,3,4,5)): z=np.abs(p-w)<.01; X[m[z],j]=v[z]          # the last snapshot of each 5 minutes stays
    return k,X
def book(s):
    f=f"bd/{s}.npy"
    if os.path.exists(f): return
    X=np.full((N,10),np.nan,"float32"); first=DAYS.index("2023-01-01")
    with cf.ThreadPoolExecutor(20) as ex:
        for k,x in ex.map(lambda a:book_day(s,*a),[(i,d) for i,d in enumerate(DAYS) if i>=first]):
            if x is not None: X[k*288:k*288+288]=x
    np.save(f,X)
if __name__=="__main__":
    w=sys.argv[1]; fn={"k5":bars,"me":metrics,"bd":book}[w]; L=S[int(sys.argv[2])::int(sys.argv[3])]
    with cf.ThreadPoolExecutor(12 if w=="k5" else 2 if w=="me" else 1) as ex:
        for s,x in zip(L,ex.map(lambda s:(fn(s),time.time())[1],L)): print(w,s,time.strftime("%H:%M:%S",time.gmtime(x)),flush=True)
    print("DONE",w,flush=True)
