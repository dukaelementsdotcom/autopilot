import numpy as np, sys, itertools; from voters import COIN,MKT,kof; import sim as S
from sklearn.ensemble import HistGradientBoostingRegressor as HGR
from sklearn.linear_model import Ridge
z=np.load("out.npz"); v=np.load("votes.npz"); liq=np.load("liq.npy"); t0=int(z["t0"]); F=list(COIN); MK=list(MKT)
R=np.stack([z["long_r"],z["short_r"]]); XT=np.stack([z["long_x"],z["short_x"]]); stp=z["stp"]; nc,nh=liq.shape
CV=[v["clong"],v["cshort"]]; MV=[v["mlong"],v["mshort"]]
sc=[np.nan_to_num(np.nanstd(c[:,:,kof("2022-01-01"):kof("2023-01-01")],axis=(1,2)),nan=1.)+1e-9 for c in CV]; ms=[np.nanstd(c[:,kof("2022-01-01"):kof("2023-01-01")],axis=1)+1e-9 for c in MV]
def feats(s,cs,ks,other=True):
    a=(np.nan_to_num(CV[s][:,cs,ks])/sc[s][:,None]).T; b=(np.nan_to_num(MV[s][:,ks])/ms[s][:,None]).T; f=[a,b]
    if other: f.append((np.nan_to_num(CV[1-s][:,cs,ks])/sc[1-s][:,None]).T)
    f+= [ (a>.5).sum(1)[:,None],(a<-.5).sum(1)[:,None],(b>.5).sum(1)[:,None],(b<-.5).sum(1)[:,None], a.std(1)[:,None], stp[cs,ks][:,None]*100]
    return np.column_stack(f).astype(np.float32)
TESTS=[("2023-01-01","2023-07-01"),("2023-07-01","2024-01-01"),("2024-01-01","2024-07-01"),("2024-07-01","2025-01-01")]
def run(kind,tests=TESTS):
    P=np.full((2,nc,nh),np.nan,np.float32); s0=kof("2022-01-01")
    for a,b in tests:
        a,b=kof(a),min(kof(b),nh)
        for s in(0,1):
            cs,ks=np.nonzero(liq[:,s0:a-72]&np.isfinite(R[s][:,s0:a-72])); ks=ks+s0; g=ks%2==0; cs,ks=cs[g],ks[g]; y=R[s][cs,ks]; ct,kt=np.nonzero(liq[:,a:b]&np.isfinite(R[s][:,a:b])); kt=kt+a
            X=feats(s,cs,ks); Xt=feats(s,ct,kt)
            if kind=="sum": n=len(F); P[s][ct,kt]=Xt[:,:n].sum(1)+Xt[:,n:n+len(MK)].sum(1); continue
            if kind=="ridge": M=Ridge(alpha=len(y)*.3).fit((X-X.mean(0))/X.std(0).clip(1e-6),y); p=M.predict((Xt-X.mean(0))/X.std(0).clip(1e-6))
            if kind=="tree": M=HGR(max_iter=120,learning_rate=.04,max_leaf_nodes=16,min_samples_leaf=2500,l2_regularization=50,early_stopping=False,random_state=0).fit(X,y); p=M.predict(Xt)
            P[s][ct,kt]=p
    return P
if __name__=="__main__":
    a,b=kof("2023-01-01"),kof("2025-01-01"); days=(b-a)/24
    for kind in("sum","ridge","tree"):
        P=run(kind); np.save(f"P_{kind}.npy",P)
        for s,n in((0,"long"),(1,"short")):
            p=P[s][:,a:b]; g=np.isfinite(p); r=R[s][:,a:b]; q=np.quantile(p[g],[.5,.8,.9,.95,.99,.995,.999]); print(kind,n,"mean gross % above quantile 50/80/90/95/99/99.5/99.9:",[round(float(np.mean(r[g&(p>x)]))*100,3) for x in q])
        base=np.nanmax(np.where(np.isfinite(P),P,-9),axis=(0,1))[a:b]
        for tq in(.0,.5,.7,.8,.9): need=np.quantile(base,tq); tr=S.stream(P,R,XT,a,b,need); print(S.report(tr,t0,days,.0012,f"{kind} hours above q{tq}"))
