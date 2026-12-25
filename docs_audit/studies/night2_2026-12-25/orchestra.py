from seesaw import *
def fundpanel(names,a0,n):
    U=np.zeros((n,len(names)),"float32")
    for q,s in enumerate(names):
        f=np.load(f"{F}/z/{s}USDT.npz")["f"]; i=((f[:,0]-T0)//H).astype(int)-a0; g=(i>=0)&(i<n); np.add.at(U[:,q],i[g],f[g,1])
    return U
def basket(p,e,j,a0,O,U,hour,frac=.2,stay=.4,every=24,n1=None,cap=.10):
    """hour = decision hour UTC (on finished hours), traded at the next open. Returns per day: gross result of 1 long + 1 short dollar halves (sum of |weights| = 1), funding, turnover"""
    n,J=O["o"].shape; o=O["o"]; lc=np.log(O["c"]); r1=np.nan_to_num(np.diff(lc,axis=0,prepend=lc[:1])); q=np.flatnonzero(np.isfinite(p)&((e+a0)%every==hour)); w=np.zeros(J); out=[]; u=np.unique(e[q]); st=np.searchsorted(e[q],u); st=np.r_[st,len(q)]
    for a,t in enumerate(u):
        if t+1+every>=n or t<200: continue
        ix=q[st[a]:st[a+1]]; jj=j[ix]; 
        if len(jj)<30: continue
        rk=np.argsort(np.argsort(p[ix]))/(len(jj)-1); vol=r1[t-167:t+1][:,jj].std(0)*24**.5; iv=1/np.maximum(vol,.02); new=np.zeros(J)
        for sd,rr in((1,rk),(-1,1-rk)):
            keep=(np.sign(w[jj])==sd)&(rr>=1-stay); top=rr>=1-frac; pick=keep|top; x=iv*pick; x=x/x.sum()*.5; x=np.minimum(x,cap*.5); x=x/x.sum()*.5; new[jj]+=sd*x
        turn=np.abs(new-w).sum(); p0,p1=o[t+1],o[t+1+every]; r=np.where(np.isfinite(p1/p0),p1/p0-1,np.where(np.isfinite(O["c"][t+every]/p0),O["c"][t+every]/p0-1,0.)); f=U[t+2:t+2+every].sum(0); g=(new*np.nan_to_num(r)).sum(); fu=-(new*f).sum(); out.append((t+a0,g,fu,turn,(np.abs(new)>0).sum(),(new[new>0]*np.nan_to_num(r)[new>0]).sum(),(new[new<0]*np.nan_to_num(r)[new<0]).sum())); w=new*(1+np.nan_to_num(r)); s=np.abs(w).sum(); w=w/s if s>0 else w
    return np.array(out)
def rep_(tag,B,L=3.,per=1):
    for c in(.0007,.0012):
        r=B[:,1]+B[:,2]-c*B[:,3]; t=B[:,0]; d=t//24; day=pd.Series(r).groupby(d).sum(); y=pd.to_datetime(day.index*86400+T0,unit="s").year; sh=day.mean()/day.std()*365**.5; eq=np.cumprod(np.maximum(1+L*day.values,.01)); dd=1-(eq/np.maximum.accumulate(eq)).min(); wk=day.groupby(day.index//7).sum(); mo=day.groupby(day.index//30).sum()
        print(f"{tag:44s} cost {100*c:.2f}% days {len(day)} up-days {100*(day>0).mean():.0f}% up-months {100*(mo>0).mean():.0f}% a day on the basket {100*day.mean():+.3f}% (gross {100*B[:,1].mean():+.3f} toll {100*B[:,2].mean():+.3f} turn {B[:,3].mean():.2f}) long {100*B[:,5].mean():+.3f} short {100*B[:,6].mean():+.3f} coins {B[:,4].mean():.0f} t(week) {wk.mean()/wk.std()*len(wk)**.5:+.2f} Sharpe {sh:.2f} | at x{L:g}: $500 -> ${500*eq[-1]:,.0f} fall {100*dd:.0f}% worst day {100*L*day.min():.0f}% | {[(int(a),round(100*day[y==a].mean(),3)) for a in sorted(set(y))]}",flush=True)
if __name__=="__main__":
    Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); n=len(O["o"]); U=fundpanel(names,a0,n); qs=quarters((2023,1),(2024,10),a0); end=hr("2025-01-01",a0); own=[i for i,x in enumerate(nm) if x.startswith("own_")]; m=int((e<end).sum()); e,j=e[:m],j[:m]
    for tag in("BORDERS","own"): p=np.load(f"/home/claude/inv/seesaw24_24_{tag}.npy"); rep_(f"{tag}, first target, 0:00",basket(p,e,j,a0,O,U,0))
    f24=fwd(O,e,j,24); vol=np.maximum(Y[:m,nm.index("own_vol")]*24**.5,.015); y=np.clip(demean(np.where(e+26<end,f24,np.nan),e)/vol,-3,3).astype("float32"); Y=np.array(Y[:m])
    for tag,cols in(("BORDERS",list(range(len(nm)))),("own",own)):
        p=wf(Y,cols,e,y,a0,qs,end,hz=24); np.save(f"/home/claude/inv/orch24_{tag}.npy",p); c=ic(p,f24,e); print(f"== {tag}: rank correlation {c.mean():+.4f}")
        for hour in(0,8,16): rep_(f"{tag} {hour}:00 fifth",basket(p,e,j,a0,O,U,hour))
        rep_(f"{tag} 0:00 tenth",basket(p,e,j,a0,O,U,0,.1,.25)); rep_(f"{tag} 0:00 third",basket(p,e,j,a0,O,U,0,.33,.5))
