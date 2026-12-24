import sys; from trial import *
def held(sc,lv,r8,k,n,gate=None,cost=COST):
    """real portfolio: the book of a decision is kept for n steps of 8 h (n sleeves), only the CHANGE of the total position pays; r8 = return of each coin over the next 8 h. gives net, gross, turnover per 8 h per dollar held"""
    T,J=sc.shape; W=np.zeros((T,J))
    for a in range(T):
        i=np.flatnonzero(lv[a]&np.isfinite(sc[a]))
        if len(i)<15: continue
        o=i[np.argsort(sc[a,i],kind="stable")]; L=o[-k:]; S=o[:k]
        if gate is not None: L=L[gate[a,L]>0]; S=S[gate[a,S]<0]
        W[a,L]=.5/k; W[a,S]=-.5/k
    H=np.array([W[max(0,a-n+1):a+1].sum(0)/n for a in range(T)]); r=np.nan_to_num(r8); g=(H*r).sum(1); tn=np.abs(np.diff(np.vstack([np.zeros(J),H]),axis=0)).sum(1); return g-tn*cost/2,g,tn,H
def show(nm,x,wk,yr,ys):
    net,g,tn,H=x; s=np.array([net[wk==w].sum() for w in np.unique(wk)]); gs=np.array([g[wk==w].sum() for w in np.unique(wk)]); used=np.abs(H).sum(1).mean(); eq=np.cumsum(net); print(f"{nm:34s} a year: gross {g.mean()*1095*100:+6.1f}% net {net.mean()*1095*100:+6.1f}% | t gross {gs.mean()/gs.std(ddof=1)*len(gs)**.5:+.2f} net {s.mean()/s.std(ddof=1)*len(s)**.5:+.2f} | turnover/8h {tn.mean():.2f} money used {used:.2f} | deepest fall {100*(np.maximum.accumulate(eq)-eq).max():.1f}% | net by year",[round(float(net[yr==y].mean()*109500),1) for y in ys],flush=True)
if __name__=="__main__":
    z=np.load("/home/claude/inv/concepts_explore.npz"); SS={k:z[k] for k in KEYS}; LV=z["LV"]; E=z["E"]; wk=E//2016; yr=np.where(E<idx(2024,1,1),2023,2024); r=z["R8"]
    Z=np.array([np.nan_to_num(np.array([zx(np.where(l,x,np.nan)) for x,l in zip(SS[k],LV)])) for k in KEYS]); print(KEYS); print(np.round(np.corrcoef(Z.reshape(6,-1)),2))
    use=("heal","habit","weight","reason","door"); s,g=tribunal(SS,LV,{},use); s4=sum(Z[KEYS.index(k)] for k in use); print("agreeing coins per decision",np.abs(g*LV).sum(1).mean())
    for n in(1,3):
        for k in("habit","weight","reason","door"): show(f"{k} {n*8}h",held(SS[k],LV,r,5,n),wk,yr,(2023,2024))
        show(f"TRIBUNAL all agree {n*8}h",held(s,LV,r,5,n,g),wk,yr,(2023,2024)); show(f"plain sum of five {n*8}h",held(np.where(LV,s4,np.nan),LV,r,5,n),wk,yr,(2023,2024))
