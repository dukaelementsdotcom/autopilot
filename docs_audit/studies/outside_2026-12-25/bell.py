from fever import *
if __name__=="__main__":
    A,B="2022-01-15","2025-01-01"; X,usd,d,i0=fever_data(A,B); YR=(2022,2023,2024); lc=np.log(X["c"]); up24=lc-shift(lc,24); sh=roll(usd,24)/np.maximum(roll(X["v"],24),1); hod=(np.arange(len(lc))+i0)%24
    for at in(23,2,22):                                       # decided on the close of this hour, traded at the next open
        for shm in(.10,.20):
            for k in(1,3):
                for mn in(0.,.10):
                    E_=X["live"]&(sh>=shm)&(roll(usd,24)>=1e6)&np.isfinite(up24)&(up24>=mn); E_[hod!=at]=False; R=pd.DataFrame(np.where(E_,-up24,np.nan)).rank(axis=1).values; on=E_&(R<=k)
                    for ex in((.05,.05,12),(.10,.08,24)): rep(f"SHORT winner close {at}h share {100*shm:.0f}% top {k} rise>={100*mn:.0f}% {100*ex[0]:.0f}/{100*ex[1]:.0f}",tr(X,i0,on,-1,np.nan_to_num(up24),ex,A,B),YR)
