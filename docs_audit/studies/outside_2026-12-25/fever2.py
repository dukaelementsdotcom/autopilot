"""before 2025 only: when exactly to short the fever"""
from fever import *
if __name__=="__main__":
    A,B="2022-01-15","2025-01-01"; X,usd,d,i0=fever_data(A,B); YR=(2022,2023,2024); lc=np.log(X["c"]); up24=lc-shift(lc,24); up3=lc-shift(lc,3); n=len(lc); hod=(np.arange(n)+i0)%24; ho=np.repeat(hod[:,None],lc.shape[1],1)
    for zl,shm in((2.5,.15),(3.,.05)):
        on,z,sh=fever(X,usd,3,zl,99.,shm); T=f"3h z>={zl:g} sh>={100*shm:g}%"
        for ex in((.10,.08,24),(.05,.05,24)):
            E=f"{100*ex[0]:.0f}/{100*ex[1]:.0f}"
            for nm,m in(("all",on),("premium above habit >0.3%",on&(d>=.003)),("premium not above",on&(d<.003)),("coin up 24h>5%",on&(up24>=.05)),("coin not up",on&(up24<.05)),("coin up in last 3h",on&(up3>0)),("Seoul evening+night 9-20 UTC",on&(ho>=9)&(ho<20)),("Seoul morning+day 20-9 UTC",on&~((ho>=9)&(ho<20)))): rep(f"{T} {E} {nm}",tr(X,i0,m,-1,z,ex,A,B),YR)
            # the fever breaks: it was at zl or more within the last 12 h, and the 3-hour share is now below 1 sd
            hot=pd.DataFrame(on.astype(float)).rolling(12,min_periods=1).sum().values>0; br=hot&(z<1)&X["live"]&(sh>=shm/2); br&=~(pd.DataFrame(br.astype(float)).rolling(12,min_periods=1).sum().shift(1).values>0); rep(f"{T} {E} FEVER BREAKS",tr(X,i0,br,-1,-z+9,ex,A,B),YR)
