# 護體：強平機率卡 v3（＋FOMC／CPI／非農事件）；v2（12/26 里子）。4h／24h 各自用「HAR＋星期＋時段（台灣時間）」預測振幅，
# 再查 2024–26 實際結果表：預測落在同一組時，拿單 4h／24h 碰到強平距離（≈0.9÷槓桿）的比例
import json,os,math,datetime as dt
D=os.path.dirname(os.path.abspath(__file__))
def card(h1,d1,px):
    J=json.load(open(D+'/liqprob3.json'))
    H,L,C=h1.H,h1.L,h1.C;c=C[-1]
    r24=(max(H[-24:])-min(L[-24:]))/c;r168=(max(H[-168:])-min(L[-168:]))/c
    dh=d1.H[-30:]+([d1.live[1]] if d1.live else []);dl=d1.L[-30:]+([d1.live[2]] if d1.live else [])
    r720=(max(dh)-min(dl))/c
    tr=[max(H[i]-L[i],abs(H[i]-C[i-1]),abs(L[i]-C[i-1])) for i in range(len(C)-14,len(C))];atr=sum(tr)/14/c
    tw=dt.datetime.utcfromtimestamp(h1.T[-1]/1000+3600+8*3600)   # 最後一根收盤時刻（台灣）
    x=[1,math.log(r24),math.log(r168),math.log(r720),math.log(atr)]+[1.0 if tw.weekday()==k else 0.0 for k in range(1,7)]+[1.0 if tw.hour==k else 0.0 for k in range(1,24)]
    col=lambda p:'#f87171' if p>=0.3 else ('#fbbf24' if p>=0.1 else '#4ade80')
    name=['最安靜','很安靜','安靜','偏安靜','普通','普通','偏激烈','激烈','很激烈','最激烈']
    lv=''.join(f'<th>{v} 倍</th>' for v in J['lev']);dist=''.join(f'<td>{px*0.9/v:.0f} 點</td>' for v in J['lev'])
    rows='';info=[]
    cl=h1.T[-1]+3600000;EN={'FOMC':'FOMC 利率決議','CPI':'CPI','NFP':'非農'}
    nxt=[(k,ms) for k,ms in J['events'] if ms>cl][:1]
    for hh in ('4','24'):
        M=J[hh];ev=[1.0 if any(k==kd and cl<ms<=cl+int(hh)*3600000 for k,ms in J['events']) else 0.0 for kd in ('FOMC','CPI','NFP')]
        p=math.exp(sum(a*b for a,b in zip(M['b'],x+ev)));g=sum(p>=e for e in M['edges'])
        rows+=f'<tr><td>拿 {hh} 小時</td>'+''.join(f'<td style="color:{col(q)}"><b>{q*100:.0f}%</b></td>' for q in M['tab'][g])+'</tr>'
        info.append(f'未來 {hh} 小時振幅約 <b>{p*100:.1f}%</b>（約 {px*p:.0f} 點，第 {g+1}/10 組・{name[g]}）')
    return (f'<div class="card wide"><h2>護體<em>現在各槓桿的強平機率</em></h2>'
        f'<div>{"；".join(info)}。</div>'+evline(nxt,cl,EN)+
        f'<div class=tscroll><table><tr><th></th>{lv}</tr><tr><td>離強平約</td>{dist}</tr>{rows}</table></div>'
        '<details><summary>這些數字怎麼來的</summary><small>機率＝2024–26 預測落在同一組時，價格實際往不利方向走到強平距離（約 0.9÷槓桿，含維持保證金）的比例，多空平均，假設沒有停損。'
        '預測用過去 1 天／7 天／30 天振幅＋ATR＋星期＋時段＋事件（公布前 4 小時振幅約放大：FOMC 1.6 倍、CPI 1.4 倍、非農 1.3 倍；公布那一小時是平常的 2–3 倍），2020–23 建模、2024–26 驗證：4 小時預測相關 0.60–0.65、24 小時 0.50–0.57，約 4 成落在 ±25% 內，大事件常低估（例：12/4 低估一倍）。'
        '紅色 ≥30%、黃色 ≥10%。你的硬規則：最多 30 倍。</small></details></div>')

def evline(nxt,cl,EN):
    if not nxt:return ''
    k,ms=nxt[0];hrs=(ms-cl)/3600000;tw=dt.datetime.utcfromtimestamp(ms/1000+8*3600)
    w='星期'+'一二三四五六日'[tw.weekday()]
    warn=hrs<=4
    return (f'<div style="color:{"#f87171" if warn else "#fbbf24" if hrs<=24 else "#9ca3af"}">下一個事件：{EN[k]}　{tw.strftime("%m/%d")}（{w}）{tw.strftime("%H:%M")}，還有 {hrs:.0f} 小時'
            +('。公布後 1 小時內你過去開的 30 筆勝率只有 20%。' if hrs<=24 else '')+'</div>')

def pred4_at(h1,d1,open_ms):
    """開倉當下（前一根已收盤 1H）的預測 4 小時振幅；資料不夠回傳 None"""
    J=json.load(open(D+'/liqprob3.json'));T=h1.T
    j=max((k for k in range(len(T)) if T[k]+3600000<=open_ms),default=None)
    if j is None or j<170:return None
    H,L,C=h1.H[:j+1],h1.L[:j+1],h1.C[:j+1];c=C[-1];cl=T[j]+3600000
    r24=(max(H[-24:])-min(L[-24:]))/c;r168=(max(H[-168:])-min(L[-168:]))/c
    dd=[k for k in range(len(d1.T)) if d1.T[k]+86400000<=cl][-30:]
    if len(dd)<20:return None
    tod=[k for k in range(j+1) if T[k]>=d1.T[dd[-1]]+86400000]
    r720=(max([d1.H[k] for k in dd]+[H[k] for k in tod])-min([d1.L[k] for k in dd]+[L[k] for k in tod]))/c
    tr=[max(H[i]-L[i],abs(H[i]-C[i-1]),abs(L[i]-C[i-1])) for i in range(len(C)-14,len(C))];atr=sum(tr)/14/c
    tw=dt.datetime.utcfromtimestamp(cl/1000+8*3600)
    ev=[1.0 if any(k==kd and cl<ms<=cl+4*3600000 for k,ms in J['events']) else 0.0 for kd in ('FOMC','CPI','NFP')]
    x=[1,math.log(r24),math.log(r168),math.log(r720),math.log(atr)]+[1.0 if tw.weekday()==k else 0.0 for k in range(1,7)]+[1.0 if tw.hour==k else 0.0 for k in range(1,24)]+ev
    return math.exp(sum(a*b for a,b in zip(J['4']['b'],x)))
