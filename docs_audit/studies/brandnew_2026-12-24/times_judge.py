from times import *
d=R[(R.G==.01)&(R.t//86400>=mid)]; show("JUDGE gap 1%",d)
for p,e in d.groupby("pair"): show("   "+p,e)
EXACT={"TQQQ","SQQQ","MUU","INTW","SNXX","MVLL","MSTU","CSOPSKHYNIX2L"}; show("info: exact twins, all days",R[(R.G==.01)&R.pair.isin(EXACT)]); show("info: exact twins, judge",d[d.pair.isin(EXACT)])
