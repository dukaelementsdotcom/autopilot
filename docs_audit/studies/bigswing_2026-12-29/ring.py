from duel import *; from numba import njit
HZ=(6,12,24,48,72); SL=(1,3,6); TOP=(0.,.5,.75); TP=(None,.05,.10)
def prep(a,b,pk,npy,cut):
    X=load(); m=(ts(cut)-T0)//H if cut else len(X["c"]); X={k:X[k][:m] for k in("c","o","h","l","v")}|{"names":X["names"]}; A=fund_panel(X)[:m]; G=shields(X,A); w=World(X,A,G); del X; gc.collect(); D=pd.read_pickle(pk)[["i","j","t"]]; DR=drafts(D,np.load(npy),a,b); h_=[];sc=[];P=[];Q=[];J1=[];J2=[];q_=[]; hist=[]
    for h in sorted(DR):
        j,l,s=DR[h]
        if len(j)<20 or h+75>=m: continue
        ol=[int(x) for x in np.argsort(-l)[:12]]; os_=[int(x) for x in np.argsort(-s) if x not in ol[:6]][:6]; ol=ol[:6]; old=np.array([v for u,v in hist if u>=h-90*24]); S=[l[ol[r]]+s[os_[r]] for r in range(6)]; hist.append((h,S[0]))
        if len(old)<60: continue
        for r in range(6): L=[(j[ol[r]],1),(j[os_[r]],-1)]; h_.append(h); sc.append(S[r]); q_.append(np.mean(old<S[r])); P.append(w.legs(h,L,72)); Q.append(worst(w,h,L,72)); J1.append(j[ol[r]]); J2.append(j[os_[r]])
    return dict(h=np.array(h_),q=np.array(q_),P=np.array(P,np.float32),W=np.array(Q,np.float32),a=np.array(J1),b=np.array(J2))
@njit
def ring(h,q,P,W,A,B,slots,hz,top,tp,tot,mm,harsh,cost):
    n=len(h); lev=20*tot/slots; cash=1.; on=np.zeros(8,np.int64); d=np.zeros(8); m=0; k=0; T=int(h[-1]-h[0])+hz+2; eq=np.ones(T); nt=0; won=0; s=0.; gone=0; R=np.full(n,np.nan)
    for x in range(T):
        t=h[0]+x                                                       # the end of hour t: exits, marks, then entries at the next open
        v=cash; g=0.; lo=cash
        for i in range(m): u=t-h[on[i]]-1; v+=d[i]*(P[on[i],u]-cost); lo+=d[i]*(W[on[i],u]-cost); g+=d[i]
        if m>0 and (lo if harsh else v)<=mm*g: gone+=1; cash=0.; m=0; eq[x:]=0.; break
        i=0
        while i<m:
            u=t-h[on[i]]-1; p=P[on[i],u]-cost
            if u>=hz-1 or p>=tp: cash+=d[i]*p; R[on[i]]=p; nt+=1; won+=p>0; s+=p; m-=1; on[i]=on[m]; d[i]=d[m]
            else: i+=1
        while k<n and h[k]<=t:
            if h[k]==t and m<slots and q[k]>=top:
                same=False
                for i in range(m): same|=(A[on[i]]==A[k])|(B[on[i]]==B[k])|(A[on[i]]==B[k])|(B[on[i]]==A[k])
                if not same: on[m]=k; d[m]=lev*v; m+=1
            k+=1
        eq[x]=v
    return eq,nt,won,s,gone,R
def go(Z,slots,hz,top,tp,tot=.30,mm=.025,harsh=False,cost=0.,ix=None):
    P,W=(Z["P"],Z["W"]) if ix is None else (Z["P"][ix],Z["W"][ix]); return ring(Z["h"],Z["q"],P,W,Z["a"],Z["b"],slots,hz,top,tp or 9.,tot,mm,harsh,cost)
