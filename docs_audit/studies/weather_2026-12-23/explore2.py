from lib import *
from sklearn.ensemble import HistGradientBoostingRegressor as G
W,v=load(CUT); X=rel(table(W,v)); st=1609459200
def gbm(X,h,start,cols,step=91,gap=2,**k):
    out=np.full(len(X),np.nan); t=X.t.values; Y=(X[f"y{h}"]-X.lv7).to_numpy(); Z=X[cols].fillna(-9).to_numpy(float)+0
    for T in range(start,int(t.max())+1,step*DAY):
        te=(t>=T)&(t<T+step*DAY); tr=(t+h*DAY<=T-gap*DAY)&np.isfinite(Y)
        if te.any(): out[te]=G(max_iter=150,learning_rate=.04,max_leaf_nodes=8,min_samples_leaf=300,l2_regularization=20,random_state=0).fit(Z[tr],Y[tr]).predict(Z[te])
    return X.lv7.to_numpy()+out
for h in (1,3):
    y=X[f"y{h}"].to_numpy(); c={"last 7 days repeat":X.lv7.to_numpy(),"HAR coin alone (change)":forecast(X,h,st,["r_lv1","r_lv30"])}
    for a in (30,300,3000): c[f"REL ridge {a}"]=forecast(X,h,st,alpha=a)
    c["REL last 2 years"]=forecast(X,h,st,alpha=300,years=2); c["REL without weekday"]=forecast(X,h,st,[q for q in REL if q not in("wkend","fri","sun")],alpha=300); c["REL without fear gauge"]=forecast(X,h,st,[q for q in REL if not q.startswith("dv")],alpha=300)
    c["trees"]=gbm(X,h,st,REL); c["half ridge, half trees"]=(c["REL ridge 300"]+c["trees"])/2
    ok=np.isfinite(y)&(X.t.values>=st)&np.all([np.isfinite(q) for q in c.values()],0); b=np.mean((y-c["last 7 days repeat"])[ok]**2); print(f"--- next {h} day(s), {ok.sum()} rows"); yr=pd.to_datetime(X.t[ok],unit="s").dt.year.values
    for n,q in c.items(): e=(y-q)[ok]**2; print(f"{n:26s} mse {e.mean():.4f}  better than last week by {100*(1-e.mean()/b):5.1f}%  by year",[round(100*(1-e[yr==k].mean()/((y-c['last 7 days repeat'])[ok]**2)[yr==k].mean()),1) for k in (2021,2022,2023)])
