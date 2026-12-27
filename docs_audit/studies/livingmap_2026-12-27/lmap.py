import sys,os,time; sys.path[:0]=["../onepercent_2026-12-25","../outside_2026-12-25"]; HERE=os.getcwd(); os.chdir("../onepercent_2026-12-25"); from shield import *; from numba import prange; os.chdir(HERE)
CO="step crowd relcrowd big_crowd oi24 take24 surge fromhigh move7d mid24".split(); NN=600; WAIT=49
@njit(parallel=True,fastmath=True)
def near(X,sg,I,rows,NN):
    out=np.full((len(rows),NN),-1,np.int32); ds=np.zeros((len(rows),NN),np.float32)
    for q in prange(len(rows)):
        r=rows[q]; m=np.searchsorted(I,I[r]-WAIT,side="right"); d=np.full(m,1e9,np.float32)
        for p in range(m):
            if sg[p]!=sg[r]: continue
            s=np.float32(0)
            for c in range(X.shape[1]): z=X[p,c]-X[r,c]; s+=z*z
            d[p]=s
        if m<=NN: continue
        k=np.argpartition(d,NN)[:NN]; k=k[np.argsort(d[k])]
        for a in range(NN):
            if d[k[a]]<1e8: out[q,a]=k[a]; ds[q,a]=np.sqrt(d[k[a]])
    return out,ds
def build(D):
    f="/home/claude/op/lmap_near.npz"
    if os.path.exists(f): z=np.load(f); return z["rows"],z["nb"],z["ds"]
    I=D.i.values.astype(np.int64); sg=np.sign(D.step.values); R=[];A=[];B=[]; qs=pd.date_range("2023-01-01","2027-01-01",freq="QS")
    for a,b in zip(qs[:-1],qs[1:]):
        a_,b_=int(a.timestamp()),int(b.timestamp()); te=np.flatnonzero((D.t>=a_)&(D.t<b_)); past=(D.t<a_).values
        if not len(te): continue
        X=np.full((len(D),len(CO)),.5,np.float32)
        for c,n in enumerate(CO): v=D[n].values.astype(float); e=np.sort(v[past&np.isfinite(v)]); g=np.isfinite(v); X[g,c]=(np.searchsorted(e,v[g],side="left")+np.searchsorted(e,v[g],side="right"))/2/len(e)
        n,d=near(X,sg,I,te,NN); R.append(te);A.append(n);B.append(d); print(a.date(),len(te),flush=True)
    R,A,B=np.concatenate(R),np.concatenate(A),np.concatenate(B); np.savez(f,rows=R,nb=A,ds=B); return R,A,B
@njit(error_model="numpy")
def walk(I,Y,rows,nb,ds,N,K,fresh,credit,scale):
    n,A=Y.shape; P=np.full((n,A),np.nan); Q=np.full((n,A),np.nan); M=np.zeros((A,5)); C=np.ones((n,A)); mu=np.zeros(A); v=np.full(A,.0036); half=1000.; E=0.;V=1e-9; HL=np.full(len(rows),1000.); ptr=0; day_s=0.;day_n=0;last=-1; Dd=np.full(n,np.nan)
    wt=np.zeros(N); 
    for q in range(len(rows)):
        r=rows[q]; now=I[r]
        while ptr<q and I[rows[ptr]]+WAIT<=now:                                  # finished meanwhile: credits, surprise
            e=rows[ptr]
            if I[e]//24!=last:
                if day_n>0: x=day_s/day_n; E=.967*E+.033*x; V=.967*V+.033*x*x
                day_s=0.;day_n=0;last=I[e]//24
                z=E/np.sqrt(V/30+1e-12); half=60*(1000/60)**(1/(1+np.exp(-z)))
            for k in range(A):
                y=Y[e,k]
                if not np.isfinite(y): continue
                sd=np.sqrt(v[k]); 
                if np.isfinite(P[e,k]): day_s+=(P[e,k]-0.)*(y-mu[k])/sd/.005; day_n+=1
                if np.isfinite(P[e,k]): x=P[e,k]; M[k]*=.9998; M[k,0]+=1; M[k,1]+=x; M[k,2]+=y; M[k,3]+=x*x; M[k,4]+=x*y
                if credit:
                    ze=(y-mu[k])/sd
                    for a in range(N):
                        p=nb[ptr,a]
                        if p<0: break
                        if np.isfinite(Y[p,k]):
                            g=ze*(Y[p,k]-mu[k])/sd; g=1. if g>1 else (-1. if g<-1 else g); c=C[p,k]*np.exp(.1*g); C[p,k]=4. if c>4 else (.25 if c<.25 else c)
                mu[k]+=.001*(y-mu[k]); v[k]+=.001*((y-mu[k])**2-v[k])
            ptr+=1
        HL[q]=half
        if nb[q,N-1]<0: continue
        h=ds[q,N-1]+1e-9
        for a in range(N):
            p=nb[q,a]; u=ds[q,a]/h; w=1-u*u*.999; wt[a]=w*(.5**((now-I[p])/24/half) if fresh else 1.)
        o=np.argsort(nb[q,:N])                                                   # row order = time order: days are neighbours
        for k in range(A):
            s=0.;S=0.;S2=0.;dw=0.;dy=0.;d0=-1
            for b in range(N+1):
                p=nb[q,o[b]] if b<N else -1; d=I[p]//24 if b<N else -2
                if d!=d0:
                    if dw>0: W=np.sqrt(dw); s+=W*dy/dw; S+=W; S2+=W*W
                    dw=0.;dy=0.;d0=d
                if b<N and np.isfinite(Y[p,k]): w=wt[o[b]]*C[p,k]; dw+=w; dy+=w*Y[p,k]
            if S>0:
                Dn=S*S/S2; P[r,k]=s/S*Dn/(Dn+K); Dd[r]=Dn; Q[r,k]=P[r,k]
                if scale and M[k,0]>=500: c=M[k]/M[k,0]; vx=c[3]-c[1]**2; sl=(c[4]-c[1]*c[2])/vx if vx>1e-12 else 0.; sl=min(max(sl,0.),2.); Q[r,k]=c[2]+sl*(P[r,k]-c[1])
    return Q,HL,Dd
