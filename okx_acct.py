# GitHub 版：用 OKX「唯讀」API key 自動抓持倉、餘額、停損止盈單 → 寫 pos.json、bal.json（格式跟 pos.py 一樣）
# key 只從環境變數讀（GitHub Secrets：OKX_KEY、OKX_SECRET、OKX_PASS），程式裡不存任何金鑰。
import os,json,time,hmac,hashlib,base64,urllib.request,urllib.error,datetime as dt
D=os.path.dirname(os.path.abspath(__file__));INST='ETH-USDT-SWAP'
def _req(path):
    k,s,p=os.environ['OKX_KEY'],os.environ['OKX_SECRET'],os.environ['OKX_PASS']
    _n=dt.datetime.now(dt.timezone.utc);ts=_n.strftime('%Y-%m-%dT%H:%M:%S.')+f"{_n.microsecond//1000:03d}Z"
    sig=base64.b64encode(hmac.new(s.encode(),(ts+'GET'+path).encode(),hashlib.sha256).digest()).decode()
    r=urllib.request.Request('https://www.okx.com'+path,headers={'OK-ACCESS-KEY':k,'OK-ACCESS-SIGN':sig,'OK-ACCESS-TIMESTAMP':ts,'OK-ACCESS-PASSPHRASE':p,'User-Agent':'eth-signal'})
    try:j=json.load(urllib.request.urlopen(r,timeout=15))
    except urllib.error.HTTPError as e:
        b=e.read().decode()[:200];raise RuntimeError(f'HTTP {e.code} {b}')
    if j.get('code')!='0':raise RuntimeError(f"OKX {path.split('?')[0]} code {j.get('code')} {j.get('msg')}")
    return j['data']
def sync():
    if not os.environ.get('OKX_KEY'):return 'no-key'
    bal=_req('/api/v5/account/balance?ccy=USDT')[0]
    _u=next((x for x in bal['details'] if x['ccy']=='USDT'),None)
    f=lambda k:float(_u.get(k) or 0) if _u else 0.0
    # 餘額＝權益 − 浮動盈虧（逐倉的保證金不在 cashBal 裡，所以不能只看 cashBal）
    eq=(f('eq')-f('upl')) if _u else None
    if eq is not None and eq<=0 and _u:eq=f('cashBal')+f('isoEq')-f('isoUpl')
    if eq is not None:json.dump({'bal':eq,'at':int(time.time()),'src':'okx'},open(D+'/bal.json','w'))
    ps=[x for x in _req(f'/api/v5/account/positions?instId={INST}') if float(x.get('pos') or 0)!=0]
    P=D+'/pos.json'
    if not ps:
        if os.path.exists(P):os.remove(P)
        return 'flat'
    x=max(ps,key=lambda q:abs(float(q['pos'])));n=float(x['pos'])
    side=x['posSide'] if x['posSide'] in('long','short') else ('long' if n>0 else 'short')
    sls=[];tps=[]
    for t in ('conditional','oco'):
        for a in _req(f'/api/v5/trade/orders-algo-pending?ordType={t}&instId={INST}'):
            if a.get('slTriggerPx'):sls.append(float(a['slTriggerPx']))
            if a.get('tpTriggerPx'):tps.append(float(a['tpTriggerPx']))
    try:
        for a in _req(f'/api/v5/account/positions?instId={INST}'):
            for c in a.get('closeOrderAlgo') or []:
                if c.get('slTriggerPx'):sls.append(float(c['slTriggerPx']))
                if c.get('tpTriggerPx'):tps.append(float(c['tpTriggerPx']))
    except Exception:pass
    # 有好幾張停損單時，用離現價最近、最先會被打到的那張（多單取最高、空單取最低）；止盈取最近的
    lg=(x['posSide']=='long') or (x['posSide'] not in('long','short') and n>0)
    stop=(max(sls) if lg else min(sls)) if sls else None
    tp=(min(tps) if lg else max(tps)) if tps else None
    old=json.load(open(P)) if os.path.exists(P) else {}
    ent=float(x['avgPx']);ct=int(x.get('cTime') or 0)//1000
    d=dict(side=side,entry=ent,stop=stop if stop else old.get('stop',ent*(0.99 if side=='long' else 1.01)),tp=tp,size=abs(n)*0.1,lev=float(x.get('lever') or 0),
           at=old['at'] if old.get('entry')==ent and old.get('at') else (ct or int(time.time())),src='okx',nostop=stop is None)
    json.dump(d,open(P,'w'),ensure_ascii=False);return 'pos'
if __name__=='__main__':print(sync())
def history(pages=10):
    """OKX 平倉紀錄（最多約 3 個月）→ trades.json，跟舊的合併，越存越多"""
    if not os.environ.get('OKX_KEY'):return 'no-key'
    F=D+'/trades.json';old={x['id']:x for x in (json.load(open(F)) if os.path.exists(F) else [])}
    after=''
    for _ in range(pages):
        d=_req(f'/api/v5/account/positions-history?instType=SWAP&instId={INST}&limit=100'+(f'&after={after}' if after else ''))
        if not d:break
        for x in d:
            k=f"{x.get('posId')}_{x.get('cTime')}"
            old[k]=dict(id=k,side=x.get('direction') or ('long' if float(x.get('pnl') or 0)>=0 else 'short'),open=int(x['cTime'])//1000,close=int(x['uTime'])//1000,
                        openPx=float(x['openAvgPx']),closePx=float(x['closeAvgPx'] or 0),lev=round(float(x.get('lever') or 0)),pnl=float(x.get('realizedPnl') or x.get('pnl') or 0),sz=round(float(x.get('openMaxPos') or 0)*0.1,4),typ=x.get('type'))
        after=d[-1]['uTime']
        if len(d)<100:break
    L=sorted(old.values(),key=lambda x:x['open'])[-600:]
    json.dump(L,open(F,'w'),ensure_ascii=False);return len(L)
