"""data, trade engine and the six event concepts. An event = (index of the bar whose OPEN is the entry, coin, side); it uses bars before that index only"""
import numpy as np, os, sys, calendar, warnings; warnings.simplefilter("ignore"); from numba import njit, prange
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),"..","concepts_2026-12-24")); from concepts import ff, coins, idx, T0
F="/home/claude/inv"; SS=(0,84,156,252,288)
def data(end,names=None):
    names=names or coins(F); X={k:np.empty((end,len(names)),"float32") for k in("o","h","l","c","v","tb","oi","b2","a2")}
    for j,s in enumerate(names):
        k=np.load(f"{F}/k5/{s}.npy",mmap_mode="r")[:end]; m=np.load(f"{F}/me/{s}.npy",mmap_mode="r")[:end]; b=np.load(f"{F}/bd/{s}.npy",mmap_mode="r")[:end]
        for i,n in enumerate(("o","h","l","c","v","tb")): X[n][:,j]=k[:,i]
        X["c"][:,j]=ff(X["c"][:,j],3); X["oi"][:,j]=ff(m[:,0],24); X["b2"][:,j]=ff(b[:,3],6); X["a2"][:,j]=ff(b[:,6],6)
    X["v"]=np.nan_to_num(X["v"]); X["tb"]=np.nan_to_num(X["tb"]); cv=np.cumsum(X["v"].astype("float64"),0); lv=np.zeros(cv.shape,bool); lv[2017:]=(cv[2016:-1]-cv[:-2017])/7>=2e7; X["live"]=lv; X["names"]=names; return X
@njit
def play(e,j,s,o,h,l,c,T,S,lim):
    """result of each trade after costs, bars held, 1 target / -1 stop / 0 time"""
    n=len(e); r=np.full(n,np.nan); b=np.zeros(n,np.int64); w=np.zeros(n,np.int64)
    for q in range(n):
        a=e[q]; k=j[q]; p=o[a,k]
        if not p>0 or a+lim>=len(o): continue
        tp=p*(1+s[q]*T); sl=p*(1-s[q]*S); d=0
        for t in range(a,a+lim):
            hi=h[t,k]; lo=l[t,k]
            if not hi>0: continue
            if (s[q]>0 and lo<=sl) or (s[q]<0 and hi>=sl): r[q]=-S-.0014; w[q]=-1; d=1
            elif (s[q]>0 and hi>=tp*1.0001) or (s[q]<0 and lo<=tp*.9999): r[q]=T-.0009; w[q]=1; d=1
            if d: b[q]=t-a+1; break
        if not d:
            x=c[a+lim-1,k]
            if x>0: r[q]=s[q]*(x/p-1)-.0014; b[q]=lim
    return r,b,w
def tw(x,e):
    ok=np.isfinite(x); x=x[ok]; w=e[ok]//2016; u=np.unique(w); s=np.bincount(np.searchsorted(u,w),x); return (len(x),x.mean(),s.mean()/s.std(ddof=1)*len(s)**.5,(x>0).mean()) if len(u)>4 else (len(x),np.nan,np.nan,np.nan)
