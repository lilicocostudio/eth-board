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
    eq=next((float(x['cashBal']) for x in bal['details'] if x['ccy']=='USDT'),None)
    if eq is not None:json.dump({'bal':eq,'at':int(time.time()),'src':'okx'},open(D+'/bal.json','w'))
    ps=[x for x in _req(f'/api/v5/account/positions?instId={INST}') if float(x.get('pos') or 0)!=0]
    P=D+'/pos.json'
    if not ps:
        if os.path.exists(P):os.remove(P)
        return 'flat'
    x=max(ps,key=lambda q:abs(float(q['pos'])));n=float(x['pos'])
    side=x['posSide'] if x['posSide'] in('long','short') else ('long' if n>0 else 'short')
    stop=tp=None
    for t in ('conditional','oco'):
        for a in _req(f'/api/v5/trade/orders-algo-pending?ordType={t}&instId={INST}'):
            if a.get('slTriggerPx'):stop=float(a['slTriggerPx'])
            if a.get('tpTriggerPx'):tp=float(a['tpTriggerPx'])
    old=json.load(open(P)) if os.path.exists(P) else {}
    ent=float(x['avgPx']);ct=int(x.get('cTime') or 0)//1000
    d=dict(side=side,entry=ent,stop=stop if stop else old.get('stop',ent*(0.99 if side=='long' else 1.01)),tp=tp,size=abs(n)*0.1,lev=float(x.get('lever') or 0),
           at=old['at'] if old.get('entry')==ent and old.get('at') else (ct or int(time.time())),src='okx',nostop=stop is None)
    json.dump(d,open(P,'w'),ensure_ascii=False);return 'pos'
if __name__=='__main__':print(sync())
