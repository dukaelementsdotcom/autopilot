from load import *; import requests,time,os; from concurrent.futures import ThreadPoolExecutor
sys_=sorted({(c["coin"],None) for c in S["closed"]}); from rm.flowlab import scan_coins; from rm import feeds_new as F
want=set(scan_coins()); sym={}
for x in F.bitget_rows(time.time()+10):
    c=F._coin(x["symbol"][:-4])
    if x["symbol"].endswith("USDT") and c in want: sym[c]=x["symbol"]
print(len(sym),"coins"); t0,t1=1794261600,1797980400-3600; W=requests.Session()
def one(a):
    c,s,e=a
    for k in range(5):
        try:
            r=W.get("https://api.bitget.com/api/v2/mix/market/history-candles",params=dict(symbol=sym[c],productType="USDT-FUTURES",granularity="1m",startTime=(s-60)*1000,endTime=e*1000,limit=200),timeout=15)
            if r.status_code==200: return [(c,int(x[0])//1000,*map(float,x[1:5]),float(x[6])) for x in r.json()["data"] if s<=int(x[0])//1000<e]
        except Exception: pass
        time.sleep(1+k)
    return []
jobs=[(c,s,min(s+197*60,t1)) for c in sym for s in range(t0,t1,197*60)]; t=time.time(); out=[]
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(one,jobs): out+=r
d=pd.DataFrame(out,columns="coin t o h l c q".split()).drop_duplicates(["coin","t"]).sort_values(["coin","t"]); d.to_parquet("m0.parquet"); n=(t1-t0)//60; g=d.groupby("coin").size(); print(len(jobs),"calls",round(time.time()-t),"s; minutes expected",n,"min have",g.min(),"middle",g.median(),"coins",len(g))
