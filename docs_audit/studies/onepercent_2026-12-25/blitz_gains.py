from shield import *
X=load(); A=fund_panel(X); G=shields(X,A)["ten"]; full=[str(x) for x in X["names"]]; d=pd.read_parquet("/home/claude/arb/calls_core.parquet"); d=d[(d.g>0)&d.coin.isin(full)].sort_values(["t","p"],ascending=[True,False]).reset_index(drop=True); d["i"]=((d.t-T0)//H).astype(int); d["j"]=[full.index(c) for c in d.coin]; d["edge"]=d.p-d.be; d=d[(d.i>200)&(d.i<N-80)].reset_index(drop=True)
print(len(d),"calls, row time = the hour just closed; entry at the next open"); I,J=d.i.values.astype(np.int64),d.j.values.astype(np.int64); vol=np.array([np.nanstd(np.diff(np.log(X["c"][i-168:i+1,j])))*24**.5 for i,j in zip(I,J)]); own=np.clip(1.25*vol,.015,.04)
@njit
def go(I,J,s,o,h,l,c,fu,tp,SL,hz):
    out=np.full((len(I),2),np.nan)
    for q in range(len(I)):
        t,j,sl=I[q],J[q],SL[q]
        if not o[t+1,j]>0: continue
        p=o[t+1,j]; f=0.; r=np.nan; a=t+1
        for a in range(t+1,t+1+hz):
            if a>t+1: f-=s*fu[a,j]
            if not h[a,j]>0: continue
            r=s*(c[a,j]/p-1)
            if h[a,j]>=p*(1+sl): r=-sl; break
            if l[a,j]<=p*(1-tp): r=tp; break
        out[q,0]=r+f; out[q,1]=a
    return out
def one_at_a_time(r,b,lev,m,a,z):
    eq=500.; pk=500.; dd=0; free=0; n=[]
    for k in np.flatnonzero((d.t.values>=a)&(d.t.values<z)):
        if I[k]<free or not np.isfinite(r[k]): continue
        free=int(b[k]); eq*=1+m*max(lev*r[k],-1); pk=max(pk,eq); dd=max(dd,1-eq/pk); n.append(r[k])
        if eq<1: break
    return eq,dd,len(n),np.mean(n)
def percoin(b,a,z):
    fr={}; keep=[]
    for k in np.flatnonzero((d.t.values>=a)&(d.t.values<z)):
        if I[k]>=fr.get(J[k],0): fr[J[k]]=int(b[k]); keep.append(k)
    return np.array(keep)
Y1,Y2,Y3=ts("2025-01-01"),ts("2026-01-01"),ts("2026-12-01"); R=[]
for sh in(0,1):
    for tp in(.01125,.02,.03,.05,.08,.12):
        for sn,SL in(("own",own),("2%",np.full(len(d),.02)),("3%",np.full(len(d),.03)),("4%",np.full(len(d),.04))):
            for hz in(12,24,48,72):
                x=go(I,J,-1.,X["o"],X["h"],X["l"],X["c"],A,tp,SL,hz); b=np.nan_to_num(x[:,1]).astype(int); r=x[:,0]-.0025+(np.exp(G[b]-G[I])-1-.001 if sh else 0); row=[sh,tp,sn,hz]
                for a,z in((Y1,Y2),(Y2,Y3)): k=percoin(b,a,z); k=k[np.isfinite(r[k])]; m,t=tw(r[k],d.t.values[k]); e=one_at_a_time(r,b,20,.30,a,z); row+=[len(k),m,t,e[0],e[1],e[2],100*e[3]]
                R.append(row)
T=pd.DataFrame(R,columns="shield tp stop hold n25 all25 t25 eq25 fall25 tr25 one25 n26 all26 t26 eq26 fall26 tr26 one26".split()); T.to_pickle("/home/claude/op/blitz_gains.pkl"); pd.set_option("display.width",250)
print("TODAY'S EXIT:\n",T[(T.tp==.01125)&(T.stop=="own")&(T.hold==12)].round(2).to_string(index=False)); print("BEST 10 BY 2025 (all calls), then what 2026 says:\n",T.sort_values("t25",ascending=False).head(10).round(2).to_string(index=False)); print("how many of the",len(T),"forms are above zero in 2025:",(T.all25>0).sum(),"in 2026:",(T.all26>0).sum(),"both:",((T.all25>0)&(T.all26>0)).sum(),"| rank agreement of the two years",round(T.all25.corr(T.all26,method="spearman"),2)); print(T.groupby(["shield","tp"])[["all25","all26","one25","one26"]].mean().round(2).to_string())
