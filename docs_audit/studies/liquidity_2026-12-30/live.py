import json,requests,time,sys,numpy as np; sys.path.insert(0,"/home/claude/autopilot"); import rm.inventions as I
D=json.load(open("/home/claude/liq/draft.json")); S=json.load(open("/home/claude/liq/sheriff.json")); F=json.load(open("/home/claude/liq/fivex.json"))
g=lambda p,**k:requests.get("https://api.bitget.com/api/v2/mix/market/"+p,params={"productType":"USDT-FUTURES",**k},timeout=20).json()["data"]
Q={x["symbol"][:-4]:x for x in g("tickers") if x["symbol"].endswith("USDT")}; json.dump(Q,open("/home/claude/liq/tick.json","w")); json.dump(g("contracts"),open("/home/claude/liq/contracts.json","w"))
print("draft state",{k:(len(v) if hasattr(v,"__len__") else v) for k,v in D.items()}); print("fills sample",D["fills"][-2:]); print("closed sample",D["closed"][-1] if D["closed"] else None); print("sheriff closed keys",S["closed"][-1] if S["closed"] else None)
T=[("Draft",p) for p in D["closed"]+D["open"]]+[("Surest",p) for p in S["closed"]+S["open"]]; C=sorted({p["c"] for _,p in T}); print(len(T),"live trades; coins",C)
def book(c):
    b=g("merge-depth",symbol=c+"USDT",limit="max",precision="scale0"); return [[float(a),float(q)] for a,q in b["bids"]],[[float(a),float(q)] for a,q in b["asks"]]
def slip(side,usd,mid):
    left=usd;cost=0.
    for p,q in side: x=min(left,p*q); cost+=x*abs(p/mid-1); left-=x
    return cost/usd if left<=1 else None
    
print("coin | Bitget 24h $M | Binance $M at last draft | spread % | one-way slip % incl half spread at $1.1k, $5k, $15k | within 0.5%: $k bid/ask | tiers")
R={}
for c in C:
    if c not in Q: print(c,"not listed"); continue
    try: b,a=book(c); m=(b[0][0]+a[0][0])/2; sp=a[0][0]/b[0][0]-1; s=[max(slip(b,u,m) or 9,slip(a,u,m) or 9) for u in(1100,5000,15000)]; d=[sum(p*q for p,q in x if abs(p/m-1)<=.005) for x in(b,a)]; t=sorted((float(x["endUnit"]),float(x["leverage"])) for x in g("query-position-lever",symbol=c+"USDT")); R[c]=dict(v=float(Q[c]["quoteVolume"]),bn=D["vol"].get(c),sp=sp,s=s,d=d,t=t[:4]); print(f"{c:9s} {R[c]['v']/1e6:7.1f} {(D['vol'].get(c) or 0)/1e6:7.1f} {100*sp:.3f} | "+" ".join(f"{100*x:.3f}" for x in s)+f" | {d[0]/1e3:.0f}/{d[1]/1e3:.0f} | {[(int(x),int(y)) for x,y in t[:4]]}")
    except Exception as e: print(c,type(e).__name__,str(e)[:100])
    time.sleep(.15)
json.dump(R,open("/home/claude/liq/live.json","w"))
sp=[(float(x["quoteVolume"]),float(x["askPr"])/float(x["bidPr"])-1) for x in Q.values() if float(x["bidPr"] or 0)>0]
for a,b in((0,1e6),(1e6,5e6),(5e6,10e6),(10e6,25e6),(25e6,100e6),(100e6,1e12)): z=[y for v,y in sp if a<=v<b]; print(f"Bitget volume {a/1e6:.0f}-{b/1e6:.0f}M: {len(z)} contracts, spread middle {100*np.median(z):.3f}% 90% {100*np.quantile(z,.9):.3f}%, over 0.15%: {np.mean(np.array(z)>.0015):.0%}")
