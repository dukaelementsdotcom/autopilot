"""the exact minute of the first won trade of every coin on Upbit and Bithumb"""
import requests,time,json,datetime as dt,sys
S=requests.Session(); EX={"upbit":("https://api.upbit.com",0),"bithumb":("https://api.bithumb.com",9)}
def main(x):
    B,off=EX[x]; out={}
    def get(p,**k):
        for a in range(8):
            time.sleep(.13)
            try:
                r=S.get(B+"/v1/candles/"+p,params=k,timeout=15)
                if r.status_code==200 and isinstance(r.json(),list): return r.json()
            except Exception: pass
            time.sleep(1+a)
        return []
    f=lambda d:(d+dt.timedelta(hours=9)).strftime("%Y-%m-%d %H:%M:%S") if off else d.strftime("%Y-%m-%dT%H:%M:%SZ"); iso=lambda r:dt.datetime.fromisoformat(r["candle_date_time_utc"])
    for m in [q["market"] for q in S.get(B+"/v1/market/all").json() if q["market"].startswith("KRW-")]:
        a=get("months",market=m,count=200)
        if not a: continue
        first=iso(a[-1]); d=get("days",market=m,count=40,to=f(first+dt.timedelta(days=36)))
        if not d: continue
        d0=min(iso(r) for r in d); h=get("minutes/60",market=m,count=60,to=f(d0+dt.timedelta(hours=40))); 
        if not h: continue
        h0=min(iso(r) for r in h); q=get("minutes/1",market=m,count=70,to=f(h0+dt.timedelta(hours=1))); m0=min([iso(r) for r in q] or [h0]); out[m[4:]]=[int(m0.replace(tzinfo=dt.timezone.utc).timestamp()),h[-1]["candle_acc_trade_price"]]
    json.dump(out,open(f"/home/claude/kr/open_{x}.json","w")); print(x,len(out),flush=True)
main(sys.argv[1])
