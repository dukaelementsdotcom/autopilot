import sys; sys.argv=[sys.argv[0],sys.argv[1],"judge"]; exec(open("round2.py").read().split('if __name__')[0]); import json; from scipy.stats import t as Tt
X=load(Z,SHARE,END*D); X["btc"]=load(Z,["BTCUSDT"],END*D)["o"][:,0]; S=shares(X,JD,END-1); CK=clock(day(2025,1),day(2026,11,27))
x,w=CK["CLOCK SPEEDS UP all 24h"]; R={"BATON BACK":S["BATON BACK gap>=0.01 out 07:00"],"TWO THERMOMETERS":S["TWO THERMOMETERS gap>=0.01 from 08:00"],"CLOCK WITH THE PAYERS":([-(a+C_)-C_ for a in x],w)}
O={k:v["p"] for k,v in json.load(open("judge.json")).items()}
for k,(x,w) in R.items():
    print(k.ljust(24),T(x,w)); w=np.array(w); s=np.array([np.array(x)[w==u].sum() for u in np.unique(w)]); O[k]=float(Tt.sf(s.mean()/s.std(ddof=1)*len(s)**.5,len(s)-1))
x=np.array(R["CLOCK WITH THE PAYERS"][0]); w=np.array(R["CLOCK WITH THE PAYERS"][1])*7; print("   clock by year",[(y,int(((w>=day(y))&(w<day(y+1))).sum()) if y<2026 else int((w>=day(y)).sum()),round(100*x[(w>=day(y))&((w<day(y+1)) if y<2026 else True)].mean(),2)) for y in(2025,2026)]) if False else None
r=0
for i,k in enumerate(sorted(O,key=O.get)): r=max(r,min(1,O[k]*(len(O)-i))); print(k.ljust(24),"p",round(O[k],4),"Holm",round(r,4))
