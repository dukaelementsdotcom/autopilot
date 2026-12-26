from engine import *
X=pickle.load(open("/home/claude/op/exit_paths.pkl","rb")); t=np.array([x[0] for x in X]); A=t<1767225600; base=np.array([play(x[5],0,.01,0,x[2],x[3])[0] for x in X]); print("today's exit: against the old minute study",round(100*np.mean([x[6] for x in X]),2),"now",round(100*base.mean(),2),"correlation",round(np.corrcoef(base,[x[6] for x in X])[0,1],3))
def say(n,r,q,more=""): print(f"{n:44s} trades {q.sum():4d} won {100*(r[q]>0).mean():.0f}% each {100*r[q].mean():+.2f}% worst {100*r[q].min():+.1f}% week t {wt(r[q],t[q]):+.1f} {more}")
say("today's exit 2025",base,A); G=[]
for c in GRID: R=run(X,c); G.append((wt(R[A,0],t[A]),c,R))
G.sort(key=lambda z:-z[0]); print("best ten on 2025 (clock k, min fall g, ladder a, target, stop)")
for w,c,R in G[:10]: say(str(c),R[:,0],A,f"| filled {R[A,2].mean():.2f} hours {R[A,1].mean()/60:.1f}")
print("what each idea does on average on 2025:"); 
for nm,ix,V in(("clock",0,KS),("ladder",2,AS),("target",3,TPS),("stop",4,SLS)): print("  ",nm,{v:round(100*np.mean([R[A,0].mean() for _,c,R in G if c[ix]==v]),2) for v in V})
pickle.dump((G[0][1],base),open("/home/claude/op/exit_pick.pkl","wb"))
