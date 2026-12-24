"""before 2025 only: buy Upbit's winner before the bell, leave after it"""
from fever import *
def winners(X,usd,i0,at,shm,k,mn,minv=1e6):
    lc=np.log(X["c"]); up=lc-shift(lc,(at+1)%24 if (at+1)%24 else 24); sh=roll(usd,24)/np.maximum(roll(X["v"],24),1); hod=(np.arange(len(lc))+i0)%24      # rise since the last bell
    E_=X["live"]&(sh>=shm)&(roll(usd,24)>=minv)&np.isfinite(up)&(up>=mn); E_[hod!=at]=False; R=pd.DataFrame(np.where(E_,-up,np.nan)).rank(axis=1).values; return E_&(R<=k),np.nan_to_num(up)
if __name__=="__main__":
    A,B="2022-01-15","2025-01-01"; X,usd,d,i0=fever_data(A,B); YR=(2022,2023,2024)
    print("path: the winner (rise since the bell >= 10%, share >= 20%, top 3) against its price at 23:00, % by hour from 12 h before to 16 h after")
    on,W=winners(X,usd,i0,22,.2,3,.10); o=np.log(X["o"]); i,j=np.nonzero(on); q=(i>40)&(i<len(o)-40); i,j=i[q],j[q]; print(" ".join(f"{k}:{100*np.nanmean(o[i+1+k,j]-o[i+1,j]):+.2f}" for k in range(-6,18)))
    for at in(20,21,22,23):
        for mn in(.05,.10,.15):
            for shm,k in((.10,3),(.20,3),(.20,1)):
                on,W=winners(X,usd,i0,at,shm,k,mn)
                for tp,sl in((.05,.05),(.10,.05)):
                    hz={20:6,21:5,22:4,23:3}[at]; rep(f"BUY at {at+1}h share {100*shm:.0f}% top {k} rise>={100*mn:.0f}% {100*tp:.0f}/{100*sl:.0f} out {(at+1+hz)%24}h",tr(X,i0,on,1,W,(tp,sl,hz),A,B),YR)
