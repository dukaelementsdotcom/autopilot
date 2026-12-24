"""usage: load.py <core|wide> <part> <parts>: the Arbiter's hourly raw files, read with its own parser (rm/fetch.py)"""
import os,sys,json,time,random,datetime as dt; os.environ["RM_DATA"]="/home/claude/arb"; sys.path.insert(0,"/home/claude/autopilot")
import pandas as pd; from concurrent.futures import ThreadPoolExecutor; from rm import fetch as F,fetch_more as M,config as C
RAW=C.DATA_DIR+"/raw"; os.makedirs(RAW,exist_ok=True); T0=dt.date(2022,12,1); LAST=dt.date(2026,12,5); day=lambda n:T0+dt.timedelta(n)
def plan():
    if sys.argv[1]=="core": return [(c,[dt.date(2020,9,1)+dt.timedelta(i) for i in range((LAST-dt.date(2020,9,1)).days+1)]) for c in C.COINS if c not in C.DEAD]
    W=json.load(open("/home/claude/inv/wide.json")); have={f[:-8] for f in os.listdir("/home/claude/inv/wide2")}
    return [(s[:-4],sorted({day(y) for x in v for y in range(x-95,x+5) if day(y)<=LAST})) for s,v in sorted(W.items()) if s[:-4] in have]
L=plan(); random.Random(1).shuffle(L); L=L[int(sys.argv[2])::int(sys.argv[3])]; X=ThreadPoolExecutor(40); t=time.time(); n=0
def spot(coin,key,kind):
    sym,fac=M.spot_sym(coin); b=F._get(f"{M.SPOT_ARCHIVE}/{kind}/klines/{sym}/1h/{sym}-1h-{key}.zip"); return None if b is None else M._spot_kl(b,fac)
for i,(c,days) in enumerate(L):
    if os.path.exists(f"{RAW}/{c}_m.parquet"): continue
    mon=sorted({d.strftime("%Y-%m") for d in days}); jm=[X.submit(F._job,c,"km",m) for m in mon if m<"2026-12"]+[X.submit(F._job,c,"kd",d.isoformat()) for d in days if d>=dt.date(2026,12,1)]
    js=[X.submit(spot,c,m,"monthly") for m in mon if m<"2026-12"]+[X.submit(spot,c,d.isoformat(),"daily") for d in days if d>=dt.date(2026,12,1)]; jd=[X.submit(F._job,c,"m",d.isoformat()) for d in days]
    bad=0; out={"k":[],"s":[],"m":[]}
    for k,js_ in (("k",jm),("m",jd)):
        for f in js_:
            r=f.result(); bad+=r[3]=="error"
            if r[3]=="ok": out[k].append(r[4])
    for f in js:
        try: r=f.result()
        except Exception: bad+=1; continue
        if r is not None: out["s"].append(r)
    if not out["k"] or not out["m"]: print("EMPTY",c,flush=True); continue
    for k in("k","s","m"):
        if out[k]: pd.concat(out[k]).drop_duplicates("t",keep="last").sort_values("t").reset_index(drop=True).to_parquet(f"{RAW}/{c}_{k}.parquet",index=False)
    n+=len(days); print(i,len(L),c,"days",n,"errors",bad,"min",round((time.time()-t)/60,1),flush=True)
print("DONE",flush=True)
