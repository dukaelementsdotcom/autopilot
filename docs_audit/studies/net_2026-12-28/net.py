import os,sys; h0=os.getcwd(); os.chdir("../fivex_2026-12-28"); sys.path.insert(0,os.getcwd()); from run5 import *; os.chdir(h0)
@njit
def runN(t0,hours,goal,K,cap,mult,I,L,M,J,s,lev):
    """as run(), but the shields of all open trades are netted; M here has the shield's 0.10% NOT taken off"""
    cash=1.; on=np.zeros(64,np.int64); d=np.zeros(64); m=0; q=np.searchsorted(I,t0); nt=0; ug=0.; un=0
    def_=0.
    for t in range(t0,t0+hours):
        v=cash
        for a in range(m): v+=d[a]*M[on[a],t-1-I[on[a]]]
        while q<len(I) and I[q]<=t:
            k=q; q+=1; same=False; g=0.; net=0.
            for a in range(m): same|=J[on[a]]==J[k]; g+=d[a]; net-=s[on[a]]*d[a]
            if same or m>=12: continue
            left=max((t0+hours-t)/hours,1/60.); x=mult*goal*ppf_phi(min(max(v/goal,1e-6),1-1e-9))/left**.5/K; top=cap*v*lev
            # largest x with g+x+|net-s*x| <= top
            z=-s[k]
            if net*z>=0: y=(top-g-abs(net))/2
            else:
                y=abs(net) if g+abs(net)<=top else 0.
                if y>0: y=max(y,(top-g+abs(net))/2)
            x=min(x,max(0.,y))
            if x<=.005*v: continue
            cash-=.0005*abs(abs(net+z*x)-abs(net)) if net*(net+z*x)>=0 else .0005*(abs(net)+abs(net+z*x)); on[m]=k; d[m]=x; m+=1; nt+=1
        v=cash; g=0.; net=0.
        for a in range(m): v+=d[a]*M[on[a],t-I[on[a]]]; g+=d[a]; net-=s[on[a]]*d[a]
        G_=g+abs(net); ug+=G_/max(v,1e-9)/lev; un+=1
        if v<=.01*G_ or v<=.01: return 0.,t-t0,nt,ug/un
        if v-.002*G_/2>=goal: return v-.002*G_/2,t-t0,nt,ug/un
        a=0
        while a<m:
            k=on[a]
            if t-I[k]>=L[k]-1:
                cash+=d[a]*M[k,L[k]-1]; n2=net+s[k]*d[a]; cash-=.0005*(abs(abs(n2)-abs(net)) if net*n2>=0 else abs(net)+abs(n2)); net=n2; m-=1; on[a]=on[m]; d[a]=d[m]
            else: a+=1
    return v,hours,nt,ug/un
def manyN(P,S,s,K,cap,mult,shift=0.,free=.001,lev=20.):
    I,L,M,r,J=P; M=M+free-shift*np.minimum(np.arange(1,51)[None]/L[:,None],1); return np.array([runN(int(t),720,5.,K,cap,mult,I,L,M,J,s,lev) for t in S])
def side(R): return np.array([float(x[2]) for x in sorted(R,key=lambda x:(x[0],-x[5]))])
if __name__=="__main__":
    a,b="2023-01-01","2025-01-01"; J=deep(); J=J[J.t<ts(b)].reset_index(drop=True); RS=pick(J,np.load("/home/claude/op/d24_ten.npy")[:len(J)],"ten",.01,a,b,4); D=pd.read_pickle("/home/claude/op/fac_DRAFT24.pkl"); RD=pick(D,np.load("/home/claude/op/fac_DRAFT24.npy"),"ten",.005,a,b,8); del D; pickle.dump((RD,None,RS),open("/home/claude/op/two_lanes24.pkl","wb"))
    P,S0=tests(RS+RD,a,b); s=side(RS+RD); say("2023-24: every trade its own shield (as live)",many(P,S0,1.24,.9,1.5)); Z=manyN(P,S0,s,1.24,.9,1.5); say("2023-24: one shield for all",Z); print("   average margin in use",round(Z[:,3].mean(),2)); say("   no edge",manyN(P,S0,s,1.24,.9,1.5,shift=P[3].mean()))
    RD,_,RS=pickle.load(open("/home/claude/op/three_lanes.pkl","rb")); P,S0=tests(RS+RD,"2025-01-01","2026-12-01"); s=side(RS+RD); say("2025-26: every trade its own shield (as live)",many(P,S0,1.24,.9,1.5)); say("2025-26: one shield for all",manyN(P,S0,s,1.24,.9,1.5)); say("   0.25% more costs",manyN(P,S0,s,1.24,.9,1.5,shift=.0025)); say("   half the edge",manyN(P,S0,s,1.24,.9,1.5,shift=P[3].mean()/2)); say("   no edge",manyN(P,S0,s,1.24,.9,1.5,shift=P[3].mean()))
