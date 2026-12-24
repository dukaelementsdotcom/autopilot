from bell2 import *; from fever import fever
LED={"DOOR-U":.00025,"DOOR-ALL":.00214,"coinbase":.296,"bitget":.997,"kucoin":.842}
if __name__=="__main__":
    A,B="2025-01-01","2026-12-01"; X,usd,d,i0=fever_data(A,B); print("coins",len(X["names"])); YR=(2025,2026); lc=np.log(X["c"]); O_={}
    on,W=winners(X,usd,i0,21,.2,3,.05); O_["BELL-BUY"]=tr(X,i0,on,1,W,(.10,.05,5),A,B); on,W=winners(X,usd,i0,21,.2,3,.10); O_["BELL-BUY-10"]=tr(X,i0,on,1,W,(.10,.05,5),A,B)
    up=lc-shift(lc,24); sh=roll(usd,24)/np.maximum(roll(X["v"],24),1); hod=(np.arange(len(lc))+i0)%24; E_=X["live"]&(sh>=.2)&(roll(usd,24)>=1e6)&np.isfinite(up)&(up>=0); E_[hod!=2]=False; R=pd.DataFrame(np.where(E_,-up,np.nan)).rank(axis=1).values; O_["BELL-SELL"]=tr(X,i0,E_&(R<=1),-1,np.nan_to_num(up),(.10,.08,24),A,B)
    on,z,s_=fever(X,usd,3,2.5,99.,.15); O_["FEVER"]=tr(X,i0,on,-1,z,(.10,.08,24),A,B)
    for k,t in O_.items():
        tt,p,ys=rep(k,t,YR); LED[k]=p; np.save(F+f"/{k}.npy",t); q=(t[:,0]*H+T0); print("      half-years",[(a[:7],int(((q>=ts(a))&(q<ts(b))).sum()),round(100*(t[(q>=ts(a))&(q<ts(b)),3].mean()-.0025),2)) for a,b in(("2025-01-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01","2026-07-01"),("2026-07-01","2026-12-01"))],"without best 1%",round(100*(np.sort(t[:,3])[:-max(1,len(t)//100)].mean()-.0025),3))
    r=0
    for i,k in enumerate(sorted(LED,key=LED.get)): r=max(r,min(1,LED[k]*(len(LED)-i))); print(f"{k:12s} p {LED[k]:.5f} Holm {r:.4f}","PASS" if r<=.05 else "")
    D={k:set((t[:,0]//24).astype(int)) for k,t in O_.items()}; dr=pd.read_parquet(F+"/DOOR-ALL.parquet"); D["DOOR"]=set(((dr.t-T0)//86400).astype(int)); n=(ts(B)-ts(A))//86400-2; print("days with a trade:",{k:len(v) for k,v in D.items()},"together",len(set().union(*D.values())),"of",n)
