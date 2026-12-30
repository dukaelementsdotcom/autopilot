"""ranked books and learner. python books4.py discover|validate|exam ; python books4.py learn|learnexam"""
import numpy as np,json,sys,os,time; from scan4 import *; from scipy.stats import rankdata; import warnings; warnings.simplefilter("ignore"); step=sys.argv[1]; t0=time.time(); F="books.json"; HZ=("4 h","24 h")
def ranks(X):
    out=np.full(X.shape,np.nan,np.float32)
    for k in range(K): x=X[:,:,k]; r=rankdata(np.where(np.isfinite(x),x,np.nan),axis=1,nan_policy="omit"); out[:,:,k]=r/np.nanmax(r,1,keepdims=True)
    return out
def data(step):
    T_,R_,Z_=[],[],[]
    for m in months(step): te,X,Z=load(m,step,"FULL","XZ"); k=te%3600==300; T_.append(te[k]); R_.append(ranks(np.array(X[k]))); Z_.append(np.array(Z[k]))
    n=max(x.shape[1] for x in R_); return np.concatenate(T_),np.concatenate(R_),np.concatenate(Z_)
COST=np.full(50,.0019); COST[:10]=.0012
def book(sc,Z):
    """3 highest long, 3 lowest short, no stop; per dollar of all six places; returns (that, the reverse)"""
    ok=np.isfinite(sc)&np.isfinite(Z).all(2); s=np.where(ok,sc,np.nan); few=ok.sum(1)<20; I=np.arange(len(s))[:,None]; hi=np.argpartition(np.where(ok,-s,9),3,1)[:,:3]; lo=np.argpartition(np.where(ok,s,9),3,1)[:,:3]; d=(Z[I,hi].mean(1)-Z[I,lo].mean(1))/2; c=((COST[hi].mean(1)+COST[lo].mean(1))/2)[:,None]; a,b=d-c,-d-c; a[few]=b[few]=np.nan; return a,b
def sc(R,a,b,sj): return R[:,:,a] if a==b else R[:,:,a]+sj*R[:,:,b]
nm=lambda z:f"{'highest' if z['sg']>0 else 'lowest'} 3 of [{names[z['a']]}"+("" if z['a']==z['b'] else (" + " if z['sj']>0 else " - ")+names[z['b']])+f"] long against the opposite 3, {HZ[z['h']]}"
if step=="discover":
    te,R,Z=data(step); broad=json.load(open("picks_FULL.json"))["broad"]; ks=[k for k in range(K) if not broad[k]]; print("hours",len(te),"readings",len(ks),round(time.time()-t0),"s",flush=True); out=[]; ST=[]; wk=te//WK-te[0]//WK; nw=wk.max()+1
    def col(a,b,sj):
        for sg,x in zip((1,-1),book(sc(R,a,b,sj),Z)):
            y=gr(x)
            for h in(0,1): v=y[:,h]; ok=np.isfinite(v); s=np.bincount(wk[ok],v[ok],nw); ST.append(s.astype(np.float32)); out.append((float(s.sum()/np.sqrt((s**2).sum())),float(v[ok].mean()),a,b,sj,sg,h,int(ok.sum())))
    for i,a in enumerate(ks):
        col(a,a,1)
        for b in ks[i+1:]: col(a,b,1); col(a,b,-1)
    S=np.array(ST).T; E=np.random.default_rng(0).choice([-1.,1.],(1000,nw)).astype(np.float32); mx=(E@(S/np.sqrt((S**2).sum(0)))).max(1); o=sorted(out,key=lambda x:-x[0]); print("ranked books:",len(o),"tests | growth above 0:",sum(x[1]>0 for x in o),"| best t",round(o[0][0],2),"| luck's best: middle",round(float(np.median(mx)),2),"95%",round(float(np.quantile(mx,.95)),2),"| above it:",sum(x[0]>np.quantile(mx,.95) for x in o),round(time.time()-t0),"s"); sel=[];cc={}
    for t,g,a,b,sj,sg,h,n in o:
        if g<=0 or t<0 or any(cc.get(x,0)>=4 for x in{a,b}): continue
        for x in{a,b}: cc[x]=cc.get(x,0)+1
        sel.append(dict(t=t,g=g,a=a,b=b,sj=sj,sg=sg,h=h,n=n)); 
        if len(sel)==50: break
    json.dump(dict(pick=sel,luck95=float(np.quantile(mx,.95)),best=o[0][0]),open(F,"w"),indent=0); print("frozen",len(sel)); [print(f"  {nm(z)} | growth {100*z['g']:+.2f}%, t {z['t']:.1f}") for z in sel[:6]]
