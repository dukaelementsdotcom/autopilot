"""steps: train (core panel, brain, core check) | wide (calls on the unseen coins, saved, no results printed) | exam"""
import os,sys,time,pickle,json; os.environ["RM_DATA"]="/home/claude/arb"; sys.path.insert(0,"/home/claude/autopilot"); import numpy as np,pandas as pd; from scipy.stats import t as Tt
from rm import config as C,features as F,referee as RF,witnesses as W_; from rm.judge import Judge
W_.panel_extras=lambda *a,**k:{}                                   # the add-on witnesses are not part of the brain itself
D="/home/claude/arb/"; ts=lambda s:int(pd.Timestamp(s).timestamp()); G0,G1=ts("2025-01-01"),ts("2026-12-01"); say=lambda *a:print(*a,flush=True)
def judge(P): J=Judge(P); J.val0,J.hold0,J.t_end=ts("2024-01-01"),G0,G1; return J
def calls(J,B,rows,reg,short=True):
    S=RF.score(J,{"fams":B["fams"],"sides":{k:v for k,v in B["sides"].items() if short is None or (k=="short")==short}},rows); out=[]
    for name,s in S.items():
        sd=B["sides"][name]; be=RF.breakeven(RF.stop_pct(J.dvol[rows])); g=np.array([{None:0,"A":2,"B":1}[RF.grade(s["prob"][i],{f:p[i] for f,p in s["fams"].items()},sd["base"],sd["margin"],be[i],s["unfamiliar"][i])] for i in range(len(rows))],np.int8)
        out.append(pd.DataFrame({"row":rows,"t":J.t[rows],"coin":J.coin[rows],"side":1 if name=="long" else -1,"g":g,"p":s["prob"],"be":be,"reg":[reg.get(int(x),"?") for x in J.t[rows]]}))
    return pd.concat(out,ignore_index=True)
def outcome(J,d):
    for nm,tg,hz in(("blitz",.01125,12),("arb",.02,48)):
        for sd in(1,-1):
            q=(d.side==sd).values
            if q.any(): r=d.row.values[q]; y,ret=RF.barrier(J,r,sd,tg,RF.stop_pct(J.dvol[r]),hz); d.loc[q,nm]=ret; d.loc[q,nm+"_y"]=y
    return d
def hold(J,r,sd,tg,hz):
    st=RF.stop_pct(J.dvol[r]); h=np.full(len(r),hz); op=np.ones(len(r),bool); e=J.O[r]
    for j in range(hz):
        k=np.minimum(r+j,J.last[r]); hit=op&((J.H[k]>=e*(1+st))|(J.L[k]<=e*(1-tg)) if sd<0 else (J.L[k]<=e*(1-st))|(J.H[k]>=e*(1+tg))); h[hit]=j+1; op&=~hit
    return h
def one_at_a_time(d,col):
    out=[]; free={}
    for i,(t,c,h) in enumerate(zip(d.t.values,d.coin.values,d[col].values)):
        if t>=free.get(c,0): out.append(i); free[c]=t+int(h)*3600
    return d.iloc[out]
def line(nm,x,t):
    if len(x)<10: say(f"{nm:46s} n {len(x)}"); return None
    w=t//604800; s=pd.Series(x).groupby(w).sum().values; tt=s.mean()/s.std(ddof=1)*len(s)**.5; say(f"{nm:46s} n {len(x):6d}  days {len(np.unique(t//86400)):4d}  won {100*np.mean(x>0):.0f}%  net {100*np.mean(x):+.3f}%  weekly t {tt:+.2f}  p {Tt.sf(tt,len(s)-1):.4f}"); return tt
if __name__=="__main__" and sys.argv[1]=="train":
    t0=time.time(); P=F.build(log=say); P=P.drop(columns=[c for c in P.columns if (c[:2] in("L_","S_") and c!="L_r24") or c.startswith("p_hl") or c.startswith("hl") or c.startswith("w_")]); say("empty columns:",[c for c in P.columns if P[c].dtype.kind=="f" and P[c].notna().sum()==0]); P.to_parquet(D+"core.parquet",index=False); say("panel",P.shape,round(time.time()-t0)); J=judge(P); B=RF.train(J,log=say); pickle.dump(B,open(D+"brain.pkl","wb")); reg=RF.regimes(J,np.unique(J.t)); pickle.dump(reg,open(D+"reg.pkl","wb")); say("trained",round(time.time()-t0))
    for k,s in B["sides"].items(): say(k,"margin",s["margin"],"off",s["off"],"live",s["live"],"exam 2025-26",s["exam"])
