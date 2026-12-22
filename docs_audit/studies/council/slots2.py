from wc import *; import time
sc=np.where(OKC&np.isfinite(EV),EV,-9.); h=lambda s:int((np.datetime64(s).astype("datetime64[s]").astype(int)-t0)//H)
R=json.load(open("/tmp/m11.json"))["referee"]; C_=R["chal"]["blitz"]["acct"]["closed"]
print("CHECK 1: Blitz's own trades, replayed with the same simulator"); a1=[];b1=[];o1=[]
for x in C_:
    if x["coin"] not in m["coins"]: continue
    c=m["coins"].index(x["coin"]); k=int((x["t"]-t0)//H); s=0 if x["side"]=="LONG" else 1
    if k+14<nh and np.isfinite(O[c,k+1]) and np.isfinite(stp[c,k]): r,_=exits(c,k,1-2*s,KINDS["Blitz now (+1.125%, session)"]); a1.append(r); b1.append(x["pct"]/100); o1.append(PR[s,c,k]-BE[c,k])
a1,b1,o1=map(np.array,(a1,b1,o1)); print(f"  {len(a1)} trades: really {b1.mean()*100:+.3f}% a trade before fees, simulator {a1.mean()*100:+.3f}%, same direction {np.mean((a1>0)==(b1>0))*100:.0f}%, correlation {np.corrcoef(a1,b1)[0,1]:.2f}; replayed odds minus break-even on them {np.nanmean(o1):+.3f}")
A,B_=h("2026-11-28"),h("2026-12-19"); K="Blitz now (+1.125%, session)"
print("CHECK 2: all shorts of liquid coins in those same 3 weeks (no picking at all):",round(float(np.nanmean(np.where(liq,z["short_r"],np.nan)[:,A:B_]))*100,3),"% ; longs",round(float(np.nanmean(np.where(liq,z["long_r"],np.nan)[:,A:B_]))*100,3),"%")
tr=book(sc,0.,A,B_,K,1); print("  replay in those weeks:",rep(tr,A,B_,1,.0012))
if __name__=="__main__":
    a,b=kof("2025-12-27"),nh; print("\nJUDGE 2026 (once)"); 
    for sl in(1,3): print("  today's rules   ",rep(book(sc,0.,a,b,K,sl),a,b,sl,.0012,f"Blitz x{sl}"))
    ex=(kof("2024-09-03"),kof("2025-12-27")); v=sc[:,:,ex[0]:ex[1]].max((0,1)); need=np.quantile(v[v>-9],.5); kd="trail 1 stop after +1.5%, 48 h"; tr=book(sc,need,a,b,kd,3); print("  CANDIDATE 1     ",rep(tr,a,b,3,.0012,"trail, x3"))
    x=sc[0][:,ex[0]:ex[1]]; q=np.quantile(x[x>-9],.99); lo_=sc.copy(); lo_[1]=-9; tr2=book(lo_,q,a,b,K,3); print("  CANDIDATE 2     ",rep(tr2,a,b,3,.0012,"only best 1% longs, x3")); print("     (its explore  ",rep(book(lo_,q,*ex,K,3),*ex,3,.0012,"only best 1% longs, x3"),")")
    print("\nBlitz rules by market state, all windows:"); tr=book(sc,0.,kof("2024-09-03"),nh,K,1); g=REG[tr[:,0].astype(int)]
    for s in(0,1):
        for r in sorted(set(g)): q=(g==r)&(tr[:,2]==s); x=tr[q,3]; print("  ","long " if s==0 else "short",r,len(x),"trades, before costs",round(x.mean()*100,3) if len(x) else None,"%, win",round(np.mean(x>.0012)*100) if len(x) else None)
