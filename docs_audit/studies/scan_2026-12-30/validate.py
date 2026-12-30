import numpy as np,json,time,lightgbm as lgb; from scipy.stats import t as Td; import warnings; warnings.simplefilter("ignore")
G=np.load("G.npy"); X=np.load("X.npy",mmap_mode="r"); Y=np.load("Y.npy",mmap_mode="r"); B=np.load("B.npy",mmap_mode="r"); FN=json.load(open("X.json")); J=json.load(open("Y.json")); names=J["names"]; te=G+300; DISC=(te>=1794441600)&(te<1796688000); VAL=te>=1796860800; LONGS=("MID","RUNNER","LOCK","TRAIL","gap 24 h","gap LOCK")
gr=lambda r:np.log1p(np.maximum(6*r,-.95))
def test(y,t,long):
    """growth a moment and one-sided p; days (3-day blocks for shapes that hold longer) are the independent pieces"""
    ok=np.isfinite(y); y,t=y[ok],t[ok]
    if len(y)<10: return len(y),np.nan,np.nan,1.
    b=t//(86400*(3 if long else 1)); u,i=np.unique(b,return_inverse=True); s=np.bincount(i,y); n=np.bincount(i); m=y.mean(); D=len(u); se=np.sqrt(D/(D-1)*((s-m*n)**2).sum())/len(y); return len(y),m,m/se,float(Td.sf(m/se,D-1))
def holm(p): o=np.argsort(p); out=np.empty(len(p)); w=0.; m=len(p); 
def holm(p):
    p=np.asarray(p); o=np.argsort(p); out=np.empty(len(p)); w=0.
    for i,k in enumerate(o): w=max(w,min(1.,p[k]*(len(p)-i))); out[k]=w
    return out
P50=json.load(open("pick50.json")); R=[]
for z in P50:
    m=np.array(B[:,:,z["i"]])&np.array(B[:,:,z["j"]]); a,b=np.nonzero(m&VAL[:,None]); r=np.array(Y[:,:,z["w"],z["s"]])[a,b]; n,g,t,p=test(gr(r),te[a],z["shape"] in LONGS); ra,rb=np.nonzero(m&DISC[:,None]); z.update(vn=n,vg=g,vt=t,vp=p,vr=float(np.nanmean(r)) if n else np.nan,dr=float(np.nanmean(np.array(Y[:,:,z["w"],z["s"]])[ra,rb])))
H=holm([z["vp"] for z in P50]); [z.update(holm=float(h)) for z,h in zip(P50,H)]; json.dump(P50,open("valid50.json","w"),indent=0,default=float)
print("TEST B: of 50, growth above 0 in weeks 5-7:",sum(z["vg"]>0 for z in P50),"| p<5% before correction:",sum(z["vp"]<.05 for z in P50),"| after:",sum(z["holm"]<=.05 for z in P50),"| growth a trade, average of the 50: discovery %+.2f%%, validation %+.2f%%"%(100*np.mean([z["g"] for z in P50]),100*np.nanmean([z["vg"] for z in P50])))
for z in sorted(P50,key=lambda z:z["vp"])[:12]: print(f"  {z['side']} {z['shape']}: {z['a']} + {z['b']} | weeks 1-4: {z['n']} moments, {100*z['dr']:+.2f}% net, growth {100*z['g']:+.2f}% | weeks 5-7: {z['vn']}, {100*z['vr']:+.2f}% net, growth {100*z['vg']:+.2f}%, t {z['vt']:.1f}, p {z['vp']:.3f}, corrected {z['holm']:.2f}")
# ranked books: long 3 strongest, short 3 weakest; forward moves from the time shapes of the coin alone (stop-free moves are not saved: use "gap" shapes, long side minus costs is in them)
print("\nRANKED BOOKS"); hz=[names.index(x) for x in("gap 1 h","gap 4 h","gap 12 h","gap 24 h")]; st=np.flatnonzero(te%1800==0); Z=np.array(X[st]); from scipy.stats import rankdata
broad=[k for k in range(Z.shape[2]) if np.nanmax(np.nanstd(Z[:,:,k],1))<1e-9]; ks=[k for k in range(Z.shape[2]) if k not in broad]; Rk=np.stack([np.where(np.isfinite(Z[:,:,k]),rankdata(np.where(np.isfinite(Z[:,:,k]),Z[:,:,k],np.nan),axis=1,nan_policy="omit"),np.nan) for k in ks],2).astype(np.float32); Rk/=np.nanmax(Rk,1,keepdims=True); L_=np.array(Y[st][:,:,hz,0]); S_=np.array(Y[st][:,:,hz,1]); dv=te[st]; dm,vm=DISC[st],VAL[st]; A=np.nan_to_num(L_); Sx=np.nan_to_num(S_); I_=np.arange(len(st))[:,None]; out=[]
def book(sc):
    s=np.where(np.isfinite(sc),sc,np.nan); nn=np.isfinite(sc).sum(1)>=20; a=np.argpartition(np.where(np.isnan(s),9,s),3,1)[:,:3]; b=np.argpartition(np.where(np.isnan(s),9,-s),3,1)[:,:3]; r=L_[I_,b].mean(1)+S_[I_,a].mean(1)+2*hf; w=L_[I_,a].mean(1)+S_[I_,b].mean(1)+2*hf; r[~nn]=np.nan; w[~nn]=np.nan; return r,w       # long the high ones, short the low ones; the ten cancel, but both sides' costs of the ten stay in: corrected below
