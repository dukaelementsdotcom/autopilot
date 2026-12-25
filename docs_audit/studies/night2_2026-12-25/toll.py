from orch_break import *
if __name__=="__main__":
    Y,nm,e,j,names,a0,O,U=setup(); J=len(names); T24=roll(U,24).astype("float32"); T24=np.nan_to_num(T24)
    for which in(24,26):
        A,C=scores(which,e,j,J,a0); print("=====","2023-24 (choose here)" if which==24 else "2025-26 (already opened: information)")
        for tag,p,kw in(("27",A+C,F1),("52",A,F2)):
            for tm in(9.,.006,.003,.0015,.001,.0005): rep_(f"{tag}, pays at most {100*tm:g}% a day",basket2(p,e,j,a0,O,U,0,toll=T24,tmax=tm,**kw))
        for tm in(9.,.0015):
            B=[basket2(A,e,j,a0,O,U,h,toll=T24,tmax=tm,**F2) for h in(0,8,16)]; k=min(len(b) for b in B); m=np.mean([b[:k] for b in B],0); m[:,0]=B[0][:k,0]; rep_(f"52 in three thirds 0/8/16, toll {100*tm:g}%",m)