def data():
    D=deep(); Y=np.clip(np.stack([target(D,k,"ten") for k in range(6)],1),-.12,.16); return D,D.i.values.astype(np.int64),Y
def tell(n,R,a,b):
    if len(R)<30: print(f"{n:40s} trades {len(R)}"); return -9
    r=np.array([x[4] for x in R]); t=np.array([x[0] for x in R])*H+T0; s=np.array([x[2] for x in R]); w=pd.Series(r).groupby(t//604800).sum(); wt=w.mean()/w.std(ddof=1)*len(w)**.5; nd=(ts(b)-ts(a))/86400; y=pd.to_datetime(t,unit="s").year
    print(f"{n:40s} trades {len(r):5d} on {7*len(np.unique(t//86400))/nd:.1f} days/week won {100*(r>0).mean():.0f}% each {100*r.mean():+.2f}% week t {wt:+.1f} | "+" ".join(f"{u}: {100*r[y==u].mean():+.2f}" for u in sorted(set(y)))+f" | long {100*r[s>0].mean() if (s>0).any() else 0:+.2f} ({(s>0).sum()}) short {100*r[s<0].mean() if (s<0).any() else 0:+.2f}",flush=True); return wt
if __name__=="__main__":
    import itertools
    D,I,Y=data(); t0=time.time(); rows,nb,ds=build(D); print("neighbours",round(time.time()-t0),"s",len(rows),flush=True); a,b="2023-01-01","2025-01-01"; m=(D.t.values[rows]<ts(b)); G=[]; L=np.load("/home/claude/op/d24_ten.npy"); L=np.vstack([L,np.full((len(D)-len(L),6),np.nan)]); print("today's learner, 1% bar:"); tell("  learner 2023-24",pick(D,L,"ten",.01,a,b,8),a,b)
    for N,K,f,c,z in itertools.product((200,600),(8,25),(0,1),(0,1),(0,1)):
        P,HL,Dn=walk(I,Y,rows[m],nb[m],ds[m],N,K,f,c,z); lo,hi=-.01,.05
        for _ in range(14): q=(lo+hi)/2; lo,hi=(q,hi) if len(pick(D,P,"ten",q,a,b,8))>1926 else (lo,q)
        w=tell(f"N {N} K {K} fade {f} credit {c} scale {z} bar {100*hi:.2f}",pick(D,P,"ten",hi,a,b,8),a,b); G.append((w,(N,K,f,c,z),hi)); n5=len(pick(D,P,"ten",.005,a,b,8)) if z else 0
        if z: print(f"        at the +0.5% bar: {n5} trades")
    G.sort(reverse=True); print("CHOSEN",G[0]); __import__("pickle").dump(G,open("/home/claude/op/lmap_pick.pkl","wb"))
