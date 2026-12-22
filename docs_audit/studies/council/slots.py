from wc import *; a=kof("2024-09-03"); b=kof("2025-12-27"); sc=np.where(OKC&np.isfinite(EV),EV,-9.)
v=sc[:,:,a:b].max((0,1)); print("best call each hour: EV quantiles",np.round(np.quantile(v[v>-9],[.5,.8,.9,.95,.99])*100,3)," hours with a valid call",np.mean(v>-9).round(3)," hours above break-even",np.mean(v>0).round(4))
for s,n in((0,"long"),(1,"short")):
    x=sc[s][:,a:b]; r=(z[n+"_r"])[:,a:b]; g=(x>-9)&np.isfinite(r); q=np.quantile(x[g],[.5,.9,.97,.99,.997]); print(n,"calls: average % in Blitz's shape by odds level (all, then top 50/10/3/1/.3%)",[round(float(r[g].mean())*100,3)]+[round(float(r[g&(x>u)].mean())*100,3) for u in q])
print("\nBLITZ RULE (above break-even)");
for sl in(1,2,3): print(" ",rep(book(sc,0.,a,b,"Blitz now (+1.125%, session)",sl),a,b,sl,.0012,f"{sl} at a time"))
Q_={q:np.quantile(v[v>-9],q) for q in(.5,.8,.95)}
for q,need in Q_.items():
    print(f"\nbar: best {100-q*100:.0f}% of hours")
    for kd in KINDS:
        for sl in(1,3): print(" ",rep(book(sc,need,a,b,kd,sl),a,b,sl,.0012,f"{kd[:30]} x{sl}"),flush=True)
