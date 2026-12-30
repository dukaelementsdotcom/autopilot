import numpy as np,json,warnings; warnings.simplefilter("ignore"); from sim import *
J=json.load(open("Y.json")); names,coins=J["names"],J["coins"]; G=np.load("G.npy"); Y=np.load("Y.npy",mmap_mode="r"); te=G+300; L=json.load(open("B.json")); fam=np.array(L["fam"]); lab=L["lab"]; Pn=len(lab); iu,ju=np.triu_indices(Pn); good=(iu==ju)|(fam[iu]!=fam[ju]); iu,ju=iu[good],ju[good]
# 1 same trades as the simulator (before funding)
t0,P=panel(); rng=np.random.default_rng(3); a=rng.integers(400,len(G)-900,400); b=rng.integers(0,49,400); k5=pd.read_parquet("k5.parquet"); D=pd.DataFrame(dict(coin=[coins[x] for x in b],te=te[a],sd=np.where(np.arange(400)%2,1.,-1.))); D["sig"]=vols(D,k5); sh=dict(SH["RUNNER"]); r=run(P,t0,D,sh).r.values; y=np.array([Y[i,j,names.index("RUNNER"),0 if s>0 else 1] for i,j,s in zip(a,b,D.sd)]); d=np.abs(r-y); print("1. scan trades against the checked simulator: same within 0.05% (funding is the difference):",np.nanmean(d<5e-4).round(3),"| middle difference",np.nanmedian(d))
S=np.load("S_d.npy",mmap_mode="r"); N=np.load("N_d.npy",mmap_mode="r"); n=np.array(N.sum(0)); ok=(n>=200)&((np.array(N)>0).sum(0)>=12)
# 2 planted edge
B=np.load("B.npy",mmap_mode="r"); disc=(te>=1794441600)&(te<1796688000); val=te>=1796860800; rg=np.random.default_rng(1); w=names.index("4 h")
se=lambda S_,n_:np.sqrt((S_**2).sum(0))/n_
X=np.sqrt((np.array(S[:,:,0],dtype=np.float64)**2).sum(0))/np.maximum(n,1); 
for w_ in("1 h","4 h","MID","LOCK","gap 4 h","gap 24 h"):
    q=names.index(w_); m=ok[q]&(n[q]>=300)&(n[q]<=3000); e=np.median(X[q][m]); print(f"2. {w_}: a typical condition's growth is known to +-{100*e:.2f}%; whole-scan proof (t 3.85) needs a true growth of about {100*4.7*e:.1f}% a trade = {100*(4.7*e)/6+.0:.2f}% net move; the 50-list road (p .001 in validation) about {100*4.2*e:.1f}%")
found=0; tries=40
for k in range(tries):
    p=rg.choice(np.flatnonzero(ok[w]&(n[w]>=300)&(n[w]<=3000))); s=np.array(S[:,w,0,p],dtype=float); nn=np.array(N[:,w,p]); base=s.sum()/nn.sum()
    for add in(.06,): z=s+(add-base)*nn; t=z.sum()/np.sqrt((z**2).sum()); found+=t>3.85
print(f"   planted growth of +6% a trade (about +1% net move) into {tries} random conditions: test A finds {found}")
# 3 does anything persist, before costs? same conditions in both halves, coin against market, no selection
def cell(rows,w,s,step=1):
    tt=np.flatnonzero(rows)[::step]; b=np.array(B[tt]).reshape(-1,Pn).astype(np.float32); y=np.array(Y[tt][:,:,w,s]).ravel(); o=np.isfinite(y); b=b*o[:,None]; y=np.nan_to_num(y); return (b.T@b)[iu,ju],(b.T@(b*y[:,None].astype(np.float32)))[iu,ju]
print("3. PERSISTENCE before costs, coin against the market (net result minus the average of all moments), all conditions with 200+ moments in both halves")
for w_ in("gap 1 h","gap 4 h","gap 12 h","gap 24 h"):
    q=names.index(w_); R=[]
    for rows in(disc,val): nn,sm=cell(rows,q,0,2); nn2,sm2=cell(rows,q,1,2); R.append((nn,(sm-sm2)/np.maximum(nn,1)/2))
    m=(R[0][0]>=100)&(R[1][0]>=100); x,y=R[0][1][m],R[1][1][m]; x=x-x.mean(); y=y-y.mean(); c=np.corrcoef(x,y)[0,1]; top=np.argsort(-np.abs(x))[:500]; print(f"   {w_}: link between the halves {c:+.2f}; the 500 strongest of weeks 1-4 promised {200*np.abs(x[top]).mean():.2f}% gap move before costs, weeks 5-7 gave {200*(np.sign(x[top])*y[top]).mean():+.3f}% (cost of coin + basket {200*.00171:.2f}%)")
