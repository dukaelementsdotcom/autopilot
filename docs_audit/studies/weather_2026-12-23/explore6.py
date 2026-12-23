from lib import *
W,v=load(CUT); X=rel(table(W,v)); st=1609459200; coins=list(W["o"].columns); data=book_data(W,CUT,coins); days=data[0]
f={h:forecast(X,h,st,alpha=A) for h in (1,3)}; put=lambda s:pd.Series(s,index=pd.MultiIndex.from_arrays([X.coin,X.t//DAY])).unstack().reindex(index=coins,columns=days).to_numpy()*1.
mix=.5*np.log((np.exp(2*f[1])+np.exp(2*f[3]))/2); rat=.5*np.log(1.); cc=1.12                         # daily volatility from the hourly range measure; cc puts it on the scale of close-to-close moves
print("scale check: median realised daily move / forecast", np.nanmedian(np.abs(np.log(data[2][:,1:]/data[2][:,:-1]))[:,366:]/.6745)/np.nanmedian(np.exp(put(mix))*24**.5))
V={"today: last ~20 days":None,"last 7 days":np.exp(put(X.lv7.to_numpy()))*24**.5*cc,"weather 1 day":np.exp(put(f[1]))*24**.5*cc,"weather 3 days":np.exp(put(f[3]))*24**.5*cc,"weather 1+3 days":np.exp(put(mix))*24**.5*cc}
a=np.searchsorted(days,st//DAY)+5; base=None
for n,s in V.items():
    r,tv=account(sized(s,data),data); r=r[a:-1]; k=describe(r)
    if base is None: base=k["vol"]
    q=describe(r*base/k["vol"]); print(f"{n:22s} Sharpe {k['sharpe']:.2f} vol {k['vol']:.2f} | at equal risk: year {q['year']*100:.0f}% worst fall {q['fall']*100:.0f}% worst 1% days {q['worst']*100:.2f}% | wobble of its monthly risk {k['wobble']:.3f} | turnover {tv[a:].mean():.2f}")
