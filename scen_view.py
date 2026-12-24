# 盤勢文字＋未來走法圖（SVG）
from feat import feats
from analog_engine import scenarios,updown
SC={'往上走':'#f06a6a','先跌後漲':'#5fb3f9','橫盤震盪':'#b0b0b0','先漲後跌':'#f2a33a','往下走':'#4cc38a'}
ACC={'1H':'2025–26 實測：這裡的上漲機率說 60% 以上時，實際上漲 54%；說 40% 以下時，實際 47%。<b>1H 方向幾乎沒有預測力，不要拿來決定多空</b>，只看區間。方向請看功法訊號。','4H':'2025–26 實測：說 40% 以下時實際上漲 38%、說 60% 以上時 48%，偏空的判斷有一點參考價值，偏多的沒有。方向請看功法訊號。'}
def shape(p):
    mx,mn,e=max(p),min(p),p[-1]
    if e>0.01 and mn<-0.01:return '先跌後漲'
    if e<-0.01 and mx>0.01:return '先漲後跌'
    if e>0.01:return '往上走'
    if e<-0.01:return '往下走'
    return '橫盤震盪'
def scen(tf,f,d1,w1,px,levels):
    i=len(f.C)-1;x=feats(f,i,d1,len(d1.C)-1,w1,len(w1.C)-1)
    if x is None:return '',[]
    sc,al=updown(tf,x);c0=f.C[i];n=len(sc[0]['path']);hist=f.C[-(n*2):]
    allv=[v for v in hist]+[c0*(1+v) for s in sc for v in s['path']]+[c0*(1+al['hi']),c0*(1+al['lo'])]
    lo,hi=min(allv)*0.995,max(allv)*1.005
    Wd,Hd,pl,pr=900,300,50,260;xs=lambda k:pl+(Wd-pl-pr)*k/(len(hist)+n-1);ys=lambda v:20+(Hd-40)*(hi-v)/(hi-lo)
    g=[f'<svg viewBox="0 0 {Wd} {Hd}" width="100%" style="background:#161616;border-radius:6px">']
    used=[]
    for nm,v in sorted([x for x in levels if x[1]],key=lambda x:x[1]):
        if lo<v<hi and all(abs(ys(v)-u)>13 for u in used):
            used.append(ys(v));g.append(f'<line x1="{pl}" x2="{Wd-pr}" y1="{ys(v):.1f}" y2="{ys(v):.1f}" stroke="#444" stroke-dasharray="4 4"/><text x="{pl-4}" y="{ys(v)+4:.1f}" fill="#888" font-size="11" text-anchor="end">{v:.0f}</text><text x="{pl+4}" y="{ys(v)-3:.1f}" fill="#777" font-size="11">{nm}</text>')
    g.append(f'<rect x="{xs(len(hist)-1):.1f}" y="{ys(c0*(1+al["hi"])):.1f}" width="{xs(len(hist)+n-1)-xs(len(hist)-1):.1f}" height="{ys(c0*(1+al["lo"]))-ys(c0*(1+al["hi"])):.1f}" fill="#ffffff" opacity="0.04"/>')
    g.append('<polyline fill="none" stroke="#ddd" stroke-width="2" points="'+' '.join(f'{xs(k):.1f},{ys(v):.1f}' for k,v in enumerate(hist))+'"/>')
    txt=[];ends=[]
    # 只在歷史上真的有準度的情況才標機率（2025–26 實測：只有 4H 說 40% 以下時有參考價值）
    showp=(tf=='4H' and al['p_up']<0.40)
    LB={'往上走':'如果往上','往下走':'如果往下'}
    for q,s in enumerate(sc):
        pts=[(len(hist)-1,c0)]+[(len(hist)+k,c0*(1+v)) for k,v in enumerate(s['path'])]
        col=SC[s['name']]
        g.append(f'<polyline fill="none" stroke="{col}" stroke-width="2" points="'+' '.join(f'{xs(a):.1f},{ys(b):.1f}' for a,b in pts)+'"/>')
        ends.append([ys(pts[-1][1]),q,s,pts[-1][1]])
    ends.sort()
    for k in range(1,len(ends)):ends[k][0]=max(ends[k][0],ends[k-1][0]+30)
    for y,q,s,e in ends:
        nm=s['name'];lab=(nm+' '+format(100*s['share'],'.0f')+'%') if showp else LB.get(nm,nm)
        g.append(f'<circle cx="{xs(len(hist)+n-1):.1f}" cy="{ys(e):.1f}" r="4" fill="{SC[nm]}" stroke="#161616" stroke-width="2"/><text x="{Wd-pr+10}" y="{y+4:.1f}" fill="#ddd" font-size="13"><tspan fill="{SC[nm]}">●</tspan> {lab}　→ {e:.0f}</text><text x="{Wd-pr+24}" y="{y+19:.1f}" fill="#999" font-size="11">途中高 {c0*(1+s["hi"]):.0f}／低 {c0*(1+s["lo"]):.0f}</text>')
        txt.append(f"{lab}（結尾約 {e:.0f}，途中高 {c0*(1+s['hi']):.0f}、低 {c0*(1+s['lo']):.0f}）")
    g.append(f'<text x="{xs(len(hist)-1):.1f}" y="{Hd-6}" fill="#777" font-size="11" text-anchor="middle">現在</text></svg>')
    span='未來 24 小時（1H）' if tf=='1H' else '未來 5 天（4H）'
    dirs=(f"收在上面 {100*al['p_up']:.0f}%／下面 {100-100*al['p_up']:.0f}%" if showp else "方向：看不出來（這組特徵歷史上猜方向跟丟銅板差不多，所以不標機率）")
    head=f"<h3>{span}　{dirs}　常見區間 {c0*(1+al['lo']):.0f}～{c0*(1+al['hi']):.0f}</h3>"
    return head+''.join(g)+f'<small>白線＝已走完的 K 棒收盤；彩色線＝歷史上最像現在的 120 個時刻，按之後收在上面還是下面分成兩組，各取中位數路徑（兩組加起來 100%，不再有「橫盤」這個和稀泥的選項）；淡色框＝常見高低區間。{ACC[tf]}</small>',txt
