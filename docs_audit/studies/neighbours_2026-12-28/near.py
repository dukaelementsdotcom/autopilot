import sys,os; HERE_=os.getcwd(); os.chdir("../factory_2026-12-27"); sys.path.insert(0,os.getcwd()); from factory import *; os.chdir(HERE_); import gc
CT=[c for c in COLS if c not in("size","age","toll24","toll8")]; NEW="alike nb1 nb3 nb24 gap1 gap3 gap24 nbcrowd nbcrowd24 nboi24".split(); SHOCK="jstep jalike jcrowd jbig jvol".split()
def neighbours(X,lo,hi):
    """{week start hour: (five nearest, how alike)}, from the 720 hours before"""
    c=X["c"]; W={}
    with np.errstate(all="ignore"): r=np.diff(np.log(c[max(lo-900,0):hi+1]),axis=0,prepend=np.nan); r-=np.nanmedian(r,1,keepdims=True)
    off=max(lo-900,0); first=lo-((lo*H+T0-4*86400)//H)%168
    for w in range(first,hi+1,168):
        a=r[max(w-720-off,0):w-off]; ok=np.isfinite(a).mean(0)>.95; ix=np.flatnonzero(ok)
        if len(ix)<20: continue
        z=np.clip(np.nan_to_num(a[:,ix]),-.05,.05); z=(z-z.mean(0))/(z.std(0)+1e-12); C=z.T@z/len(z); np.fill_diagonal(C,-9); o=np.argsort(-C,1)[:,:5]; N=np.full((c.shape[1],5),-1); S=np.full((c.shape[1],5),np.nan); N[ix]=ix[o]; S[ix]=np.take_along_axis(C,o,1); W[w]=(N,S)
    return first,W
def around(D,X,P,first,W):
    I,K=D.i.values,D.j.values; wk=first+(I-first)//168*168; c=X["c"]; N=np.full((len(D),5),-1); S=np.full((len(D),5),np.nan)
    for w in np.unique(wk):
        if w in W: q=wk==w; N[q]=W[w][0][K[q]]; S[q]=W[w][1][K[q]]
    g=lambda A,b:np.where(N>=0,A[np.maximum(I-b,0)[:,None],N],np.nan); L=np.log
    with np.errstate(all="ignore"):
        import warnings; warnings.simplefilter("ignore"); D["alike"]=np.nanmean(S,1)
        for h in(1,3,24): D[f"nb{h}"]=np.nanmean(g(c,0)/g(c,h)-1,1); D[f"gap{h}"]=c[I,K]/c[I-h,K]-1-D[f"nb{h}"]
        D["move"]=c[I,K]/c[I-24,K]-1; D["rel24"]=D.move-D.mid24; D["nbcrowd"]=np.nanmean(L(g(P["crowd"],0)),1); D["nbcrowd24"]=np.nanmean(L(g(P["crowd"],0)/g(P["crowd"],24)),1); D["nboi24"]=np.nanmean(g(P["oi"],0)/g(P["oi"],24)-1,1)
    cv=np.cumsum(np.nan_to_num(X["v"]).astype(float),0); D["surge"]=(cv[I,K]-cv[I-24,K])/np.maximum((cv[I-24,K]-cv[I-96,K])/3,1); return D.replace([np.inf,-np.inf],np.nan)
def shock(J,first,W,live,lo,hi):
    last={}; jumped={}; E=[]; info=[]; J=J[(J.step.abs()>=.149)].sort_values("i",kind="stable"); allj=[(int(i),int(j)) for i,j in zip(J.i,J.j)]
    for r in J.itertuples():
        i,j=int(r.i),int(r.j); jumped[j]=i
        if not lo<=i<hi: continue
        w=first+(i-first)//168*168
        if w not in W: continue
        for n,s in zip(W[w][0][j],W[w][1][j]):
            if n<0 or not live[i,n] or i-jumped.get(n,-999)<48 or i-last.get(n,-999)<24: continue
            last[n]=i; E.append((i,int(n),1 if r.step>0 else -1,0.)); info.append((i,int(n),r.step,s,r.crowd,r.big,np.log(max(r.vol24,1))))
    return E,pd.DataFrame(info,columns=["i","j"]+SHOCK)
