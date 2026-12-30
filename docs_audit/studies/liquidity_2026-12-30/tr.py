import os,sys; sys.path.insert(0,os.getcwd()); from factory import *
RD,_,RS=pickle.load(open("/home/claude/op/three_lanes.pkl","rb")); X=load(); n=[str(x) for x in X["names"]]; v24=pd.DataFrame(np.nan_to_num(X["v"])).rolling(24,min_periods=1).sum().values; R=[]
for l,Z in(("draft",RD),("surest",RS)):
    for x in Z: i,j,b=int(x[0]),int(x[1]),int(x[3]); R.append((l,n[j],int(x[2]),i,j,b,(i+1)*H+T0,(b+1)*H+T0,float(x[4]),float(x[5]),float(v24[i,j]),float(X["c"][i,j])))
pd.DataFrame(R,columns="lane c s i j b t0 t1 r sure vol px".split()).to_parquet("/home/claude/liq/trades.parquet"); print(pd.DataFrame(R).head(3)); d=pd.DataFrame(R)[10]/1e6; print(d.describe(percentiles=[.05,.1,.25,.5,.75,.9]).round(1))
