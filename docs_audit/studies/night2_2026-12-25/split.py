"""30% margin x 10 in total, split over several places. Minute prices, real funding, 0.1% slippage each side, 5 minutes late"""
import sys,pickle; sys.path[:0]=["/home/claude/autopilot/docs_audit/studies/outside_2026-12-25"]; from door_minutes import *; from fever import *; from fever import fever as fv
def prices(per,A,B):
    c=F+f"/split_{A[:4]}.pkl"
    if os.path.exists(c): return pickle.load(open(c,"rb"))
    X2,usd,d,i0=fever_data(A,B); on,z,s_=fv(X2,usd,3,2.5,99.,.15); t=tr(X2,i0,on,-1,z,(.10,.08,24),A,B); full=[str(x) for x in X["names"]]; sub=[str(x) for x in X2["names"]]; mp=np.array([full.index(s) for s in sub]); zz={(int(a)+i0,int(mp[b])):float(z[a,b]) for a,b in zip(*np.nonzero(on))}
    E=[(e[0],e[1],"door",(e[0]//3600+1)*3600+300,9.) for e in events() if ts(A)<=e[0]<ts(B)]+[(a[0]*H+T0,int(mp[int(a[1])]),"fever",a[0]*H+T0+3900,zz.get((int(a[0]),int(mp[int(a[1])])),2.5)) for a in t]; E.sort(key=lambda e:e[3])
    with ThreadPoolExecutor(12) as pool: BB=list(pool.map(lambda e:bars(e[3],e[1]),E)); BT=list(pool.map(lambda e:bars(e[3],full.index("BTC")),E))
    out=[]; FU={j:funding(j) for j in {e[1] for e in E}|{full.index("BTC")}}
    for e,b,bt in zip(E,BB,BT):
        if len(b)<100: continue
        row={"t":e[3],"j":e[1],"kind":e[2],"z":e[4]}
        for ex in((.10,.08,24),(.10,.045,24),(.05,.05,12),(.05,.045,24),(.15,.08,48),(9.,.08,24)):
            s=short(b,FU[e[1]],e[3],*ex,.001); 
            if s:
                i=np.searchsorted(bt[:,0],e[3]); k=np.searchsorted(bt[:,0],e[3]+s[2]*3600); k=min(k,len(bt)-1); row[ex]=(s[0],s[2],bt[k,1]/bt[i,1]-1-.001)
        out.append(row)
    pickle.dump(out,open(c,"wb")); return out
def acct(R,places,share,L=10):
    """share = margin per place, part of the account at entry"""
    eq=pk=500.;dd=0;op=[];n=0;days=set();daily={}
    for t0,h,r in R:
        t1=t0+h*3600
        for o in sorted([o for o in op if o[0]<=t0]): eq+=o[1]*max(L*o[2],-1); op.remove(o); pk=max(pk,eq); dd=max(dd,1-eq/pk); daily[int(o[0]//86400)]=eq
        if len(op)>=places or eq<20: continue
        op.append((t1,eq*share,r)); n+=1; days.add(int(t0//86400))
    for o in sorted(op): eq+=o[1]*max(L*o[2],-1); pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return eq,dd,n,len(days)
if __name__=="__main__":
    for per,(A,B) in {"before 2025":("2022-01-15","2025-01-01"),"2025-26":("2025-01-01","2026-12-01")}.items():
        P_=prices(per,A,B); nd=(ts(B)-ts(A))//86400; print("==",per,len(P_),flush=True)
        for ex in((.10,.08,24),(.10,.045,24),(.05,.05,12),(.05,.045,24),(.15,.08,48),(9.,.08,24)):
            Q=[p for p in P_ if ex in p]; r=np.array([p[ex][0] for p in Q]); f=np.array([p["kind"]=="fever" for p in Q]); hb=np.array([(p[ex][0]+p[ex][2])/2 for p in Q]); R=[(p["t"],p[ex][1],p[ex][0]) for p in Q]; RH=[(p["t"],p[ex][1],(p[ex][0]+p[ex][2])/2) for p in Q]
            print(f" {100*ex[0]:g}/{100*ex[1]:g}/{ex[2]}: fever {100*r[f].mean():+.2f}% (sd {100*r[f].std():.1f}) door {100*r[~f].mean():+.2f}% | hedged with bitcoin, per dollar of both legs {100*hb.mean():+.2f}% (sd {100*hb.std():.1f})")
            for k,sh in((3,.10),(5,.06)):
                a=acct(R,k,sh); b=acct(RH,k,sh); print(f"     {k} places of {100*sh:.0f}% margin: $500 -> ${a[0]:,.0f}, fall {100*a[1]:.0f}%, {a[2]} trades on {a[3]} of {nd} days | hedged: ${b[0]:,.0f}, fall {100*b[1]:.0f}%",flush=True)
