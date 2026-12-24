"""Upbit KRW hourly candles (close, volume in won, first-trade time), newest to oldest, resumable"""
import requests,time,os,sys,json,numpy as np,datetime as dt
from concurrent.futures import ThreadPoolExecutor
S=requests.Session(); D="/home/claude/kr/u60/"; os.makedirs(D,exist_ok=True); A=dt.datetime(2022,1,1); U=60
z=np.load("/home/claude/inv/brand.npz"); nm=[str(x) for x in z["names"]]; lv=z["live"].sum(0); w={}
for n,l in zip(nm,lv): w[n[4:] if n.startswith("1000") and not n.startswith("1000000") else n]=int(l)
m=[x["market"][4:] for x in S.get("https://api.upbit.com/v1/market/all").json() if x["market"].startswith("KRW-")]; L=sorted([c for c in m if w.get(c,0)>0],key=lambda c:-w[c]); L=["USDT","BTC"]+[c for c in L if c!="BTC"]; print(len(m),"KRW markets, matched",len(L),flush=True)
last=[0.]; import threading; lk=threading.Lock()
def get(c,to):
    for k in range(8):
        with lk: d=last[0]+.115-time.time(); last[0]=max(time.time(),last[0]+.115)
        if d>0: time.sleep(d)
        try:
            r=S.get(f"https://api.upbit.com/v1/candles/minutes/{U}",params={"market":"KRW-"+c,"count":200,"to":to.strftime("%Y-%m-%dT%H:%M:%SZ")},timeout=15)
            if r.status_code==200: return r.json()
            time.sleep(1+k)
        except Exception: time.sleep(1+k)
    raise IOError(c)
def one(c):
    f=D+c+".npy"
    if os.path.exists(f): return
    to=dt.datetime(2026,12,24); out=[]
    while to>A:
        r=get(c,to)
        if not r: break
        out+=[(dt.datetime.fromisoformat(x["candle_date_time_utc"]).replace(tzinfo=dt.timezone.utc).timestamp(),x["opening_price"],x["high_price"],x["low_price"],x["trade_price"],x["candle_acc_trade_price"]) for x in r]; to=dt.datetime.fromisoformat(r[-1]["candle_date_time_utc"])
    np.save(f,np.array(out)[::-1]); print(c,len(out),flush=True)
with ThreadPoolExecutor(6) as X: list(X.map(one,L))
print("DONE",flush=True)
