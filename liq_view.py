# 護體：強平機率卡（12/26 里子）。HAR 預測未來 48h 振幅 → 查 2024–26 實際結果表：拿單 4h／24h 碰到強平距離（≈0.9÷槓桿）的機率
import json,os,math
D=os.path.dirname(os.path.abspath(__file__))
def card(h1,d1,px):
    J=json.load(open(D+'/liqprob.json'));b=J['b']
    H,L,C=h1.H,h1.L,h1.C;c=C[-1]
    r24=(max(H[-24:])-min(L[-24:]))/c;r168=(max(H[-168:])-min(L[-168:]))/c
    dh=d1.H[-30:]+([d1.live[1]] if d1.live else []);dl=d1.L[-30:]+([d1.live[2]] if d1.live else [])
    r720=(max(dh)-min(dl))/c
    tr=[max(H[i]-L[i],abs(H[i]-C[i-1]),abs(L[i]-C[i-1])) for i in range(len(C)-14,len(C))];atr=sum(tr)/14/c
    pred=math.exp(b[0]+b[1]*math.log(r24)+b[2]*math.log(r168)+b[3]*math.log(r720)+b[4]*math.log(atr))
    g=sum(pred>=e for e in J['edges'])
    col=lambda p:'#f87171' if p>=0.3 else ('#fbbf24' if p>=0.1 else '#4ade80')
    def row(hh):return ''.join(f'<td style="color:{col(p)}"><b>{p*100:.0f}%</b></td>' for p in J['tab'][hh][g])
    lv=''.join(f'<th>{x} 倍</th>' for x in J['lev'])
    dist=''.join(f'<td>{px*0.9/x:.0f} 點</td>' for x in J['lev'])
    calm=['最安靜','很安靜','安靜','偏安靜','普通','普通','偏激烈','激烈','很激烈','最激烈'][g]
    return (f'<div class="card wide"><h2>護體<em>現在各槓桿的強平機率</em></h2>'
        f'<div>預測未來 48 小時振幅約 <b>{pred*100:.1f}%</b>（約 {px*pred:.0f} 點），在 2024–26 屬於第 {g+1}/10 組（{calm}）。</div>'
        f'<table><tr><th></th>{lv}</tr><tr><td>離強平約</td>{dist}</tr><tr><td>拿 4 小時碰到強平</td>{row("4")}</tr><tr><td>拿 24 小時碰到強平</td>{row("24")}</tr></table>'
        '<small>機率＝2024–26 預測落在同一組時，實際價格往不利方向走到強平距離（約 0.9÷槓桿，含維持保證金）的比例，多空平均，假設沒有停損。'
        '預測本身只中等準：落在 ±25% 內約 4 成、±50% 內約 75%，大事件常低估（例：12/4 預測 10.9%，實際 23.7%）。紅色 ≥30%、黃色 ≥10%。你的硬規則：最多 30 倍。</small></div>')
