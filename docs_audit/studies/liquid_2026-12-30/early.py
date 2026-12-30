"""does a reading made before the hour choose the same trades as the reading after it? 8 past hours, real data"""
import sys,time,json,gzip,subprocess,copy; sys.path.insert(0,"/home/claude/autopilot"); import rm.draft as DR,rm.sheriff as SF,rm.inventions as I
H=3600; now=int(time.time()); sh=lambda f:json.loads(gzip.decompress(subprocess.run(["git","show",f"FETCH_HEAD:{f}.json.gz"],capture_output=True,check=True).stdout))
subprocess.run(["git","fetch","-q","--depth","1","origin","sheriff"],check=True); B,P=sh("state"),sh("prices"); Q=I.quotes(I.get("tickers")); rwa={x["symbol"][:-4]:int(x.get("isRwa")=="YES") for x in I.get("contracts")}
D=json.load(open("/home/claude/liq/draft.json")); names=[c for c in Q if c not in SF.NOT and not rwa.get(c,1) and Q[c][3]>=3e5]; names=sorted(names,key=lambda c:-max(D["vol"].get(c,0),3*Q[c][3]))[:250]; bn={SF.binance_name(c):c for c in names}
t=time.time(); X=SF.feed(list(bn),time.time()+150,tag="rehearsal"); print("feed",len(X),"of",len(bn),round(time.time()-t),"s"); json.dump(X,open("/home/claude/lq/feed.json","w"))
t=time.time(); MO=I.many({c:(lambda c=c:SF.month(c)) for c in names},time.time()+120,8); print("30-day bars",len(MO),round(time.time()-t),"s")
top=now//H*H; hrs=[h for h in range(top-3*H,top-80*H,-H) if h%(12*H)==0][:5]+[top-3*H,top-7*H,top-17*H]; big=[n for n,v in X.items() if sum(x[5]*x[4] for x in v["k"][-24:])>=8e6]; print("coins to follow closely",len(big),[time.strftime("%d %H",time.gmtime(h)) for h in hrs])
def ask(hour,get): S={"cold":{},"vol":dict(D["vol"]),"drafts":0,"notes":[],"log":[]}; Bk=dict(B,born=0); return DR.draft(S,Q,now,hour,rwa,lambda:(copy.deepcopy(Bk),{c:{k:v for k,v in p.items() if int(k)<hour//H} for c,p in P.items()}),time.time()+200,get,lambda c:[x for x in MO.get(c,[]) if int(x[0])//1000<=hour] or MO[c],time.time),S["board"]
same=tot=0
for hour in hrs:
    full={n:{"k":[x for x in v["k"] if x[0]<hour],"m":v["m"]} for n,v in X.items()}
    m1=I.many({n:(lambda n=n:I.get("history-candles" if now-hour>86400*2 else "candles",symbol=bn[n]+"USDT",granularity="1m",startTime=(hour-H-60)*1000,endTime=(hour-60)*1000,limit=70)) for n in big},time.time()+100,8); hb=I.many({n:(lambda n=n:I.get("candles",symbol=bn[n]+"USDT",granularity="1H",startTime=(hour-26*H)*1000,endTime=(hour)*1000,limit=30)) for n in big},time.time()+100,8); early={}
    for n,v in full.items():
        k=[x for x in v["k"] if x[0]<hour-H]; m=[x for x in v["m"] if x[0]<=hour-600]; true=next((x for x in v["k"] if x[0]==hour-H),None)
        if not k or not true: early[n]={"k":k,"m":m}; continue
        last=k[-1]; raw=[x for x in m1.get(n) or [] if hour-H<=int(x[0])//1000<=hour-120]; h1={int(x[0])//1000:x for x in hb.get(n) or []}
        if len(raw)>=30 and last[0] in h1:
            f=last[4]/float(h1[last[0]][4]); vb=sum(float(h1[x[0]][5]) for x in k[-24:] if x[0] in h1); va=sum(x[5] for x in k[-24:] if x[0] in h1); el=len(raw)/60; raw=sorted(raw,key=lambda x:int(x[0])); o,hi,lo,c=float(raw[0][1])*f,max(float(x[2]) for x in raw)*f,min(float(x[3]) for x in raw)*f,float(raw[-1][4])*f; vol=sum(float(x[5]) for x in raw)/el*(va/vb if vb else 1)
        else: o=last[4]; c=true[4]; hi,lo=max(o,c),min(o,c); vol=last[5]
        tk=[x[5] for x in m if x[0]>=hour-H and x[5]]; sharebuy=(lambda r:r/(1+r))(sum(tk)/len(tk)) if tk else last[6]/max(last[5],1e-9); early[n]={"k":k+[[hour-H,o,hi,lo,c,vol,vol*sharebuy]],"m":m}
    try:
        a,ba=ask(hour,lambda *z,**y:copy.deepcopy(full)); b,bb=ask(hour,lambda *z,**y:copy.deepcopy(early))
    except Exception as e: print(time.strftime("%d %H",time.gmtime(hour)),type(e).__name__,e); continue
    A={(w["c"],w["s"]):w["sure"] for w in a}; E={(w["c"],w["s"]):w["sure"] for w in b}; top8=lambda q:set(sorted(q,key=lambda k:-q[k])[:8]); x,y=top8(A),top8(E); same+=len(x&y); tot+=len(x|y); la=dict((c,v) for c,v in ba["L"]+ba["S"]); lb=dict((c,v) for c,v in bb["L"]+bb["S"]); co=set(la)&set(lb); print(time.strftime("%d %H",time.gmtime(hour)),"after the hour:",{f"{c}{'+' if s>0 else '-'}":round(100*v,2) for (c,s),v in A.items()},"| before:",{f"{c}{'+' if s>0 else '-'}":round(100*v,2) for (c,s),v in E.items()},"| forecast gap on shared top coins %.2f%%"%(100*sum(abs(la[c]-lb[c]) for c in co)/max(1,len(co))),flush=True)
print("same trades",same,"of",tot)
