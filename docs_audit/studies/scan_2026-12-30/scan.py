import numpy as np,json,time,gc,sys; t00=time.time(); G=np.load("G.npy"); X=np.load("X.npy",mmap_mode="r"); Yr=np.load("Y.npy",mmap_mode="r"); FN=json.load(open("X.json")); J=json.load(open("Y.json")); names,coins=J["names"],J["coins"]; T,C,K=X.shape; te=G+300
DISC=(te>=1794441600)&(te<1796688000); VAL=te>=1796860800                                   # Nov 12 - Dec 7 inclusive | from Dec 10
import datetime as d_; print("discovery",d_.datetime.utcfromtimestamp(te[DISC][0]),d_.datetime.utcfromtimestamp(te[DISC][-1]),"| validation",d_.datetime.utcfromtimestamp(te[VAL][0]),d_.datetime.utcfromtimestamp(te[VAL][-1]))
B=[];lab=[]
for k,nm in enumerate(FN):
    x=np.array(X[:,:,k]); y=x[DISC]; y=y[np.isfinite(y)]; q=np.quantile(y,[.05,.15,.85,.95]); broad=np.nanmax(np.nanstd(x[DISC][::50],1))<1e-9
    for s,p,m in(("<","5%",x<=q[0]),("<","15%",x<=q[1]),(">","15%",x>=q[2]),(">","5%",x>=q[3])): B.append(m); lab.append((k,f"{nm} {'lowest' if s=='<' else 'highest'} {p}"))
    if not broad:
        z=np.where(np.isfinite(x),x,np.nan); lo=np.argsort(np.argsort(np.where(np.isnan(z),np.inf,z),1),1)<3; hi=np.argsort(np.argsort(np.where(np.isnan(z),np.inf,-z),1),1)<3; ok=np.isfinite(z)
        B.append(lo&ok); lab.append((k,f"{nm} 3 lowest coins")); B.append(hi&ok); lab.append((k,f"{nm} 3 highest coins"))
hr=(te//3600)%24; wd=((te//86400)+4)%7
for a in range(0,24,4): B.append(np.repeat(((hr>=a)&(hr<a+4))[:,None],C,1)); lab.append((1000,f"{a}-{a+4} h UTC"))
B.append(np.repeat(((wd==0)|(wd==6))[:,None],C,1)); lab.append((1000,"weekend"))
B=np.stack(B,2); Pn=B.shape[2]; fam=np.array([a for a,_ in lab]); lab=[b for _,b in lab]; np.save("B.npy",B); json.dump(dict(lab=lab,fam=fam.tolist()),open("B.json","w")); iu,ju=np.triu_indices(Pn); good=(iu==ju)|(fam[iu]!=fam[ju]); iu,ju=iu[good],ju[good]; print("conditions",Pn,"| singles and pairs",len(iu),"| tests",len(iu)*len(names)*2,round(time.time()-t00),"s",flush=True)
def sums(rows):
    days=np.unique(te[rows]//86400); S=np.zeros((len(days),len(names),2,len(iu)),np.float32); N=np.zeros((len(days),len(names),len(iu)),np.int32)
    for d,day in enumerate(days):
        t=np.flatnonzero(rows&(te//86400==day)); b=np.array(B[t]).reshape(-1,Pn).astype(np.float32); y=np.array(Yr[t]).reshape(-1,len(names),2)
        for w in range(len(names)):
            ok=np.isfinite(y[:,w,0])&np.isfinite(y[:,w,1]); bb=b*ok[:,None]; N[d,w]=(bb.T@b)[iu,ju]
            for s in(0,1): g=np.log1p(np.maximum(6*np.nan_to_num(y[:,w,s]),-.95)).astype(np.float32); S[d,w,s]=(bb.T@(b*g[:,None]))[iu,ju]
    return days,S,N
dd,S,N=sums(DISC); print("discovery days",len(dd),round(time.time()-t00),"s",flush=True); np.save("S_d.npy",S); np.save("N_d.npy",N)
n=N.sum(0); nd=(N>0).sum(0); ok=(n>=200)&(nd>=12); ok2=np.repeat(ok[:,None],2,1); mean=S.sum(0)/np.maximum(n[:,None],1); t=S.sum(0)/np.sqrt((S.astype(np.float64)**2).sum(0)+1e-12); t=np.where(ok2,t,-99)
print("tests with 200 moments on 12 days:",ok2.sum(),"| growth above 0:",((mean>0)&ok2).sum(),"| t>2:",(t>2).sum(),"| t>3:",(t>3).sum(),"| t<-3:",((t<-3)&ok2).sum(),"| best t",round(float(t.max()),2))
rng=np.random.default_rng(0); Fl=S.reshape(len(dd),-1)[:,ok2.ravel()]; q2=np.sqrt((Fl.astype(np.float64)**2).sum(0)); ctr=Fl-Fl.mean(0); q3=np.sqrt((ctr.astype(np.float64)**2).sum(0)); mx=[];mc=[]
for i in range(0,1000,50): e=rng.choice([-1.,1.],(50,len(dd))).astype(np.float32); mx+=list((e@Fl/q2).max(1)); mc+=list((e@ctr/q3).max(1))
print("TEST A: 95% of luck stays below t =",round(float(np.quantile(mx,.95)),2),"(centered:",round(float(np.quantile(mc,.95)),2),") middle of luck",round(float(np.median(mx)),2),"| survivors",(t>np.quantile(mx,.95)).sum(),"| p of the best",np.mean(np.array(mx)>=t.max()),round(time.time()-t00),"s",flush=True)
o=np.argsort(-t.ravel())[:200000]; sel=[]; c1={}; c2={}; 
for x in o:
    w,s,p=np.unravel_index(x,t.shape)
    if t[w,s,p]<0 or mean[w,s,p]<=0: continue
    a,b=sorted((int(fam[iu[p]]),int(fam[ju[p]]))); k1=(a,b); k2s=[(z,w) for z in {a,b}]
    if c1.get(k1,0)>=3 or any(c2.get(z,0)>=3 for z in k2s): continue
    c1[k1]=c1.get(k1,0)+1
    for z in k2s: c2[z]=c2.get(z,0)+1
    sel.append((int(w),int(s),int(p)))
    if len(sel)==50: break
json.dump([dict(shape=names[w],side="long" if s==0 else "short",a=lab[iu[p]],b=lab[ju[p]],i=int(iu[p]),j=int(ju[p]),w=w,s=s,p=p,n=int(n[w,p]),days=int(nd[w,p]),g=float(mean[w,s,p]),t=float(t[w,s,p])) for w,s,p in sel],open("pick50.json","w"),indent=0)
print("\nthe 50 frozen for validation, first 12:"); [print(f"  {z['side']} {z['shape']}: {z['a']} + {z['b']} | {z['n']} moments, {z['days']} days, growth {100*z['g']:+.2f}% a trade, t {z['t']:.2f}") for z in json.load(open("pick50.json"))[:12]]
