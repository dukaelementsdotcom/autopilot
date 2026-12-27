from run5 import *; RD,_,RS=pickle.load(open("/home/claude/op/three_lanes.pkl","rb")); P,S0=tests(RS+RD,"2025-01-01","2026-12-01"); I,L,M,r,J=P
say("0.25% more costs a trade",many(P,S0,1.24,.9,1.5,shift=.0025))
rng=np.random.default_rng(0); q=rng.random(len(I))>.2; say("one trade in five missed",many((I[q],L[q],M[q],r[q],J[q]),S0,1.24,.9,1.5))
o=np.argsort(-r); q=np.ones(len(I),bool); q[o[:25]]=False; say("without the 25 best trades",many((I[q],L[q],M[q],r[q],J[q]),S0,1.24,.9,1.5))