def narrative(px,f15,h1,h4,d1,w1,OIV,fra,dret,divg,tangle):
    L=[]
    big='週、日 ST 都空' if w1.SD[-1]<0 and d1.SD[-1]<0 else ('週、日 ST 都多' if w1.SD[-1]>0 and d1.SD[-1]>0 else '週、日方向不一致')
    L.append(f"<b>大級別：</b>{big}。日 MA60 {d1.M[60][-1]:.0f}{'在上方壓著' if d1.M[60][-1]>px else '在下方'}、日 ST {'空方線' if d1.SD[-1]<0 else '多方線'} {d1.SL[-1]:.0f}、週 MA10 {w1.M[10][-1]:.0f}。")
    L.append(f"<b>中級別：</b>4H ST {'多，多方線' if h4.SD[-1]>0 else '空，空方線'} {h4.SL[-1]:.0f}；4H MA20 {h4.M[20][-1]:.0f}、MA60 {h4.M[60][-1]:.0f}。"+('4H 均線糾結，容易來回洗。' if tangle.get('4H') else ''))
    L.append(f"<b>小級別：</b>1H ST {'多' if h1.SD[-1]>0 else '空'}（{h1.SL[-1]:.0f}）、15m ST {'多' if f15.SD[-1]>0 else '空'}（{f15.SL[-1]:.0f}）。"+('15m／1H 均線糾結，短線在等方向。' if tangle.get('15m') or tangle.get('1H') else ''))
    dp=h1.C[-1]/h1.C[-5]-1;do=OIV[-1]/OIV[-5]-1
    if dp>0.003 and do>0.005:oi='近 4 小時價漲、OI 增：新多單進場推升'
    elif dp>0.003 and do<-0.005:oi='近 4 小時價漲、OI 減：空單回補（嘎空）'
    elif dp<-0.003 and do>0.005:oi='近 4 小時價跌、OI 增：新空單追進（反過來就是嘎空燃料）'
    elif dp<-0.003 and do<-0.005:oi='近 4 小時價跌、OI 減：多單停損出場'
    else:oi='近 4 小時價格和 OI 都沒什麼變化：觀望'
    L.append(f"<b>籌碼：</b>{oi}。資金費率近 3 期平均 {100*fra:.4f}%{'（空單擁擠）' if fra<-0.00005 else '（多單擁擠）' if fra>0.0003 else ''}；散戶多空比 24h {dret:+.2f}{'（散戶在退多）' if dret<-0.1 else '（散戶在追多）' if dret>0.1 else ''}。"+('大戶加多、散戶減多。' if divg else ''))
    return '<br>'.join(L)
import json,os
BC=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/band_coef.json'))
SPAN={('15m',1):'這根 15 分',('15m',4):'未來 1 小時',('1H',1):'這根 1 小時',('1H',4):'未來 4 小時',('1H',24):'未來 24 小時',
      ('4H',1):'這根 4 小時',('4H',6):'未來 1 天',('1D',1):'今天這根日 K',('1D',3):'未來 3 天',('1D',7):'未來 7 天'}
def bands(K,px):
    import datetime as _dt
    MS={'15m':900000,'1H':3600000,'4H':14400000,'1D':86400000}
    rows=''
    for key,b in BC.items():
        f=K[b['tf']];n=len(f.C)
        tr=[max(f.H[i]-f.L[i],abs(f.H[i]-f.C[i-1]),abs(f.L[i]-f.C[i-1])) for i in range(n-14,n)];atr=sum(tr)/14
        c0=f.C[-1];hi=c0+b['au']*atr;lo=c0-b['ad']*atr
        t0=f.T[-1]+MS[b['tf']];t1=t0+b['hz']*MS[b['tf']]
        when=_dt.datetime.fromtimestamp(t0/1000).strftime('%m/%d %H:%M')+'–'+_dt.datetime.fromtimestamp(t1/1000).strftime('%m/%d %H:%M')
        hi8=c0+b.get('au8',0)*atr;lo8=c0-b.get('ad8',0)*atr
        rows+=(f"<tr><td>{SPAN[(b['tf'],b['hz'])]}<br><small>{when}</small></td>"
               f"<td><b>{lo:.0f} ～ {hi:.0f}</b><br><small>高低點 ±1% 命中 {100*b['ph']:.0f}%／{100*b['pl']:.0f}%</small></td>"
               f"<td><b>{lo8:.0f} ～ {hi8:.0f}</b><br><small>整段落在裡面 {100*b.get('cov8',0):.0f}%</small></td><td>ATR {atr:.1f}</td></tr>")
    return ('<table><tr><td><b>期間</b></td><td><b>常見高低點</b>（最可能碰到的位置）</td><td><b>八成區間</b>（放停損、止盈參考）</td><td></td></tr>'+rows+'</table>'
            '<small>算法：已收盤的收盤價 ± 係數×ATR(14)，係數用 2022–24 訂、2025–26 驗證。「常見」是最可能的高低點，週期越長越不準（日 K 只有四成多）；「八成」是 80% 的時候整段都不會跑出去的範圍。數據公布日波動通常是平常 1.5 倍，容易跑出區間。</small>')
