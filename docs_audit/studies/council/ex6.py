from dd import *
c=coins.index("LUNA"); k0=int((1652184000-t0)//3600); print("LUNA hourly opens",np.round(P[c,k0:k0+60:3],4))
r24=np.full_like(lo_,np.nan); r24[:,24:]=lo_[:,24:]-lo_[:,:-24]; r1h=np.abs(np.nan_to_num(lr)); mx=pd.DataFrame(r1h.T).rolling(72,min_periods=1).max().values.T
wild={x:liq&(np.abs(np.nan_to_num(r24))<x[0])&(mx<x[1]) for x in((.25,.12),(.35,.2),(.5,.3))}; np.save("calm_uni.npy",wild[(.35,.2)])
if __name__=="__main__":
    print("share of coin-hours removed",{x:round(1-(w.sum()/liq.sum()),4) for x,w in wild.items()})
    for x,w in wild.items():
        for step in(8,24):
            o=[]; 
            for off in range(0,step,1 if step==8 else 3):
                E,TT,i=sim2(S0,a,b,step=step,off=off,uni=w,cap=.04); r=np.diff(np.log(np.maximum(E[23::24],1e-3))); o.append((np.exp(r.mean()*365),(1-E/np.maximum.accumulate(E)).max(),i.get("chg",0),bool(i.get("dead"))))
            o=np.array(o,float); print(x,f"step {step}: growth/yr min {o[:,0].min():.1f} median {np.median(o[:,0]):.1f} max {o[:,0].max():.1f}; deepest fall median {np.median(o[:,1])*100:.0f}% worst {o[:,1].max()*100:.0f}%; changes/day {o[:,2].mean():.0f}; wiped {int(o[:,3].sum())}/{len(o)}",flush=True)
