from orch2 import *
def basket2(p,e,j,a0,O,U,hour,frac=.2,stay=.4,every=24,cap=.10,beta=False,lin=False,maxvol=9.,ivp=1.,delay=0,want=False,toll=None,tmax=9.):
    """like basket(); beta: both sides equally heavy in market sensitivity instead of dollars; lin: weight grows with the rank; maxvol: wilder coins are left out; delay: hours after the decision"""
    n,J=O["o"].shape; o=O["o"]; lc=np.log(O["c"]); r1=np.nan_to_num(np.diff(lc,axis=0,prepend=lc[:1])); q=np.flatnonzero(np.isfinite(p)&((e+a0)%every==hour)); w=np.zeros(J); out=[];W=[]; u=np.unique(e[q]); st=np.r_[np.searchsorted(e[q],u),len(q)]
    for a,t in enumerate(u):
        t1=t+1+delay
        if t1+every>=n or t<340: continue
        ix=q[st[a]:st[a+1]]; jj=j[ix]; R=r1[t-167:t+1][:,jj]; vol=R.std(0)*24**.5; ok=vol<=maxvol; ix,jj,R,vol=ix[ok],jj[ok],R[:,ok],vol[ok]
        if len(jj)<30: continue
        rk=np.argsort(np.argsort(p[ix]))/(len(jj)-1); iv=1/np.maximum(vol,.02)**ivp; new=np.zeros(J); mk=R.mean(1); be=(R*mk[:,None]).mean(0)/(mk**2).mean()
        for sd,rr in((1,rk),(-1,1-rk)):
            keep=(np.sign(w[jj])==sd)&(rr>=1-stay); pick=keep|(rr>=1-frac)
            if toll is not None: pick&=sd*toll[t,jj]<=tmax                                   # what this side paid over the last 24 h, known at the decision
            x=iv*pick*(np.maximum(rr-(1-stay),0)+.05 if lin else 1.); x=x/x.sum()*.5; x=np.minimum(x,cap*.5); x=x/x.sum()*.5; new[jj]+=sd*x
        if beta:
            b=np.zeros(J); b[jj]=np.clip(be,.2,3); bl,bs=(new[new>0]*b[new>0]).sum(),-(new[new<0]*b[new<0]).sum(); new[new>0]*=2*bs/(bl+bs); new[new<0]*=2*bl/(bl+bs); new/=np.abs(new).sum()
        turn=np.abs(new-w).sum(); p0=o[t1]; p1=o[t1+every]; r=np.where(np.isfinite(p1/p0),p1/p0-1,np.where(np.isfinite(O["c"][t1+every-1]/p0),O["c"][t1+every-1]/p0-1,0.)); r=np.nan_to_num(r); f=U[t1+1:t1+1+every].sum(0); out.append((t+a0,(new*r).sum(),-(new*f).sum(),turn,(new!=0).sum(),(new*r)[new>0].sum(),(new*r)[new<0].sum())); w=new*(1+r); s=np.abs(w).sum(); w=w/s; W.append(new.astype("float32"))
    return (np.array(out),np.array(W)) if want else np.array(out)
if __name__=="__main__":
    Y,nm,e,j,L,S,names,a0=loadall(); O=opens(a0,names); n=len(O["o"]); U=fundpanel(names,a0,n); end=hr("2025-01-01",a0); m=int((e<end).sum()); e,j=e[:m],j[:m]; J=len(names); sm=lambda f:smooth(np.load(f),e,j,J,0)
    A,B,C,D=sm("/home/claude/inv/orch24_h24.npy"),sm("/home/claude/inv/orch24_own.npy"),sm("/home/claude/inv/seesaw24_24_BORDERS.npy"),sm("/home/claude/inv/seesaw24_24_own.npy")
    for tag,p in(("A borders",A),("A+C two targets",A+C),("A+B",A+B),("A+B+C+D",A+B+C+D)):
        for kt,kw in(("plain",{}),("beta-even",dict(beta=True)),("rank weights",dict(lin=True)),("rank+beta",dict(lin=True,beta=True)),("no coin above 9% a day",dict(maxvol=.09)),("tenth, rank, beta",dict(frac=.1,stay=.3,lin=True,beta=True))):
            x=basket2(p,e,j,a0,O,U,0,**kw); rep_(f"{tag}, {kt}",x)
