# 天象圖：K 線（瀏覽器直接向 OKX 抓即時資料）＋ MA／ST 開關 ＋ 過去進出場點、功法訊號、目前持倉線
import json,datetime as dt
def _sig_points(S):
    out=[];y=dt.datetime.now().year
    for x in S.get('log',[]):
        if x.get('kind') not in('long','short'):continue
        try:t=dt.datetime.strptime(f"{y}/{x['t']}",'%Y/%m/%d %H:%M')
        except Exception:continue
        if t>dt.datetime.now()+dt.timedelta(days=1):t=t.replace(year=y-1)
        out.append(dict(t=int(t.timestamp()),side=x['kind'],title=x.get('title','')[:40]))
    seen={(o['t']//60,o['title']) for o in out}
    for o in S.get('sighist',[]):
        if (o['t']//60,o['title']) not in seen:out.append(o)
    return out
def card(S,pos,trades,bt=None):
    data=dict(sig=_sig_points(S),trades=trades or [],pos=pos or None,bt=bt or [])
    js=json.dumps(data,ensure_ascii=False).replace('</','<\\/')
    return CARD.replace('__DATA__',js).replace('__VER__',dt.datetime.now().strftime('%m/%d %H:%M'))
CARD=r'''<div class="card wide" id="tx"><h2>天象<em>K 線｜即時（OKX）｜紅漲綠跌｜版本 __VER__</em></h2>
<div class=txbar>
 <span id=txtf></span>
 <span class=txsep></span>
 <label><input type=checkbox id=txma checked> MA</label>
 <label><input type=checkbox id=txst checked> ST</label>
 <label><input type=checkbox id=txvol checked> 成交量</label> <label><input type=checkbox id=txmacd checked> MACD</label> <label><input type=checkbox id=txtr> 過去實單</label>
 <label><input type=checkbox id=txsg checked> 功法訊號</label>
 <label><input type=checkbox id=txbt> 回測</label>
 <select id=txsel style="min-height:34px;max-width:260px;background:#0b0f17;color:#cfe;border:1px solid rgba(62,240,255,.25);border-radius:3px"></select>
 <button id=txnow style="display:none">回到現在</button>
 <span id=txinfo class=txinfo></span>
</div>
<div id=txc style="height:600px;position:relative"></div>
<div class=sub id=txleg>MA5 <i style="color:#f5d76e">━</i> MA10 <i style="color:#ff6fb5">━</i> MA20 <i style="color:#5fb3f9">━</i> MA60 <i style="color:#f2a33a">━</i>　MACD(12,26,9) <i style="color:#e6e1ff">━</i>快線 <i style="color:#f5d76e">━</i>慢線、柱紅正綠負（深色＝變長、淺色＝縮短）　ST(14,3) <i style="color:#f06a6a">━</i>多 <i style="color:#4cc38a">━</i>空　▲▼ 你的實單進場、●出場（數字＝盈虧 U）　回測：<i style="color:#7fd6ff">■</i>主修 <i style="color:#c9a0ff">■</i>副招 <i style="color:#f2a33a">■</i>第十七招 <i style="color:#ff9ad5">■</i>第十八招 <i style="color:#b8e986">■</i>第九招 進場，◆出場（數字＝賺幾 R）。從右邊選單挑一筆會跳過去；往左拖會自動載入更早的 K 線</div>
</div>
<style>
.txbar{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;margin:0 0 8px}
.txbar button{min-height:34px;min-width:42px;padding:4px 10px;background:transparent;color:var(--dim,#9aa);border:1px solid rgba(62,240,255,.25);border-radius:3px;font:13px inherit;cursor:pointer}
.txbar button.on{color:#0b0f17;background:#3ef0ff;border-color:#3ef0ff}
.txbar label{font-size:13px;display:flex;gap:4px;align-items:center;cursor:pointer}
.txsep{width:1px;height:22px;background:rgba(62,240,255,.25)}
.txinfo{margin-left:auto;font-size:12px;opacity:.75}
</style>
<script>
{
const TXD=__DATA__;
const TFS=[['1m','1分'],['5m','5分'],['15m','15分'],['1H','1時'],['4H','4時'],['1D','1日'],['1W','1週'],['1M','1月']];
const SEC={'1m':60,'5m':300,'15m':900,'1H':3600,'4H':14400,'1D':86400,'1W':604800,'1M':2592000};
const TZ=8*3600;   // 圖上時間用台灣時間
let tf='1H';try{tf=localStorage.getItem('tx_tf')||'1H'}catch(e){}
const box=document.getElementById('txtf');
box.innerHTML=TFS.map(([k,l])=>`<button data-tf="${k}">${l}</button>`).join('');
function load(src,cb){const s=document.createElement('script');s.src=src;s.onload=cb;s.onerror=()=>{document.getElementById('txinfo').textContent='圖表程式載入失敗'};document.head.appendChild(s)}
load('https://unpkg.com/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js',init);
function ma(c,n){const o=[];let s=0;for(let i=0;i<c.length;i++){s+=c[i].close;if(i>=n)s-=c[i-n].close;if(i>=n-1)o.push({time:c[i].time,value:s/n})}return o}
function st(c,p=14,m=3){const n=c.length,tr=[c[0].high-c[0].low];for(let i=1;i<n;i++)tr.push(Math.max(c[i].high-c[i].low,Math.abs(c[i].high-c[i-1].close),Math.abs(c[i].low-c[i-1].close)));
 const atr=Array(n).fill(null);if(n<p)return[];atr[p-1]=tr.slice(0,p).reduce((a,b)=>a+b,0)/p;for(let i=p;i<n;i++)atr[i]=(atr[i-1]*(p-1)+tr[i])/p;
 let up=null,dn=null,d=1;const o=[];
 for(let i=p-1;i<n;i++){const hl=(c[i].high+c[i].low)/2,bu=hl+m*atr[i],bl=hl-m*atr[i];if(up===null){up=bu;dn=bl;continue}
  up=(bu<up||c[i-1].close>up)?bu:up;dn=(bl>dn||c[i-1].close<dn)?bl:dn;
  if(d===1&&c[i].close<dn)d=-1;else if(d===-1&&c[i].close>up)d=1;
  o.push({time:c[i].time,value:d===1?dn:up,color:d===1?'#f06a6a':'#4cc38a'})}
 return o}
let chart,cs,vs,mas=[],stS,mh,md,me,lines=[],timer,busy=false;
async function fetchK(tf,n=600,endMs=0){let out=[],after=endMs?String(endMs):'';
 while(out.length<n){const u=`https://www.okx.com/api/v5/market/${after?'history-candles':'candles'}?instId=ETH-USDT-SWAP&bar=${tf}&limit=${after?100:300}${after?'&after='+after:''}`;
  const r=await fetch(u);const j=await r.json();if(!j.data||!j.data.length)break;out=out.concat(j.data);after=j.data[j.data.length-1][0];if(j.data.length<100)break}
 return out.reverse().map(x=>({time:Math.floor(+x[0]/1000)+TZ,open:+x[1],high:+x[2],low:+x[3],close:+x[4],vol:+x[6]}))}
function snap(t,c){const s=SEC[tf];let lo=0,hi=c.length-1;if(!c.length||t<c[0].time-s||t>c[hi].time+s)return null;
 while(lo<hi){const m=(lo+hi+1)>>1;if(c[m].time<=t)lo=m;else hi=m-1}return c[lo].time}
function markers(c){const M=[];
 if(document.getElementById('txtr').checked)for(const x of TXD.trades){
  const lg=x.side==='long';const a=snap(x.open+TZ,c);if(a)M.push({time:a,position:lg?'belowBar':'aboveBar',color:lg?'#f06a6a':'#4cc38a',shape:lg?'arrowUp':'arrowDown',text:`${lg?'多':'空'} ${(+x.openPx).toFixed(1)}${x.lev?' '+x.lev+'x':''}`});
  if(x.close){const b=snap(x.close+TZ,c);if(b)M.push({time:b,position:lg?'aboveBar':'belowBar',color:x.pnl>=0?'#f5d76e':'#b0b0b0',shape:'circle',text:`出 ${(+x.closePx).toFixed(1)} ${x.pnl>=0?'+':''}${Math.round(x.pnl)}U`})}}
 if(document.getElementById('txsg').checked)for(const x of TXD.sig){const a=snap(x.t+TZ,c);if(a)M.push({time:a,position:x.side==='long'?'belowBar':'aboveBar',color:'#c9a0ff',shape:'square',text:x.title.replace(/【[^】]*】/,'').slice(0,10)})}
 if(document.getElementById('txbt').checked)for(const x of TXD.bt){const lg=x.s==='long',col=x.g==='主修'?'#7fd6ff':x.g==='時勢'?(x.n==='第十八招'?'#ff9ad5':x.n==='第九招'?'#b8e986':'#f2a33a'):'#c9a0ff';
  const a=snap(x.o+TZ,c);if(a)M.push({time:a,position:lg?'belowBar':'aboveBar',color:col,shape:lg?'arrowUp':'arrowDown',text:x.n.replace('第','').replace('招','')+(lg?'多':'空')});
  const b=snap(x.c+TZ,c);if(b)M.push({time:b,position:lg?'aboveBar':'belowBar',color:x.R>=0?'#f5d76e':'#8a8a8a',shape:'circle',text:(x.R>=0?'+':'')+x.R.toFixed(1)+'R'})}
 return M.sort((a,b)=>a.time-b.time)}
let C=[],live=true;
function ema(a,n){const k=2/(n+1),o=[];let e=a[0];for(let i=0;i<a.length;i++){e=i?a[i]*k+e*(1-k):a[0];o.push(e)}return o}
function macd(c){if(c.length<35)return{d:[],e:[],h:[]};const cl=c.map(x=>x.close),f=ema(cl,12),s=ema(cl,26),dif=cl.map((_,i)=>f[i]-s[i]),dea=ema(dif,9),o={d:[],e:[],h:[]};
 for(let i=33;i<c.length;i++){const t=c[i].time,h=dif[i]-dea[i],hp=dif[i-1]-dea[i-1],grow=Math.abs(h)>=Math.abs(hp);
  o.d.push({time:t,value:dif[i]});o.e.push({time:t,value:dea[i]});
  o.h.push({time:t,value:h,color:h>=0?(grow?'rgba(240,106,106,.95)':'rgba(240,106,106,.45)'):(grow?'rgba(76,195,138,.95)':'rgba(76,195,138,.45)')})}return o}
function layout(){const on=document.getElementById('txmacd').checked;
 chart.priceScale('right').applyOptions({scaleMargins:on?{top:.04,bottom:.36}:{top:.08,bottom:.2}});
 chart.priceScale('vol').applyOptions({scaleMargins:on?{top:.6,bottom:.28}:{top:.82,bottom:0}});
 chart.priceScale('macd').applyOptions({visible:false,scaleMargins:{top:.76,bottom:.02}})}
function drawMacd(){if(!mh)return;const on=document.getElementById('txmacd').checked,m=on?macd(C):{d:[],e:[],h:[]};mh.setData(m.h);md.setData(m.d);me.setData(m.e);layout()}
const vb=k=>({time:k.time,value:k.vol,color:k.close>=k.open?'rgba(240,106,106,.45)':'rgba(76,195,138,.45)'});
function draw(){if(!cs)return;cs.setData(C);vs.setData(document.getElementById('txvol').checked?C.map(vb):[]);
 const on=document.getElementById('txma').checked;[5,10,20,60].forEach((n,i)=>mas[i].setData(on?ma(C,n):[]));
 stS.setData(document.getElementById('txst').checked?st(C):[]);drawMacd();
 cs.setMarkers(markers(C));
 lines.forEach(l=>cs.removePriceLine(l));lines=[];
 const p=TXD.pos;if(p){
  lines.push(cs.createPriceLine({price:+p.entry,color:'#3ef0ff',lineWidth:1,lineStyle:2,title:`持倉 ${p.side==='long'?'多':'空'} ${(+p.entry).toFixed(2)}`}));
  if(p.stop)lines.push(cs.createPriceLine({price:+p.stop,color:'#4cc38a',lineWidth:1,lineStyle:2,title:'停損'}));
  if(p.tp)lines.push(cs.createPriceLine({price:+p.tp,color:'#f06a6a',lineWidth:1,lineStyle:2,title:'止盈'}))}}
async function setTf(k){if(busy)return;busy=true;tf=k;try{localStorage.setItem('tx_tf',k)}catch(e){}
 box.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.tf===k));
 document.getElementById('txinfo').textContent='載入中…';
 try{C=await fetchK(k);live=true;document.getElementById('txnow').style.display='none';draw();chart.timeScale().scrollToRealTime();document.getElementById('txinfo').textContent=`${C.length} 根｜即時更新`}
 catch(e){document.getElementById('txinfo').textContent='抓不到 OKX 資料'}
 busy=false}
async function tick(){if(busy||!C.length||!live)return;try{const r=await fetch(`https://www.okx.com/api/v5/market/candles?instId=ETH-USDT-SWAP&bar=${tf}&limit=3`);const j=await r.json();
 for(const x of j.data.reverse()){const k={time:Math.floor(+x[0]/1000)+TZ,open:+x[1],high:+x[2],low:+x[3],close:+x[4],vol:+x[6]};const L=C[C.length-1];
  if(k.time===L.time)C[C.length-1]=k;else if(k.time>L.time)C.push(k)}
 cs.update(C[C.length-1]);if(document.getElementById('txvol').checked)vs.update(vb(C[C.length-1]));if(document.getElementById('txma').checked)[5,10,20,60].forEach((n,i)=>{const m=ma(C.slice(-n),n);if(m.length)mas[i].update(m[m.length-1])});if(document.getElementById('txmacd').checked){const m=macd(C.slice(-300));if(m.h.length){mh.update(m.h[m.h.length-1]);md.update(m.d[m.d.length-1]);me.update(m.e[m.e.length-1])}}}catch(e){}}
function init(){const el=document.getElementById('txc');
 chart=LightweightCharts.createChart(el,{autoSize:true,layout:{background:{color:'transparent'},textColor:'#9fb3c8'},grid:{vertLines:{color:'rgba(62,240,255,.06)'},horzLines:{color:'rgba(62,240,255,.06)'}},
  rightPriceScale:{borderColor:'rgba(62,240,255,.25)'},timeScale:{borderColor:'rgba(62,240,255,.25)',timeVisible:true,secondsVisible:false},crosshair:{mode:0},localization:{locale:'zh-TW'}});
 cs=chart.addCandlestickSeries({upColor:'#f06a6a',downColor:'#4cc38a',borderVisible:false,wickUpColor:'#f06a6a',wickDownColor:'#4cc38a'});
 vs=chart.addHistogramSeries({priceScaleId:'vol',priceFormat:{type:'volume'},priceLineVisible:false,lastValueVisible:false});chart.priceScale('vol').applyOptions({scaleMargins:{top:.82,bottom:0}});
 mas=['#f5d76e','#ff6fb5','#5fb3f9','#f2a33a'].map(c=>chart.addLineSeries({color:c,lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false}));
 stS=chart.addLineSeries({lineWidth:2,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false,lineType:1});
 mh=chart.addHistogramSeries({priceScaleId:'macd',priceLineVisible:false,lastValueVisible:false});
 md=chart.addLineSeries({priceScaleId:'macd',color:'#e6e1ff',lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});
 me=chart.addLineSeries({priceScaleId:'macd',color:'#f5d76e',lineWidth:1,priceLineVisible:false,lastValueVisible:false,crosshairMarkerVisible:false});layout();
 box.addEventListener('click',e=>{const b=e.target.closest('button');if(b)setTf(b.dataset.tf)});
 ['txma','txst','txvol','txmacd','txtr','txsg','txbt'].forEach(id=>{const el=document.getElementById(id);try{const v=localStorage.getItem('tx_'+id);if(v!==null)el.checked=v==='1'}catch(e){}
  el.addEventListener('change',()=>{try{localStorage.setItem('tx_'+id,el.checked?'1':'0')}catch(e){};draw()})});
 const sel=document.getElementById('txsel');
 sel.innerHTML='<option value="">回測交易（'+TXD.bt.length+' 筆）跳到…</option>'+TXD.bt.map((x,i)=>{const d=new Date((x.o+TZ)*1000).toISOString().slice(0,16).replace('T',' ');return `<option value="${i}">${d} ${x.n}${x.s==='long'?'多':'空'} ${x.R>=0?'+':''}${x.R.toFixed(1)}R</option>`}).reverse().join('');
 sel.addEventListener('change',()=>{const x=TXD.bt[+sel.value];if(x)jump(x)});
 chart.timeScale().subscribeVisibleLogicalRangeChange(r=>{if(r&&r.from<15)older();if(r&&!live&&r.to>C.length-15)newer()});
 document.getElementById('txnow').addEventListener('click',()=>setTf(tf));
 setTf(tf);timer=setInterval(tick,5000)}
let newerBusy=false;
async function newer(){if(newerBusy||busy||live||!C.length)return;newerBusy=true;try{
 const last=C[C.length-1].time;
 const r=await fetch(`https://www.okx.com/api/v5/market/history-candles?instId=ETH-USDT-SWAP&bar=${tf}&limit=100&before=${(last-TZ)*1000}`);const j=await r.json();
 if(j.data&&j.data.length){const add=j.data.reverse().map(x=>({time:Math.floor(+x[0]/1000)+TZ,open:+x[1],high:+x[2],low:+x[3],close:+x[4]})).filter(k=>k.time>last);
  const vr=chart.timeScale().getVisibleLogicalRange();C=C.concat(add);draw();if(vr)chart.timeScale().setVisibleLogicalRange(vr);
  if(add.length<50){live=true;document.getElementById('txnow').style.display='none'}}
 else{live=true;document.getElementById('txnow').style.display='none'}}catch(e){}
 newerBusy=false}
let olderBusy=false;
async function older(){if(olderBusy||busy||!C.length)return;olderBusy=true;try{
 const r=await fetch(`https://www.okx.com/api/v5/market/history-candles?instId=ETH-USDT-SWAP&bar=${tf}&limit=100&after=${(C[0].time-TZ)*1000}`);const j=await r.json();
 if(j.data&&j.data.length){const add=j.data.reverse().map(x=>({time:Math.floor(+x[0]/1000)+TZ,open:+x[1],high:+x[2],low:+x[3],close:+x[4]})).filter(k=>k.time<C[0].time);
  const vr=chart.timeScale().getVisibleLogicalRange();C=add.concat(C);draw();if(vr)chart.timeScale().setVisibleLogicalRange({from:vr.from+add.length,to:vr.to+add.length})}}catch(e){}
 olderBusy=false}
async function jump(x){if(busy)return;busy=true;
 // 依持有時間挑週期：短單看 15 分，長單看 1 時／4 時
 const h=(x.c-x.o)/3600,k=h<=12?'15m':h<=96?'1H':'4H';tf=k;box.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b.dataset.tf===k));
 document.getElementById('txinfo').textContent='載入中…';
 try{const pad=SEC[k]*120;C=await fetchK(k,400,(x.c+pad)*1000);live=false;document.getElementById('txnow').style.display='';draw();
  chart.timeScale().setVisibleRange({from:x.o+TZ-SEC[k]*80,to:x.c+TZ+SEC[k]*40});
  document.getElementById('txinfo').textContent=`${x.n}${x.s==='long'?'多':'空'}｜${x.g}｜停損 ${x.rk}%｜結果 ${x.R>=0?'+':''}${x.R}R｜持有 ${h.toFixed(0)} 小時`}
 catch(e){document.getElementById('txinfo').textContent='抓不到 OKX 資料'}
 busy=false}
}
</script>'''
