"""which readings are needed? 2024 only (explore). A = all 59; B = price, volume and aggressive buying only; C = B + depth of our own recorder's kind (hourly is enough) without open positions"""
from cond_wf import *
z=np.load("/home/claude/inv/cond_ex.npz"); Y,e,j,nm=z["Y"],z["e"],z["j"],[str(x) for x in z["nm"]]; w=np.load("/home/claude/inv/cond_wf24.npz"); Lo,Sh,H_=w["Lo"],w["Sh"],(w["hl"],w["hs"]); end=idx(2025,1,1); chk=e>=idx(2024,1,1)
OI_=[n for n in nm if n.startswith(("oi_","moi_")) or n in("narrow","mnarrow","lose","door","fresh","trapup","trapdn")]; DE=["lean2","lean2_1h"]
rep("A all readings, top 1%",trade(np.where(chk,w["p"],np.nan),bar(w["p"],e,1),e,j,Lo,Sh,H_,3),(2024,))
keep=[i for i,n in enumerate(nm) if n not in OI_+DE]; print("B uses",len(keep)); p=wf(Y[:,keep],e,Lo-Sh,qstart((2023,10),(2024,10)),end); np.save("/home/claude/inv/cond_B24.npy",p)
for pc in(1,.5,2): rep(f"B price and volume only, top {pc}%",trade(np.where(chk,p,np.nan),bar(p,e,pc),e,j,Lo,Sh,H_,3),(2024,))
print("agreement of the two scores",np.corrcoef(p[chk],w["p"][chk])[0,1].round(2))
