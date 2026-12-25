"""every voter of the frozen replica on 2024 (used to learn new ways of counting) and on 2025 - Nov 2026 (unseen): all 51 coins, every 4 hours, long and short"""
import sys; sys.path.insert(0,"../arbiter_wide_2026-12-24"); from replica import *
O="/home/claude/op/voters2y.parquet"
def build():
    B=pickle.load(open(D+"brain.pkl","rb")); P=pd.read_parquet(D+"core.parquet"); P=P[P.t>=ts("2023-11-15")].reset_index(drop=True); J=judge(P); print("rows",len(P),flush=True)
    m=(J.t>=ts("2024-01-01"))&(J.t<G1-3*86400)&np.isfinite(J.dvol)&np.isfinite(J.O)&(J.t//3600%4==0)&~P.coin.isin(C.DEAD).values; R_=np.flatnonzero(m); K=[]
    for q in range(0,len(R_),8000):
        r=R_[q:q+8000]; S=RF.score(J,{"fams":B["fams"],"sides":B["sides"]},r)
        for n,s in S.items():
            sd=1 if n=="long" else -1; st=RF.stop_pct(J.dvol[r]); y,ret=RF.barrier(J,r,sd,.02,st,48); K.append(pd.DataFrame({"t":J.t[r],"coin":J.coin[r],"side":sd,"p":s["prob"],"be":RF.breakeven(st),"stop":st,"y":y,"ret":ret,"r24":P.r24.values[r],"dvol":J.dvol[r],**{"v_"+f:np.asarray(v) for f,v in s["fams"].items()}}))
        print(q,len(R_),int(time.time()),flush=True)
    pd.concat(K,ignore_index=True).to_parquet(O)
if __name__=="__main__": build()
