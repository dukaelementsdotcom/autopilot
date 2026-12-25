from look2 import *
if __name__=="__main__":
    X=load(); A=fund_panel(X); E=[e for e in events(X) if ts("2022-01-01")<=e[0]*H+T0<CUT-4*86400 and e[2]>0]; c="/home/claude/op/f24.pkl"
    D=pd.concat([feats(X,E,A),hold(X,E)],axis=1); D["i"]=[e[0] for e in E]; D["j"]=[e[1] for e in E]; D.to_pickle(c); I,J=D.i.values,D.j.values; t=I*H+T0; yr_=pd.to_datetime(t,unit="s").year.values
    ex_=[(.05,.05,12),(.10,.08,24),(.10,.05,24),(.15,.10,48),(.20,.10,72),(9.,.10,24)]; Lg={ex:sim(I,J,np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex) for ex in ex_}; S={ex:sim(I,J,-np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex) for ex in ex_}
    for f in("crowd","topacc","big"):
        x=D[f].values; print("==",f,"quantiles of the ratio",np.round(np.exp(np.nanpercentile(x,[5,10,20,50,80,90,95])),2))
        for lo,hi,nm in((0,.6,"<0.6"),(.6,.8,"0.6-0.8"),(.8,1,"0.8-1"),(1,1.3,"1-1.3"),(1.3,1.7,"1.3-1.7"),(1.7,2.5,"1.7-2.5"),(2.5,99,">2.5")):
            q=(np.exp(x)>=lo)&(np.exp(x)<hi); 
            if q.sum()<30: continue
            print(f" {nm:8s} n {q.sum():4d} days {len(np.unique(t[q]//86400)):3d} long: "+" ".join("%+.2f(%+.1f)"%tw(Lg[e][q],t[q]) for e in ex_)+" | short: "+" ".join("%+.2f(%+.1f)"%tw(S[e][q],t[q]) for e in ex_)+" | long10/8 by year "+str([round(100*np.nanmean(Lg[ex_[1]][q&(yr_==y)]),1) for y in(2022,2023,2024)]),flush=True)
