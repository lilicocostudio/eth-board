# 乾旱濾網（閉關 12/24）：用 OKX 1H 重算第十一招（週一破頂）、第十三招（每日破頂）最近的實際結果
# 最近 10 筆合計 < −3R → 乾旱期：每筆風險降到 1/3
import json,urllib.request,time,os
from core import supertrend
D=os.path.dirname(os.path.abspath(__file__))
def _get(u):
    r=urllib.request.Request('https://www.okx.com'+u,headers={'User-Agent':'eth-signal'})
    return json.load(urllib.request.urlopen(r,timeout=15))['data']
def hist1h(n=2200):
    out={};after=''
    while len(out)<n:
        d=_get('/api/v5/market/history-candles?instId=ETH-USDT-SWAP&bar=1H&limit=100'+(f'&after={after}' if after else ''))
        if not d:break
        for x in d:
            if x[8]=='1':out[int(x[0])]=[float(v) for v in x[1:5]]
        after=min(int(x[0]) for x in d);time.sleep(0.15)
    ks=sorted(out);return ks,[out[k][1] for k in ks],[out[k][2] for k in ks],[out[k][3] for k in ks]
def compute():
    T,H,L,C=hist1h();n=len(C)
    # 4H（UTC 對齊）由 1H 合成；每根 1H 對應「已收盤」的最後一根 4H 的 ST 方向
    b4={}
    for t,h,l,c in zip(T,H,L,C):
        k=t//14400000;v=b4.get(k)
        b4[k]=[max(v[0],h),min(v[1],l),c,v[3]+1] if v else [h,l,c,1]
    k4=[k for k in sorted(b4) if b4[k][3]==4]
    d4,_=supertrend([b4[k][0] for k in k4],[b4[k][1] for k in k4],[b4[k][2] for k in k4])
    st4={k:d for k,d in zip(k4,d4)}
    c4=[b4[k][2] for k in k4];ma60={k4[j]:(sum(c4[j-59:j+1])/60 if j>=59 else None) for j in range(len(k4))}
    def m60(i):
        k=(T[i]+3600000)//14400000-1
        while k not in ma60 and k>k4[0]:k-=1
        return ma60.get(k)
    def up60(i):
        m=m60(i-1);return m is not None and C[i-1]>=m
    def s4(i):  # 第 i 根 1H 收盤時，最後一根已收盤 4H 的方向
        k=(T[i]+3600000)//14400000-1
        while k not in st4 and k>k4[0]:k-=1
        return st4.get(k,0)
    # 週段數（3% ZigZag，UTC 週一起）
    wk=lambda t:(t//1000+3*86400)//(7*86400)
    cnt={};d=0;e=0
    for q in range(1,n):
        if d==0:
            if H[q]>=C[0]*1.03:d,e=1,q
            elif L[q]<=C[0]*0.97:d,e=-1,q
            continue
        if d==1:
            if H[q]>=H[e]:e=q
            elif L[q]<=H[e]*0.97:d,e=-1,q;cnt[wk(T[q])]=cnt.get(wk(T[q]),0)+1
        else:
            if L[q]<=L[e]:e=q
            elif H[q]>=L[e]*1.03:d,e=1,q;cnt[wk(T[q])]=cnt.get(wk(T[q]),0)+1
    weeks=sorted(set(wk(t) for t in T))
    sig=[]
    idx={t:i for i,t in enumerate(T)}
    # 第十一招
    for w in weeks[1:]:
        W0=w*7*86400000-3*86400000;mon=[idx[t] for t in range(W0,W0+86400000,3600000) if t in idx]
        if len(mon)<24:continue
        mh=max(H[i] for i in mon);ml=min(L[i] for i in mon)
        for i in range(mon[-1]+1,min(mon[-1]+1+144,n)):
            if C[i]>mh:
                if up60(i):sig.append((i,'第十一招',(mh+ml)/2))
                break
    # 第十三招（非亂週）
    for t0 in range((T[0]//86400000+1)*86400000,T[-1],86400000):
        if cnt.get(wk(t0)-1,0)>=9 or wk(t0)-1<weeks[0]:continue
        rg=[idx[t] for t in range(t0,t0+8*3600000,3600000) if t in idx]
        if len(rg)<8:continue
        mh=max(H[i] for i in rg);ml=min(L[i] for i in rg)
        for i in range(rg[-1]+1,min(rg[-1]+17,n)):
            if C[i]>mh:
                if up60(i):sig.append((i,'第十三招',(mh+ml)/2))
                break
    sig.sort();res=[];busy=-1
    for i,nm,stop in sig:
        if i<=busy:continue
        e=C[i];risk=1-stop/e
        if risk<=0.003:risk=0.003;stop=e*(1-risk)
        out=None
        for q in range(i+1,n):
            if L[q]<=stop:out=(q,(stop/e-1-0.0012)/risk);break
            if s4(q)<0:out=(q,(C[q]/e-1-0.001)/risk);break
        if out is None:res.append(dict(t=T[i],nm=nm,R=None,open=True));busy=n;break
        res.append(dict(t=T[i],nm=nm,R=round(out[1],2),open=False));busy=out[0]
    done=[r for r in res if not r['open']]
    last=done[-10:];s=round(sum(r['R'] for r in last),2)
    hot=any(r['R']>=5 for r in done[-5:])
    tier='乾旱' if s<-3 else ('順風' if hot else '平常');risk={'乾旱':2.7,'平常':8,'順風':10}[tier]
    out=dict(at=int(time.time()),n=len(done),last10=last,sum10=s,drought=s<-3,hot=hot,tier=tier,risk=risk,prevweek=cnt.get(weeks[-1]-1,0))
    json.dump(out,open(D+'/drought.json','w'),ensure_ascii=False)
    return out
if __name__=='__main__':
    import datetime as dt
    o=compute()
    for r in o['last10']:print(dt.datetime.fromtimestamp(r['t']/1000).strftime('%m/%d %H時'),r['nm'],f"{r['R']:+.2f}R")
    print('近 10 筆合計',o['sum10'],'R → 檔位',o['tier'],'每筆風險',o['risk'],'%')
