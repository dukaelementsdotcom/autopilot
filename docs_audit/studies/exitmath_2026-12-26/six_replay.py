import json,gzip,time,sys,copy,math,statistics as st; sys.path.insert(0,"/home/claude/autopilot")
import rm.sheriff as Z, rm.inventions as I
S=json.load(gzip.open("/tmp/sh/state.json.gz")); P=json.load(gzip.open("/tmp/sh/prices.json.gz")); H=3600; M=60; now=int(time.time()); f=lambda t:time.strftime("%b %d %H:%M",time.gmtime(t+10800))
rwa=S["info"]["rwa"]; Q=I.quotes(I.get("tickers")); sig=[(n["t"],n["text"].split("shorted ")[1].split()[0],float(n["text"].split("(")[1].split("%")[0])) for n in reversed(S["notes"]) if "would have shorted" in n["text"]]
try: X=Z.feed(list({Z.binance_name(c) for _,c,_ in sig}),time.time()+100)
except Exception as e: X={}; print("feed",e)
print("feed answered for",{k:(len(v["k"]),len(v["m"])) for k,v in X.items()}); col=Z.model()["columns"]; A=Z.model()["actions"]; mem={}
def bars(c,a,b):
    out=[]; 
    while a<b: q=I.candles(c,"1m",a,min(b,a+200*M*5)); out+=[x for x in q if a<=x[0]<b]; a=min(b,a+200*M*5)
    return sorted({x[0]:x for x in out}.values())
def ten(t): 
    if t not in mem: mem[t]=[(I.candles(c,"1m",t,t+5*M) or [[0,None]])[0][1] for c in Z.TEN]
    return mem[t]
R=[]
for t,c,sure in sig:
    hour=t//H*H; plan=None
    try:
        v=X[Z.binance_name(c)]; k=[x for x in v["k"] if x[0]<hour]; m=[x for x in v["m"] if x[0]<=hour]; ev=Z.events(k,hour); s2=copy.deepcopy(S); s2["log"]=[x for x in S["log"] if x[0]<=hour]; W=Z.market(P,s2,hour,Q,rwa)
        h=str(hour//H-1); old,px=P[c].get(str(hour//H-169)),P[c].get(h); hi=max(float(x[2]) for x in Z.month(c)); W={**W,"c7":lambda x:px/old-1 if old and px else None,"high":hi*k[-1][4]/px}
        r=Z.readings(k,m,hour,ev[0],W); L=[x[1] for x in S["crowds"] if x[0]<=hour]; mc=st.median(L) if len(L)>=5 else None; r["midcrowd"],r["relcrowd"]=mc,Z.sub(r["crowd"],mc); p=Z.predict([r[n] for n in col]); j=max(range(6),key=p.__getitem__); plan=A[j]; note=f"learner again: {100*p[j]:.1f}% (recorded {sure}%) plan {plan}, short plans {[(a[1:],round(100*q,2)) for a,q in zip(A,p) if a[0]<0]}, crowd known {r['crowd'] is not None}, 24h change known {r['crowd24'] is not None}"
    except Exception as e: note=f"learner could not be re-run: {type(e).__name__} {str(e)[:80]}"
    t0=t//M*M+M; B=bars(c,t0,now//M*M); e=B[0][1]*(1-Z.SLIP); T0=ten(B[0][0]); print(f"\n{c} {f(t)}: {note}")
    for a in [a for a in A if a[0]<0]:
        _,tp,sl,hz=a; up,dn=e*(1-tp),e*(1+sl); end=hour+hz*H; out=None
        for u,o,h_,l,cl,*_ in B:
            if u>=end: out=(o*(1+Z.SLIP),u,"time"); break
            if h_>=dn: out=(max(o,dn)*(1+Z.STOPSLIP),u,"stop"); break
            if l<=up*.9998: out=(up,u,"target"); break
        if not out: out=(B[-1][4],B[-1][0],"open")
        sh=Z.shield(T0,ten(out[1]))
        try: fu=Z.toll(c,t,out[1]); g=-sum(Z.toll(x,t,out[1]) for x in Z.TEN)/10
        except Exception: fu=g=0; print("   tolls missing")
        net=-(out[0]/e-1)+fu+sh+g-4*Z.FEE-.0002; mark="  <== its choice" if plan==a else ""; R.append((c,t,a[1:],out[2],out[1],net,bool(mark)))
        print(f"   {tp*100:.0f}/{sl*100:.0f}/{hz}h {out[2]:6s} {f(out[1])} coin {-100*(out[0]/e-1):+.2f}% shield {100*sh:+.2f}% tolls {100*(fu+g):+.2f}% NET {100*net:+.2f}%{mark}")
json.dump(R,open("/tmp/sh/exact.json","w"))
