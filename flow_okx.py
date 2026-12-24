# GitHub 版用：GitHub 主機在美國，Binance 會擋（451），改用 OKX 每 15 分鐘主動買賣量（rubik taker-volume）。
# OKX 的成交會把一張大單拆成很多筆，算不出「單筆 ≥50 ETH 大單」，所以大單欄位一律空著，看板會顯示「大單資料暫缺」。
# 介面跟 flow_live 一樣：c[str(15分K開盤毫秒)] = [主動買, 主動賣, 大買, 大賣]
import json,urllib.request,os,bisect
D=os.path.dirname(os.path.abspath(__file__));CF=D+'/flow_cache_okx.json'
U='https://www.okx.com/api/v5/rubik/stat/taker-volume-contract?instId=ETH-USDT-SWAP&period=15m&limit=100'
def load():
    return json.load(open(CF)) if os.path.exists(CF) else {}
def update(c,now_ms,keep_days=30,back=None):
    d=json.load(urllib.request.urlopen(urllib.request.Request(U,headers={'User-Agent':'eth-signal'}),timeout=15))['data']
    last=now_ms//900000*900000;n=0
    for ts,sv,bv in d:
        if int(ts)<last and str(int(ts)) not in c:c[str(int(ts))]=[float(bv),float(sv),0.0,0.0];n+=1
    cut=now_ms-keep_days*86400000
    for k in [k for k in c if int(k)<cut]:del c[k]
    json.dump(c,open(CF,'w'));return n
def share(v):
    return None   # OKX 算不出大單
def cvd(v):
    t=v[0]+v[1];return (v[0]-v[1])/t if t>0 else None
def bigshare_rank(c,k):
    return None,None,None
def hour_cvd(c,t_hour):
    vs=[c.get(str(t_hour+i*900000)) for i in range(4)]
    if any(v is None for v in vs):return None
    return cvd([sum(v[i] for v in vs) for i in range(4)])
