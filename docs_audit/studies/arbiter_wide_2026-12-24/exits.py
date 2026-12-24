"""after the exam, information only: the same calls with the two exits already computed, and what the wins and losses look like"""
import sys; sys.argv=["x","none"]; from replica import *
for k in("core","wide"):
    d=pd.read_parquet(D+f"calls_{k}.parquet").sort_values(["t","p"],ascending=[True,False]).reset_index(drop=True); d=d[np.isfinite(d.blitz)&np.isfinite(d.arb)]; x=one_at_a_time(d[d.g>0],"hb"); b,a=x.blitz.values,x.arb.values; say("==",k,"Blitz exit: average win %.2f%%, average loss %.2f%%, won %.0f%%, needs %.0f%%"%(100*b[b>0].mean(),100*b[b<=0].mean(),100*(b>0).mean(),100*-b[b<=0].mean()/(b[b>0].mean()-b[b<=0].mean())))
    line("  +2%/48 h minus Blitz exit, same calls",a-b,x.t.values)
    for y in(2025,2026): q=((x.t>=ts(f"{y}-01-01"))&(x.t<ts(f"{y+1}-01-01"))).values; line(f"     {y}",(a-b)[q],x.t.values[q]); line(f"     {y} +2%/48 h itself",a[q],x.t.values[q])
    x["ha"]=48; z=one_at_a_time(d[d.g>0].assign(ha=48),"ha"); line("  +2%/48 h, coin blocked for 48 h",z.arb.values,z.t.values)
    for c in(.0025,.0015,.0010): say("     cost %.2f%%: Blitz exit %+.3f%%, +2%%/48 h %+.3f%%"%(100*c,100*(b.mean()+.0025-c),100*(a.mean()+.0025-c)))
