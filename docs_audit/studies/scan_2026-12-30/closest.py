import warnings; warnings.simplefilter("ignore"); from sim import *
J=json.load(open("Y.json")); names,coins=J["names"],J["coins"]; G=np.load("G.npy"); te=G+300; Y=np.load("Y.npy",mmap_mode="r"); B=np.load("B.npy",mmap_mode="r"); z=sorted(json.load(open("valid50.json")),key=lambda z:z["vp"]); disc=(te>=1794441600)&(te<1796688000); val=te>=1796860800; t0,P=panel(); k5=pd.read_parquet("k5.parquet"); s=I.SHAPES["LOCK"]
spec={"LOCK":dict(k=3,lo=.008,hi=.03,tp=.05,hold=4320,arm=.012,first=.003,keep=.8),"MID":SH["MID"],"RUNNER":SH["RUNNER"]}
for q in z[:3]:
    m=np.array(B[:,:,q["i"]])&np.array(B[:,:,q["j"]]); print("\n",q["side"],q["shape"],q["a"],"+",q["b"])
    for nm,rows in(("weeks 1-4",disc),("weeks 5-7",val)):
        a,b=np.nonzero(m&rows[:,None]); D=pd.DataFrame(dict(coin=[coins[x] for x in b],te=te[a])); D["sd"]=1. if q["side"]=="long" else -1.; D["sig"]=vols(D,k5); r=run(P,t0,D,spec[q["shape"]]); w=names.index("gap LOCK"); gp=np.nanmean(np.array(Y[:,:,w,q["s"]])[a,b]); o=[]
        for L in(20,15): e,dd,n=acct(D,r.r.values,r["min"].values,L=L); o.append(f"{L}x: $500 -> ${e:,.0f}, {n} trades, fell {100*dd:.0f}%")
        print(f"   {nm}: {' | '.join(o)} | coins {D.coin.nunique()}, top coin {D.coin.value_counts(normalize=True).iloc[0]:.0%} of moments | against the market (gap LOCK) {100*gp:+.2f}% net | any short LOCK at that time {100*np.nanmean(np.array(Y[rows][:,:,names.index('LOCK'),1])):+.2f}%")
