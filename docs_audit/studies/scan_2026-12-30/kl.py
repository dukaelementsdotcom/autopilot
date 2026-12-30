from load import *; import requests,time; from concurrent.futures import ThreadPoolExecutor; from rm.flowlab import scan_coins,spot_sym
W=requests.Session(); t0,t1=1794261600-86400,int(time.time())//300*300; cs=sorted(scan_coins())
def one(a):
    c,s=a
    for k in range(5):
        try:
            r=W.get("https://data-api.binance.vision/api/v3/klines",params=dict(symbol=spot_sym(c),interval="5m",startTime=s*1000,endTime=(s+300000)*1000-1,limit=1000),timeout=20)
            if r.status_code==200: return [(c,int(x[0])//1000,*map(float,x[1:6]),float(x[9])) for x in r.json()]
        except Exception: pass
        time.sleep(1+k)
    return []
out=[]
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(one,[(c,s) for c in cs for s in range(t0,t1,300000)]): out+=r
d=pd.DataFrame(out,columns="coin t o h l c v tb".split()).drop_duplicates(["coin","t"]).sort_values(["coin","t"]); d=d[d.t<t1]; d.to_parquet("k5.parquet"); print(len(cs),d.coin.nunique(),d.groupby("coin").size().describe())
