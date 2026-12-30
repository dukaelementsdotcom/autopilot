"""python ../liquidity_2026-12-30/replay.py   (run inside factory_2026-12-27)"""
import os,sys,time; sys.path.insert(0,os.getcwd()); from factory import *
L="/home/claude/liq/"; T=pd.read_parquet(L+"trades.parquet"); X=load(); A=fund_panel(X); G=shields(X,A)["ten"]; Dp=pd.read_parquet(L+"depth.parquet"); Dp=Dp[Dp.ok=="ok"].drop_duplicates(["c","t"]).set_index(["c","t"]); N=pd.read_parquet(L+"now.parquet").set_index("c")
I,J,S=T.i.values.astype(np.int64),T.j.values.astype(np.int64),T.s.values.astype(float); k_=np.full(len(T),-1); er=np.full(len(T),9.)
for k,e in enumerate(EXS):
    p=path(I,J,S,X["o"],X["h"],X["l"],X["c"],A,*e); b=np.nan_to_num(p[:,1]).astype(int); y=p[:,0]-.0035-S*(np.exp(G[b]-G[I])-1); z=np.where(b==T.b.values,np.abs(y-T.r.values),9); u=z<er-1e-9; k_[u]=k; er[u]=z[u]
T["x"]=k_; print("exit rule found for",(er<1e-6).mean().round(4),T.groupby("lane").x.value_counts().to_dict())
# today's books: Bitget's walked price and spread from Binance's 1% depth
d=Dp.xs(1798588200,level="t")[["b1","a1"]].mean(axis=1); q=N.join(d.rename("d1"),how="inner").dropna(); q=q[q.d1>0]; fit={}
for s in ("spr","s200","s1100","s3000","s15000"): fit[s]=np.polyfit(np.log(q.d1),np.log(q[s].clip(lower=1e-6)),1); r_=np.log(q[s].clip(lower=1e-6))-np.polyval(fit[s],np.log(q.d1)); fit[s+"m"]=float(np.exp(r_).mean()); print(f"  {s}: rises {-fit[s][0]:.2f} when the book halves..., scatter x{np.exp(r_.std()):.2f}, at $15k depth {100*np.exp(np.polyval(fit[s],np.log(15e3)))*fit[s+'m']:.3f}%, $100k {100*np.exp(np.polyval(fit[s],np.log(1e5)))*fit[s+'m']:.3f}%, $1M {100*np.exp(np.polyval(fit[s],np.log(1e6)))*fit[s+'m']:.3f}%")
est=lambda s,x:np.exp(np.polyval(fit[s],np.log(np.maximum(x,500.))))*fit[s+"m"]
def dep(c,t,side): 
    try: v=Dp.loc[(c,t)][side]; return float(v) if np.isfinite(v) and v>0 else np.nan
    except KeyError: return np.nan
T["din"]=[dep(r.c,r.t0,"a1" if r.s>0 else "b1") for r in T.itertuples()]; T["dout"]=[dep(r.c,r.t1,"b1" if r.s>0 else "a1") for r in T.itertuples()]; T["dmid"]=T[["din","dout"]].mean(axis=1); T["din"]=T.din.fillna(T.dmid); T["dout"]=T.dout.fillna(T.dmid)
for s in("s200","s1100","s3000","s15000"): T["c"+s]=est(s,T.din)+est(s,T.dout)
T["spr"]=est("spr",T.din)
C={}
def bars(c,t0,n):
    o=[]
    for d in range(int(t0)//86400,int(t0+n)//86400+1):
        k=(c,d)
        if k not in C:
            f=f"{L}k/{c}_{time.strftime('%Y-%m-%d',time.gmtime(d*86400))}.npy"; C[k]=np.load(f) if os.path.exists(f) else np.zeros((0,6))
        o.append(C[k])
    if len(C)>4000: C.clear()
    a=np.concatenate(o); return a[(a[:,0]>=t0)&(a[:,0]<t0+n)]
fu=np.nan_to_num(A)
def replay(r,wait):
    """result of the coin alone (toll in, no costs), the entry against the hour's first price, hours held"""
    tp,sl,hz=EXS[r.x]; a=bars(r.c,r.t0,hz*3600)
    if len(a)<hz*50 or a[0,0]>r.t0+60: return (np.nan,)*4
    e=a[0,1] if wait==0 else (lambda b:(b[1]+b[4])/2)(a[min(wait//60,len(a)-1)]); q=a if wait==0 else a[a[:,0]>r.t0+wait]; s=r.s; hi,lo=q[:,2],q[:,3]
    st=(lo<=e*(1-sl)) if s>0 else (hi>=e*(1+sl)); tg=(hi>=e*(1+tp)) if s>0 else (lo<=e*(1-tp)); n1=st.argmax() if st.any() else 10**9; n2=tg.argmax() if tg.any() else 10**9
    if n1<=n2 and n1<10**9: g=-sl; n=n1; op=s*(q[n,1]/e-1); g=min(g,op)                                                    # a jump through the stop costs the jump
    elif n2<10**9: g=tp; n=n2
    else: n=len(q)-1; g=s*(q[-1,4]/e-1)
    h=int((q[n,0]-r.t0)//3600); f=-s*fu[r.i+2:r.i+2+h,r.j].sum(); return g+f,s*(e/a[0,1]-1),h,0 if n1<=n2 and n1<10**9 else 1 if n2<10**9 else 2
for w in(0,60,300): z=np.array([replay(r,w) for r in T.itertuples()]); T[f"g{w}"],T[f"gap{w}"],T[f"h{w}"],T[f"how{w}"]=z.T
for w in(0,60,300): b=np.clip(T.i+1+np.nan_to_num(T[f"h{w}"]).astype(int),0,len(G)-1).astype(int); T[f"n{w}"]=T[f"g{w}"]-T.s*(np.exp(G[b]-G[T.i])-1)
T.to_parquet(L+"rep.parquet")