hf=.0007+.0001                                                                       # cost of the basket half that a real book does not pay (it holds no basket): 2 fees + spread of the ten, per dollar of the pair
def col(r,name):
    for q in range(4):
        for sg in(1,-1):
            x=r[0 if sg>0 else 1][:,q]
            y=gr(x); n,g,t,p=test(y[dm],dv[dm],q==3); out.append((t,g,name,q,sg,n))
# cost of one side of a coin (coin half) for the reversed book: long + short of the same coin = -(all costs of both)
t0=time.time(); cache={}
for i,k in enumerate(ks):
    cache[(i,i)]=1; col(book(Rk[:,:,i]),(i,i,1))
for i in range(len(ks)):
    for j in range(i+1,len(ks)):
        for sj in(1,-1): col(book(Rk[:,:,i]+sj*Rk[:,:,j]),(i,j,sj))
    if time.time()-t0>330: print("stopped at",i); break
out.sort(key=lambda x:-x[0]); print("tests",len(out),"| growth above 0 in weeks 1-4:",sum(o[1]>0 for o in out),"| best t",round(out[0][0],2),"| t>3",sum(o[0]>3 for o in out),round(time.time()-t0),"s"); sel=[];cc={}
for o in out:
    if o[1]<=0: continue
    a,b,_=o[2]
    if any(cc.get(x,0)>=4 for x in{a,b}): continue
    for x in{a,b}: cc[x]=cc.get(x,0)+1
    sel.append(o)
    if len(sel)==50: break
V=[]
for t,g,(a,b,sj),q,sg,n in sel:
    x=book(Rk[:,:,a] if a==b else Rk[:,:,a]+sj*Rk[:,:,b])[0 if sg>0 else 1][:,q]; vn,vg,vt,vp=test(gr(x[vm]),dv[vm],q==3); V.append(dict(name=f"{'high' if sg>0 else 'low'} [{FN[ks[a]]}{'' if a==b else (' + ' if sj>0 else ' - ')+FN[ks[b]]}] against the opposite, {('1 h','4 h','12 h','24 h')[q]}",g=g,t=t,vg=vg,vt=vt,vp=vp,dr=float(np.nanmean(x[dm])),vr=float(np.nanmean(x[vm]))))
if V:
    H=holm([v["vp"] for v in V]); [v.update(holm=float(h)) for v,h in zip(V,H)]; json.dump(V,open("valid_books.json","w"),indent=0,default=float); print("frozen",len(V),"| above 0 in weeks 5-7:",sum(v["vg"]>0 for v in V),"| passes:",sum(v["holm"]<=.05 for v in V)); 
    for v in sorted(V,key=lambda v:v["vp"])[:7]: print(f"  {v['name']} | weeks 1-4 {100*v['dr']:+.2f}% net, growth {100*v['g']:+.2f}% (t {v['t']:.1f}) | weeks 5-7 {100*v['vr']:+.2f}% net, growth {100*v['vg']:+.2f}% (t {v['vt']:.1f}), corrected p {v['holm']:.2f}")
print("\nLEARNER"); si=np.arange(0,len(te),3); d=np.flatnonzero(DISC); d=d[d%3==0]; vv=np.flatnonzero(VAL); vv=vv[vv%1==0]; Xd=np.array(X[d]).reshape(-1,X.shape[2]); Xv=np.array(X[vv]).reshape(-1,X.shape[2]); tv=np.repeat(te[vv],X.shape[1]); q=[]
for nm in("1 h","4 h","LOCK","gap 24 h"):
    w=names.index(nm); pr=[];yy=[]
    for s in(0,1): y=gr(np.array(Y[d][:,:,w,s]).ravel()); ok=np.isfinite(y); m=lgb.train(dict(objective="regression",learning_rate=.03,num_leaves=16,min_data_in_leaf=1500,feature_fraction=.4,bagging_fraction=.5,bagging_freq=1,lambda_l2=50,verbose=-1,num_threads=2,seed=1),lgb.Dataset(Xd[ok],y[ok]),200); pr.append(m.predict(Xv)); yy.append(gr(np.array(Y[vv][:,:,w,s]).ravel()))
    pr,yy=np.array(pr),np.array(yy); b=pr.argmax(0); best=pr.max(0); y=yy[b,np.arange(len(b))]; k=best>=np.quantile(best,.99); n,g,t,p=test(y[k],tv[k],nm in LONGS); q.append(p); print(f"  {nm}: surest 1% in weeks 5-7: {n} moments, promised growth {100*best[k].mean():+.2f}%, got {100*g:+.2f}% (t {t:.1f}, p {p:.2f}), short {b[k].mean():.0%}",flush=True)
print("  corrected p",holm(q).round(2))