def stats(Z,out):
    eq,nt,won,s,gone,R=out; mo=len(eq)/730.; f=np.isfinite(R); wk=pd.Series(R[f]).groupby(Z["h"][f]//168).sum(); return dict(n=nt,wk=nt/(len(eq)/168),won=won/max(nt,1),r=s/max(nt,1),t=wk.mean()/wk.std()*len(wk)**.5,g=max(eq[-1],1e-6)**(1/mo),gone=gone,dd=1-np.min(eq/np.maximum.accumulate(eq)),eq=eq)
def line(nm,s): e=s["eq"]; mm=np.array([e[min(i+730,len(e)-1)]/max(e[i],1e-9) for i in range(0,len(e)-365,730)]); print(f"{nm:46s} {s['n']:5d}, {s['wk']:.1f}/week | won {s['won']:.0%} | {100*s['r']:+.2f}% = {2000*s['r']:+.0f}% on margin | t {s['t']:.1f} | month x{s['g']:.2f}, middle {np.median(mm):.2f}, best {mm.max():.1f}, worst {mm.min():.2f}, up {np.mean(mm>1):.0%} | fall {s['dd']:.0%}{' | GONE' if s['gone'] else ''}",flush=True)
if __name__=="__main__":
    Z=prep("2023-01-01","2025-01-01","/home/claude/op/fac_DRAFT24.pkl","/home/claude/op/fac_DRAFT24.npy","2025-01-10"); pickle.dump(Z,open("/home/claude/op/ring24.pkl","wb")); print("how a duel grows, % of the position after costs, by hours held:")
    for nm,q in(("best pair, every draft",slice(0,None,6)),):
        for lo,hi,n2 in((0,1.1,"all"),(.5,1.1,"best half"),(.75,1.1,"best quarter")):
            f=np.zeros(len(Z["q"]),bool); f[q]=True; f&=(Z["q"]>=lo); print(f"  {nm}, {n2} ({f.sum()}): "+"  ".join(f"{u}h {100*Z['P'][f][:,u-1].mean():+.2f}" for u in(1,3,6,12,18,24,36,48,60,72)),flush=True)
    for r in(1,2,5): f=(np.arange(len(Z["q"]))%6==r); print(f"  pair number {r+1}, every draft: "+"  ".join(f"{u}h {100*Z['P'][f][:,u-1].mean():+.2f}" for u in(6,12,24,48,72)))
    g=np.zeros((5,3,3,3)); S={}
    for i,hz in enumerate(HZ):
        for j,sl in enumerate(SL):
            for k,top in enumerate(TOP):
                for l,tp in enumerate(TP): s=stats(Z,go(Z,sl,hz,top,tp)); S[i,j,k,l]=s; g[i,j,k,l]=np.log(max(s["g"],.2))
    print("\naverage growth a month by hold",{h:round(float(np.exp(g[i].mean())),2) for i,h in enumerate(HZ)},"| duels at once",{h:round(float(np.exp(g[:,i].mean())),2) for i,h in enumerate(SL)},"| how sure",{h:round(float(np.exp(g[:,:,i].mean())),2) for i,h in enumerate(TOP)},"| target",{str(h):round(float(np.exp(g[...,i].mean())),2) for i,h in enumerate(TP)})
    sm=np.zeros_like(g)
    for c in np.ndindex(g.shape): nb=[c]+[tuple(c[a]+(d if a==x else 0) for a in range(4)) for x in range(4) for d in(-1,1) if 0<=c[x]+d<g.shape[x]]; sm[c]=np.mean([g[y] for y in nb])
    nm=lambda c:f"hold {HZ[c[0]]}h, {SL[c[1]]} at once, best {100-100*TOP[c[2]]:.0f}%, target {TP[c[3]] or 'none'}"
    print("\nby own and neighbours' growth:"); o=sorted(np.ndindex(g.shape),key=lambda c:-sm[c])
    for c in o[:8]: line(f"{nm(c)} [{np.exp(sm[c]):.2f}]",S[c])
    print("accounts gone:",sum(s["gone"] for s in S.values()),"of 135"); print("CHOICE",o[0],nm(o[0]))
