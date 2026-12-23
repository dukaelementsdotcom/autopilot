"""TOLL GATE on 1-minute prices: average path around the gate and results by entry delay. usage: toll_minutes.py <data> <minute folder> <from y m> <to y m>"""
import sys,os,io,zipfile,time,urllib.request,concurrent.futures as cf; from lib import *; from signals import *
Z,MF=sys.argv[1:3]; y0,m0,y1,m1=map(int,sys.argv[3:7]); os.makedirs(MF,exist_ok=True); lo,hi=day(y0,m0),day(y1,m1); TH=.003
def get(u):
    for k in range(5):
        try: return urllib.request.urlopen(u,timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(1+k)
        except Exception: time.sleep(1+k)
    return None
def minutes(s,dt):
    f=f"{MF}/{s}_{dt}.npy"
    if os.path.exists(f): return np.load(f)
    b=get(f"https://data.binance.vision/data/futures/um/daily/klines/{s}/1m/{s}-1m-{dt}.zip"); a=np.zeros((0,7))
    if b:
        z=zipfile.ZipFile(io.BytesIO(b)); a=np.array([[float(q) for q in (int(r[0])//1000,r[1],r[2],r[3],r[4],r[7],r[10])] for r in (l.split(",") for l in z.read(z.namelist()[0]).decode().splitlines() if l[:1].isdigit())])
    np.save(f,a); return a
def events():
    names=coins(); X=load(Z,names,hi*D); fu=X["fund"]; v=X["v"]; E=[]
    for t in range(max(lo*D,168),hi*D-9):
        for c in np.flatnonzero(np.abs(fu[t])>=TH):
            q=np.nansum(v[t-24:t,c]); 
            if names[c]!="BTCUSDT" and q>=5e6: E.append((names[c],t,float(fu[t,c]),float(q)))
    return E
if __name__=="__main__":
    E=events(); need=set()
    ds=lambda t:time.strftime("%Y-%m-%d",time.gmtime(T0+t*H))
    for s,t,f,q in E:
        for k in(-4,8): need.add((s,ds(t+k))); need.add(("BTCUSDT",ds(t+k)))
    print("events",len(E),"files",len(need),flush=True)
    with cf.ThreadPoolExecutor(48) as ex: list(ex.map(lambda a:minutes(*a),sorted(need)))
    cache={}
    def ser(s,t):
        k=(s,ds(t-4),ds(t+8))
        if k not in cache:
            a=[minutes(s,x) for x in sorted({k[1],k[2]})]; a=np.vstack(a); 
            if len(cache)>400: cache.clear()
            cache[k]=a
        a=cache[k]; g=np.full((721,3),np.nan); i=((a[:,0]-(T0+t*H))//60).astype(int)+240; ok=(i>=0)&(i<721); g[i[ok],0]=a[ok,1]; g[i[ok],1]=a[ok,4]; g[i[ok],2]=a[ok,2]; return g       # open, close, high from -240 to +480 minutes
    P=[];M=[]
    for s,t,f,q in E:
        g=ser(s,t); b=ser("BTCUSDT",t)
        if not np.isfinite(g[238:302,0]).all() or not np.isfinite(b[238:302,0]).all(): continue
        P.append(np.stack([g[:,0],b[:,0],g[:,2]],1)); M.append((T0+t*H,f,q,int(s=="x")))
    np.savez(MF+f"/events_{y0}{m0:02d}_{y1}{m1:02d}.npz",P=np.array(P,"float64"),M=np.array(M)); print("kept",len(P))
