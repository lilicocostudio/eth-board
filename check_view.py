# 開倉前檢查（12/26 里子）：研究結論＝她的進場點＋三 ST 同向＋停損 2%＋2R＋虧完等 12h → 兩段 ×1.50／×1.62
import datetime as dt,time
def card(k,trades,bal,px):
    st={tf:k[tf].SD[-1] for tf in ('4H','1H','15m')}
    al=1 if all(v>0 for v in st.values()) else (-1 if all(v<0 for v in st.values()) else 0)
    tw=lambda x:dt.datetime.utcfromtimestamp(x+8*3600);now=time.time()
    tr=sorted(trades or [],key=lambda x:x['close']);today=[x for x in tr if tw(x['close']).date()==tw(now).date()]
    loss=[x for x in tr if x['pnl']<0];wait=(loss[-1]['close']+12*3600-now)/3600 if loss else -1
    streak=0
    for x in reversed(today):
        if x['pnl']<0:streak+=1
        else:break
    h=tw(now).hour
    ok=lambda b:'<b style="color:#4ade80">✓</b>' if b else '<b style="color:#f87171">✗</b>'
    rows=[(al!=0,'三個 ST（4H／1H／15m）同向',' '.join(f'{tf} {"多" if v>0 else "空"}' for tf,v in st.items())+('　→ 只考慮做'+('多' if al>0 else '空') if al else '　→ 不同向，研究上沒有優勢')),
          (wait<=0,'上次虧損後滿 12 小時',f'還要 {wait:.1f} 小時' if wait>0 else '已滿'),
          (len(today)<5,'今天不到 5 筆',f'今天已 {len(today)} 筆'),
          (streak<2,'沒有連輸 2 筆',f'目前連輸 {streak} 筆'),
          (not 21<=h<=23,'不在 21–24 點',f'現在 {h} 點')]
    allok=all(r[0] for r in rows)
    sl=f'做多停損 {px*0.98:.1f}、目標 {px*1.04:.1f}；做空停損 {px*1.02:.1f}、目標 {px*0.96:.1f}'
    sz=f'停損 2% 時，每筆虧本金 10% → 最多等效 5 倍'+(f'（本金 {bal:.0f}U → 部位約 {bal*5:.0f}U、約 {bal*5/px:.2f} 顆）' if bal else '')+'；用 30 倍也只能放本金的 1/6 當保證金'
    return (f'<div class="card wide"><h2>開倉前檢查<em>{"全部通過" if allok else "還有沒過的"}</em></h2>'
        '<table>'+''.join(f'<tr><td>{ok(a)}</td><td>{b}</td><td>{c}</td></tr>' for a,b,c in rows)+'</table>'
        f'<div>{sl}</div><div>{sz}</div>'
        '<details><summary>為什麼是這幾條</summary><small>依據：你 2,402 筆真實進場點重算（一次一筆、每筆風險 5%）：只取三 ST 同向＋停損 2%＋2R＋最多 24h＋虧完等 12h → 前半 ×1.50、後半 ×1.62；你實際的 0.4% 停損＋馬上再開 → 歸零。參數由同一份資料挑出、60 筆，持續用新單驗證。</small></details></div>')
