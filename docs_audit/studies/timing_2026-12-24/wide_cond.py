"""the Wide Conductor. steps: models | scores | judge"""
import inspect; from daily import *; import cond as CD; from scipy.stats import t as Tt
F="/home/claude/inv"; END=idx(2026,12,1); G0=idx(2025,1,1); A0=G0-22*288; Q=qstart((2025,1),(2026,10)); STOP=idx(2026,12,24)
src=inspect.getsource(CD.table)
def rp(a,b):
    global src; assert src.count(a)==1,(a,src.count(a)); src=src.replace(a,b)
rp("np.nanmedian(np.where(lv,x,np.nan),1)","np.nanmedian(np.where(lv,x,np.nan)[:,:REF],1)"); rp('b=np.where(lv,A["breath"],np.nan)','b=np.where(lv,A["breath"],np.nan)[:,:REF]'); rp("(g//288+3)%7","((g+A0)//288+3)%7"); rp("q=lv.copy(); q[:,btc]&=True","q=lv.copy(); q[:,:SKIP]=False"); src=src.replace("def table(","def tableW(")
G=dict(vars(CD)); G.update(REF=51,A0=A0,SKIP=51); exec(src,G); tableW=G["tableW"]
def window(names):
    X=data(STOP); X={k:(v[A0:] if isinstance(v,np.ndarray) else v) for k,v in X.items()}; J=len(names); n=len(X["c"])
    if not J: return X
    N={k:np.full((n,J),np.nan,"float32") for k in("o","h","l","c","v","tb","oi","b2","a2")}
    for q,s in enumerate(names):
        z=np.load(f"{F}/wide2/{s}.npz"); k=z["k"][:n]; m=len(k)
        for i,x in enumerate(("o","h","l","c","v","tb")): N[x][:m,q]=k[:,i]
        N["c"][:,q]=ff(N["c"][:,q],3); N["oi"][:m,q]=ff(z["oi"][:n],24); N["b2"][:m,q]=ff(z["b2"][:n],6); N["a2"][:m,q]=ff(z["a2"][:n],6)
    N["v"]=np.nan_to_num(N["v"]); N["tb"]=np.nan_to_num(N["tb"]); cv=np.cumsum(N["v"].astype("float64"),0); lv=np.zeros(cv.shape,bool); lv[2017:]=(cv[2016:-1]-cv[:-2017])/7>=2e7; N["live"]=lv
    return {**{k:np.hstack([X[k],N[k]]) for k in N},"names":list(X["names"])+list(names)}
def score(MD,Y,e):
    p=np.full(len(e),np.nan)
    for a,b,ms in zip(Q,Q[1:]+[STOP],MD): te=(e>=a)&(e<b); p[te]=np.mean([m.predict(Y[te]) for m in ms],0) if te.any() else 0
    return p
def models(): return [[lgb.Booster(model_file=f"{F}/mdl/{a}_{s}.txt") for s in(1,2,3)] for a in Q]
if __name__=="__main__" and sys.argv[1]=="models":
    os.makedirs(F+"/mdl",exist_ok=True); X=data(STOP); Y,nm,e,j=table(X,idx(2023,1,20)); z=np.load(F+"/cond_judge.npz"); y=z["Lo"]-z["Sh"]; assert (z["e"]==e).all()
    for a in Q:
        if os.path.exists(f'{F}/mdl/{a}_3.txt'): continue
        q=(e<a-97)&np.isfinite(y); lim=np.nanpercentile(np.abs(y[q]),99.5); D=lgb.Dataset(Y[q],np.clip(y[q],-lim,lim),free_raw_data=False)
        for s in(1,2,3): lgb.train({**P,"seed":s},D,300).save_model(f"{F}/mdl/{a}_{s}.txt")
        print(a,flush=True)
    t=e>=Q[0]; p=score(models(),Y[t],e[t]); print("same scores as before, largest difference",np.nanmax(abs(p-z["p"][t]))); np.savez(F+"/par.npz",Y=Y[t][::7],e=e[t][::7],j=j[t][::7],nm=np.array(nm))
if __name__=="__main__" and sys.argv[1]=="parity":
    X=window([]); G["SKIP"]=0; exec(src,G); Y,nm,e,j=G["tableW"](X,22*288); z=np.load(F+"/par.npz"); key=lambda e,j:e*1000+j; k=key(e+A0,j); o=np.argsort(k); w=o[np.searchsorted(k[o],key(z["e"],z["j"]))]; assert (k[w]==key(z["e"],z["j"])).all()
    a,b=Y[w],z["Y"]; d=np.nanmedian(abs(a-b),0)/(np.nanstd(b,0)+1e-12); cr=[np.corrcoef(np.nan_to_num(a[:,i]),np.nan_to_num(b[:,i]))[0,1] for i in range(59)]; print("readings that differ:",[(nm[i],round(float(cr[i]),4)) for i in range(59) if not cr[i]>.999]); M=models(); print("score correlation",np.corrcoef(score(M,a,z["e"]),score(M,b,z["e"]))[0,1])
if __name__=="__main__" and sys.argv[1]=="scores":
    M=models(); L=sorted(f[:-4] for f in os.listdir(F+"/wide2")); part,parts=int(sys.argv[2]),int(sys.argv[3]); O_=[]
    for q in range(0,len(L),50):
        if (q//50)%parts!=part: continue
        g=f"{F}/wsc_{q}.npz"
        if os.path.exists(g): continue
        nn=L[q:q+50]; X=window(nn); Y,nm,e,j=tableW(X,22*288); p=score(M,Y,e+A0); T=ruler(Y,nm); c3=np.full(len(e),.03); r=results(X,Y,nm,e,j,c3,c3); np.savez(g,p=p,e=e+A0,j=np.array([X["names"][x] for x in j]),L=r[0],S=r[1],hl=r[2],hs=r[3]); print(q,len(e),flush=True); del X,Y
