"""Bitget books of the 330 most traded contracts now: spread and walked price"""
import json,requests,time,numpy as np,concurrent.futures as F; S=requests.Session(); Q=json.load(open("/home/claude/liq/tick.json")); C=sorted(Q,key=lambda c:-float(Q[c]["quoteVolume"]))[:330]
def slip(side,usd,mid):
    left=usd;cost=0.
    for p,q in side: x=min(left,p*q); cost+=x*abs(p/mid-1); left-=x
    return cost/usd if left<=1 else np.nan
def one(c):
    o=[]
    for k in range(3):
        try:
            b=S.get("https://api.bitget.com/api/v2/mix/market/merge-depth",params=dict(symbol=c+"USDT",productType="USDT-FUTURES",limit="max",precision="scale0"),timeout=20).json()["data"]; x,y=[[(float(a),float(q)) for a,q in b[s]] for s in("bids","asks")]; m=(x[0][0]+y[0][0])/2; o.append([y[0][0]/x[0][0]-1]+[(slip(x,u,m)+slip(y,u,m))/2 for u in(200,1100,3000,15000)])
        except Exception as e: pass
        time.sleep(1.2)
    return c,float(Q[c]["quoteVolume"]),*(np.median(o,0) if o else [np.nan]*5)
with F.ThreadPoolExecutor(6) as P: R=list(P.map(one,C))
import pandas as pd; pd.DataFrame(R,columns="c vbg spr s200 s1100 s3000 s15000".split()).to_parquet("/home/claude/liq/now.parquet"); print(pd.DataFrame(R).describe())
