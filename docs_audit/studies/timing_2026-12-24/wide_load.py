"""usage: wide_load.py <part> <parts> ; one small file per coin: 5-minute open/high/low/close, and the door score every 8 h"""
import sys,json,random,time,os,calendar,resource; sys.path[:0]=["/home/claude/inv","/home/claude/autopilot/docs_audit/studies/concepts_2026-12-24"]; os.chdir("/home/claude/inv")
import numpy as np,concurrent.futures as cf; from download import get,ls,rows,rd,book_day,B,DAYS,T0,N; from concepts import ff,O,Lw,Hh,C_,V
NOT=set("USDC PAXG XAUT XAU XAG SPY QQQ AAPL MSFT AMZN GOOGL META TSLA PLTR ORCL DELL GLW ARM RKLB NATGAS BZ CL BTCDOM SQQQ TQQQ SOXS UVXY SPCX UNITREE ANTHROPIC AAOI AXTI COHR CBRS CRWV LITE NBIS MVLL MUU SNXX INTW CSOPSKHYNIX2L ZHONGJI ZHIPU MINIMAX EWY STABLE USTC".split())
W={k:v for k,v in json.load(open("wide.json")).items() if k[:-4] not in NOT}; L=sorted(W); random.Random(1).shuffle(L); L=L[int(sys.argv[1])::int(sys.argv[2])]; os.makedirs("wide",exist_ok=True); X6=cf.ThreadPoolExecutor(48); G=np.arange((1735689600-T0)//300,N-1,96)
def met(s,d):
    b=get(B+f"data/futures/um/daily/metrics/{s}/{s}-metrics-{d}.zip"); out=[]
    if b:
        for l in rd(b).decode().splitlines()[1:]:
            r=l.replace('"','').split(",",3)
            try: out.append(((calendar.timegm(time.strptime(r[0],"%Y-%m-%d %H:%M:%S"))-T0)//300,float(r[2])))
            except ValueError: pass
    return out
def one(s):
    live=set(W[s]); need=sorted({y for x in live for y in range(x-15,x+4) if 0<=y<len(DAYS)}); mon=sorted({DAYS[d][:7] for d in need}); k=np.full((N,7),np.nan,"float32"); oi=np.full(N,np.nan); b=np.full((N,10),np.nan,"float32")
    u=[f"data/futures/um/monthly/klines/{s}/5m/{s}-5m-{m}.zip" for m in mon if m<"2026-12"]+[f"data/futures/um/daily/klines/{s}/5m/{s}-5m-{d}.zip" for d in DAYS if d>="2026-12" and "2026-12" in mon]
    a=[X6.submit(get,B+x) for x in u]; m=[X6.submit(met,s,DAYS[d]) for d in need]; q=[X6.submit(book_day,s,d,DAYS[d]) for d in need]
    for f in a:
        z=f.result()
        if z:
            for r in rows(z):
                t=int(r[0])//1000 if len(r[0])<15 else int(r[0])//10**6; i=(t-T0)//300
                if 0<=i<N: k[i]=[float(r[j]) for j in(1,2,3,4,7,10,8)]
    for f in m:
        for i,v in f.result():
            if 0<=i<N: oi[i]=v
    for f in q:
        d,x=f.result()
        if x is not None: b[d*288:d*288+288]=x
    c=ff(k[:,C_],3); lc=np.log(c); oi=ff(oi); b3,b6=ff(b[:,3],6),ff(b[:,6],6); r12=np.full(N,np.nan); r12[12:]=lc[12:]-lc[:-12]; cv=np.cumsum(np.r_[0,np.nan_to_num(k[:,V])]); sc=np.full(len(G),np.nan); lv=np.zeros(len(G),bool)
    for g,e in enumerate(G):                                                                    # exactly concepts.score_at, part 6
        if not np.isfinite(lc[e-1]) or not np.isfinite(lc[e-8*288]): continue
        lv[g]=(cv[e]-cv[e-7*288])/7>=2e7
        if not lv[g]: continue
        o=oi[e-864:e]; p=np.exp(lc[e-864:e]); do=np.diff(o); add=np.where(np.isfinite(do)&(do>0),do,0); hist=np.arange(e-14*288,e,72); nar=np.log(oi[hist]/(b3[hist]+b6[hist])); now=np.log(oi[e-12:e]/(b3[e-12:e]+b6[e-12:e]))
        if add.sum()>0 and np.isfinite(nar).sum()>30 and np.isfinite(now).any():
            ent=np.nansum(add*p[1:])/add.sum(); vol=np.nanstd(r12[e-7*288:e])*24**.5; sc[g]=np.clip((lc[e-1]-np.log(ent))/vol,-3,3)*max(0,(np.nanmean(now)-np.nanmean(nar))/(np.nanstd(nar)+1e-9))
    np.savez_compressed(f"wide/{s}.npz",sc=sc,lv=lv,k=k[G[0]:,:4],n=len(need)); return len(need)
if __name__=="__main__":
    t=time.time(); n=0
    for i,s in enumerate(L):
        if os.path.exists(f"wide/{s}.npz"): continue
        try: n+=one(s)
        except Exception as e: print("BAD",s,repr(e)[:200],flush=True); continue
        print(i,len(L),s,"days",n,"min",round((time.time()-t)/60,1),flush=True)
    print("DONE",flush=True)
