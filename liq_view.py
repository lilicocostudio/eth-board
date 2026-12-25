# 護體：強平機率卡 v2（12/26 里子）。4h／24h 各自用「HAR＋星期＋時段（台灣時間）」預測振幅，
# 再查 2024–26 實際結果表：預測落在同一組時，拿單 4h／24h 碰到強平距離（≈0.9÷槓桿）的比例
import json,os,math,datetime as dt
D=os.path.dirname(os.path.abspath(__file__))
def card(h1,d1,px):
    J=json.load(open(D+'/liqprob2.json'))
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
    for hh in ('4','24'):
        M=J[hh];p=math.exp(sum(a*b for a,b in zip(M['b'],x)));g=sum(p>=e for e in M['edges'])
        rows+=f'<tr><td>拿 {hh} 小時</td>'+''.join(f'<td style="color:{col(q)}"><b>{q*100:.0f}%</b></td>' for q in M['tab'][g])+'</tr>'
        info.append(f'未來 {hh} 小時振幅約 <b>{p*100:.1f}%</b>（約 {px*p:.0f} 點，第 {g+1}/10 組・{name[g]}）')
    return (f'<div class="card wide"><h2>護體<em>現在各槓桿的強平機率</em></h2>'
        f'<div>{"；".join(info)}。</div>'
        f'<table><tr><th></th>{lv}</tr><tr><td>離強平約</td>{dist}</tr>{rows}</table>'
        '<small>機率＝2024–26 預測落在同一組時，價格實際往不利方向走到強平距離（約 0.9÷槓桿，含維持保證金）的比例，多空平均，假設沒有停損。'
        '預測用過去 1 天／7 天／30 天振幅＋ATR＋星期＋時段，2020–23 建模、2024–26 驗證：4 小時預測相關 0.60–0.65、24 小時 0.50–0.57，約 4 成落在 ±25% 內，大事件常低估（例：12/4 低估一倍）。'
        '紅色 ≥30%、黃色 ≥10%。你的硬規則：最多 30 倍。</small></div>')
