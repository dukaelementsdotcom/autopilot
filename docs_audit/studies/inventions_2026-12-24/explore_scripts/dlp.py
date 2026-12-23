"""hourly premium index (futures price against spot, what sets the funding toll) for every coin -> p/<coin>.npy [t, close]"""
import os,sys,numpy as np,concurrent.futures as cf; from dl import get,ls,rows,B
os.makedirs("p",exist_ok=True)
def one(s):
    f=f"p/{s}.npy"
    if os.path.exists(f): return
    R=[]
    for k in sorted(k for k in ls(f"data/futures/um/monthly/premiumIndexKlines/{s}/1h/",False) if k.endswith(".zip")):
        b=get(B+k)
        if b: R+=[(int(r[0])//1000,float(r[1]),float(r[2]),float(r[3]),float(r[4])) for r in rows(b)]
    np.save(f,np.array(R))
S=[x[:-4] for x in os.listdir("z")]; bad=[]
with cf.ThreadPoolExecutor(64) as ex:
    fu={ex.submit(one,s):s for s in S}
    for x in cf.as_completed(fu):
        try: x.result()
        except Exception as e: bad.append((fu[x],str(e)[:60]))
print("DONE",len(S),bad)
