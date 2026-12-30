"""no look-ahead: blank everything after a cut inside the month, rebuild, compare every reading known before the cut; and hand-check trades"""
import build4 as B,numpy as np,pandas as pd,sys; m=sys.argv[1]; cut=int(pd.Timestamp(m+"-15 07:35").timestamp()); n,X,Y,T,l=B.month(m,save=False); rp=pd.read_parquet
def cutread(f):
    x=rp(f); k=x.t+(300 if "/k_" in f else 0)<=cut
    x=x.copy(); x.loc[~k,[c for c in x.columns if c!="t"]]=np.nan; return x
pd.read_parquet=cutread; n,X2,Y2,T2,l2=B.month(m,save=False); k=T<=cut; a,b=X[k],X2[k]; bad=[(n[q],int((~np.isclose(a[:,:,q],b[:,:,q],equal_nan=True,rtol=1e-3,atol=1e-7)).sum())) for q in range(a.shape[2])]
print(m,"moments before the cut",k.sum(),"| readings that change when the future is removed:",[x for x in bad if x[1]] or "none","| last moment before the cut",pd.Timestamp(T[k][-1],unit="s")," trades unknown after the cut:",np.isfinite(Y2[~k]).sum())
