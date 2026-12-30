"""python scan4.py discover|validate|exam FULL|LIQUID   -- each step reads only its own years; exam only takes what passed validation"""
import numpy as np,json,sys,time,glob,os,datetime as dt; from scipy.stats import t as Td; t0=time.time(); M="/home/claude/y4/m/"; names=json.load(open(M+"names.json")); K=len(names)
SH=["1 h","4 h","12 h","24 h","MID","RUNNER","LOCK","TRAIL","ADAPT","gap 1 h","gap 4 h","gap 24 h","gap LOCK"]; ts=lambda s:int(dt.datetime.fromisoformat(s+"T00:00:00+00:00").timestamp())
SPLIT=dict(discover=(ts("2022-11-01"),ts("2024-10-29")),validate=(ts("2024-11-01"),ts("2025-10-29")),exam=(ts("2025-11-01"),ts("2026-11-06"))); WK=7*86400
gr=lambda r,L=6.:np.log1p(np.maximum(L*r,-.95))
def months(step): a,b=SPLIT[step]; return [m for m in sorted(f[-11:-4] for f in glob.glob(M+"X_*.npy")) if ts(m+"-01")<b and ts(m+"-01")>=a-86400]
def load(m,step,u,what="XY"):
    a,b=SPLIT[step]; T=np.load(M+f"T_{m}.npy"); k=(T>=a)&(T<b); n=50 if u=="FULL" else 10; return [T[k]]+[np.load(M+f"{q}_{m}.npy",mmap_mode="r")[k][:,:n] for q in what]
