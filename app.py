# 以太幣訊號看板：每 5 分鐘跑一次（launchd），抓 OKX／Binance 即時資料 → 判斷功法四招 → 寫 dashboard.html → 新訊號跳 Mac 通知
import json,urllib.request,time,datetime as dt,os,subprocess,html,traceback
from core import ma,supertrend,state
from scen_view import scen,narrative,bands
PUB=os.environ.get('EB_PUBLIC')=='1'   # GitHub 版：大單改 OKX、只發 Telegram、持倉用 OKX 唯讀 key 自動抓
if PUB:
    try:
        import okx_acct;print('OKX 帳戶',okx_acct.sync())
        print('OKX 平倉紀錄',okx_acct.history())
    except Exception as _e:print('OKX 帳戶讀取失敗',_e)
if PUB:import flow_okx as FL
else:import flow_live as FL
D=os.path.dirname(os.path.abspath(__file__));SF=D+'/state.json';STATS=json.load(open(D+'/state_stats.json'))
def get(url,okx=True,to=12):
    r=json.load(urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=to))
    return r['data'] if okx else r
OK='https://www.okx.com';INST='ETH-USDT-SWAP'
class K:
    def __init__(s,bar,n=300):
        d=get(f'{OK}/api/v5/market/candles?instId={INST}&bar={bar}&limit={n}')[::-1]
        if d and d[-1][8]=='0':s.live=[float(x) for x in d[-1][1:6]];d=d[:-1]   # 只用已收盤的 K 判斷
        else:s.live=None
        s.T=[int(x[0]) for x in d];s.O=[float(x[1]) for x in d];s.H=[float(x[2]) for x in d];s.L=[float(x[3]) for x in d];s.C=[float(x[4]) for x in d];s.V=[float(x[5]) for x in d]
        s.M={p:ma(s.C,p) for p in (5,10,20,60)};s.SD,s.SL=supertrend(s.H,s.L,s.C)
def tg(text):
    try:
        cfg={'TELEGRAM_TOKEN':os.environ['TELEGRAM_TOKEN'],'TELEGRAM_CHAT_ID':os.environ['TELEGRAM_CHAT_ID']} if os.environ.get('TELEGRAM_TOKEN') else dict(l.strip().split('=',1) for l in open(D+'/.tg') if '=' in l)
        req=urllib.request.Request(f"https://api.telegram.org/bot{cfg['TELEGRAM_TOKEN']}/sendMessage",data=json.dumps({'chat_id':cfg['TELEGRAM_CHAT_ID'],'text':text}).encode(),headers={'Content-Type':'application/json'})
        urllib.request.urlopen(req,timeout=15).read()
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} telegram 失敗 {e}\n')
def notify(title,msg):
    if PUB:   # GitHub 版：只發 Telegram（有設 Secrets 才發）
        if os.environ.get('TELEGRAM_TOKEN'):tg(f'【{title}】\n{msg}')
        return
    if os.path.exists(D+'/.tg_via_github'):   # Telegram 改由 GitHub 發，Mac 只跳桌面通知，避免重複
        subprocess.run(['osascript','-e',f'display notification {json.dumps(msg,ensure_ascii=False)} with title {json.dumps(title,ensure_ascii=False)} sound name "Glass"']);return
    subprocess.run(['osascript','-e',f'display notification {json.dumps(msg,ensure_ascii=False)} with title {json.dumps(title,ensure_ascii=False)} sound name "Glass"'])
    tg(f'【{title}】\n{msg}')
