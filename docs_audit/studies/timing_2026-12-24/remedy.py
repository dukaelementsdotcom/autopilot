from cond_wf import *
def walk(p,B,e,j,X,mx=3,strike=None,bail=None,skip=None,samedir=99,gap=96,T=.03,S=.03,lim=96):
    """the account trade by trade with the remedies; prices bar by bar. strike = bars without that direction after a stop; bail = (bars, loss)"""
    q=np.flatnonzero(np.abs(p)>=B); 
    if skip is not None: q=q[~skip[q]]
    q=q[np.lexsort((-np.abs(p[q]),e[q]))]; o,h,l,c=X["o"],X["h"],X["l"],X["c"]; op=[]; last={}; ban={1:-1,-1:-1}; out=[]
    for i in q:
        t=e[i]; k=j[i]; sd=1 if p[i]>0 else -1
        for x in op:
            if x[0]<=t and x[2]=="stop" and not x[3]: ban[x[1]]=max(ban[x[1]],x[0]+(strike or 0)); x[3]=True
        op=[x for x in op if x[0]>t]
        if len(op)>=mx or t-last.get(k,-9999)<gap or t<ban[sd] or sum(x[1]==sd for x in op)>=samedir or t+lim>=len(o) or not o[t,k]>0: continue
        a=o[t,k]; H_,L_,C_2=h[t:t+lim,k],l[t:t+lim,k],c[t:t+lim,k]; bad=(L_<=a*(1-S)) if sd>0 else (H_>=a*(1+S)); good=(H_>=a*(1+T)*1.0001) if sd>0 else (L_<=a*(1-T)*.9999); ib=np.argmax(bad) if bad.any() else 9999; ig=np.argmax(good) if good.any() else 9999; end_=lim; how="time"; r=sd*(C_2[-1]/a-1)-.0014
        if ib<=ig and ib<9999: end_=ib+1; how="stop"; r=-S-.0014
        elif ig<9999: end_=ig+1; how="target"; r=T-.0009
        if bail and end_>bail[0] and sd*(C_2[bail[0]-1]/a-1)<=-bail[1]: end_=bail[0]; how="stop"; r=sd*(C_2[bail[0]-1]/a-1)-.0014
        if not np.isfinite(r): continue
        op.append([t+end_,sd,how,False]); last[k]=t; out.append((t,k,sd,r,end_))
    return np.array(out)
def worst(t): d=t[:,0]//288; u=np.unique(d); v=np.array([t[d==k,3].sum() for k in u]); return f"worst day {100*v.min():.0f}%, losing days {(v<0).mean():.0%}, sum {100*t[:,3].sum():.0f}%"
def acc(t,L=10): 
    eq=pk=500.;dd=0
    for _,r in sorted((a+h,r) for a,_,_,r,h in t): eq*=1+.3*L*r; pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return f"$500 -> ${eq:,.0f}, fell {100*dd:.0f}%"
if __name__=="__main__":
    z=np.load("/home/claude/inv/cond_ex.npz"); Y,e,j,nm=z["Y"],z["e"],z["j"],[str(x) for x in z["nm"]]; w=np.load("/home/claude/inv/cond_wf24.npz"); X=data(idx(2025,1,1)); p=np.where(e>=idx(2024,1,1),w["p"],np.nan); B=bar(w["p"],e,1); fr=np.nan_to_num(Y[:,nm.index("busy")])>1.; hr=(e%288)/12
    for nm_,kw in (("as it was",{}),("R1 one strike 8 h",dict(strike=96)),("R1 one strike 24 h",dict(strike=288)),("R2 bail out 60 min -1%",dict(bail=(12,.01))),("R2 bail out 30 min -1%",dict(bail=(6,.01))),("R3 no frenzy",dict(skip=fr)),("R4 max 2 one way",dict(samedir=2)),("R4 max 1 one way",dict(samedir=1)),("R1 8h + R3",dict(strike=96,skip=fr)),("R1 24h + R3",dict(strike=288,skip=fr)),("R1 24h + R4 max 1",dict(strike=288,samedir=1)),("R1 8h + R2 60",dict(strike=96,bail=(12,.01)))):
        t=walk(p,B,e,j,X,**kw); rep(nm_,t,(2024,)); print("        ",worst(t),"|",acc(t))
