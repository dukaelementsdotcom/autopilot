from load import *; import requests,time,io,zipfile; from concurrent.futures import ThreadPoolExecutor; from rm.flowlab import scan_coins
W=requests.Session(); cs=sorted(scan_coins()); t0=1794261600-2*86400; now=int(time.time()); days=[pd.to_datetime(t,unit="s").strftime("%Y-%m-%d") for t in range(t0//86400*86400,now,86400)]
def g(url,**p):
    for k in range(4):
        try:
            r=W.get(url,params=p,timeout=20)
            if r.status_code in(200,404): return r
        except Exception: pass
        time.sleep(1+2*k)
def met(a):
    c,d=a; r=g(f"https://data.binance.vision/data/futures/um/daily/metrics/{c}USDT/{c}USDT-metrics-{d}.zip")
    if r is None or r.status_code!=200: return None
    z=zipfile.ZipFile(io.BytesIO(r.content)); x=pd.read_csv(z.open(z.namelist()[0])); x["coin"]=c; return x
t=time.time()
with ThreadPoolExecutor(16) as ex: M=[x for x in ex.map(met,[(c,d) for c in cs for d in days]) if x is not None]
M=pd.concat(M); M["t"]=pd.to_datetime(M.create_time).astype("int64")//10**9 if str(pd.to_datetime(M.create_time).dtype).endswith("ns]") else (pd.to_datetime(M.create_time)-pd.Timestamp("1970-01-01"))//pd.Timedelta("1s"); M.drop(columns=["create_time","symbol"]).to_parquet("x_metrics.parquet"); print("binance positions",M.shape,M.coin.nunique(),pd.to_datetime(M.t.max(),unit="s"),round(time.time()-t),"s",list(M.columns),flush=True)
sy=lambda c:c[4:] if c.startswith("1000") else c
def bg(c):
    o=[]
    for p in range(1,8):
        r=g("https://api.bitget.com/api/v2/mix/market/history-fund-rate",symbol=c+"USDT",productType="USDT-FUTURES",pageSize=100,pageNo=p)
        d=(r.json().get("data") or []) if r is not None and r.status_code==200 else []; o+=[(c,int(x["fundingTime"])//1000,float(x["fundingRate"])) for x in d]
        if len(d)<100 or o[-1][1]<t0: break
    return o
def okx(c):
    o=[];af=""
    for p in range(6):
        r=g("https://www.okx.com/api/v5/public/funding-rate-history",instId=f"{sy(c)}-USDT-SWAP",limit=100,**({"after":af} if af else {})); d=(r.json().get("data") or []) if r is not None and r.status_code==200 else []
        if not d: break
        o+=[(c,int(x["fundingTime"])//1000,float(x["realizedRate"] or x["fundingRate"])) for x in d]; af=d[-1]["fundingTime"]
        if int(af)//1000<t0: break
        time.sleep(.25)
    return o
def hl(c):
    n="k"+c[4:] if c.startswith("1000") else c; o=[]; s=t0*1000
    for p in range(6):
        try: d=W.post("https://api.hyperliquid.xyz/info",json=dict(type="fundingHistory",coin=n,startTime=s),timeout=20).json()
        except Exception: d=[]
        if not isinstance(d,list) or not d: break
        o+=[(c,int(x["time"])//1000,float(x["fundingRate"])*8,float(x["premium"])) for x in d]; s=d[-1]["time"]+1
        if len(d)<500: break
        time.sleep(.3)
    return o
for nm,fn,w,cols in(("bitget",bg,4,["coin","t","fr"]),("okx",okx,2,["coin","t","fr"]),("hl",hl,2,["coin","t","fr","prem"])):
    with ThreadPoolExecutor(w) as ex: d=pd.DataFrame(sum(ex.map(fn,cs),[]),columns=cols); 
    d.drop_duplicates(["coin","t"]).to_parquet(f"x_fund_{nm}.parquet"); print(nm,d.shape,d.coin.nunique(),pd.to_datetime(d.t.min(),unit="s") if len(d) else "",flush=True)
def cbs(a):
    c,s=a; r=g(f"https://api.exchange.coinbase.com/products/{c}-USD/candles",granularity=300,start=pd.to_datetime(s,unit="s").isoformat()+"Z",end=pd.to_datetime(s+299*300,unit="s").isoformat()+"Z"); time.sleep(.15); return [(c,int(x[0]),float(x[4])) for x in r.json()] if r is not None and r.status_code==200 else []
with ThreadPoolExecutor(3) as ex: d=pd.DataFrame(sum(ex.map(cbs,[(c,s) for c in("BTC","ETH","SOL") for s in range(t0,now,300*300)]),[]),columns=["coin","t","cb"])
d.drop_duplicates(["coin","t"]).to_parquet("x_cb.parquet"); print("coinbase",d.shape,d.groupby("coin").size().to_dict())
