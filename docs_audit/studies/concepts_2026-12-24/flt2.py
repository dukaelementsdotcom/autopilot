import sys,json,time; sys.path.insert(0,'/home/claude/autopilot'); sys.path.insert(0,'/home/claude/autopilot/docs_audit/studies/concepts_2026-12-24')
from concepts import *; from rm import referee as RF
import gzip
f=lambda t:time.strftime('%b%d',time.gmtime(t)); X=[];seen=set()
for n in("ledger_hist","ledger"):
    for l in gzip.open('/home/claude/stcopy/archive/'+n+'.jsonl.gz','rt'):
        x=json.loads(l); k=(x['coin'],x['side'],x['t']//21600)
        if x.get('y') is None or x.get('unf') or x['prob']<x['be'] or k in seen: continue
        seen.add(k); X.append(x)
print('calls',len(X),{s:sum(x['side']==s for x in X) for s in('short','long')},f(min(x['t'] for x in X)),f(max(x['t'] for x in X)))
F='/home/claude/inv'; names=coins(F); D=load(F,names,idx(2026,12,24)); pre(D); rows=[]; memo={}
for x in X:
    c=x['coin']+'USDT'; e=(int(x['t'])-T0)//300
    if c not in D: continue
    d=D[c]; lc=d['lc']; b=d['b']; o=d['oi'][e-864:e]; p=np.exp(lc[e-864:e]); do=np.diff(o); add=np.where(np.isfinite(do)&(do>0),do,0); h=np.arange(e-4032,e,72); ex=lambda i:np.log(d['oi'][i]/(b[i,3]+b[i,6])); q=ex(h); n=ex(np.arange(e-12,e))
    if not add.sum()>0 or not np.isfinite(q).sum()>30 or not np.isfinite(n).any(): continue
    vol=np.nanstd(d['r12'][e-2016:e])*24**.5; L=np.clip((lc[e-1]-np.log(np.nansum(add*p[1:])/add.sum()))/vol,-3,3); N=(np.nanmean(n)-np.nanmean(q))/(np.nanstd(q)+1e-9); rows.append((x['t'],x['side']=='short',x['y'],x['be'],x['ret'],L,N,L*max(N,0)))
A=np.array(rows,float); np.save('/home/claude/inv/flt2.npy',A); print('with a door reading',len(A))
def blk(q): return np.array([(A[q&(A[:,0]//21600==k),2]-A[q&(A[:,0]//21600==k),3]).mean() for k in np.unique(A[q,0]//21600)])
def line(nm,q):
    if q.sum()<5: print(nm,int(q.sum())); return
    v=blk(q); print(f"{nm:44s} calls {int(q.sum()):4d} moves {len(v):3d} won {100*A[q,2].mean():.0f}% break-even {100*A[q,3].mean():.0f}% avg {100*A[q,4].mean():+.2f}% a call")
for nm,s in(("SHORT",A[:,1]==1),("LONG",A[:,1]==0)):
    g=-1 if nm=="SHORT" else 1; line(nm+" all",s); line(nm+" through the door",s&(A[:,7]*g>0)); line(nm+" no door",s&~(A[:,7]*g>0)); line(nm+"   losers but wide door",s&(A[:,5]*g>0)&(A[:,6]<=0)); line(nm+"   narrow door but they are winning",s&(A[:,5]*g<=0)&(A[:,6]>0))
    a,b=blk(s&(A[:,7]*g>0)),blk(s&~(A[:,7]*g>0))
    if len(a)>4 and len(b)>4: from scipy.stats import ttest_ind; t=ttest_ind(a,b,equal_var=False,alternative='greater'); print('   difference per move',round(a.mean()-b.mean(),3),'t',round(t.statistic,2),'p',round(t.pvalue,3))
