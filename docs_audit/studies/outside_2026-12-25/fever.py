from kr import *
def fever_data(a,b,use=("u60",)):
    """panel from a to b plus readings; volumes of the chosen Korean exchanges added"""
    X=load(); i0=max((ts(a)-T0)//H-24*20,0); i1=min((ts(b)-T0)//H+30,N); U=np.zeros_like(X["v"]); C0=None
    for u in use:
        C,V=krw(X,f"/home/claude/kr/{u}/"); U+=np.nan_to_num(V); C0=C if C0 is None else np.where(np.isfinite(C0),C0,C)
    has=np.isfinite(C0).sum(0)>200; X={k:(v[i0:i1][:,has] if k!="names" else v[has]) for k,v in X.items()}; C0,U=C0[i0:i1][:,has],U[i0:i1][:,has]; Pi,d,usd=island(X,C0,U,24); return X,usd,d,i0
def fever(X,usd,w=3,zlo=2.,zhi=99.,share=.05,look=168,first=12):
    k,b=roll(usd,w),roll(X["v"],w); sh=k/np.maximum(b,1); s=np.log(sh+1e-4); S=pd.DataFrame(s).rolling(look,min_periods=100); z=(s-shift(S.mean().values,w))/shift(S.std().values,w); on=X["live"]&(z>=zlo)&(z<zhi)&(sh>=share)&(k>=1.5e5); 
    q=pd.DataFrame(on.astype(float)).rolling(first,min_periods=1).sum().shift(1).values; on&=~(q>0); return on,z,sh
def tr(X,i0,on,side,W,ex,a,b,mx=3):
    i,j=np.nonzero(on); g=np.lexsort((-W[i,j],i)); i,j=i[g],j[g]; q=(i+i0>=(ts(a)-T0)//H)&(i+i0<(ts(b)-T0)//H-30); i,j=i[q],j[q]; r=np.array(run(i.astype(np.int64),j.astype(np.int64),np.full(len(i),float(side)) if np.isscalar(side) else side[i,j].astype(float),X["o"],X["h"],X["l"],X["c"],*ex,mx)).reshape(-1,5); r[:,0]+=i0; return r
if __name__=="__main__":
    A,B="2022-01-15","2025-01-01"; X,usd,d,i0=fever_data(A,B); print("coins",len(X["names"])); YR=(2022,2023,2024)
    for w in(3,6,12):
        for zl in(2.,2.5,3.):
            for shm in(.05,.15):
                on,z,sh=fever(X,usd,w,zl,99.,shm)
                for ex in((.05,.05,24),(.10,.08,24)): rep(f"FEVER short {w}h z>={zl:g} share>={100*shm:g}% {100*ex[0]:.0f}/{100*ex[1]:.0f}/{ex[2]}",tr(X,i0,on,-1,z,ex,A,B),YR)