def main():
    now=dt.datetime.now();S=json.load(open(SF)) if os.path.exists(SF) else {'fired':[],'trades':[],'log':[]}
    px=float(get(f'{OK}/api/v5/market/ticker?instId={INST}')[0]['last'])
    k={b:K(b) for b in ('5m','15m','1H','4H','1Dutc','1Wutc')};time.sleep(0.2)
    f5,f15,h1,h4,d1,w1=(k[b] for b in ('5m','15m','1H','4H','1Dutc','1Wutc'))
    # 籌碼
    oi1=get(f'{OK}/api/v5/rubik/stat/contracts/open-interest-history?instId={INST}&period=1H&limit=48')[::-1]
    OIT=[int(x[0]) for x in oi1];OIV=[float(x[2]) for x in oi1]
    def oi_at(t):
        c=[v for tt,v in zip(OIT,OIV) if tt<=t];return c[-1] if c else None
    fr=[float(x['realizedRate']) for x in get(f'{OK}/api/v5/public/funding-rate-history?instId={INST}&limit=3')]
    fra=sum(fr)/len(fr);frnow=float(get(f'{OK}/api/v5/public/funding-rate?instId={INST}')[0]['fundingRate'])
    src='Binance'
    try:
        tp=get('https://fapi.binance.com/futures/data/topLongShortPositionRatio?symbol=ETHUSDT&period=1h&limit=25',False,6)
        ga=get('https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol=ETHUSDT&period=1h&limit=25',False,6)
        top=[float(x['longShortRatio']) for x in tp];ret_=[float(x['longShortRatio']) for x in ga]
    except Exception:
        src='OKX（Binance 連不上）'
        top=[float(x[1]) for x in get(f'{OK}/api/v5/rubik/stat/contracts/long-short-position-ratio-contract-top-trader?instId={INST}&period=1H&limit=25')][::-1]
        ret_=[float(x[1]) for x in get(f'{OK}/api/v5/rubik/stat/contracts/long-short-account-ratio-contract?instId={INST}&period=1H&limit=25')][::-1]
    dtop=top[-1]-top[0];dret=ret_[-1]-ret_[0];divg=dtop>0.05 and dret<-0.05
    # 第十七招用：散戶帳戶多空比、大戶帳戶多空比在過去 720 小時的百分位
    LSP=None
    try:
        def _bn(ep):
            a1=get(f'https://fapi.binance.com/futures/data/{ep}?symbol=ETHUSDT&period=1h&limit=500',False,8)
            a0=get(f'https://fapi.binance.com/futures/data/{ep}?symbol=ETHUSDT&period=1h&limit=500&endTime={int(a1[0]["timestamp"])-1}',False,8)
            return [float(x['longShortRatio']) for x in (a0+a1)][-720:]
        _r=_bn('globalLongShortAccountRatio');_t=_bn('topLongShortAccountRatio');_ls_src='Binance'
    except Exception:
        # GitHub 主機連不上 Binance：改存 OKX 帳戶多空比，自己累積 30 天
        H_=S.setdefault('lsr',{})
        try:
            for x in get(f'{OK}/api/v5/rubik/stat/contracts/long-short-account-ratio-contract?instId={INST}&period=1H&limit=100'):H_.setdefault(x[0],[None,None])[0]=float(x[1])
            for x in get(f'{OK}/api/v5/rubik/stat/contracts/long-short-account-ratio-contract-top-trader?instId={INST}&period=1H&limit=100'):H_.setdefault(x[0],[None,None])[1]=float(x[1])
        except Exception:pass
        for k_ in sorted(H_)[:-720]:H_.pop(k_)
        _ks=sorted(H_);_r=[H_[k_][0] for k_ in _ks if H_[k_][0] is not None];_t=[H_[k_][1] for k_ in _ks if H_[k_][1] is not None];_ls_src='OKX（未回測驗證）'
    try:
        def _pct(v):return sum(x<v[-1] for x in v)/len(v) if len(v)>=200 else None
        LSP=dict(r=_pct(_r),t=_pct(_t),n=min(len(_r),len(_t)),src=_ls_src,rs=_r)
    except Exception:LSP=None
    liq=[]
    try:
        for x in get(f'{OK}/api/v5/public/liquidation-orders?instType=SWAP&uly=ETH-USDT&state=filled&limit=100'):
            for d_ in x['details']:liq.append((int(d_['ts']),float(d_['bkPx']),float(d_['sz']),d_['posSide']))
    except Exception:pass
    # 累積爆倉紀錄（OKX 只給最近一小段，自己存起來越存越多）
    LF=D+'/liq_log.json';LL=json.load(open(LF)) if os.path.exists(LF) else []
    seen={(a,b,c) for a,b,c,_ in LL};LL+= [list(x) for x in liq if (x[0],x[1],x[2]) not in seen]
    LL=[x for x in LL if x[0]>time.time()*1000-7*86400000];json.dump(LL,open(LF,'w'))
    new=[];W_bear=w1.SD[-1]<0;D_bear=d1.SD[-1]<0
    try:
        FC=FL.load();FL.update(FC,int(time.time()*1000))
    except Exception as e:
        FC={};open(D+'/error.log','a').write(f'{now} 大單資料失敗 {e}\n')
    def pos7note():
        hi=max(h1.H[-168:]);lo=min(h1.L[-168:]);p7=(f15.C[-1]-lo)/(hi-lo+1e-9)
        return f"｜7 天區間位置 {100*p7:.0f}%（"+('<69%：回測再加分，去頂3 +1.2～+2.6R' if p7<0.69 else '≥69%：在區間上緣，回測較差，可減量')+"）｜功法 v3（12/24 修正）：不加碼（加碼那份回頭會虧到 −5R，壞年份會打穿帳戶）。每筆風險 2%：槓桿＝2% ÷ 停損 0.8% ≈ 2.5 倍。抱到 4H ST 翻空。"
    def bignote(t):
        sh,pc,md=FL.bigshare_rank(FC,t) if FC else (None,None,None)
        if sh is None:return '（大單資料暫缺）'
        if pc is None:return f'大單占比 {100*sh:.0f}%（基準還不夠）'
        good=pc>=50
        return f"大單占比 {100*sh:.0f}%（近 30 天第 {pc:.0f} 百分位，中位 {100*md:.0f}%）→ "+('大能有出手，第一招回測較可信（去頂3 +0.7～+1.7R）' if good else '大能少，第一招回測偏負（去頂3 −0.3～−0.05R），謹慎')
    def fire(key,title,body,kind):
        if key in S['fired']:return
        _pf=key.split('_')[0]
        if kind=='long' and _pf in ('S6','S6s','S6d','S11','S13') and h4.SD[-1]<0:   # 12/25 里子決定：多單招只在 4H ST 多時做（第一招例外，里子：4H 逆向的大賺不能放棄）
            title='【4H 逆向・不建議出手】'+title;body='4H ST 還是空的：這招在 4H 逆向時 2025–26 回測是虧的，12/25 起只在 4H 順向做。'+body;kind='avoid'
        if kind=='long' and _pf in ('L1','L1in') and h4.SD[-1]<0 and w1.M[20][-1] and h1.C[-1]<w1.M[20][-1]*0.85:   # 第一招：4H 逆向且跌破週 MA20 超過 15% 才擋
            title='【4H 逆向＋離週 MA20 太遠・不建議出手】'+title;body=f'4H ST 空，價格在週 MA20（{w1.M[20][-1]:.0f}）下方 {100*(1-h1.C[-1]/w1.M[20][-1]):.0f}%：回測第一招在這種深熊位置 4H 逆向進場全虧（2025–26 約 10 次）；離週 MA20 15% 以內的 4H 逆向照做（2022/10 +21R、2023/3 +30R 都在這區）。'+body;kind='avoid'
        elif kind=='long' and _pf in ('L1','L1in') and h4.SD[-1]<0:   # 第二十招：第一招在 4H 逆向、離週 MA20 15% 內
            title='【時勢招・每筆風險 1%】第二十招 逆勢假跌破（'+title+'）';body=f'4H ST 還是空的，但價格離週 MA20（{w1.M[20][-1]:.0f}）在 15% 以內：這是第一招的「逆勢版」。回測只有 10 筆：2022–23 4 筆 +27R（2022/10 +21R、2023/3 +30R 抓到大底），2025–26 6 筆 −0.8R，多數是 −1R，靠極少數抓到大轉折。樣本很少，每筆風險 1%，停損照第一招。'+body
        if kind=='long' and _pf=='S9' and h4.SD[-1]>0 and f15.SD[-1]<0:   # 12/25 尊重 15m ST：第九招 15m 逆向 2025–26 −0.41R
            title='【15m ST 還空・等翻多再看】'+title;body='15m ST 還是空的：第九招 15m 逆向進場 2025–26 平均 −0.41R（104 筆），15m 順向 +0.34R。等 15m 翻多再進。'+body;kind='avoid'
        if kind=='long' and _pf in ('S11','S13'):   # 12/25 里子決定：離 48h 低點太遠＝延遲進場
            _d48=h1.C[-1]/min(h1.L[-48:])-1
            if _pf=='S11' and _d48>0.06:
                title='【離 48h 低點太遠・觀察招】'+title;body=f'已經離 48 小時低點 {min(h1.L[-48:]):.1f} 漲了 {100*_d48:.1f}%（超過 6%）：第十一招在這種位置進場，2023–24 6 筆 −0.35R、2025–26 6 筆 −0.73R，兩期都虧（樣本少）。'+body;kind='avoid'
            elif _pf=='S13' and _d48>0.043:
                title='【進場偏晚】'+title;body=f'已經離 48 小時低點 {min(h1.L[-48:]):.1f} 漲了 {100*_d48:.1f}%（超過 4.3%）：第十三招偏晚進場平均還是賺（2023–24 +1.64R、2025–26 +0.44R），但去掉最賺 2 筆只剩 +0.39R／−0.92R，比早進場（+1.57／+0.44）差很多，靠少數大單。可以減量。'+body
        if kind=='long':
            try:
                _ps=json.load(open(D+'/pos.json'))
                if _ps and _ps.get('side')=='short':body+='　｜你手上有空單：回測（12/25）空單持有中出現多單訊號時，第十二招、第十七招的空單「平空反手」比續抱好（反手那筆多單平均 +0.66R／+2.9R，空單只少賺一點）；第十二招b 的空單續抱較好（反手多單平均只 +0.09R，空單錢多在後段）。'
            except Exception:pass
        if kind in('long','short'):
            if _pf in('L1in','L2in','S11','S13'):title="【主修・每筆風險 2%，同時最多 2 張】"+title
            elif _pf in('S6','S6s','S6d','S7','S8','S10L','S12','S12b'):title='【副招・每筆風險 3%，同時最多 2 張】'+title
            elif _pf in('S3','S4','S5','S9'):title='【時勢招・不在定稿模擬裡，建議每筆風險 1%】'+title
            try:
                _r=0.02 if _pf in('L1in','L2in','S11','S13') else (0.03 if _pf in('S6','S6s','S6d','S7','S8','S10L','S12','S12b') else (0.01 if _pf in('S3','S4','S5','S9') else None))
                _B=json.load(open(D+'/bal.json'))['bal'] if os.path.exists(D+'/bal.json') else None
                if _r and _B:
                    _amt=_B*_r;_ex='、'.join(f"停損 {sl*100:g}% → 名目 {_amt/sl:,.0f}U（{min(_amt/sl/_B,30):.1f} 倍）" for sl in ((0.008,0.015) if _r==0.02 else (0.02,0.03) if _r==0.03 else (0.01,0.02)))
                    body=body+f"\n💰 帳戶 {_B:.0f}U × {_r*100:.0f}% ＝ 這筆最多虧 {_amt:.1f}U。倉位（名目）＝ {_amt:.1f}U ÷ 停損距離：{_ex}。超過 30 倍就縮倉。"
            except Exception:pass
        S['fired'].append(key);S['fired']=S['fired'][-300:];new.append((title,body))
        S['log'].insert(0,dict(t=now.strftime('%m/%d %H:%M'),kind=kind,title=title,body=body));S['log']=S['log'][:60]
        if kind in('long','short'):S.setdefault('sighist',[]).append(dict(t=int(now.timestamp()),side=kind,title=title[:40]));S['sighist']=S['sighist'][-800:]
        if kind in('long','short'):S.setdefault('sigt',[]).append([time.time(),kind]);S['sigt']=S['sigt'][-200:]
    def closed(f,t):   # 時間 t 之前已收盤的上級別 K 的索引
        ms=f.T[1]-f.T[0] if len(f.T)>1 else 0
        c=[i for i,tt in enumerate(f.T) if tt+ms<=t];return c[-1] if c else None
    # ── 第一招：假跌破（15m 刺穿 1H/4H 的線又收回，爆量 3 倍，週 ST 空）
    i=len(f15.C)-1;t15=f15.T[i]
    lines=[]
    for nm,f in (('1H',h1),('4H',h4)):
        j=closed(f,t15)
        if j is None:continue
        if f.SD[j]>0:lines.append((nm+' ST多方線',f.SL[j]))
        if nm=='1H':lines.append(('1H MA60',f.M[60][j]))
        else:lines+= [('4H MA20',f.M[20][j]),('4H MA60',f.M[60][j])]
    vol3=f15.V[i]>3*sum(f15.V[i-20:i])/20
    for nm,v in lines:
        if v and all(f15.C[q]>v for q in range(i-8,i)) and f15.L[i]<v<f15.C[i]:
            key=f'L1_{t15}'
            if vol3 and W_bear:
                if divg:fire(key,'第一招 假跌破（但避開）',f'15m 刺破{nm} {v:.1f} 收回、爆量，但大戶加多＋散戶減多，回測勝率 0–7%，這次不做。若之後被洗下去，可看第二招埋伏。','avoid')
                elif key not in S['fired']:
                    fire(key,'第一招 假跌破：等 5m 回踩 MA20 做多',f'15m 刺破{nm} {v:.1f} 又收回，量 {f15.V[i]/(sum(f15.V[i-20:i])/20):.1f} 倍，週 ST 空。6 小時內等 5m 回踩 MA20 進場，停損 0.8%，抱到 4H ST 翻空（中長線）。'+bignote(t15)+pos7note(),'long')
                    S['trades'].append(dict(kind='L1wait',t=t15,exp=t15+6*3600000,line=nm))
            else:
                S.setdefault('watch',[]).insert(0,f"{now.strftime('%m/%d %H:%M')} 15m 刺破{nm} {v:.1f} 收回，但{'量不足3倍' if not vol3 else '週ST非空'}，不算第一招")
                S['watch']=S['watch'][:10]
    # 追蹤第一招 → 進場 → 停損/出場 → 第二招埋伏
    j5=len(f5.C)-1;m20_5=f5.M[20][j5]
    for tr in S['trades']:
        if tr.get('done'):continue
        if tr['kind']=='L1wait':
            if f5.T[j5]>tr['exp']:tr['done']=1;continue
            if f5.T[j5]>tr['t'] and f5.SD[j5-1]>0 and m20_5 and f5.L[j5]<=m20_5:
                tr.update(kind='L1on',entry=m20_5,stop=m20_5*0.992,t_in=f5.T[j5])
                fire(f"L1in_{tr['t']}",'第一招 進場點到了',f'5m 回踩 MA20 {m20_5:.1f}，停損 {m20_5*0.992:.1f}，抱到 4H ST 翻空。','long')
        elif tr['kind'] in ('L1on','L2on'):
            if f5.L[j5]<=tr['stop']:
                tr['done']=1
                if tr['kind']=='L1on':
                    lim=tr['entry']*0.96
                    S['trades'].append(dict(kind='L2wait',t=f5.T[j5],exp=f5.T[j5]+3*86400000,lim=lim,stop=lim*0.98))
                    fire(f"L1stop_{tr['t']}",'第一槍被洗掉 → 第二招埋伏',f'可在 {lim:.1f} 掛多單埋伏，停損 {lim*0.98:.1f}，抱到 4H ST 翻空。3 天內有效。','long')
                else:fire(f"L2stop_{tr['t']}",'埋伏單停損',f"跌破 {tr['stop']:.1f}，這輪結束。",'info')
            elif h4.SD[-1]<0 and closed(h4,f5.T[j5]) and h4.T[-1]>tr.get('t_in',0):
                tr['done']=1;fire(f"exit_{tr['t']}_{tr['kind']}",'4H ST 翻空：多單出場',f"進場 {tr['entry']:.1f}，現價 {px:.1f}。",'info')
        elif tr['kind']=='L2wait':
            if f5.T[j5]>tr['exp']:tr['done']=1
            elif f5.L[j5]<=tr['lim']:
                tr.update(kind='L2on',entry=tr['lim'],t_in=f5.T[j5]);fire(f"L2in_{tr['t']}",'埋伏單成交',f"{tr['lim']:.1f} 成交，停損 {tr['stop']:.1f}，抱到 4H ST 翻空。",'long')
    S['trades']=[t for t in S['trades'] if not t.get('done')]+[t for t in S['trades'] if t.get('done')][-10:]
    # ── 第三招：4H 反彈無力做空
    i=len(h4.C)-1;m=h4.M[10]
    if m[i] and m[i-1] and h4.SD[i-1]<0 and m[i]<m[i-1] and h4.C[i-1]<m[i-1] and h4.C[i]>m[i]:
        vr=h4.V[i]/(sum(h4.V[i-10:i])/10);wick=(h4.H[i]-max(h4.C[i],h4.O[i]))/(h4.H[i]-h4.L[i]+1e-9)
        o0=oi_at(h4.T[i]);o1=oi_at(h4.T[i]+14400000);oic=(o1/o0-1) if o0 and o1 else 0
        if vr>=1.5 or wick>=0.4 or oic<-0.01:
            e=h4.C[i];stop=h4.H[i]*1.001;risk=stop/e-1
            strong=D_bear and W_bear and d1.M[5][-1]<d1.M[20][-1]
            piv=[h4.L[q] for q in range(max(3,i-120),i-2) if h4.L[q]==min(h4.L[q-3:q+4])]
            cand=[x for x in piv+[h4.M[60][i],d1.M[20][-1],d1.M[60][-1],d1.M[10][-1]] if x and x<e*(1-risk)]
            tpx=max(cand) if cand else None
            why='爆量' if vr>=1.5 else ('長上影' if wick>=0.4 else 'OI 減少')
            if 0.002<risk<0.08:
                fire(f'S3_{h4.T[i]}','第三招 4H 反彈無力：做空',f'4H 收回 MA10 但{why}。進場約 {e:.1f}，停損 {stop:.1f}；'+('日週都空→抱到 4H ST 翻多（中長線）' if strong else f'止盈看最近支撐 {tpx:.1f}（短中線）' if tpx else '止盈看最近支撐'),'short')
    # ── 第四招：S1 短打空（15m 24h 新高後 3h 沒再高、15m ST 翻空、< 日 MA60、衝高時 OI 增、資金費率>0）
    e=len(f15.C)-1;i=e-12
    if i>100 and f15.H[i]>=max(f15.H[i-96:i]) and max(f15.H[i+1:e+1])<f15.H[i] and f15.SD[e]<0 and d1.M[60][-1] and f15.C[e]<d1.M[60][-1]:
        o0=oi_at(f15.T[i]-6*3600000);o1=oi_at(f15.T[i]);A=(o1/o0-1) if o0 and o1 else 0
        if A>0.005:
            if fra>0:fire(f'S4_{f15.T[e]}','第四招 S1：短打空',f'24h 高點 {f15.H[i]:.1f} 後 3 小時沒再高、15m ST 翻空、在日 MA60 下、衝高時 OI +{100*A:.1f}%、資金費率>0。進場約 {f15.C[e]:.1f}，停損 +1%（{f15.C[e]*1.01:.1f}），止盈 −1~2%（{f15.C[e]*0.99:.1f}~{f15.C[e]*0.98:.1f}）。回測先到 −2% 機率 50–54%。','short')
            else:fire(f'S4x_{f15.T[e]}','S1 出現但資金費率<0（避開）','空單擁擠時做空回測不賺，這次不做。','avoid')
    # ── 第五招：第一次挑戰前幾日高點失敗（1H 收回壓力下）＋OI 6h 減少 → 做空
    i=len(h1.C)-1
    if i>200:
        piv=[h1.H[q] for q in range(i-168,i-12) if h1.H[q]==max(h1.H[q-3:q+4]) and h1.H[i]>=h1.H[q]*0.99 and h1.H[i]<=h1.H[q]*1.006]
        if piv:
            ph=max(piv)
            if max(h1.H[i-12:i])<ph*0.99 and max(h1.H[i-168:i-12])<=ph*1.006 and h1.C[i]<ph*0.995:
                o0=oi_at(h1.T[i]+3600000-6*3600000);o1=oi_at(h1.T[i]+3600000);doi=(o1/o0-1) if o0 and o1 else 0
                e=h1.C[i];stop=max(h1.H[i],ph)*1.004;risk=stop/e-1
                if risk<=0.03:
                    if doi<0:fire(f'S5_{h1.T[i]}','第五招 挑戰前高失敗：做空',f'1H 碰前高 {ph:.1f} 收回 {e:.1f}，OI 6h {100*doi:+.1f}%（空單回補完）。停損 {stop:.1f}（{100*risk:.1f}%），止盈 −1%（{e*0.99:.1f}）勝 70–72%、−1.5%（{e*0.985:.1f}）勝 61–62%。停損較遠，槓桿要降。','short')
                    else:S.setdefault('watch',[]).insert(0,f"{now.strftime('%m/%d %H:%M')} 1H 挑戰前高 {ph:.1f} 失敗，但 OI 在增（勝率只有 62–65%、不賺），不算第五招")
    # ── 1H 創 48h 新高但主動買不足（CVD 低）→ 頂部機率較高
    i=len(h1.C)-1
    if i>60 and h1.H[i]>=max(h1.H[i-48:i]) and FC:
        cv=FL.hour_cvd(FC,h1.T[i])
        if cv is not None and cv<0.023:
            fire(f'TOPW_{h1.T[i]}','新高但買盤不足（頂部警示）',f'1H 創 48 小時新高 {h1.H[i]:.1f}，但這小時主動買賣差只有 {100*cv:+.1f}%。回測這種新高事後是中大轉折高點 27–33%（買盤強的只有 20–23%）。不是做空訊號，多單可考慮收一部分。','topwarn')
    # ── 第六招 蓄勢破箱（閉關 12/24）：過去 7 天振幅 ≤10%，1H 收盤首次突破 7 天箱頂 → 做多，停損箱底，抱到 4H ST 翻空
    i=len(h1.C)-1
    if i>=170:
        bh=max(h1.H[i-168:i]);bl=min(h1.L[i-168:i]);rg=bh/bl-1
        if rg<=0.10 and h1.C[i]>bh and h1.C[i-1]<=max(h1.H[i-169:i-1]):
            risk=h1.C[i]/bl-1
            fire(f'S6_{h1.T[i]}','第六招 蓄勢破箱：做多',f'過去 7 天箱子 {bl:.1f}–{bh:.1f}（振幅 {100*rg:.1f}%，很窄），1H 收 {h1.C[i]:.1f} 突破箱頂。停損箱底 {bl:.1f}（{100*risk:.1f}%，槓桿要依停損距離降），抱到 4H ST 翻空。回測：週 ST 空時 +0.5／+1.3R、大單≥中位 +0.6／+1.1R；8/19 那波 +5.6R 就是這型。'+('週 ST 空 ✓' if W_bear else '週 ST 多（回測較差，減量）')+'｜'+bignote(h1.T[i]+2700000),'long')
    # ── 第六招（短版）3 天箱：過去 72h 振幅 ≤6%、週 ST 空，1H 收盤首次突破 → 做多，停損箱底；抱短到 1H ST 翻、抱長到 4H ST 翻
    i=len(h1.C)-1
    if i>=80 and W_bear:
        bh=max(h1.H[i-72:i]);bl=min(h1.L[i-72:i]);rg=bh/bl-1
        if rg<=0.063 and h1.C[i]>bh and h1.C[i-1]<=max(h1.H[i-73:i-1]):
            _g=S.get('gear',0);fire(f'S6s_{h1.T[i]}','第六招（3 天箱）蓄勢破箱：做多'+('' if _g<=4 else f'（上週亂 {_g} 段，建議跳過）'),('' if _g<=4 else f'【上週 {_g} 段：亂週之後這招回測 −0.4～−0.9R，建議跳過】')+f'過去 3 天箱子 {bl:.1f}–{bh:.1f}（振幅 {100*rg:.1f}%），週 ST 空，1H 收 {h1.C[i]:.1f} 突破。停損箱底 {bl:.1f}（{100*(h1.C[i]/bl-1):.1f}%）。抱短到 1H ST 翻空（回測 +0.3～+0.5R），抱長到 4H ST 翻空（+0.6～+0.8R）。熊市空單擁擠，壓縮後向上軋空。'+bignote(h1.T[i]+2700000),('long' if _g<=4 else 'avoid'))
    # ── 第六招（超短版）24h 箱：過去 24h 振幅 ≤2.8%、週 ST 空，1H 收盤首次突破 → 做多，停損箱底，抱到 4H ST 翻空（回測一年約 25 次，+0.77R，去頂3 +0.41R）
    i=len(h1.C)-1
    if i>=30 and W_bear:
        bh=max(h1.H[i-24:i]);bl=min(h1.L[i-24:i]);rg=bh/bl-1
        if rg<=0.028 and h1.C[i]>bh and h1.C[i-1]<=max(h1.H[i-25:i-1]):
            _g=S.get('gear',0);fire(f'S6d_{h1.T[i]}','第六招（24h 箱）蓄勢破箱：做多'+('' if _g<=4 else f'（上週亂 {_g} 段，建議跳過）'),('' if _g<=4 else f'【上週 {_g} 段：亂週之後這招回測 −0.4～−0.9R，建議跳過】')+f'過去 24 小時箱子 {bl:.1f}–{bh:.1f}（振幅 {100*rg:.1f}%），週 ST 空，1H 收 {h1.C[i]:.1f} 突破。停損箱底 {bl:.1f}（{100*(h1.C[i]/bl-1):.1f}%），抱到 4H ST 翻空。副招每筆 3%，槓桿＝3% ÷ 停損距離。'+bignote(h1.T[i]+2700000),('long' if _g<=4 else 'avoid'))
    # ── 第七招 深殺接／第八招 急拉追（閉關 12/24，1 分 K，2023–24 訂、2025–26 驗）
    try:
        m1=K('1m',300)
        if len(m1.C)>=245:
            for q in range(len(m1.C)-5,len(m1.C)):
                ma=sum(m1.C[q-239:q+1])/240;dv=m1.C[q]/ma-1;r60=m1.C[q]/m1.C[q-60]-1
                if dv<=-0.041:
                    fire(f'S7_{m1.T[q]//86400000}','第七招 深殺接：做多',f'1 分 K 收 {m1.C[q]:.1f}，低於 4 小時均線 {ma:.1f} 達 {100*dv:.1f}%（歷史最深 0.1%）。停損 3%（{m1.C[q]*0.97:.1f}）。出場：下一根 1H 收盤時 1H ST 若仍是空方就出場（多半 1–2 小時），已翻多就抱到翻空。24 小時只接第一刀。回測勝 60–75%，每筆 +0.3～+0.6%。連環殺盤會連續停損（12/05 實例 −8.7%）。副招每筆 3%：停損 3% → 約 1 倍。｜⚠ 你 2023–26 實際跟第七招 51 筆勝率 14%、淨 −1,849U：要做就嚴守 3% 停損、槓桿 ≤10 倍，不然跳過。','long');break
                if r60>=0.030 and not W_bear:
                    fire(f'S8_{m1.T[q]//3600000}','第八招 急拉追：做多',f'60 分鐘急漲 {100*r60:+.1f}%，週 ST 多。停損 3%（{m1.C[q]*0.97:.1f}）、止盈 3%（{m1.C[q]*1.03:.1f}），最多抱 8 小時。回測每筆 +0.6～+0.8%。週 ST 空時這招不成立。','long');break
    except Exception as e_:
        open(D+'/error.log','a').write(f'{now} 1分K失敗 {e_}\n')
    # ── 觀察招 日 MA20 反壓空（12/24 由大窺小）：週 MA5 下彎＋日 MA20 下彎，反彈 6 小時內碰日 MA20 收在下方，1H ST 翻空 → 空，停損 12h 高點上 0.2%，2R 出場
    try:
        i=len(h1.C)-1;dm=d1.M[20];wm=w1.M[5]
        if None not in (dm[-1],dm[-2],wm[-1],wm[-2]) and wm[-1]<wm[-2] and dm[-1]<dm[-2] and h1.SD[i]<0 and h1.SD[i-1]>0:
            lv=dm[-1]
            if max(h1.H[i-6:i+1])>=lv*0.998 and h1.C[i]<lv:
                stop=max(h1.H[i-12:i+1])*1.002;rk=stop/h1.C[i]-1
                if 0.004<=rk<=0.05:
                    fire(f'S15_{h1.T[i]}','【觀察招・不建議出手】日 MA20 反壓空',f'週 MA5 下彎、日 MA20 下彎（{lv:.1f}），反彈碰到日 MA20 收在下方，1H ST 翻空（收 {h1.C[i]:.1f}）。過去 20 天買的人平均成本在這條線，反彈到這裡解套賣壓最大。參考：停損 {stop:.1f}（{100*rk:.1f}%）、2R 目標 {h1.C[i]*(1-2*rk):.1f}。回測 2022–24 21 筆 +0.95R，2025–26 只有 8 筆 +0.09R、去頂後為負，樣本太少，先記錄不出手。','short')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S15 {e}\n')
    # ── 第十七招 接刀散戶空（12/25 做空研究）：週 MA5 下彎＋散戶或大戶帳戶多空比在 30 天 90 百分位以上＋1H 收盤首次跌破前 24 根低點 → 空，停 3%／止盈 6%／最多 48h
    try:
        i=len(h1.C)-1;wm=w1.M[5]
        if LSP and None not in (wm[-1],wm[-2]) and wm[-1]<wm[-2] and ((LSP['r'] or 0)>=0.9 or (LSP['t'] or 0)>=0.9):
            lo24=min(h1.L[i-24:i]);lo24p=min(h1.L[i-25:i-1])
            if h1.C[i]<lo24 and h1.C[i-1]>=lo24p:
                _s12=any(k_.startswith(('S12_','S12b_')) and int(k_.split('_')[1])>=h1.T[i]-24*3600000 for k_ in S['fired'] if k_.split('_')[-1].isdigit())
                if not(w1.SD[-1]>0 and _s12):
                    fire(f'S17_{h1.T[i]}','【時勢招・每筆風險 1%，自己決定進不進】第十七招 接刀散戶空：做空',f'週 MA5 下彎；散戶帳戶多空比在 30 天裡排 {100*(LSP["r"] or 0):.0f} 百分位、大戶 {100*(LSP["t"] or 0):.0f} 百分位（{LSP["src"]}），多單還很擠；1H 收 {h1.C[i]:.1f} 首次跌破 24 小時低點 {lo24:.1f}。下面有被迫停損的多單＝燃料。停損 3%（{h1.C[i]*1.03:.1f}）、止盈 6%（{h1.C[i]*0.94:.1f}）、最多 48 小時。回測（排除跟第十二招重疊後）：2022–24 39 筆去頂 −0.12R、2024 年 −3.4R；2025–26 20 筆去頂 +0.82R，錢大多來自 2026。12/25 里子決定升級：照研究標準不合格（2022–24 不賺），進不進場自己決定，要做建議每筆風險 1%。','short')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S17 {e}\n')
    # ── 觀察招 第十八招 熊市散戶加碼破低（12/25 做空研究第三輪）：週 ST 空、日 ST 多，散戶帳戶多空比 24h 變化（延遲 1 根）在 720 根裡 ≥80 百分位，1H 收盤首次跌破前 24 根低點 → 空，停 3%／2R／48h
    try:
        i=len(h1.C)-1;rs=(LSP or {}).get('rs') or []
        if len(rs)>=250 and w1.SD[-1]<0 and d1.SD[-1]>0:
            dd=[rs[k]-rs[k-24] for k in range(24,len(rs))];x=dd[-2];pc=sum(v<x for v in dd[:-1])/len(dd[:-1])
            lo24=min(h1.L[i-24:i]);lo24p=min(h1.L[i-25:i-1])
            if pc>=0.8 and h1.C[i]<lo24 and h1.C[i-1]>=lo24p:
                fire(f'S18_{h1.T[i]}','【觀察招・不建議出手】第十八招 熊市散戶加碼破低',f'週 ST 空、日 ST 多（熊市裡的局部反彈）；散戶帳戶多空比 24 小時內急升，排 {100*pc:.0f} 百分位，代表散戶正在加多；1H 收 {h1.C[i]:.1f} 首次跌破 24 小時低點 {lo24:.1f}，剛進場的多單會被迫停損。參考：停損 3%（{h1.C[i]*1.03:.1f}）、2R 目標 {h1.C[i]*0.94:.1f}、最多 48 小時。回測排除重疊後 2022–24 29 筆去頂 +0.08R、2025–26 19 筆去頂 +0.06R，鄰近參數都不成立，先記錄不出手。','short')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S18 {e}\n')
    # ── 觀察招 第十九招 熊市衝高破底（12/25 熊市下殺研究）：週 ST 空，24h 內創過 7 天高，創高後 ≥6 根，1H 收盤首次跌破前 6 根低點 → 空，停損衝高高點上 0.2%，2R，最多 48h
    try:
        def _s19(j):
            ks=[k for k in range(max(168,j-24),j+1) if h1.H[k]>max(h1.H[k-168:k])]
            if not ks or j-ks[-1]<6:return None
            return (ks[-1],max(h1.H[ks[-1]:j+1])) if h1.C[j]<min(h1.L[j-6:j]) else None
        i=len(h1.C)-1
        if w1.SD[-1]<0 and len(h1.C)>200:
            r=_s19(i)
            if r and not _s19(i-1):
                st=r[1]*1.002;rk=st/h1.C[i]-1
                if 0.004<=rk<=0.05:
                    fire(f'S19_{h1.T[i]}','【觀察招・不建議出手】第十九招 熊市衝高破底：做空',f'週 ST 空；24 小時內衝過 7 天高點 {r[1]:.1f}，之後 1H 收 {h1.C[i]:.1f} 首次跌破前 6 根低點，追高的多單被困住。參考：停損 {st:.1f}（{rk:.1%}）、2R 目標 {h1.C[i]*(1-2*rk):.1f}、最多 48 小時。回測：2022–24 50 筆去頂 −0.23R（虧），2025–26 39 筆去頂 +0.14R（賺），兩段相反所以不合格。2024 年 9–11 月熊轉牛那段連虧最多。進不進場自己決定，做的話每筆風險 1%。','short')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S19 {e}\n')
    # ── 觀察招 第二十一招 急漲後 15m 翻空（12/25 里子提議）：近 8 小時 15m 價格曾離 15m MA60 ≥3%，15m ST 由多翻空 → 空，停損 15m ST 線，15m ST 翻多出場
    try:
        j=len(f15.C)-1;m60=f15.M[60]
        if f15.SD[j]==-1 and f15.SD[j-1]==1 and f15.SL[j]:
            ext=max((f15.H[q]/m60[q]-1) for q in range(j-32,j+1) if m60[q])
            rk=f15.SL[j]/f15.C[j]-1
            if ext>=0.03 and 0.003<=rk<=0.04:
                fire(f'S21_{f15.T[j]}','【觀察招・不建議出手】第二十一招 急漲後 15m 翻空：做空',f'近 8 小時價格曾高出 15m MA60 {100*ext:.1f}%，現在 15m ST 翻空，15m 收 {f15.C[j]:.1f}。參考：停損 15m ST 線 {f15.SL[j]:.1f}（{100*rk:.1f}%），15m ST 翻多就出場。回測 2023–24 76 筆去頂 −0.23R（虧）、2025–26 100 筆去頂 +0.14R（賺），週 ST 多時較好（2025–26 +0.34R）。兩段不一致，進不進自己決定，做的話每筆風險 1%。','short')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S21 {e}\n')
    # ── 第二十二招 日線空頭反彈碰日 MA20 做空（12/25 抓高低點研究、里子決定上板）：日 ST 空，1H 從下往上碰到日 MA20 → 空，停損 MA20 上 2.5%，止盈 2R（5%），最多 96h
    try:
        i=len(h1.C)-1;m=d1.M[20][-1]
        if m and d1.SD[-1]<0:
            if h1.C[i-1]<m*0.997 and h1.H[i]>=m:
                fire(f'S22_{d1.T[-1]}','【每筆風險 1%】第二十二招 空頭反彈碰日 MA20：做空',f'日 ST 是空的，價格反彈碰到日 MA20 {m:.1f}（1H 高 {h1.H[i]:.1f}、收 {h1.C[i]:.1f}）。回測進場價＝日 MA20，停損 {m*1.025:.1f}（+2.5%），止盈 {m*0.95:.1f}（2R），最多 96 小時。'
                     '回測 2021–24 76 筆去頂 +0.23R、2025–26 40 筆 +0.25R；停損 1.5%／2.5%、2R／3R 都賺，但 2026 年 −3R。現價已離 MA20 太遠就不追。','short')
            elif m*0.985<=h1.C[i]<m*0.997:
                fire(f'S22p_{d1.T[-1]}','第二十二招埋伏：日 MA20 可掛空',f'日 ST 空，價格離日 MA20 {m:.1f} 只剩 {100*(m/h1.C[i]-1):.1f}%。可在 {m:.1f} 掛空單，停損 {m*1.025:.1f}，止盈 {m*0.95:.1f}，每筆風險 1%。','info')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S22 {e}\n')
    # ── 觀察招 第二十三招 碰日 MA60 做多（12/25）：1H 從上往下碰到日 MA60 → 多，停損 MA60 下 1.5%，止盈 3R（4.5%），最多 96h
    try:
        i=len(h1.C)-1;m=d1.M[60][-1]
        if m and h1.C[i-1]>m*1.003 and h1.L[i]<=m:
            fire(f'S23_{d1.T[-1]}','【觀察招・不建議出手】第二十三招 碰日 MA60：做多',f'價格從上面跌到日 MA60 {m:.1f}（1H 低 {h1.L[i]:.1f}、收 {h1.C[i]:.1f}）。參考：進場 {m:.1f}，停損 {m*0.985:.1f}（−1.5%），止盈 {m*1.045:.1f}（3R），最多 96 小時。'
                 '回測 2021–24 83 筆去頂 +0.18R、2025–26 25 筆 +0.23R，但按日 ST、4H 方向拆開後 2025–26 都虧，不穩。做的話每筆風險 1%。','long')
    except Exception as e:open(D+'/error.log','a').write(f'{dt.datetime.now()} S23 {e}\n')
    # ── 第九招 V 反彈（閉關 12/24）：日 ST 空，48h 新低後 48h 內 1H 收盤離低點首次 ≥1.5% → 做多，停損低點下 0.3%，抱到 4H ST 翻空
    i=len(h1.C)-1
    if i>=100 and D_bear:   # 12/24 下午里子要求恢復（時勢招）：2023–25 每年 +1.2～+1.7R，2022、2026 虧
        seg=range(i-47,i+1);ext=min(seg,key=lambda q:h1.L[q]);lo_=h1.L[ext]
        if lo_<=min(h1.L[ext-48:ext]) and h1.C[i]>=lo_*1.015 and all(h1.C[q]<lo_*1.015 for q in range(ext,i)):
            stop=lo_*0.997;rk=h1.C[i]/stop-1
            fire(f'S9_{h1.T[ext]}',('【觀察招・不建議出手】第九招 V 反彈：做多（4H 還是空頭）' if h4.SD[-1]<0 else '第九招 V 反彈：做多'),('4H ST 還是空的，這時抄底回測一直虧（2025–26 有 119 筆，合計 −67R），先看不做。' if h4.SD[-1]<0 else '')+f'48h 新低 {lo_:.1f} 之後，1H 收 {h1.C[i]:.1f} 已反彈 {100*(h1.C[i]/lo_-1):.1f}%，日 ST 空。停損 {stop:.1f}（{100*rk:.1f}%），抱到 4H ST 翻空。回測一年約 60 次、+0.5～+0.7R，勝率只有 2 成多，靠少數大段；2022 大熊年是虧的。每筆風險 8% → 槓桿約 {8/(100*rk):.0f} 倍。','long')
    # ── 本週檔位（閉關 12/24）：上週（UTC 週一～週日）1H ZigZag 3% 段數 ≤4 → 本週 1H 短打有效；≥5 → 1H 短打會被洗，改用 4H 抱長
    try:
        import datetime as _dt
        wk0=int((_dt.datetime.utcnow().date()-_dt.timedelta(days=_dt.datetime.utcnow().weekday())).strftime('%s'))*1000 if False else None
        nowu=_dt.datetime.utcnow();mon=_dt.datetime(nowu.year,nowu.month,nowu.day)-_dt.timedelta(days=nowu.weekday())
        a=int((mon-_dt.timedelta(days=7)).replace(tzinfo=_dt.timezone.utc).timestamp()*1000);b=int(mon.replace(tzinfo=_dt.timezone.utc).timestamp()*1000)
        d_=0;e_=0;cnt=0
        for q in range(1,len(h1.C)):
            if d_==0:
                if h1.H[q]>=h1.C[0]*1.03:d_=1;e_=q
                elif h1.L[q]<=h1.C[0]*0.97:d_=-1;e_=q
                continue
            if d_==1:
                if h1.H[q]>=h1.H[e_]:e_=q
                elif h1.L[q]<=h1.H[e_]*0.97:d_=-1;e_=q;cnt+=a<=h1.T[q]<b
            else:
                if h1.L[q]<=h1.L[e_]:e_=q
                elif h1.H[q]>=h1.L[e_]*1.03:d_=1;e_=q;cnt+=a<=h1.T[q]<b
        S['gear']=cnt
        quiet=cnt<=4
        fire(f'GEAR_{b}','本週檔位：'+('短打週（1H）' if quiet else '抱長週（4H）'),f'上週 1H 出現 {cnt} 段 3% 以上的波段。'+('上週很安靜：這週 1H ST 短打有效（停損 2%），而且只做「逆週 ST」方向最好（週 ST 空就只做 1H 翻多的多單）：回測每筆 +0.6～+0.8%，兩段都賺。' if quiet else '上週夠亂：回測這種週 1H 短打每筆 −0.4～−0.5%（會被來回洗），1H 訊號別追，改看 4H ST、抱長（每筆 +0.3～+1.4%）。')+'這只是換檔參考，不是進場訊號。','warn')
    except Exception as e_x:
        open(D+'/error.log','a').write(f'{now} 檔位失敗 {e_x}\n')
    # ── 第十招 亂週追風（閉關 12/24）：上週 3% 段 ≥9（亂週），1H 收盤單根漲 ≥2.5% → 追多（停損 2%／止盈 3%／最多 48h）；跌 ≥2.5% → 追空（次選）
    i=len(h1.C)-1;_g=S.get('gear',0)
    if _g>=9 and i>2:
        r1=h1.C[i]/h1.C[i-1]-1
        if r1>=0.025:
            fire(f'S10L_{h1.T[i]}','第十招 亂週追風：追多',f'上週 {_g} 段（亂週），這根 1H 漲 {100*r1:+.1f}%。亂週裡急漲會延續：市價追多，停損 2%（{h1.C[i]*0.98:.1f}）、止盈 3%（{h1.C[i]*1.03:.1f}），最多抱 48 小時。回測勝 54%、每筆 +0.6%，2022 起每個半年都正。千萬別反手空（回測 −0.6～−1.0%）。','long')
        elif r1<=-0.025 and h4.SD[-1]<0:
            fire(f'S10S_{h1.T[i]}','【觀察招・不建議出手】第十招b 亂週追空',f'上週 {_g} 段（亂週），這根 1H 跌 {100*r1:+.1f}%。亂週裡急跌會延續：停損 2%（{h1.C[i]*1.02:.1f}）、止盈 3%（{h1.C[i]*0.97:.1f}），最多 48 小時。（已加 4H ST 空過濾）12/25 複查：2025–26 去掉最賺 2 筆後 −0.03R、2023 年整年沒訊號，已降為觀察招，先記錄不出手。千萬別接刀做多（回測 −0.3～−0.7%）。','short')
    # ── 第十一招 週一破頂（閉關 12/24）：週一（UTC 週一 00:00＝台灣 08:00 起 24h）區間，之後第一根 1H 收盤站上週一高點 → 做多，停損週一區間中間，抱到 4H ST 翻空
    try:
        i=len(h1.C)-1;W0=((h1.T[i]//1000+3*86400)//(7*86400))*7*86400*1000-3*86400*1000
        mon=[k for k in range(len(h1.T)) if W0<=h1.T[k]<W0+86400000]
        if len(mon)==24 and h1.T[i]>=W0+86400000:
            mh=max(h1.H[k] for k in mon);ml=min(h1.L[k] for k in mon);mid=(mh+ml)/2
            aft=[k for k in range(mon[-1]+1,i)]
            if h1.C[i]>mh and all(h1.C[k]<=mh for k in aft) and h4.M[60][-1] and h1.C[i-1]>=h4.M[60][-1]:
                _g=S.get('gear',0)
                _u72=h1.C[i]/min(h1.L[max(0,i-72):i])-1
                if _u72>=0.07:fire(f'S11x_{W0}','第十一招 週一破頂：已經追高，這次不做',f'1H 收 {h1.C[i]:.1f} 突破，但離 72 小時低點 {min(h1.L[max(0,i-72):i]):.1f} 已經漲了 {100*_u72:.1f}%。回測 2022–26：破頂招在漲超過 7% 之後才進場，去掉最賺 2 筆是 −0.38R（2022–24）／−0.23R（2025–26），沒追高的是 +1.48R／+0.71R。等回踩或下一個訊號。','warn')
                else:fire(f'S11_{W0}','第十一招 週一破頂：做多',f'1H 收盤 {h1.C[i]:.1f} 站上週一高點 {mh:.1f}（週一區間 {ml:.1f}–{mh:.1f}）。停損放週一區間中間 {mid:.1f}（{100*(1-mid/h1.C[i]):.1f}%），抱到 4H ST 翻空。上週 {_g} 段'+('（安靜週，回測最強 +1.4～+2.0R）' if _g<=4 else ('（亂週，回測較弱，可減量）' if _g>=9 else '（回測 +0.5～+1.2R）'))+'。（已加濾網：突破前價格在 4H MA60 之上；回測在上 +0.59/+0.70R、在下 ≈0）多數是小虧，靠少數大段（8/19 那筆 +18.8R）。做空版不成立。','long')
    except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} S11 {e}\n')
    # ── 第十二招 多頭破勢空（閉關 12/24）：週 ST 多，1H 收盤首次比前 48 根最高點低 4% → 做空，停損 3%、止盈 9%（3R）、最多 72h
    try:
        i=len(h1.C)-1
        if not W_bear and i>=50:
            hA=max(h1.H[i-48:i]);hB=max(h1.H[i-49:i-1])
            if h1.C[i]<=hA*0.96 and h1.C[i-1]>hB*0.96:
                fire(f'S12_{h1.T[i]}','第十二招 多頭破勢空：做空',f'週 ST 還是多，但 1H 收盤 {h1.C[i]:.1f} 已比 48 小時高點 {hA:.1f} 低 {100*(1-h1.C[i]/hA):.1f}%。下跌段功法：做空，停損 3%（{h1.C[i]*1.03:.1f}）、止盈 9%（{h1.C[i]*0.91:.1f}），最多 72 小時。回測勝 42–48%、每筆 +0.2～+0.4R（拿掉最大 3 筆仍正）。注意：週 ST 空的時候追空回測全負，這招只在週 ST 多時有效。','short')
    except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} S12 {e}\n')
    # ── 第十二招b 多頭探底空（閉關 12/24）：週 ST 多，1H 收盤首次落入 7 天（168 根）區間最底 10.4% → 做空，停損 3%、止盈 9%、最多 120h（12/25 改）；24h 內有第十二招或上一筆 12b 就不做
    try:
        i=len(h1.C)-1
        def _p7(j):
            lo=min(h1.L[j-167:j+1]);hi=max(h1.H[j-167:j+1]);return (h1.C[j]-lo)/(hi-lo+1e-9),lo,hi
        if not W_bear and i>=220:
            p0,lo,hi=_p7(i);p1,_,_=_p7(i-1)
            r12=any(h1.C[j]<=max(h1.H[j-48:j])*0.96 and h1.C[j-1]>max(h1.H[j-49:j-1])*0.96 for j in range(i-24,i+1))
            last=S.get('s12b_t',0)
            if p0<=0.104 and p1>0.104 and not r12 and h1.T[i]-last>=24*3600000:
                S['s12b_t']=h1.T[i]
                fire(f'S12b_{h1.T[i]}','第十二招b 多頭探底空：做空',f'週 ST 還是多，但 1H 收盤 {h1.C[i]:.1f} 跌到 7 天區間（{lo:.1f}–{hi:.1f}）最底部 {100*p0:.0f}% 的位置。做空，停損 3%（{h1.C[i]*1.03:.1f}）、止盈 9%（{h1.C[i]*0.91:.1f}），最多 120 小時（12/25 由 72 改 120：去頂 +0.18→+0.34R／+0.64→+0.96R）。','short')
    except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} S12b {e}\n')
    # ── 第十三招 每日破頂（閉關 12/24）：非亂週，台灣 08:00–16:00（UTC 00–08）8 根 1H 的區間，當天之後第一根 1H 收盤站上區間高 → 做多，停損區間中間，4H ST 為空就出場
    try:
        i=len(h1.C)-1;D0=(h1.T[i]//86400000)*86400000;_g=S.get('gear',0)
        rng=[k for k in range(len(h1.T)) if D0<=h1.T[k]<D0+8*3600000]
        if _g<9 and len(rng)==8 and h1.T[i]>=D0+8*3600000:
            mh=max(h1.H[k] for k in rng);ml=min(h1.L[k] for k in rng);mid=(mh+ml)/2
            if h1.C[i]>mh and all(h1.C[k]<=mh for k in range(rng[-1]+1,i)) and h4.M[60][-1] and h1.C[i-1]>=h4.M[60][-1]:
                _u72=h1.C[i]/min(h1.L[max(0,i-72):i])-1
                if _u72>=0.07:fire(f'S13x_{D0}','第十三招 每日破頂：已經追高，這次不做',f'1H 收 {h1.C[i]:.1f} 突破，但離 72 小時低點 {min(h1.L[max(0,i-72):i]):.1f} 已經漲了 {100*_u72:.1f}%。回測 2022–26：破頂招在漲超過 7% 之後才進場，去掉最賺 2 筆是 −0.38R（2022–24）／−0.23R（2025–26），沒追高的是 +1.48R／+0.71R。等回踩或下一個訊號。','warn')
                else:fire(f'S13_{D0}','第十三招 每日破頂：做多',f'今天台灣 08–16 點區間 {ml:.1f}–{mh:.1f}，1H 收 {h1.C[i]:.1f} 突破。停損區間中間 {mid:.1f}（{100*(1-mid/h1.C[i]):.1f}%），4H ST 一轉空就出場（現在 4H ST {"空→下一根 1H 收盤就走" if h4.SD[-1]<0 else "多→抱到翻空"}）。上週 {_g} 段（非亂週才做），突破前價格在 4H MA60 之上。回測 +1.73R／+1.51R（MA60 之下 ≈0，已濾掉）、勝率 3 成，靠少數大段；補到第一招漏掉的大漲段（10–20% 段覆蓋 32%→42%）。','long')
    except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} S13 {e}\n')
    # ── 乾旱濾網（閉關 12/24）：每天一次重算第十一、十三招最近 10 筆，合計 < −3R → 乾旱期，風險降到 1/3
    try:
        _today=now.strftime('%Y%m%d')
        if S.get('dr_day')!=_today:
            import drought_live as DL
            _o=DL.compute();S['dr_day']=_today;_was=S.get('drought')
            S['drought']=_o['drought'];_wt=S.get('tier');S['tier']=_o['tier'];S['risk']=_o['risk']
            if _o['tier']=='順風' and _wt!='順風':(lambda *a:None)(f'HOT_{_today}','🔥 順風檔：每筆風險可拉到 10%',f"主修招近 5 筆內出現 ≥+5R 大段。回測：大段之後 10 筆內再出大段的機率 70%（平常 38%）。接下來 5 筆每筆風險 10%（激進 12%），之後回到 8%。",'warn')
            if _o['drought'] and _was is not True:
                (lambda *a:None)(f'DRY_{_today}','🏜 進入乾旱期：風險降到 1/3',f"主修招（第十一、十三招）最近 10 筆合計 {_o['sum10']:+.1f}R，沒有大段。回測：這時把每筆風險降到原本的 1/3（例如 8%→2.7%）。回測：有這條規則，8% 風險一年爆掉機率從 23% 降到 0–2%。等合計回到 −3R 以上再恢復。",'warn')
            elif not _o['drought'] and _was is True:
                (lambda *a:None)(f'WET_{_today}','🌧 乾旱期結束：恢復正常風險',f"主修招最近 10 筆合計 {_o['sum10']:+.1f}R，已回到 −3R 以上，每筆風險可恢復（上限 8%）。",'warn')
    except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} DRY {e}\n')
    # ── 持倉守護：pos.json 有單時，出現反向訊號或結構轉壞就提醒收單（不會下單）
    PF=D+'/pos.json';pos=json.load(open(PF)) if os.path.exists(PF) else None
    if pos:
        sg=1 if pos['side']=='long' else -1;en=pos['entry'];sz=pos.get('size',0);tag=f"P{pos.get('at','')}"
        pnl=(px-en)*sz*sg;pct=100*sg*(px/en-1)
        head=f"你的{'多' if sg>0 else '空'}單 {en:.2f}，現價 {px:.1f}（{pct:+.2f}%，"+(f"浮盈 {pnl:+.0f}U" if sz else '')+f"），停損 {pos['stop']:.2f}"
        be=en*(1+0.001*sg);h1l=h1.SL[-1]
        _at=pos.get('at',0)
        if _at and time.time()-_at<6*3600:
            _hist=[]
            for x in S.get('log',[]):
                try:_hist.append([dt.datetime.strptime(f"{now.year}/{x['t']}",'%Y/%m/%d %H:%M').timestamp(),x['kind']])
                except Exception:pass
            _ok=any(abs(t_-_at)<=4*3600 and k_==('long' if sg>0 else 'short') for t_,k_ in S.get('sigt',[])+_hist)
            if not _ok:fire(f'NOSIG_{_at}','⚠️ 這筆沒有燈',f"{head}。前後 4 小時內沒有任何同方向的功法訊號。你 2023–26 的紀錄：有訊號的多單 143 筆 +10,879U，沒訊號的 1,109 筆 −22,713U、空單 1,150 筆 −7,534U。建議平掉或縮到最小。",'warn')
        # 風險守護（閉關 12/24）：單筆風險 > 5% 或槓桿 > 30 倍就提醒一次
        try:
            _b=json.load(open(D+'/bal.json'))['bal'] if os.path.exists(D+'/bal.json') else None
            _rk=100*sz*abs(en-pos['stop'])/_b if (_b and sz) else None;_lv=pos.get('lev',0) or 0
            if (_rk and _rk>5) or _lv>30:
                fire(f'RISK_{pos.get("at","")}','⚠️ 這筆風險太大',f"{head}。這筆打到停損會虧 {sz*abs(en-pos['stop']):.0f}U＝帳戶 {_rk:.0f}%"+(f"，槓桿 {_lv:.0f} 倍" if _lv else '')+"。你 12/22 定的規則：絕對不開 30 倍以上；閉關定案：主修每筆 2%、副招每筆 3%（約 "+(f"{_b*0.02:.1f}–{_b*0.03:.1f}U" if _b else '')+"）。",'warn')
        except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} RISK {e}\n')
        cands=[x for x in (be,h1l if h1.SD[-1]*sg>0 else None) if x and sg*(px*(1-0.003*sg)-x)>0 and sg*(x-pos['stop'])>0]
        tight=(max(cands) if sg>0 else min(cands)) if cands else None
        tip=("建議：先收一半"+(f"，或把停損拉到 {tight:.1f}（保本或 1H ST 線，只往有利方向移）" if tight else "；停損已經很近，不用再移")+"。") if pct>0.3 else "建議：照原停損走，不要往不利方向移、不要加碼。"
        opp='short' if sg>0 else 'long'
        for e_ in S['log'][:len(new)]:
            if e_['kind']==opp or (sg>0 and e_['kind']=='topwarn'):fire(f"{tag}_opp_{e_['t']}_{e_['title'][:6]}",'⚠️ 反向訊號：注意你的持倉',f"{e_['title']}。{head}。{tip}",'warn')
        i1=len(h1.C)-1;i4=len(h4.C)-1
        if h1.SD[i1]*sg<0 and h1.SD[i1-1]*sg>0:fire(f"{tag}_h1_{h1.T[i1]}",'⚠️ 1H ST 翻向不利',f"1H ST 翻{'空' if sg>0 else '多'}（線 {h1l:.1f}）。{head}。{tip}",'warn')
        if h4.SD[i4]*sg<0 and h4.SD[i4-1]*sg>0:fire(f"{tag}_h4_{h4.T[i4]}",'⚠️ 4H ST 翻向不利',f"4H ST 翻{'空' if sg>0 else '多'}，第一招的出場條件。{head}。",'warn')
        hi7_=max(h1.H[-168:-3]) if sg>0 else min(h1.L[-168:-3])
        if pct>0.5 and abs(px/hi7_-1)<0.005:fire(f"{tag}_ph_{round(hi7_)}",'⚠️ 碰到 7 天前高／前低',f"現價接近 {hi7_:.1f}，同一前高 5 天內被突破約 7 成、但當下常先回落。{head}。{tip}",'warn')
        # 加碼提示＋12 小時沒動提醒（閉關 12/24，里子 12/24「加」）
        try:
            _R0=S.setdefault('posR',{}).setdefault(tag,abs(en-pos['stop']))
            _big=(_rk and _rk>5) or _lv>30
            if _R0 and sg*(px-en)>=2*_R0:
                if _big:fire(f"{tag}_add2R",'浮盈 +2R：但這筆不能加碼',f"{head}。這筆已經超過帳戶 5% 風險或 30 倍，不要再加。可以把停損拉到 {en+sg*_R0:.1f}（進場 +1R）鎖住獲利。",'warn')
                else:fire(f"{tag}_add2R",'浮盈 +2R：可以加碼一次',f"{head}。只限主修招（一／十一／十三）：加一張一樣大的單（風險 2%），兩張的停損一起移到 {en+sg*_R0:.1f}（原進場 +1R），最壞是保本。回測一年中位數 1,019U → 1,120U。只加這一次。",'info')
            if _at and time.time()-_at>=12*3600 and time.time()-_at<13*3600:
                _k=[k for k in range(len(h1.T)) if h1.T[k]>=(_at//3600)*3600000]
                _mfe=(max(h1.H[k] for k in _k)/en-1 if sg>0 else 1-min(h1.L[k] for k in _k)/en) if _k else 0
                if _mfe<0.005:fire(f"{tag}_12h",'進場 12 小時還沒賺到 0.5%',f"{head}。進場後最多只到 {100*_mfe:+.2f}%。回測：這種單先出場，15 倍爆倉率 18% → 14%。建議先平掉，等下一個訊號。",'warn')
        except Exception as e:open('error.log','a').write(f'{dt.datetime.now()} ADD {e}\n')
        if pos.get('tp') and sg*(px-pos['tp']*(1-0.004*sg))>=0:fire(f"{tag}_tp",'止盈價快到了',f"止盈 {pos['tp']:.2f}。{head}。",'warn')
        if abs(px/pos['stop']-1)<0.003:fire(f"{tag}_sl_{now.strftime('%d%H')}",'離停損不到 0.3%',f"{head}。照計畫，不要把停損往不利方向移。",'warn')
    # ── 預測：各週期狀態統計＋均線扣抵
    TFN={'15m':f15,'1H':h1,'4H':h4,'1D':d1,'1W':w1};TH={'15m':.003,'1H':.006,'4H':.012,'1D':.03,'1W':.06}
    UNIT={'15m':('小時',.25),'1H':('小時',1),'4H':('小時',4),'1D':('天',1),'1W':('週',1)}
    fc=[]
    for tf,f in TFN.items():
        i=len(f.C)-1;s=state(f.C,f.M,f.SD,i)
        if not s:continue
        key,spread=s;tg=spread<TH[tf];stt=STATS[tf]['states'];rec=stt.get(key+'｜糾結') if tg else None;rec=rec or stt.get(key)
        n1,n2=STATS[tf]['n'];u,mul=UNIT[tf]
        ded=[]
        for p in (5,10,20,60):
            if len(f.C)>p+2:
                d0=f.C[-p];trend='↑' if f.M[p][i]>f.M[p][i-1] else '↓'
                flat=sum(f.C[-p+3:]+[px]*3)/p if p>3 else px
                ded.append(f"MA{p} {f.M[p][i]:.1f}{trend}｜扣抵價 <b>{d0:.1f}</b>：下一根收在它上面 MA{p} 就往上、下面就往下；價格不動 3 根後約 {flat:.1f}")
        fc.append(dict(tf=tf,key=key+('｜糾結' if tg else ''),st=f"ST{'多' if f.SD[i]>0 else '空'} 線 {f.SL[i]:.1f}",rec=rec,n1=n1,n2=n2,u=u,mul=mul,ded=ded))
    # 前高前低、MA60 回測
    hi7=max(h1.H[-168:]);lo7=min(h1.L[-168:]);hi30=max(d1.H[-30:]);lo30=min(d1.L[-30:])
    piv_h=sorted({round(h1.H[q],1) for q in range(3,len(h1.H)-3) if h1.H[q]==max(h1.H[q-3:q+4]) and h1.H[q]>px})[:4]
    piv_l=sorted({round(h1.L[q],1) for q in range(3,len(h1.L)-3) if h1.L[q]==min(h1.L[q-3:q+4]) and h1.L[q]<px},reverse=True)[:4]
    ma60_15=f15.M[60][-1];ext=px/ma60_15-1
    ma60note=f'15m 離 MA60 {100*ext:+.1f}%。'+(f' 超過 4%：回測 MA60（{ma60_15:.1f}）機率 100%、中位 11 小時，常刺破 2.8%（約 {ma60_15*0.972:.1f}）。' if ext>0.04 else f' 跌超過 4%：常反抽回 MA60（{ma60_15:.1f}）。' if ext<-0.04 else '')
    # 爆倉分布（近 7 天累積）
    bk={}
    for t,p,sz,side in LL:
        b=round(p/5)*5;bk.setdefault((b,side),0);bk[(b,side)]+=sz
    lq=sorted(bk.items(),key=lambda x:-x[1])[:8]
    # 短中長建議
    if W_bear and D_bear and h4.SD[-1]>0:hz='大級別（週、日）空、4H 多：多單只做中短（目標前高或日 ST 空方線 {:.1f}），空單等 4H 反彈無力或 S1'.format(d1.SL[-1])
    elif W_bear and D_bear:hz='週日 4H 全空：空單可放長抱到 4H ST 翻多；多單只做假跌破第一招'
    elif not W_bear and not D_bear and h4.SD[-1]>0:hz='週日 4H 全多：多單可放長；空單只做短'
    else:hz='週期方向不一致：以短中線為主，到前高前低就走'
    tangle={r['tf']:r['key'].endswith('糾結') for r in fc}
    lv=[('日ST',d1.SL[-1]),('7天高',hi7),('7天低',lo7),('4H MA60',h4.M[60][-1]),('1H MA60',h1.M[60][-1]),('日MA20',d1.M[20][-1])]+[('1H前高',v) for v in piv_h[:2]]+[('1H前低',v) for v in piv_l[:2]]
    sv1,tx1=scen('1H',h1,d1,w1,px,lv);sv4,tx4=scen('4H',h4,d1,w1,px,lv)
    pan=narrative(px,f15,h1,h4,d1,w1,OIV,fra,dret,divg,tangle)
    if tx1:pan+='<br><b>未來 24 小時幾種走法：</b>'+'；'.join(tx1)
    if tx4:pan+='<br><b>未來 5 天幾種走法：</b>'+'；'.join(tx4)
    json.dump(S,open(SF,'w'),ensure_ascii=False)
    for t_,b_ in new:notify('以太幣訊號：'+t_,b_)
    # ── HTML
    E=html.escape
    def pct(x):return f'{100*x:.0f}%'
    rows=''
    for r in fc:
        rec=r['rec']
        pr=(f"{r['n1']*r['mul']:g}{r['u']}後漲機率 <b>{pct(rec['p1'])}</b>｜{r['n2']*r['mul']:g}{r['u']}後 <b>{pct(rec['p2'])}</b>｜這段期間通常最高 +{100*rec['up']:.1f}%（{px*(1+rec['up']):.0f}）、最低 −{100*rec['dn']:.1f}%（{px*(1-rec['dn']):.0f}）｜樣本 {rec['n']}" if rec else '樣本太少')
        lean=''
        if rec:lean='偏漲' if rec['p2']>=0.55 else '偏跌' if rec['p2']<=0.45 else '看不出方向'
        rows+=f"<tr><td><b>{r['tf']}</b></td><td>{E(r['key'])}<br><small>{r['st']}</small></td><td class='{ 'up' if lean=='偏漲' else 'dn' if lean=='偏跌' else ''}'>{lean}</td><td>{pr}<details><summary>均線扣抵</summary>{'<br>'.join(r['ded'])}</details></td></tr>"
    _sg=lambda x:f"<div class='sig {x['kind']}'><span>{x['t']}</span> <b>{E(x['title'])}</b><br>{E(x['body'])}</div>"
    logs=(''.join(_sg(x) for x in S['log'][:3])+(f"<details class=more><summary>更早的 {len(S['log'][3:20])} 則訊號</summary>"+''.join(_sg(x) for x in S['log'][3:20])+"</details>" if len(S['log'])>3 else '')) or '<div class="sig">還沒有訊號</div>'
    KN={'L1wait':'第一招 等 5m 回踩 MA20','L1on':'第一招 已進場','L2wait':'第二招 埋伏中','L2on':'第二招 已成交'}
    act=''.join(f"<li>{KN.get(t['kind'],t['kind'])}："+'，'.join(f"{n_} {t[k_]:.1f}" for k_,n_ in (('entry','進場'),('lim','掛單'),('stop','停損')) if isinstance(t.get(k_),(int,float)))+(f"（{t['line']}）" if t.get('line') else '')+"</li>" for t in S['trades'] if not t.get('done')) or '<li>無</li>'
    watch=''.join(f'<li>{E(w)}</li>' for w in S.get('watch',[])[:5]) or '<li>無</li>'
    # ── 修為（帳戶 → 境界），bal.json 由 pos.py bal 寫入
    import math
    bal=json.load(open(D+'/bal.json'))['bal'] if os.path.exists(D+'/bal.json') else None
    # 12/26 里子決定：境界改成「NT$200 起、每層 ×1.6」，門檻看台幣（築基 1 萬、金丹 10 萬…飛昇 1 兆，化神之後每境 ×10）
    _RL=[('煉氣',0,'#9fb8a8'),('築基',1e4,'#5ec8e6'),('金丹',1e5,'#f2c14e'),('元嬰',1e6,'#c9a2ff'),('化神',1e7,'#ff6b5e'),
         ('煉虛',1e8,'#6fe0c8'),('合體',1e9,'#ff9f6b'),('大乘',1e10,'#ffe066'),('渡劫',1e11,'#8ab4ff'),('飛昇',1e12,'#fff6d8')]
    _CN='零一二三四五六七八九'
    def _rk(k):   # 第 k 次 → (境界, 層, 顏色)
        if k<0:return ('凡人',0,'#888')
        v=200*1.6**k;r=[x for x in _RL if v>=x[1]][-1];k0=0
        while 200*1.6**k0<r[1]:k0+=1
        return (r[0],k-k0+1,r[2])
    def realm(k):
        nm,ly,_=_rk(k)
        if nm=='凡人':return '凡人'
        return nm+(_CN[ly] if ly<10 else str(ly))+'層'
    try:
        _fx=json.load(open(D+'/fx.json'))
        if time.time()-_fx['at']>86400:raise ValueError
    except Exception:
        try:
            _r=json.load(urllib.request.urlopen(urllib.request.Request('https://open.er-api.com/v6/latest/USD',headers={'User-Agent':'Mozilla/5.0'}),timeout=10))
            _fx={'twd':float(_r['rates']['TWD']),'at':int(time.time())};json.dump(_fx,open(D+'/fx.json','w'))
        except Exception:_fx={'twd':33.03,'at':0}
    TWD=_fx['twd']
    _bal0=bal;_upl=0
    if bal and pos and pos.get('size'):
        _upl=(px-pos['entry'])*pos['size']*(1 if pos['side']=='long' else -1);bal=max(bal+_upl,0.01)
    if bal:
        nt=bal*TWD;k=int(math.floor(math.log(nt/200)/math.log(1.6)+1e-9));cur=200*1.6**k;nxt=200*1.6**(k+1)
        prog=max(0,min(100,100*(nt-cur)/(nxt-cur)));_c=_rk(k)[2]
        xiu=(f"<div class=realm><div class=rname style='color:{_c}'>{realm(k)}</div><div class=bar><i style='width:{prog:.0f}%;background:{_c}'></i></div>"
             f"<div class=rnum>權益 {bal:.1f}U ≈ NT${nt:,.0f}"+(f"（餘額 {_bal0:.0f} {_upl:+.0f} 浮動）" if _upl else '')
             +f" → 下一層 {realm(k+1)} NT${nxt:,.0f}（{nxt/TWD:,.1f}U），還差 {(nxt-nt)/TWD:,.1f}U｜NT$200 起每層 ×1.6，匯率 1 美元＝{TWD:.2f} 台幣</div></div>")
    else:xiu="<div class=realm><div class=rname>修為未登記</div><div class=rnum>在終端機跑 python3 pos.py bal 帳戶U數</div></div>"
    sh,pc,md=FL.bigshare_rank(FC,int(time.time()*1000)//900000*900000-900000) if FC else (None,None,None)
    kb=int(time.time()*1000)//900000*900000-900000;vb=FC.get(str(kb)) if FC else None
    if vb and pc is not None:
        tot=vb[0]+vb[1];bigp=100*(vb[2]+vb[3])/tot;bnet=vb[2]-vb[3]
        lvl='比平常活躍' if pc>=67 else ('跟平常差不多' if pc>=33 else '比平常安靜')
        dirn=f"大能淨{'買' if bnet>0 else '賣'} {abs(bnet):.0f} 顆（買 {vb[2]:.0f}／賣 {vb[3]:.0f}）"
        dn=(f"<div class=split><i class=big style='width:{bigp:.0f}%'>大能 {bigp:.0f}%</i><i class=small style='width:{100-bigp:.0f}%'>散修 {100-bigp:.0f}%</i></div>"
            f"<div class=sub>最近一根 15 分 K 的成交量，誰出的手。</div>"
            f"<div class=meter><span>安靜</span><div class=bar2><i style='width:{pc:.0f}%'></i></div><span>活躍</span></div>"
            f"<div class=sub>大能出手程度：近 30 天第 {pc:.0f} 百分位（中位 {100*md:.0f}%）→ <b>{lvl}</b>。{dirn}。</div>"
            f"<div class=sub>回測：第一招刺破那根大能占比在中位數以上的，兩段都較好（去頂3 +0.7～+1.7R）；以下的偏負。占比只說大能有沒有出手，方向看淨買賣。</div>")
    elif PUB and FC:
        # GitHub 版：Binance 擋美國 IP，改顯示 OKX 主動買賣力道
        _k=sorted(int(k) for k in FC);_rows=''
        for _lab,_n in (('近 1 小時',4),('近 4 小時',16),('近 24 小時',96)):
            _v=[FC[str(k)] for k in _k[-_n:]];_b=sum(x[0] for x in _v);_s=sum(x[1] for x in _v)
            if _b+_s<=0:continue
            _bp=100*_b/(_b+_s)
            _rows+=(f"<div class=sub>{_lab}：主動買 {_bp:.0f}%／主動賣 {100-_bp:.0f}%　"+('<b>買方較積極</b>' if _bp>=53 else ('<b>賣方較積極</b>' if _bp<=47 else '差不多'))+"</div>"
                    f"<div class=split><i class=big style='width:{_bp:.0f}%'>買 {_bp:.0f}%</i><i class=small style='width:{100-_bp:.0f}%'>賣 {100-_bp:.0f}%</i></div>")
        dn=(_rows or "<div class=sub>主動買賣資料暫缺</div>")+"<div class=sub>GitHub 主機在美國，Binance 不讓美國連線，所以這裡改看 OKX 的主動買賣力道；單筆大單只在 Mac 本機版看得到。</div>"
    else:dn="<div class=sub>大單資料暫缺</div>"
    posd=json.load(open(D+'/pos.json')) if os.path.exists(D+'/pos.json') else None
    if posd:
        sg=1 if posd['side']=='long' else -1;pp=100*sg*(px/posd['entry']-1);pu=(px-posd['entry'])*posd.get('size',0)*sg
        fa=(f"<div class='fabao {'long' if sg>0 else 'short'}'><b>{'多' if sg>0 else '空'}　{posd['entry']:.2f}</b>　{posd.get('size',0)} 顆　{posd.get('lev') or ''}倍"
            f"<div class=pnl>{pp:+.2f}%　{pu:+.0f}U</div><div class=sub>護體（停損）{posd['stop']:.2f}　｜　收功（止盈）{posd.get('tp') or '—'}</div></div>")
    else:fa="<div class=sub>無持倉（開單後跑 pos.py 登記，才會提醒反向訊號）</div>"
    CSS="""
:root{--bg:#07060d;--panel:rgba(18,14,34,.78);--cy:#3ef0ff;--mg:#ff3ea5;--au:#ffd76a;--long:#ff4d6d;--short:#3dffa8;--tx:#ece8ff;--dim:#a9a3cc}
*{box-sizing:border-box}
body{margin:0;color:var(--tx);font:15px/1.75 -apple-system,"PingFang TC",sans-serif;background:var(--bg);
 background-image:radial-gradient(ellipse at 15% -10%,rgba(255,62,165,.22),transparent 55%),radial-gradient(ellipse at 90% 10%,rgba(62,240,255,.18),transparent 50%),
 linear-gradient(rgba(62,240,255,.05) 1px,transparent 1px),linear-gradient(90deg,rgba(62,240,255,.05) 1px,transparent 1px);
 background-size:auto,auto,32px 32px,32px 32px;background-attachment:fixed}
.wrap{max-width:1180px;margin:0 auto;padding:22px}
header{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;flex-wrap:wrap;border-bottom:1px solid rgba(62,240,255,.35);padding-bottom:14px;position:relative}
header:after{content:"";position:absolute;left:0;bottom:-1px;width:180px;height:2px;background:linear-gradient(90deg,var(--mg),var(--cy));box-shadow:0 0 12px var(--mg)}
.title{font-family:"Noto Serif TC","Songti TC",serif;font-size:30px;letter-spacing:.25em;color:#fff;text-shadow:0 0 6px var(--cy),0 0 18px rgba(62,240,255,.6)}
.title small{display:block;font:12px/1.4 ui-monospace,Menlo,monospace;letter-spacing:.35em;color:var(--mg);text-shadow:0 0 8px var(--mg)}
.price{font:700 36px ui-monospace,Menlo,monospace;color:var(--au);text-shadow:0 0 14px rgba(255,215,106,.7)}
.price small{display:block;font-size:12px;color:var(--dim);text-shadow:none;font-weight:400}
.realm{margin:16px 0 6px;display:grid;grid-template-columns:auto 1fr;gap:4px 14px;align-items:center}
.rname{font-family:"Noto Serif TC","Songti TC",serif;font-size:20px;color:var(--au);text-shadow:0 0 10px rgba(255,215,106,.6);letter-spacing:.15em}
.bar,.bar2{height:10px;border:1px solid rgba(255,215,106,.5);border-radius:6px;overflow:hidden;background:rgba(255,255,255,.04)}
.bar i{display:block;height:100%;background:linear-gradient(90deg,#b8860b,var(--au));box-shadow:0 0 12px var(--au)}
.rnum{grid-column:2;font-size:12px;color:var(--dim)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:14px;margin-top:10px}
.card{background:var(--panel);border:1px solid rgba(62,240,255,.25);border-radius:4px;padding:14px 16px;position:relative;backdrop-filter:blur(4px);
 clip-path:polygon(0 0,calc(100% - 14px) 0,100% 14px,100% 100%,14px 100%,0 calc(100% - 14px))}
.card.wide{grid-column:1/-1}.card{min-width:0;overflow-wrap:anywhere}
h2{margin:0 0 10px;font:600 17px "Noto Serif TC","Songti TC",serif;letter-spacing:.2em;color:var(--cy);text-shadow:0 0 8px rgba(62,240,255,.7);display:flex;align-items:baseline;gap:10px}
h2 em{font:400 11px ui-monospace,Menlo,monospace;letter-spacing:.1em;color:var(--dim);font-style:normal}
h2:before{content:"◈";color:var(--mg);text-shadow:0 0 8px var(--mg)}
table{border-collapse:collapse;width:100%}td{border-bottom:1px solid rgba(143,136,181,.18);padding:7px 6px;vertical-align:top;font-size:13px}
td b{font-family:ui-monospace,Menlo,monospace;color:#fff}
small,.sub{color:var(--dim);font-size:12px}
.up{color:var(--long)}.dn{color:var(--short)}
.sig{border:1px solid rgba(143,136,181,.3);border-left:3px solid var(--dim);padding:8px 12px;margin:8px 0;background:rgba(255,255,255,.02);font-size:13px}
.sig span{font:12px ui-monospace,Menlo,monospace;color:var(--dim)}
.sig.long{border-left-color:var(--long);box-shadow:inset 6px 0 18px -12px var(--long)}.sig.long b{color:var(--long)}
.sig.short{border-left-color:var(--short);box-shadow:inset 6px 0 18px -12px var(--short)}.sig.short b{color:var(--short)}
.sig.avoid{border-left-color:#fa0}.sig.warn{border-left-color:var(--au)}.sig.warn b{color:var(--au)}
.sig.topwarn{border-left-color:var(--mg);animation:pulse 2.4s infinite}.sig.topwarn b{color:var(--mg)}
@keyframes pulse{50%{box-shadow:0 0 18px rgba(255,62,165,.45)}}

@keyframes glow{50%{box-shadow:0 0 16px rgba(62,240,255,.25)}}
.split{display:flex;height:22px;border-radius:4px;overflow:hidden;margin:4px 0 4px;font:600 12px ui-monospace,Menlo,monospace}.split i{font-style:normal;display:flex;align-items:center;padding:0 8px;white-space:nowrap}.split .big{background:linear-gradient(90deg,#b3207a,var(--mg));color:#fff;box-shadow:0 0 12px var(--mg)}.split .small{background:rgba(62,240,255,.18);color:var(--cy);justify-content:flex-end}
.meter{display:flex;align-items:center;gap:10px;font-size:12px;color:var(--dim);margin:4px 0 8px}
.bar2{flex:1;border-color:rgba(255,62,165,.5)}.bar2 i{display:block;height:100%;background:linear-gradient(90deg,var(--cy),var(--mg));box-shadow:0 0 12px var(--mg)}
.fabao{border:1px solid;padding:10px 12px;border-radius:4px}
.fabao.long{border-color:var(--long);box-shadow:0 0 16px -6px var(--long)}.fabao.short{border-color:var(--short);box-shadow:0 0 16px -6px var(--short)}
.fabao b{font:700 18px ui-monospace,Menlo,monospace}.fabao.long b{color:var(--long)}.fabao.short b{color:var(--short)}
.pnl{font:700 22px ui-monospace,Menlo,monospace;color:#fff;margin:2px 0}
ul{margin:6px 0;padding-left:18px}svg{max-width:100%;height:auto}
.now{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));gap:10px;margin:14px 0 8px}
.chip{background:var(--panel);border:1px solid rgba(143,136,181,.35);border-left:4px solid var(--dim);border-radius:6px;padding:10px 12px;display:flex;flex-direction:column;gap:2px;min-width:0}
.chip small{font-size:12px;color:var(--dim)}.chip b{font-size:17px;color:#fff;line-height:1.35}.chip i{font-style:normal;font-size:13px;color:var(--dim)}
.chip.up{border-left-color:var(--long)}.chip.up b{color:var(--long)}.chip.dn{border-left-color:var(--short)}.chip.dn b{color:var(--short)}
.chip.mid{border-left-color:var(--au)}.chip.ok{border-left-color:#4ade80}.chip.ok b{color:#4ade80}.chip.bad{border-left-color:#f87171}.chip.bad b{color:#f87171}.chip.warn{border-left-color:var(--au)}.chip.warn b{color:var(--au)}
.chip.sigc b{font-size:14px}.chip.sigc.long{border-left-color:var(--long)}.chip.sigc.short{border-left-color:var(--short)}
.chip a,.jump a{color:var(--cy);text-decoration:none}
.jump{display:flex;gap:6px;flex-wrap:wrap;margin:6px 0 4px;position:sticky;top:0;z-index:5;padding:8px 0;background:linear-gradient(var(--bg) 70%,transparent)}
.jump a{border:1px solid rgba(62,240,255,.35);border-radius:999px;padding:3px 12px;font-size:13px;background:rgba(18,14,34,.9)}
.sec,.extra>summary{display:flex;align-items:baseline;gap:10px;margin:26px 0 4px;font:600 19px "Noto Serif TC","Songti TC",serif;color:#fff;letter-spacing:.12em;scroll-margin-top:52px}
.sec span,.extra>summary span{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--mg);color:#fff;font:700 14px ui-monospace,Menlo,monospace;letter-spacing:0;box-shadow:0 0 10px var(--mg)}
.sec em,.extra>summary em{font:400 13px -apple-system,sans-serif;color:var(--dim);font-style:normal;letter-spacing:0}
.extra>summary{cursor:pointer;list-style:none}.extra>summary::-webkit-details-marker{display:none}.extra[open]>summary em{display:none}
#ck,#sig,#rv{scroll-margin-top:52px}
.key{margin-top:10px;padding:8px 12px;border-left:3px solid var(--au);background:rgba(255,215,106,.06)}
.tscroll{overflow-x:auto}details.more{margin-top:8px}details small{display:block;margin-top:6px}
@media(max-width:600px){.wrap{padding:14px}.title{font-size:24px}.price{font-size:30px}.now{grid-template-columns:1fr 1fr}.chip b{font-size:15px}td{font-size:13px;padding:6px 4px}}
summary{color:var(--cy);cursor:pointer;font-size:13px}
footer{margin:26px 0 10px;text-align:center;font:11px ui-monospace,Menlo,monospace;letter-spacing:.3em;color:var(--dim)}
"""
    ZP='''<div class="card wide"><h2>功法總譜<em>十三招＋十二b｜哪些在用、為什麼有些沒出現</em></h2>
<details open><summary>主修（每筆風險 2%，同時最多 2 張）：靠大段賺錢，勝率約兩三成</summary><table>
<tr><td><b>第一招 假跌破</b>（多）</td><td>週 ST 空時，15 分 K 刺破 1H／4H 的線又收回，爆量 3 倍、大單 ≥ 中位、在 7 天區間下半部 → 等 5 分 K 回踩 MA20 進場</td><td>停損 0.8%，抱到 4H ST 翻空</td></tr>
<tr><td><b>第十一招 週一破頂</b>（多）</td><td>週一（台灣 08:00 起 24 小時）收完後，第一根 1H 收盤站上週一高點，而且突破前在 4H MA60 之上</td><td>停損週一區間中間，4H ST 轉空出場。你實戰 22 筆 +11,387U。12/25 起離 48h 低點超過 6% 降為觀察招</td></tr>
<tr><td><b>第十三招 每日破頂</b>（多）</td><td>上週不是亂週（3% 波段 &lt;9 段）；台灣 08–16 點的區間，之後當天第一根 1H 收盤站上區間高，而且在 4H MA60 之上</td><td>停損區間中間，4H ST 轉空出場。12/25 起離 48h 低點超過 4.3% 標「進場偏晚」</td></tr>
</table></details>
<details open><summary>副招（每筆風險 3%，同時最多 2 張）：勝率約五成，補主修空窗</summary><table>
<tr><td><b>第六招 蓄勢破箱</b>（多）</td><td>7 天箱子（振幅 ≤10%）被 1H 收盤突破；3 天、24 小時的小箱子只在上週很安靜（≤4 段）時做</td><td>停損箱底，抱到 4H ST 翻空</td></tr>
<tr><td><b>第七招 深殺接</b>（多）</td><td>1 分 K 跌到 4 小時均線下 4.1% 以上</td><td>停損 3%；下一根 1H 收盤 ST 還是空就走。你實戰勝率 14%，要做就嚴守停損</td></tr>
<tr><td><b>第八招 急拉追</b>（多）</td><td>週 ST 多，60 分鐘內急漲 3% 以上</td><td>停損 3%、止盈 3%，最多 8 小時</td></tr>
<tr><td><b>第十招 亂週追風</b>（多）</td><td>上週 ≥9 段（亂週），1H 單根漲 2.5% 以上</td><td>停損 2%、止盈 3%，最多 48 小時</td></tr>
<tr><td><b>第十二招 多頭破勢空</b>（空）</td><td>週 ST 多，1H 收盤首次比 48 小時高點低 4%</td><td>停損 3%、止盈 9%，最多 120 小時（12/25 由 72 改）</td></tr>
<tr><td><b>第十二招b 多頭探底空</b>（空）</td><td>週 ST 多，1H 收盤首次跌進 7 天區間最底部 10%；前 24 小時有第十二招就不做</td><td>停損 3%、止盈 9%，最多 120 小時（12/25 由 72 改）</td></tr>
</table></details>
<details open><summary>時勢招（每筆風險建議 1%）：只在某些行情賺錢，沒有放進定稿的資金模擬</summary><table>
<tr><td><b>第三招 4H 反彈無力</b>（空）</td><td>4H 反彈到 MA10 收不上去；日、週都空時抱長到 4H ST 翻多</td><td>空頭反彈時用</td></tr>
<tr><td><b>第四招 S1 短打空</b>（空）</td><td>15 分 K 創 24h 新高後 3 小時沒再高、15m ST 翻空、在日 MA60 下、衝高時 OI 增、資金費率 &gt;0</td><td>停損 1%、止盈 1–2%</td></tr>
<tr><td><b>第五招 挑戰前高失敗</b>（空）</td><td>1H 碰前高收回、OI 6 小時減少</td><td>止盈 1% 勝率約 70%；換定義會掉到 57%，要小心</td></tr>
<tr><td><b>第二十二招 空頭反彈碰日 MA20</b>（空・每筆 1%）</td><td>日 ST 空，價格從下往上碰到日 MA20（快到時先通知埋伏）</td><td>停損 MA20 上 2.5%、止盈 2R、最多 96h。2021–24 +0.23R、2025–26 +0.25R；2026 年 −3R</td></tr>
<tr><td><b>第二十三招 碰日 MA60</b>（多・觀察）</td><td>價格從上往下碰到日 MA60</td><td>停損 1.5%、止盈 3R。兩期 +0.18／+0.23R，但拆開大級別後不穩，自己決定</td></tr>
<tr><td><b>第二十一招 急漲後 15m 翻空</b>（空・觀察）</td><td>近 8h 價格曾離 15m MA60 ≥3%，15m ST 翻空；停 ST 線，翻多出</td><td>2023–24 去頂 −0.23R、2025–26 +0.14R，不合格，自己決定</td></tr>
<tr><td><b>第二十招 逆勢假跌破</b>（多）</td><td>第一招條件成立，但 4H ST 空、價格離週 MA20 15% 以內（再遠就不做）</td><td>只有 10 筆：2022–23 +27R（抓到 2022/10、2023/3 大底），2025–26 −0.8R。每筆風險 1%</td></tr>
<tr><td><b>第十九招 熊市衝高破底</b>（空・觀察）</td><td>週 ST 空，24h 內創 7 天高，1H 收盤跌破前 6 根低點</td><td>2022–24 去頂 −0.23R、2025–26 +0.14R，不合格，自己決定</td></tr>
<tr><td><b>第九招 V 反彈</b>（多）</td><td>日 ST 空，48h 新低後 1H 收盤離低點首次 ≥1.5%</td><td>2023–25 每年 +1.2～+1.7R；2022、2026 虧（10–12 月瀑布盤 45 次 −31R）。連虧時先停。<b>12/25 起 4H ST 空時降為觀察招</b>（4H 空時 2022 −42R、2025 −32R、2026 −35R）</td></tr>
<tr><td><b>第十招b 亂週追空</b>（空・觀察招）</td><td>亂週、4H ST 空，1H 單根跌 2.5% 以上</td><td>停損 2%、止盈 3%。12/25 複查 2025–26 去頂 −0.03R，只通知不出手（跟第十招追多是兩招）</td></tr>
<tr><td><b>第二招 埋伏單</b>（多）</td><td>第一招被洗掉後，在更低處掛單再接一次</td><td>跟著第一招出現，停損 2%</td></tr>
<tr><td><b>第十七招 接刀散戶空</b>（空・12/25 升級）</td><td>週 MA5 下彎，散戶或大戶帳戶多空比 30 天 ≥90 百分位，1H 收盤首次跌破 24h 低點</td><td>停損 3%、止盈 6%、最多 48 小時。2022–24 去頂 −0.12R、2025–26 +0.82R；研究不合格，自己決定</td></tr></table></details>
<small><b>為什麼有些招很久沒出現：</b>每招都有大環境條件，條件不對就不會亮。例如週 ST 空的時候，第八、十二、十二b 都不會出現，但第一、三、九招才有機會出現；第一招要週 ST 空，所以多頭時沒有；第十招只在亂週；第十三招在亂週不做；第十一、十三招在 4H MA60 下面不做。整套平均每週約 3–4 次訊號，但有時一兩週都沒有，這是正常的。沒燈就不出手。</small></div>'''

    try:
        import chart_view
        _tr=json.load(open(D+'/trades.json')) if os.path.exists(D+'/trades.json') else []
        TX=chart_view.card(S,json.load(open(D+'/pos.json')) if os.path.exists(D+'/pos.json') else None,_tr,json.load(open(D+'/bt_trades.json')) if os.path.exists(D+'/bt_trades.json') else [])
    except Exception as _e:TX=f'<div class="card wide">天象圖錯誤：{html.escape(str(_e))}</div>'
    # ── 百點波段（12/26 里子：波段常約 100 點）：15m 反轉 ≥60 點才算一段；歷史 2023–26 3,222 段，各價位、前後半段都穩定
    HV=''
    try:
        _H=f15.H+[max(px,f15.live[1]) if f15.live else px];_L=f15.L+[min(px,f15.live[2]) if f15.live else px]
        piv=[];d=0;ex=_H[0];ei=0
        for q in range(1,len(_H)):
            if d>=0:
                if _H[q]>ex:ex=_H[q];ei=q
                elif _L[q]<ex-60:piv.append((ei,ex,'高'));d=-1;ex=_L[q];ei=q
            if d<0:
                if _L[q]<ex:ex=_L[q];ei=q
                elif _H[q]>ex+60:piv.append((ei,ex,'低'));d=1;ex=_H[q];ei=q
        if piv:
            pi,pv,pk=piv[-1];sg=1 if pk=='低' else -1;run=abs(ex-pv)
            TBL={60:{80:73,100:51,120:37,150:22,200:10,300:2},80:{100:71,120:50,150:31,200:14,300:3},100:{120:71,150:43,200:20,300:4},120:{150:61,200:28,300:6},150:{200:46,300:10}}
            base=max([k for k in TBL if k<=run] or [60])
            tg_=''.join(f"<li>{'+' if sg>0 else '−'}{k} 點 → <b>{pv+sg*k:.1f}</b>：{v}%</li>" for k,v in TBL[base].items() if k>run)
            _tw=dt.datetime.utcfromtimestamp(f15.T[min(pi,len(f15.T)-1)]/1000+8*3600).strftime('%m/%d %H:%M')
            HV=(f'<div class="card"><h2>百點波段<em>參考目標，不是進場訊號</em></h2>'
                f'<div>這一段從 {_tw} 的波段{pk}點 <b>{pv:.1f}</b> 起{"漲" if sg>0 else "跌"}，目前最遠走到 {ex:.1f}（{run:.0f} 點）。'
                f'從那裡反向 {"跌" if sg>0 else "漲"}超過 60 點（{ex-sg*60:.1f}）這段就算結束。</div>'
                f'<div class=sub>歷史上已經走了 {base} 點以上的波段，最後能走到：</div><ul>{tg_}</ul>'
                f'<div class=sub>反過來：如果 {ex:.1f} 就是這一段的{"高" if sg>0 else "低"}點，等價格{"跌" if sg>0 else "漲"}到 {ex-sg*60:.1f}（反轉 60 點）才算新的一段成立，那段的參考目標是 {ex-sg*100:.1f}（±100 點，約 51%）、{ex-sg*150:.1f}（±150 點，約 22%）。</div>'
                '<small>15m、反轉 ≥60 點才算一段。2023–26 共 3,222 段，價格 1,300～5,000 各價位中位數都約 100 點；跌深殺深約 1 成超過 200 點。'
                '中位數其實是「門檻 60 點的 1.7 倍」，不是 100 這個數字特別。</small></div>')
    except Exception as _e:HV=f'<div class="card">百點波段錯誤：{html.escape(str(_e))}</div>'
    # ── 護體：強平機率（12/26 里子）
    try:
        import liq_view;LQ=liq_view.card(h1,d1,px)
    except Exception as _e:LQ=f'<div class="card wide">強平機率錯誤：{html.escape(str(_e))}</div>'
    try:
        import check_view;_b=json.load(open(D+'/bal.json'))['bal'] if os.path.exists(D+'/bal.json') else None
        CK=check_view.card({_b2:K(_b2) for _b2 in ('4H','1H','15m')},json.load(open(D+'/trades.json')) if os.path.exists(D+'/trades.json') else [],_b,px)
    except Exception as _e:CK=f'<div class="card wide">開倉前檢查錯誤：{html.escape(str(_e))}</div>'
    # ── 今日交易體檢（12/25 里子：「你幫我檢查呀」）：OKX 平倉紀錄逐筆對照硬規則
    RV=''
    try:
        _tr2=json.load(open(D+'/trades.json')) if os.path.exists(D+'/trades.json') else []
        _tw=lambda x:dt.datetime.utcfromtimestamp(x+8*3600)
        _today=_tw(time.time()).date()
        _days=sorted({_tw(x['close']).date() for x in _tr2})
        _day=_today if _today in _days else (_days[-1] if _days else None)
        if _day:
            _d=sorted([x for x in _tr2 if _tw(x['close']).date()==_day],key=lambda x:x['close'])
            _eq=json.load(open(D+'/bal.json'))['bal'] if os.path.exists(D+'/bal.json') else None
            _after=[x for x in _tr2 if _tw(x['close']).date()>_day]
            _eqe=(_eq-sum(x['pnl'] for x in _after)) if _eq is not None else None   # 當天收盤時權益（往回推，沒算出入金）
            _eqs=(_eqe-sum(x['pnl'] for x in _d)) if _eqe is not None else None
            rows='';cur=_eqs;streak=0;brk={'倍數＞30':0,'虧超過本金10%':0,'21–24 點開倉':0,'超過第5筆':0,'連輸2筆後還開':0,'強平比預測振幅近':0}
            for n_,x in enumerate(_d,1):
                f=[]
                if x['lev']>30:f.append('倍數＞30');brk['倍數＞30']+=1
                if cur and x['pnl']<-0.1*cur:f.append(f'虧本金 {100*-x["pnl"]/cur:.0f}%');brk['虧超過本金10%']+=1
                if _tw(x['open']).hour>=21:f.append('21–24 點開倉');brk['21–24 點開倉']+=1
                if n_>5:f.append('超過第5筆');brk['超過第5筆']+=1
                if streak>=2:f.append('連輸2筆後還開');brk['連輸2筆後還開']+=1
                try:
                    _p4=liq_view.pred4_at(h1,d1,int(x['open']*1000))
                    if _p4 and _p4>=0.9/float(x['lev']):f.append(f'危險：強平距離 {90/float(x["lev"]):.1f}% ＜ 預測 4h 振幅 {_p4*100:.1f}%');brk['強平比預測振幅近']+=1
                except Exception:pass
                pct=f'{100*x["pnl"]/cur:+.0f}%' if cur else '—'
                rows+=(f'<tr><td>{n_}</td><td>{_tw(x["open"]).strftime("%H:%M")}→{_tw(x["close"]).strftime("%H:%M")}</td><td>{"多" if x["side"]=="long" else "空"}</td>'
                       f'<td>{x.get("sz") or "—"}</td><td>{x["lev"]}x</td><td>{x["openPx"]:.2f}→{x["closePx"]:.2f}</td>'
                       f'<td style="color:{"#4ade80" if x["pnl"]>=0 else "#f87171"}">{x["pnl"]:+.2f}U（{pct}）</td><td style="color:#fbbf24">{"、".join(f) or "✓"}</td></tr>')
                cur=(cur+x['pnl']) if cur is not None else None
                streak=streak+1 if x['pnl']<0 else 0
            tot=sum(x['pnl'] for x in _d);w=sum(1 for x in _d if x['pnl']>0)
            sm='、'.join(f'{k} {v} 次' for k,v in brk.items() if v) or '全部守住'
            RV=(f'<div class="card wide"><h3>今日交易體檢｜{_day.strftime("%m/%d")}（台灣時間）</h3>'
                f'<div>{len(_d)} 筆，贏 {w} 輸 {len(_d)-w}，合計 {tot:+.2f}U'+(f'，權益 {_eqs:.1f} → {_eqe:.1f}U（往回推算，沒扣出入金）' if _eqs is not None else '')+'</div>'
                f'<div style="color:#fbbf24">破規則：{sm}</div>'
                '<table><tr><th>#</th><th>開→平</th><th>方向</th><th>顆數</th><th>倍數</th><th>開→平價</th><th>盈虧（佔當時本金）</th><th>規則</th></tr>'+rows+'</table>'
                '<small>規則：最多 30 倍、每筆虧損 ≤ 本金 10%、21–24 點不開倉、每天最多 5 筆、連輸 2 筆就停。危險＝開倉時強平距離（約 0.9÷倍數）比「護體」預測的 4 小時振幅還近：你過去 79% 的單是這樣開的，合計 −20,210U；其餘 +841U。</small></div>')
    except Exception as _e:RV=f'<div class="card wide">交易體檢錯誤：{html.escape(str(_e))}</div>'
    try:
        LST=(f"<div class=sub><b>帳戶多空比 30 天百分位</b>（{LSP['src']}）：散戶 {100*LSP['r']:.0f}%、大戶 {100*LSP['t']:.0f}%。"+("90% 以上＝多單擠，跌破 24h 低點時第十七招會觸發。" if max(LSP['r'],LSP['t'])>=0.9 else ("10% 以下＝空單擠：回測週 ST 空時，散戶比在中位以下去追空跌破，每筆 −0.36R、勝率 24%，不要追空。" if max(LSP['r'],LSP['t'])<=0.1 else "不擠。"))+"</div>") if LSP and LSP['r'] is not None and LSP['t'] is not None else "<div class=sub>帳戶多空比：累積中（需要約 200 小時資料）</div>"
    except Exception:LST=''
    try:
        _st={'4H':h4.SD[-1],'1H':h1.SD[-1],'15m':f15.SD[-1]};_al=1 if all(v>0 for v in _st.values()) else (-1 if all(v<0 for v in _st.values()) else 0)
        _c1=('<div class="chip '+('up' if _al>0 else 'dn' if _al<0 else 'mid')+'"><small>三個 ST 方向</small><b>'+'・'.join(f'{t} {"多" if v>0 else "空"}' for t,v in _st.items())+'</b><i>'+('同向，只考慮做'+('多' if _al>0 else '空') if _al else '不同向，研究上沒優勢')+'</i></div>')
        _nx=CK.count('✗');_c2=f'<div class="chip {"ok" if _nx==0 else "bad"}"><small>開倉前檢查</small><b>{"全部通過" if _nx==0 else f"{_nx} 項沒過"}</b><i><a href="#ck">看哪幾項 ↓</a></i></div>'
        _EN={'FOMC':'FOMC 利率決議','CPI':'CPI','NFP':'非農'};_now=time.time()*1000
        _ev=min((e for e in json.load(open(D+'/liqprob3.json'))['events'] if e[1]>_now),key=lambda e:e[1],default=None)
        if _ev:
            _hh=(_ev[1]-_now)/3.6e6;_et=dt.datetime.utcfromtimestamp(_ev[1]/1000+8*3600)
            _c3=f'<div class="chip {"bad" if _hh<=4 else "warn" if _hh<=24 else ""}"><small>下一個大事件</small><b>{_EN.get(_ev[0],_ev[0])} {_et.strftime("%m/%d %H:%M")}</b><i>還有 {_hh:.0f} 小時'+('，公布前後別開新單' if _hh<=24 else '')+'</i></div>'
        else:_c3=''
        if posd:_c4=f'<div class="chip {"up" if sg>0 else "dn"}"><small>持倉</small><b>{"多" if sg>0 else "空"} {posd["entry"]:.2f}</b><i>{pp:+.2f}%（{pu:+.0f}U）</i></div>'
        else:_c4='<div class="chip"><small>持倉</small><b>無</b><i>開單後跑 pos.py 登記</i></div>'
        _l0=S['log'][0] if S['log'] else None
        _c5=(f'<div class="chip sigc {_l0["kind"]}"><small>最新訊號 {_l0["t"][-5:]}</small><b>{E(_l0["title"])}</b><i><a href="#sig">看全部 ↓</a></i></div>') if _l0 else ''
        SUMM=f'<div class=now>{_c1}{_c2}{_c3}{_c4}{_c5}</div>'
    except Exception as _e:SUMM=f'<div class=sub>摘要錯誤：{html.escape(str(_e))}</div>'
    LQ=LQ.replace('<h2>護體<em>現在各槓桿的強平機率','<h2>爆倉風險<em>各槓桿被強平的機率｜護體')
    TX=TX.replace('<h2>天象<em>','<h2>K 線圖<em>天象｜')
    RV=RV.replace('<div class="card wide"><h3>今日交易體檢｜','<div class="card wide" id="rv"><h2>今日交易體檢<em>').replace('（台灣時間）</h3>','（台灣時間）</em></h2>',1)
    RV=RV or '<div class="card wide"><div class=sub>今天還沒有平倉紀錄。平倉後跑 pos.py 或同步交易，這裡會自動對答案。</div></div>'
    CK=CK.replace('<div class="card wide"><h2>開倉前檢查','<div class="card wide" id="ck"><h2>開倉前檢查',1)
    page=f"""<!DOCTYPE html><html lang="zh-Hant"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="300"><link rel="apple-touch-icon" href="icon-180.png"><link rel="manifest" href="manifest.webmanifest"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="天機閣"><meta name="apple-mobile-web-app-status-bar-style" content="black-translucent"><meta name="theme-color" content="#0b0f17"><title>天機閣．以太幣</title>
<style>{CSS}</style><div class=wrap>
<header><div class=title>天機閣<small>ETH ／ 以太幣 ／ 訊號看板</small></div><div class=price>{px:.2f}<small>{now.strftime('%m/%d %H:%M')} 更新｜每 5 分鐘一次</small></div></header>
{xiu}
{SUMM}
<nav class=jump><a href="#s1">開單前</a><a href="#sig">訊號</a><a href="#s3">盤勢</a><a href="#s4">今日體檢</a><a href="#s5">更多資料</a></nav>
<div class=sec id=s1><span>1</span>開單前看這裡<em>檢查、爆倉風險、你的持倉</em></div>
<div class=grid>
{CK}
{LQ}
<div class=card><h2>你的持倉<em>本命法器</em></h2>{fa}<h2 style="margin-top:16px">追蹤中的招式<em>運功中</em></h2><ul>{act}</ul><details><summary>觀察中（還沒觸發）</summary><ul>{watch}</ul></details></div>
<div class=card id=sig><h2>最新訊號<em>招式｜觸發會傳 Telegram／Mac</em></h2>{logs}</div>
</div>
<div class=sec id=s3><span>2</span>盤勢<em>大中小級別、K 線、壓力支撐</em></div>
<div class=grid>
<div class="card wide"><h2>盤勢總覽<em>天機</em></h2>{pan}<div class=key><b>短中長怎麼做：</b>{E(hz)}</div></div>
{TX}
<div class=card><h2>壓力與支撐<em>陣法禁制｜ST／前高前低</em></h2>近 7 天 高 {hi7:.1f}／低 {lo7:.1f}；近 30 天 高 {hi30:.1f}／低 {lo30:.1f}<br>
上方 1H 轉折高點：{'、'.join(map(str,piv_h)) or '無'}<br>下方 1H 轉折低點：{'、'.join(map(str,piv_l)) or '無'}<br>
日 ST {'多方線' if d1.SD[-1]>0 else '空方線'} {d1.SL[-1]:.1f}；週 MA10 {w1.M[10][-1]:.1f}；日 MA60 {d1.M[60][-1]:.1f}<br>{ma60note}</div>
{HV}
</div>
<div class=sec id=s4><span>3</span>今日交易體檢<em>平倉後自動對答案</em></div>
<div class=grid>
{RV}
</div>
<details class=extra id=s5><summary><span>4</span>更多資料<em>籌碼、大單、爆倉區、波動範圍、推演、卦象、功法總譜（點開）</em></summary>
<div class=grid>
<div class=card><h2>籌碼<em>氣運</em></h2>
OI（OKX）：近 24 小時 {100*(OIV[-1]/OIV[-25]-1):+.1f}%，近 4 小時 {100*(OIV[-1]/OIV[-5]-1):+.1f}%（{OIV[-1]/1e4:.1f} 萬顆）<br>
資金費率：本期 {100*frnow:.4f}%，近 3 期平均 {100*fra:.4f}%　{'<span class=dn>很負＝空單擁擠，別空</span>' if fra<-0.00005 else ''}<br>
大戶持倉多空比 {top[-1]:.2f}（24h {dtop:+.2f}）／散戶人數多空比 {ret_[-1]:.2f}（24h {dret:+.2f}）　資料：{src}　{'<span class=dn>大戶加多＋散戶減多：假跌破別做</span>' if divg else ''}</div>
<div class=card><h2>{'主動買賣力道' if PUB else '大單'}<em>宗門大能出手｜{'OKX' if PUB else 'Binance 單筆 ≥50 顆'}</em></h2>{dn}{LST}</div>
<div class=card><h2>爆倉集中區<em>殞落之地｜OKX 近 7 天</em></h2>{'<br>'.join(f"{b:.0f} 附近 {'多單' if s=='long' else '空單'}爆 {v:.0f} 張" for (b,s),v in lq) or '還沒累積到'}</div>
<div class="card wide"><h2>各週期波動範圍<em>天衍｜常見高低點與八成區間</em></h2>{bands({'15m':f15,'1H':h1,'4H':h4,'1D':d1},px)}</div>
<div class="card wide"><h2>未來幾種走法<em>推演（參考）</em></h2>{sv1}<br><br>{sv4}</div>
<div class="card wide"><h2>各週期歷史統計<em>卦象｜2022–2026 同樣均線狀態之後</em></h2>
<small>只看均線和 ST 的話，歷史上猜方向大多跟丟銅板差不多（45–55%），所以這裡主要看「常見波動範圍」；方向請看功法訊號和籌碼（誰被套）。</small>
<div class=tscroll><table>{rows}</table></div></div>
{ZP}
</div></details>
<footer>天 機 不 可 盡 信 ． 護 體 先 於 收 功</footer></div>
</html>"""
    open(D+'/dashboard.html','w').write(page)
    print(now,'ok',px,'新訊號',len(new))
if __name__=='__main__':
    try:main()
    except Exception:open(D+'/error.log','a').write(dt.datetime.now().isoformat()+'\n'+traceback.format_exc())
