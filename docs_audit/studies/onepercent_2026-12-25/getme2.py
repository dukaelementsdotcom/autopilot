from getme import *
X=load(); n=[str(x) for x in X["names"]]; J=set()
for lim in(.10,.15,.30,.45):
    for i,j,s,m in events(X,lim):
        t=(i+1)*H+T0
        if t>=ts("2022-01-01") and s>0:
            for b in(0,86400): J.add((n[j],dt.datetime.fromtimestamp(t-b-60,dt.timezone.utc).strftime("%Y-%m-%d")))
J=sorted(J,key=lambda a:a[1]); print(len(J),flush=True)
with ThreadPoolExecutor(32) as p: e=sum(p.map(one,J))
print("failed",e)
