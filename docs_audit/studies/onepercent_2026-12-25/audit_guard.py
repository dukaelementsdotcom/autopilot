"""AUDIT Dec 25: the hourly side knows when a squeeze wave runs (rm/squeeze.py). Would the 5-minute squeeze engine and the inventions have done better had they known? One trade a signal and shape, forward paper trades since Dec 23"""
import gzip,json,sys,numpy as np,pandas as pd; sys.path.insert(0,"/home/claude/autopilot"); from rm.squeeze import wave_series
W=wave_series(pd.read_parquet("/tmp/aud/collect/rec_liq.parquet",columns=["t","liqL","liqS"])); g=pd.read_parquet("/tmp/aud/collect/rec_liq.parquet",columns=["t","liqL","liqS"]); w2=wave_series(g.rename(columns={"liqL":"liqS","liqS":"liqL"}))
L=[json.loads(x) for x in gzip.open("/tmp/aud/it.gz","rt")]; D=pd.DataFrame(L); D["shape"]=D.arm.str.split("|").str[2]; D=D.drop_duplicates(["sid","shape","coin"]); h=(D.t//3600-1)*3600
D["wave"]=[bool(W.wave.get(x,False)) for x in h]; D["flush"]=[bool(w2.wave.get(x,False)) for x in h]; D["day"]=pd.to_datetime(D.t,unit="s").dt.strftime("%m-%d %Hh")
print("hours covered",D.day.min(),"to",D.day.max(),"| wave hours since",int(W[W.index>=D.t.min()].wave.sum()),"of",int((W.index>=D.t.min()).sum()))
for s in("LONG","SHORT"):
    for k in(True,False): q=D[(D.side==s)&(D.wave==k)]; b=q.groupby(q.t//10800).r.mean(); print(f"{s:5s} {'during a squeeze wave' if k else 'otherwise':22s} n {len(q):4d} in {len(b):2d} separate 3-hour blocks, {100*q.r.mean() if len(q) else 0:+.2f}% a trade, blocks {100*b.mean() if len(b) else 0:+.2f}%")