def drift(nm,ev,X):
    e,j,s=ev; out=[]; o=X["o"]
    mk=np.nanmean(np.where(X["live"],1,np.nan)) if False else None
    for h in(12,48,96):
        ok=e+h<len(o); x=np.full(len(e),np.nan); x[ok]=s[ok]*(o[e[ok]+h,j[ok]]/o[e[ok],j[ok]]-1); a=tw(x,e); out.append(f"{h//12}h {1e4*a[1]:+6.1f}bp t{a[2]:+.1f}")
    d=len(np.unique(e//288)); print(f"{nm:40s} n {len(e):6d} ({len(e)/max(1,(e.max()-e.min())/288):.1f} a day) long {100*(s>0).mean():.0f}% |"," | ".join(out),flush=True)
EXITS=((.015,.010),(.01,.02),(.03,.015))
def exits(nm,ev,X,lim=96):
    e,j,s=ev
    for T,S in EXITS: r,b,w=play(e,j,s,X["o"],X["h"],X["l"],X["c"],T,S,lim); a=tw(r,e); print(f"     +{100*T:g}/-{100*S:g}%: net {100*a[1]:+.3f}% a trade, won {100*a[3]:.0f}%, t {a[2]:+.2f}, held {np.nanmean(b)*5/60:.1f} h")
def uniq(L): 
    a=np.array(L,dtype=np.int64).reshape(-1,3); return a[:,0],a[:,1],a[:,2]
# ── 1 regret walls ──
@njit
def walls(h,l,c,v,tb,oi,lv,lo,win=864):
    out=[]; brk=[]; G=.0025; N,J=c.shape
    for k in range(J):
        f=c[:,k]; first=np.nanmin(np.where(f>0,f,np.nan)); 
        if not first>0: continue
        nb=int(np.log(np.nanmax(f)/first)/G)+800; B=np.zeros((2,nb)); at=np.zeros(N,np.int64); am=np.zeros(N); sd=np.zeros(N,np.int64); tot=0.0; lvl=np.zeros(2); on=np.zeros(2); lastf=np.full(2,-9999); eat=np.zeros(2,np.int64); watch=np.full(2,-1); wl=np.zeros(2)
        for t in range(1,N):
            if t>=win and am[t-win]>0: B[sd[t-win],at[t-win]]-=am[t-win]; tot-=am[t-win]
            if f[t]>0 and oi[t,k]>0 and oi[t-1,k]>0 and v[t,k]>0:
                a=oi[t,k]-oi[t-1,k]
                if a>0 and a<.05*oi[t,k]: b=int(np.log(f[t]/first)/G)+400; at[t]=b; am[t]=a; sd[t]=0 if tb[t,k]>.5*v[t,k] else 1; B[sd[t],b]+=a; tot+=a
            if t<lo or not lv[t,k] or not f[t]>0 or tot<=0: continue
            for u in range(2):                                        # 0 = wall of trapped buyers above, 1 = floor of trapped sellers below
                s=1 if u==0 else -1
                if on[u]>0:                                            # watched level, first touch
                    hit=(h[t,k]>=lvl[u]) if u==0 else (l[t,k]<=lvl[u])
                    if hit: on[u]=0; lastf[u]=t; watch[u]=t; wl[u]=lvl[u]; eat[u]=0; out.append((t+1,k,-s))
                if watch[u]>0:
                    if s*(f[t]/wl[u]-1)>.001: eat[u]+=1
                    else: eat[u]=0
                    if eat[u]==6: brk.append((t+1,k,s)); watch[u]=-1
                    elif t-watch[u]>48: watch[u]=-1
                if t%12==0 and t-lastf[u]>48:
                    on[u]=0; best=0.0; pb=int(np.log(f[t]/first)/G)+400
                    for d in range(3,17):
                        q=pb+s*d
                        if q<1 or q>=nb-1: continue
                        m=B[u,q-1]+B[u,q]+B[u,q+1]
                        if m>best: best=m; lvl[u]=first*np.exp((q-400+.5)*G)
                    if best>.08*tot: on[u]=1
    return out,brk
# ── 2 breath lines, 3 inheritance ──
@njit
def breath(o,h,l,c,v,lv,lo,SB):
    f15=[(0,0,0)];f25=[(0,0,0)];inh=[(0,0,0)]; N,J=c.shape
    for k in range(J):
        hist=np.full((4,20),np.nan); cnt=np.zeros(4,np.int64); prev=np.nan; pv=np.nan
        for d in range(N//288):
            for s in range(4):
                a=d*288+SB[s]; b=d*288+SB[s+1]; p=o[a,k]; x=hist[s][np.isfinite(hist[s])]; med=np.median(x) if len(x)>=10 else np.nan; up=dn=0.0; E=med*np.sqrt(prev) if prev==prev else np.nan; st=np.zeros((2,2)); pvv=0.0; vv=0.0; done=0; ini=0.0
                for t in range(a,b):
                    if not (h[t,k]>0 and p>0): continue
                    up=max(up,h[t,k]/p-1); dn=max(dn,1-l[t,k]/p); pvv+=c[t,k]*v[t,k]; vv+=v[t,k]
                    if a<lo or t+1>=N or not lv[a,k]: continue
                    if E>0:
                        for q in range(2):
                            m=E*(1.5 if q==0 else 2.5)
                            if m<.004: continue
                            if st[q,0]==0 and up>=m:
                                st[q,0]=1
                                if q==0: f15.append((t+1,k,-1))
                                else: f25.append((t+1,k,1))
                            if st[q,1]==0 and dn>=m:
                                st[q,1]=1
                                if q==0: f15.append((t+1,k,1))
                                else: f25.append((t+1,k,-1))
                    if pv>0 and done==0:
                        g=c[t,k]/pv-1
                        if ini==0:
                            if abs(p/pv-1)>=.005: ini=1.0 if p>pv else -1.0
                            else: done=1
                        if ini!=0 and done==0 and ((ini>0 and l[t,k]<=pv) or (ini<0 and h[t,k]>=pv)): inh.append((t+1,k,int(ini))); done=1
                r=max(up,dn)
                prev=min(max(r/med,.3),3.) if med>0 else np.nan
                if r>0: hist[s,cnt[s]%20]=r; cnt[s]+=1
                pv=pvv/vv if vv>0 else np.nan
    return f15[1:],f25[1:],inh[1:]
def overruled(X,lo):
    o=X["o"]; N=len(o); L=[]
    for a,b,c_ in((0,84,156),(-132,0,84)):                              # Asia-London at 13:00 ; New York+Late - Asia at 07:00
        D=np.arange(max(lo//288,30),N//288); m1=np.stack([o[d*288+b]/o[d*288+a]-1 for d in D]); m2=np.stack([o[d*288+c_]/o[d*288+b]-1 for d in D])
        for i in range(25,len(D)):
            n1=np.nanmedian(np.abs(m1[i-20:i]),0); n2=np.nanmedian(np.abs(m2[i-20:i]),0); q=np.flatnonzero((np.sign(m1[i])!=np.sign(m2[i]))&(np.abs(m1[i])>.7*n1)&(np.abs(m2[i])>.7*n2)&X["live"][D[i]*288+c_]); L+=[(D[i]*288+c_+1,k,int(np.sign(m2[i,k]))) for k in q]
    return uniq(L)
def chosen(X,lo,first=6,top=1):
    o,v,c=X["o"],X["v"],X["c"]; N=len(o); L=[]
    for s in range(4):
        D=np.arange(1,N//288); vv=np.stack([v[d*288+SS[s]:d*288+SS[s]+first].sum(0) for d in D]); mv=np.stack([c[d*288+SS[s]+first-1]/o[d*288+SS[s]]-1 for d in D])
        for i in range(21,len(D)):
            t=D[i]*288+SS[s]+first
            if t<lo or t>=N: continue
            a=vv[i]/(np.median(vv[i-20:i],0)+1); lv=X["live"][t]; own=mv[i]-np.nanmedian(mv[i][lv]) if lv.any() else mv[i]; sg=np.nanstd(mv[i-20:i],0)+1e-9; q=np.where(lv&np.isfinite(own)&(np.abs(own)>1.5*sg),a,0)
            for k in np.argsort(-q)[:top]:
                if q[k]>3: L.append((t+1 if t+1<N else t,k,int(np.sign(own[k]))))
    return uniq(L)
