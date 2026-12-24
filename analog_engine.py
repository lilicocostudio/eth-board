# 相似盤勢 → 未來幾種走法（kNN 找歷史相似時刻，再把它們之後的路徑分群）
import json,numpy as np
_A=None
def load():
    global _A
    if _A is None:
        raw=json.load(open(__file__.rsplit('/',1)[0]+'/analog.json'));_A={}
        for tf,rows in raw.items():
            _A[tf]=dict(t=np.array([r[0] for r in rows]),X=np.array([r[1] for r in rows],float),P=np.array([r[2] for r in rows],float),
                        hi=np.array([r[3] for r in rows]),lo=np.array([r[4] for r in rows]))
    return _A
W=np.array([2,1,1,1,1,1,1,2,1,1,2,.7,.7])   # ST 方向類特徵加重
def scenarios(tf,x,before=None,k=120,nc=3,seed=0):
    A=load()[tf];m=np.ones(len(A['t']),bool)
    if before is not None:m=A['t']<before
    X=A['X'][m];P=A['P'][m];hi=A['hi'][m];lo=A['lo'][m]
    sd=X.std(0)+1e-9;d=(((X-np.array(x))/sd*W)**2).sum(1);idx=np.argsort(d)[:k]
    Pk=P[idx];rng=np.random.default_rng(seed);cen=Pk[rng.choice(len(Pk),nc,replace=False)]
    for _ in range(30):
        lab=((Pk[:,None,:]-cen[None])**2).sum(2).argmin(1)
        cen=np.array([Pk[lab==c].mean(0) if (lab==c).any() else cen[c] for c in range(nc)])
    out=[]
    for c in range(nc):
        s=lab==c
        if not s.any():continue
        med=np.median(Pk[s],0)
        out.append(dict(share=float(s.mean()),path=med.tolist(),end=float(med[-1]),hi=float(np.median(hi[idx][s])),lo=float(np.median(lo[idx][s]))))
    out.sort(key=lambda r:-r['share'])
    allp=dict(end_med=float(np.median(Pk[:,-1])),hi=float(np.median(hi[idx])),lo=float(np.median(lo[idx])),p_up=float((Pk[:,-1]>0).mean()))
    return out,allp
def updown(tf,x,before=None,k=120):
    # 12/24 改：不再分三群（k-means 對單峰分布永遠切出一大塊「中間組」，看起來像橫盤 50–60%，實際只有 33%）
    # 改成按 24h／5 天後收在上面或下面分兩組，機率加起來 100%
    A=load()[tf];m=np.ones(len(A['t']),bool)
    if before is not None:m=A['t']<before
    X=A['X'][m];P=A['P'][m];hi=A['hi'][m];lo=A['lo'][m]
    sd=X.std(0)+1e-9;d=(((X-np.array(x))/sd*W)**2).sum(1);idx=np.argsort(d)[:k]
    Pk=P[idx];hk=hi[idx];lk=lo[idx];out=[]
    for nm,s in (('往上走',Pk[:,-1]>0),('往下走',Pk[:,-1]<=0)):
        if s.sum()<5:continue
        med=np.median(Pk[s],0)
        out.append(dict(name=nm,share=float(s.mean()),path=med.tolist(),end=float(med[-1]),hi=float(np.median(hk[s])),lo=float(np.median(lk[s])),
                        q_big=float((np.abs(Pk[s][:,-1])>0.02).mean())))
    out.sort(key=lambda r:-r['share'])
    allp=dict(end_med=float(np.median(Pk[:,-1])),hi=float(np.median(hk)),lo=float(np.median(lk)),p_up=float((Pk[:,-1]>0).mean()),
              flat=float((np.abs(Pk[:,-1])<0.01).mean()))
    return out,allp
