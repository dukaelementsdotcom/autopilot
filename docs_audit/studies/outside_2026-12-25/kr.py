import sys; sys.path.insert(0,"/home/claude/autopilot/docs_audit/studies/brandnew_2026-12-24"); from base import *
def shift(a,k): b=np.full(a.shape,np.nan); b[k:]=a[:-k]; return b
def krw(X,D="/home/claude/kr/u60/"):
    """Upbit hourly close and volume (won) on the perp table; 1000X perps scaled"""
    nm=[str(x) for x in X["names"]]; C=np.full(X["c"].shape,np.nan,"float32"); V=np.zeros(X["c"].shape,"float32"); n=len(C)
    for j,s in enumerate(nm):
        k=1.
        for m in("1000000","1000"):
            if s.startswith(m): k=float(m); s=s[len(m):]; break
        f=D+s+".npy"
        if not os.path.exists(f): continue
        a=np.load(f); 
        if len(a)<500: continue
        i=((a[:,0]-T0)//H).astype(int); q=(i>=0)&(i<n); C[i[q],j]=a[q,4]*k; V[i[q],j]=a[q,5]
    return C,V
def island(X,C,V,look=72,minusd=1e5):
    """own premium minus the middle premium (premium in won per dollar), and that against its mean of the last `look` hours"""
    P=np.log(C)-np.log(X["c"]); fx=np.nanmedian(np.where(X["live"],P,np.nan),1,keepdims=True); usd=V/np.exp(fx); Pi=P-fx; b=pd.DataFrame(Pi).rolling(look,min_periods=look//2).median().shift(1).values; return Pi,Pi-b,usd