if __name__=="__main__" and sys.argv[1] in("core","wide"):
    B=pickle.load(open(D+"brain.pkl","rb")); reg=pickle.load(open(D+"reg.pkl","rb")); P=pd.read_parquet(D+"core.parquet"); J0=judge(P)
    if sys.argv[1]=="core":
        m=(J0.t>=G0)&(J0.t<G1)&np.isfinite(J0.dvol)&np.isfinite(J0.O)&~P.coin.isin(C.DEAD).values; m&=np.array([reg.get(int(x),"?")=="down-calm" for x in J0.t]); d=outcome(J0,calls(J0,B,np.flatnonzero(m),reg)); d["hb"]=hold(J0,d.row.values,-1,.01125,12); d.to_parquet(D+"calls_core.parquet"); say("core hours in falling and calm",len(d),"calls",int((d.g>0).sum()))
    else:
        need=sorted({c for v in B["fams"].values() for c in v}|set(RF.KNN_FEATS)|{"p_vol24"}); L=sorted({f[:-10] for f in os.listdir(D+"raw") if f.endswith("_k.parquet")}-set(C.COINS)); LV={k[:-4]:set(v) for k,v in json.load(open("/home/claude/inv/wide.json")).items()}; keep=[]; P=P[P.t>=ts("2024-08-01")].reset_index(drop=True)
        for q in range(0,len(L),40):
            X=F.build_extra(P,L[q:q+40],need,say); X=X[X.t>=ts("2024-09-01")].reset_index(drop=True); J=judge(X); day=(J.t-ts("2022-12-01"))//86400; lv=np.array([int(a) in LV.get(c,()) for a,c in zip(day,J.coin)]); m=(J.t>=G0)&(J.t<G1)&lv&np.isfinite(J.dvol)&np.isfinite(J.O)&np.array([reg.get(int(x),"?")=="down-calm" for x in J.t]); r=np.flatnonzero(m)
            if not len(r): continue
            d=outcome(J,calls(J,B,r,reg)); d["hb"]=hold(J,d.row.values,-1,.01125,12); d["batch"]=q; keep.append(d); say(q,len(L),"hours",len(d),"calls",int((d.g>0).sum()))
        pd.concat(keep,ignore_index=True).to_parquet(D+"calls_wide.parquet")
if __name__=="__main__" and sys.argv[1]=="exam":
    Z={k:pd.read_parquet(D+f"calls_{k}.parquet").sort_values(["t","p"],ascending=[True,False]).reset_index(drop=True) for k in("core","wide") if os.path.exists(D+f"calls_{k}.parquet")}
    for k,d in Z.items():
        d=d[np.isfinite(d.blitz)]; base=d.groupby("t").blitz.mean(); x=one_at_a_time(d[d.g>0],"hb"); say("\n====",k,"coins",d.coin.nunique(),"with a call",x.coin.nunique()); line("SHORT calls, Blitz exit",x.blitz.values,x.t.values)
        for y in(2025,2026): q=(x.t>=ts(f"{y}-01-01"))&(x.t<ts(f"{y+1}-01-01")); line(f"   {y}",x.blitz.values[q],x.t.values[q])
        line("   minus shorting every live coin that hour",x.blitz.values-base.reindex(x.t).values,x.t.values); e=one_at_a_time(d,"hb"); line("   shorting every live coin, all hours",e.blitz.values,e.t.values); a=x[x.g==2]; line("   grade A only",a.blitz.values,a.t.values); line("   +2% target, 48 h (info)",x.arb.values,x.t.values); f=x.groupby("t").head(1); f=f.assign(coin="any"); f=one_at_a_time(f,"hb"); line("   one trade at a time, the best call",f.blitz.values,f.t.values)
    if len(Z)==2: a,b=[set(z[z.g>0].t//86400) for z in Z.values()]; say("\ndays with a call: core",len(a),"wide",len(b),"either",len(a|b),"of",(G1-G0)//86400)
