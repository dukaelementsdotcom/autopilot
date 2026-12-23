exec(open('/home/claude/inv/more.py').read().split('print("FALSE DEATH')[0])
fu=X["fund"]; cf_=np.cumsum(np.vstack([np.zeros((1,v.shape[1])),fu]),0); hi_=X["h"]; low=X["l"]
rr=np.abs(np.nan_to_num(np.log(o[1:]/o[:-1]))); 
def ev(th,share_lo,share_hi,sides,cool):
    out=[]; last=np.full(len(names),-999)
    for t in range(max(lo,30),N-50):
        base=np.nan_to_num(P[0,t-25:t-1]).mean(0); act=(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]); act[b]=False; na=act.sum(); 
        if na<20: continue
        dn=act&(base-P[1,t-1]>=th); up=act&(P[2,t-1]-base>=th); 
        for sd,hit in((-1,dn),(1,up)):
            sh=hit.sum()/na
            if sd not in sides or not hit.any() or not(share_lo<=sh<share_hi): continue
            for q in np.flatnonzero(hit):
                if t-last[q]<cool: continue
                last[q]=t; out.append((t,q,sd,o[t,q]/o[t-1,q]-1,sh,o[t,q]/o[t-24,q]-1))
    return out
def res(E,pos,h,hedge=False,cost=.0025):
    t=E[:,0].astype(int); q=E[:,1].astype(int); e=o[np.minimum(t+h,N-1),q]; ok=np.isfinite(e); x=np.where(ok,pos*(e/o[t,q]-1-(cf_[t+h+1,q]-cf_[t+1,q])),np.nan)-cost
    if hedge: x=x-pos*(o[t+h,b]/o[t,b]-1)-.001
    return x
def rep(nm,E,pos,hs,mask=None):
    E=np.array(E,float); 
    if mask is not None: E=E[mask(E)]
    for h in hs:
        for hd in(False,True):
            x=res(E,pos,h,hd); k=np.isfinite(x); print(f"{nm:44s} {h:2d}h {'hedged  ' if hd else 'unhedged'}",T(x[k],(E[k,0]//168)),"| years",[round(100*float(x[k&(E[:,0]>=day(y)*D if False else (E[:,0]>=day(y,1)*D)&(E[:,0]<day(y+1,1)*D))].mean()),2) for y in(2021,2022,2023)],flush=True)
if __name__=="__main__":
    for th in(.01,.02,.03):
        E=ev(th,0,.03,(1,-1),24); rep(f"MADMAN alone up or down >= {th} short",E,-1,(4,24)); rep("   up only",E,-1,(24,),lambda e:e[:,2]>0); rep("   down only",E,-1,(24,),lambda e:e[:,2]<0)
    # placebo: just as wild coins (24 h move size) without any throw
    E=np.array(ev(.02,0,.03,(1,-1),24),float); rep("madman that rose >10% in 24h",E,-1,(24,),lambda e:e[:,5]>.1); rep("madman, no big 24h rise",E,-1,(24,),lambda e:e[:,5]<=.1)
    pl=[];last=np.full(len(names),-999)
    for t in range(max(lo,30),N-50):
        act=(cv[t]-cv[t-24]>=5e6)&np.isfinite(o[t]); act[b]=False; g=o[t]/o[t-24]-1; base=np.nan_to_num(P[0,t-25:t-1]).mean(0); q_=np.flatnonzero(act&(g>.2)&(base-P[1,t-1]<.01)&(P[2,t-1]-base<.01))
        for q in q_:
            if t-last[q]>=24: last[q]=t; pl.append((t,q,1,0,0,g[q]))
    rep("PLACEBO rose >20% but no throw",pl,-1,(24,))
    for th in(.015,.02,.03):
        for sl in(.1,.2,.4):
            E=ev(th,sl,1.01,(-1,),24); 
            if len(E)>10: rep(f"FIRE SALE >= {th} on {sl:.0%} of coins: buy",E,1,(4,24)); print("     separate days",len({int(e[0]//24) for e in E}))