elif step in("validate","exam"):
    J=json.load(open(F)); R_=J["pick"] if step=="validate" else [z for z in J["pick"] if z["validate_holm"]<=.05 and z["validate_g"]>0]
    if not R_: print("books: nothing to judge in",step); sys.exit()
    if step=="exam": assert "exam_opened" not in J; J["exam_opened"]=True
    te,R,Z=data(step)
    for z in R_: x=book(sc(R,z["a"],z["b"],z["sj"]),Z)[0 if z["sg"]>0 else 1][:,z["h"]]; n,D,g,t,p=test(gr(x),te); z.update({step+"_n":n,step+"_g":float(g),step+"_t":float(t),step+"_p":p,step+"_r":float(np.nanmean(x)),step+"_g15":float(np.nanmean(gr(x,4.5)))})
    for z,h in zip(R_,holm([z[step+"_p"] for z in R_])): z[step+"_holm"]=float(h)
    json.dump(J,open(F,"w"),indent=0); print(f"books {step}: {len(R_)} | growth above 0: {sum(z[step+'_g']>0 for z in R_)} | PASS {sum(z[step+'_holm']<=.05 and z[step+'_g']>0 for z in R_)} | average {100*np.mean([z['g'] for z in R_]):+.2f}% -> {100*np.mean([z[step+'_g'] for z in R_]):+.2f}%"); [print(f"  {nm(z)} | discovery {100*z['g']:+.2f}% t {z['t']:.1f} | {step} net {100*z[step+'_r']:+.3f}%, growth {100*z[step+'_g']:+.2f}% (15x {100*z[step+'_g15']:+.2f}%), t {z[step+'_t']:.1f}, corrected p {z[step+'_holm']:.2f}") for z in sorted(R_,key=lambda z:z[step+"_p"])[:6]]
else:
    import lightgbm as lgb; ex=step=="learnexam"; st="exam" if ex else "validate"; W=[SH.index(x) for x in("4 h","LOCK","gap 24 h")]; T,X,Y=[],[],[]
    for m in months("discover"): te,x,y=load(m,"discover","FULL"); k=te%3600==300; X.append(np.array(x[k]).reshape(-1,K)); Y.append(np.array(y[k][:,:,W]).reshape(-1,3,2)); T.append(np.repeat(te[k],x.shape[1]))
    X,Y=np.concatenate(X),np.concatenate(Y); keep=json.load(open("learn.json"))["pass"] if ex else [0,1,2]; res=[]
    if not keep: print("learner: nothing to judge in the exam"); sys.exit()
    for q in keep:
        M_=[]
        for s in(0,1): y=gr(Y[:,q,s].astype(float)); ok=np.isfinite(y); M_.append(lgb.train(dict(objective="regression",learning_rate=.03,num_leaves=24,min_data_in_leaf=4000,feature_fraction=.4,bagging_fraction=.5,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=2,seed=1),lgb.Dataset(X[ok],y[ok]),250))
        P,G,TT,LQ=[],[],[],[]
        for m in months(st): te,x,y=load(m,st,"FULL"); xx=np.array(x).reshape(-1,K); p=np.array([z.predict(xx) for z in M_]); b=p.argmax(0); yy=np.array(y[:,:,W[q]]).reshape(-1,2); P.append(p.max(0)); G.append(yy[np.arange(len(b)),b]); TT.append(np.repeat(te,x.shape[1])); LQ.append(np.tile(np.arange(x.shape[1])<10,len(te)))
        P,G,TT,LQ=map(np.concatenate,(P,G,TT,LQ)); a_=np.isfinite(G); P,G,TT,LQ=P[a_],G[a_],TT[a_],LQ[a_]                    # coins without prices cannot be traded
        for nme,u in(("FULL",np.ones(len(P),bool)),("LIQUID",LQ)): k=u&(P>=np.quantile(P[u],.99)); n,D,g,t,p=test(gr(G[k].astype(float)),TT[k]); res.append((q,nme,n,g,t,p)); print(f"  learner {SH[W[q]]} {nme}: surest 1% in {st}: {n} moments, promised {100*P[k].mean():+.2f}%, net {100*np.nanmean(G[k]):+.3f}%, growth {100*g:+.2f}% (t {t:.1f}, p {p:.3f})",flush=True)
    if not ex:
        ps=[]
        for nme in("FULL","LIQUID"): r=[z for z in res if z[1]==nme]; h=holm([z[5] for z in r]); print("  corrected",nme,h.round(2)); ps+=[z[0] for z,a in zip(r,h) if a<=.05 and z[3]>0]
        json.dump(dict(**{"pass":sorted(set(ps))}),open("learn.json","w"))
