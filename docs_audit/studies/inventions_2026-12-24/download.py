"""every Binance USD-M USDT perpetual, delisted ones too: 1h bars + funding, monthly archive files -> one .npz per coin"""
import urllib.request,re,io,zipfile,os,sys,time,numpy as np,concurrent.futures as cf
S="https://s3-ap-northeast-1.amazonaws.com/data.binance.vision"; B="https://data.binance.vision/"
def get(u):
    for k in range(5):
        try: return urllib.request.urlopen(u,timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code==404: return None
            time.sleep(1+k)
        except Exception: time.sleep(1+k)
    raise RuntimeError("download failed: "+u)
def ls(prefix,delim=True):
    out=[];mk=""
    while True:
        x=get(f"{S}?prefix={prefix}&marker={mk}"+("&delimiter=/" if delim else "")).decode()
        k=re.findall(r"<CommonPrefixes><Prefix>(.*?)</Prefix>",x) if delim else re.findall(r"<Key>(.*?)</Key>",x); out+=k
        if "<IsTruncated>true" not in x: return out
        m=re.search(r"<NextMarker>(.*?)</NextMarker>",x); mk=m.group(1) if m else k[-1]
def rows(b):
    z=zipfile.ZipFile(io.BytesIO(b)); return [l.split(",") for l in z.read(z.namelist()[0]).decode().splitlines() if l[:1].isdigit()]
def coin(s):
    f=f"z/{s}.npz"
    if os.path.exists(f): return s,"have"
    ks=[k for k in ls(f"data/futures/um/monthly/klines/{s}/1h/",False) if k.endswith(".zip")]; fs=[k for k in ls(f"data/futures/um/monthly/fundingRate/{s}/",False) if k.endswith(".zip")]
    K=[];F=[]
    for k in sorted(ks):
        b=get(B+k)
        if b: K+=[(int(r[0])//1000 if len(r[0])<15 else int(r[0])//10**6,float(r[1]),float(r[2]),float(r[3]),float(r[4]),float(r[7]),float(r[10]),float(r[8])) for r in rows(b)]
    for k in sorted(fs):
        b=get(B+k)
        if b: F+=[(int(r[0])//1000,float(r[2])) for r in rows(b)]
    np.savez(f,k=np.array(K),f=np.array(F)); return s,len(K)
if __name__=="__main__":
    syms=[p.split("/")[-2] for p in ls("data/futures/um/monthly/klines/")]; syms=[s for s in syms if s.endswith("USDT")]; open("syms.txt","w").write("\n".join(syms)); print(len(syms),flush=True)
    bad=[]
    with cf.ThreadPoolExecutor(64) as ex:
        fu={ex.submit(coin,s):s for s in syms}
        for i,x in enumerate(cf.as_completed(fu)):
            try: x.result()
            except Exception as e: bad.append(fu[x]); print("BAD",fu[x],e,flush=True)
            if i%50==0: print(i,flush=True)
    print("DONE bad",bad,flush=True)