def broadcast(X): return [bool(np.nanmax(np.nanmax(X[:,:,k],1)-np.nanmin(X[:,:,k],1))==0) for k in range(K)]
def conds(X,te,thr,broad):
    B=[]
    for k in range(K):
        x=X[:,:,k]; q=thr[k]; B+=[x<=q[0],x<=q[1],x>=q[2],x>=q[3]]
        if not broad[k]: ok=np.isfinite(x); B+=[(np.argsort(np.argsort(np.where(ok,x,np.inf),1),1)<3)&ok,(np.argsort(np.argsort(np.where(ok,-x,np.inf),1),1)<3)&ok]
    hr=(te//3600)%24; wd=(te//86400+4)%7; one=np.ones(X.shape[1],bool)
    for a in range(0,24,4): B.append(((hr>=a)&(hr<a+4))[:,None]&one)
    B.append(((wd==0)|(wd==6))[:,None]&one); return np.stack(B,2)
def labels(broad):
    L=[]
    for k,n in enumerate(names):
        L+=[(k,f"{n} {x}") for x in("lowest 5%","lowest 15%","highest 15%","highest 5%")]
        if not broad[k]: L+=[(k,f"{n} 3 lowest coins"),(k,f"{n} 3 highest coins")]
    return L+[(1000,f"{a}-{a+4} h UTC") for a in range(0,24,4)]+[(1000,"weekend")]
def test(y,t):
    ok=np.isfinite(y); y,t=y[ok],t[ok]
    if len(y)<10: return len(y),0,np.nan,np.nan,1.
    u,i=np.unique(t//WK,return_inverse=True); D=len(u)
    if D<5: return len(y),D,y.mean(),np.nan,1.
    s=np.bincount(i,y); n=np.bincount(i); m=y.mean(); se=np.sqrt(D/(D-1)*((s-m*n)**2).sum())/len(y); return len(y),D,m,m/se,float(Td.sf(m/se,D-1))
def holm(p):
    p=np.asarray(p); o=np.argsort(p); out=np.empty(len(p)); w=0.
    for i,k in enumerate(o): w=max(w,min(1.,p[k]*(len(p)-i))); out[k]=w
    return out
def discover(u):
    ms=months("discover"); print(u,"discovery",ms[0],"-",ms[-1],len(ms),"months",flush=True); Q=[load(m,"discover",u,"X")[1][::4].reshape(-1,K) for m in ms]; A=np.concatenate(Q); del Q; thr=[np.nanquantile(A[:,k],[.05,.15,.85,.95]).tolist() for k in range(K)]; del A
    broad=broadcast(np.array(load(ms[5],"discover",u,"X")[1])[::20]); L=labels(broad); fam=np.array([a for a,_ in L]); lab=[b for _,b in L]; P=len(L); iu,ju=np.triu_indices(P); good=(iu==ju)|(fam[iu]!=fam[ju]); iu,ju=iu[good],ju[good]; W0=SPLIT["discover"][0]//WK; nw=SPLIT["discover"][1]//WK-W0+1
    print("conditions",P,"singles and pairs",len(iu),"tests",len(iu)*26,round(time.time()-t0),"s",flush=True); S=np.zeros((nw,13,2,len(iu)),np.float32); N=np.zeros((nw,13,len(iu)),np.int32)
    for m in ms:
        te,X,Y=load(m,"discover",u); B=conds(X,te,thr,broad); w_=te//WK-W0
        for w in np.unique(w_):
            k=w_==w; b=B[k].reshape(-1,P).astype(np.float32); y=Y[k].reshape(-1,13,2)
            for q in range(13):
                ok=np.isfinite(y[:,q]).all(1); bb=b[ok]; N[w,q]+=(bb.T@bb)[iu,ju].astype(np.int32)
                for s in(0,1): S[w,q,s]+=(bb.T@(bb*gr(y[ok,q,s])[:,None].astype(np.float32)))[iu,ju]
        print(m,round(time.time()-t0),"s",end=" | ",flush=True)
    n=N.sum(0); nd=(N>0).sum(0); ok=(n>=300)&(nd>=40); ok2=np.repeat(ok[:,None],2,1); mean=S.sum(0)/np.maximum(n[:,None],1); t=S.sum(0)/np.sqrt((S.astype(np.float64)**2).sum(0)+1e-12); t=np.where(ok2,t,-99); base=[(SH[q],round(100*float(mean[q,s].max()),2)) for q in range(13) for s in(0,1)]
    print("\nvalid tests",int(ok2.sum()),"| growth above 0:",int(((mean>0)&ok2).sum()),"| t>2:",int((t>2).sum()),"| t>3:",int((t>3).sum()),"| t>4:",int((t>4).sum()),"| best t",round(float(t.max()),2),flush=True)
    rng=np.random.default_rng(0); x=np.flatnonzero(ok2.ravel()); mx=np.full(1000,-9.); E=rng.choice([-1.,1.],(1000,nw)).astype(np.float32); SS=S.reshape(nw,-1)
    for a in range(0,len(x),40000): F=SS[:,x[a:a+40000]]; mx=np.maximum(mx,(E@(F/np.sqrt((F.astype(np.float64)**2).sum(0)+1e-12).astype(np.float32))).max(1))
    print("TEST A: luck's best: middle",round(float(np.median(mx)),2),"95%",round(float(np.quantile(mx,.95)),2),"| above it:",int((t>np.quantile(mx,.95)).sum()),"| p of the best",float(np.mean(mx>=t.max())),flush=True)
    sel=[];c1={};c2={}; tr=np.where(mean>0,t,-99).ravel(); top=np.argsort(-tr)[:400000]
    for z in top:
        if tr[z]<0: break
        w,s,p=(int(v) for v in np.unravel_index(z,t.shape)); a,b=sorted((int(fam[iu[p]]),int(fam[ju[p]]))); k2=[(v,w) for v in{a,b}]
        if c1.get((a,b),0)>=3 or any(c2.get(v,0)>=3 for v in k2): continue
        c1[(a,b)]=c1.get((a,b),0)+1
        for v in k2: c2[v]=c2.get(v,0)+1
        sel.append(dict(side="long" if s==0 else "short",shape=SH[w],a=lab[iu[p]],b=lab[ju[p]],i=int(iu[p]),j=int(ju[p]),w=w,s=s,n=int(n[w,p]),weeks=int(nd[w,p]),g=float(mean[w,s,p]),t=float(t[w,s,p]),above_luck=bool(t[w,s,p]>np.quantile(mx,.95))))
        if len(sel)==50: break
    json.dump(dict(thr=thr,broad=broad,pick=sel,luck95=float(np.quantile(mx,.95)),luck50=float(np.median(mx)),best=float(t.max())),open(f"picks_{u}.json","w"),indent=0); print("frozen",len(sel)); show(sel[:8],"")
def show(R,step):
    for z in R: print(f"  {z['side']} {z['shape']}: {z['a']}"+("" if z['a']==z['b'] else f" + {z['b']}")+f" | discovery {z['n']} moments, {z['weeks']} weeks, growth {100*z['g']:+.2f}%, t {z['t']:.1f}"+(f" | {step} {z[step+'_n']} moments, net {100*z[step+'_r']:+.3f}%, growth {100*z[step+'_g']:+.2f}% (15x {100*z[step+'_g15']:+.2f}%), t {z[step+'_t']:.1f}, corrected p {z[step+'_holm']:.2f}" if step else ""),flush=True)
def judge(u,step,R,J):
    """R: rules to judge on the years of `step`"""
    col=[([],[]) for _ in R]
    for m in months(step):
        te,X,Y=load(m,step,u); B=conds(X,te,J["thr"],J["broad"])
        for z,(ys,tt) in zip(R,col): a,b=np.nonzero(B[:,:,z["i"]]&B[:,:,z["j"]]); ys.append(np.asarray(Y[a,b,z["w"],z["s"]])); tt.append(te[a])
    for z,(ys,tt) in zip(R,col): y=np.concatenate(ys).astype(float); t=np.concatenate(tt); n,D,g,tv,p=test(gr(y),t); z.update({step+"_n":n,step+"_weeks":D,step+"_g":float(g),step+"_t":float(tv),step+"_p":p,step+"_r":float(np.nanmean(y)) if n else np.nan,step+"_g15":float(np.nanmean(gr(y,4.5))) if n else np.nan})
    for z,h in zip(R,holm([z[step+"_p"] for z in R])): z[step+"_holm"]=float(h)
    return R
if __name__=="__main__":
    step,u=sys.argv[1:3]; f=f"picks_{u}.json"
    if step=="discover": discover(u); sys.exit()
    J=json.load(open(f)); R=J["pick"] if step=="validate" else [z for z in J["pick"] if z.get("validate_holm",1)<=.05 and z["validate_g"]>0]
    if step=="exam": assert "exam_opened" not in J,"the exam is opened once"; J["exam_opened"]=dt.datetime.utcnow().isoformat()
    if not R: print(u,"nothing passed validation: the Final Exam stays closed"); json.dump({k:v for k,v in J.items() if k!="exam_opened"},open(f,"w"),indent=0); sys.exit()
    judge(u,step,R,J); json.dump(J,open(f,"w"),indent=0); print(f"{u} {step}: {len(R)} judged | growth above 0: {sum(z[step+'_g']>0 for z in R)} | p<5% before correction: {sum(z[step+'_p']<.05 for z in R)} | PASS: {sum(z[step+'_holm']<=.05 and z[step+'_g']>0 for z in R)} | average growth a trade {100*np.mean([z['g'] for z in R]):+.2f}% -> {100*np.nanmean([z[step+'_g'] for z in R]):+.2f}%"); show(sorted(R,key=lambda z:z[step+"_p"])[:8],step)
