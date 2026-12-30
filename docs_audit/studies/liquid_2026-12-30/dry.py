"""dry run with the real exchanges: pretends the last full hour is the next draft"""
import sys,time,json,copy; sys.path.insert(0,"/home/claude/autopilot"); import rm.liquid as LQ,rm.fivexl as FL,rm.fivex as F,rm.inventions as I
from rm.team import branch_json
hour=int(time.time())//3600*3600; off=time.time()-(hour-LQ.READ-2); clock=lambda:time.time()-off; old=branch_json("draft","state.json.gz"); real=I.get; n={}
def f(p,**k): n[p]=n.get(p,0)+1; return real(p,**k)
_m=I.many; I.many=lambda j,stop,w=6:_m(j,stop+off,w)
slept=[0.]
def sleep(x):
    global off
    slept[0]+=x; off-=0 
    import builtins; time.sleep(min(x,1)); 
    globals()["off"]=off-max(0,x-1)
t=time.time(); E=LQ.entry(hour,lambda:(branch_json("sheriff","state.json.gz"),branch_json("sheriff","prices.json.gz")),old,clock=lambda:time.time()-off,sleep=sleep,fetch=f); v,c=E.pop("vol",{}),E.pop("cold",{})
print("real seconds",round(time.time()-t),"| calls",n,"| error",E["error"],"| filled",E["at"] and round(E["at"]-hour,2),"s from the hour, books took",E.get("took"),"| decided",E.get("made"),"s before | read",E["read"])
for w in E["W"]: print("  ",w["c"],w["s"],w["sure"],"vol $M",round(w["vol"]/1e6),"spread",w["spr"] and round(100*w["spr"],3),"->",w["no"] or ("in",w["in"],"walk",[(u,x and round(100*x,3)) for u,x in w["walk"]]))
json.dump(E,open("/home/claude/lq/E.json","w"))
if E["at"]:
    now=time.time(); S=LQ.fresh(hour-7200); S["hour"]=hour-LQ.EVERY; S=LQ.run(S,now,lambda:[E]); V=LQ.view(S); print("lane:",V["eq"],V["open"],V["errors"],LQ.health({"liquid":V})); P=FL.fresh(hour-60); P=FL.run(P,min(now,hour+2300),lambda:branch_json("sheriff","state.json.gz"),lambda:S); X=FL.view(P); print("pot:",{k:X[k] for k in("pot","vault","paid","margin","errors","open")}); [print("  ",x["text"]) for x in X["log"]]; print(FL.health({"fivexl":X},X["at"]+60))
