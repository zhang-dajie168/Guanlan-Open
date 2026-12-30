// 行情序列为日期、开、收、高、低、手。所有窗口沿用完整历史计算均线。
(()=>{
const style=document.createElement('style')
style.textContent=`
dialog:has(.candles){width:min(990px,96vw);max-width:96vw;max-height:94vh;color:#16273f;padding:20px 24px;overscroll-behavior:contain}
.candles{margin:13px 0;font:14px/1.55 "Microsoft Yahei",sans-serif;font-variant-numeric:tabular-nums;color:#364760}
.candles .kc-top,.candles .kc-opts,.candles .kc-values,.candles .kc-key{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.kc-top{justify-content:space-between;padding-top:10px;border-top:1px solid #e4eaf2}
.candles button{padding:4px 9px;font:inherit;color:#43536a;border:1px solid #e0e6f0;border-radius:6px;background:white;cursor:pointer;height:32px}
.candles button[aria-pressed=true]{color:#1759db;border-color:#d8e5ff;background:#edf4ff;font-weight:600}
.candles .kc-key{gap:12px;margin:7px 0 0}.kc-key button{border:none;padding:0;background:none;height:25px}
.kc-key button[aria-pressed=true]{background:none}.kc-key button[aria-pressed=false]{opacity:.55;text-decoration:line-through}
.kc-values{margin-top:10px;background:#f5f8fc;padding:7px 10px;border-radius:7px}
.kc-values span{white-space:nowrap}.kc-values b{margin-right:5px}.kc-values strong{font-weight:600}
.kc-canvas{width:100%;display:block;touch-action:pan-y;cursor:crosshair;outline-offset:2px}
.kc-bottom{border-top:1px solid #edf0f5;padding:6px 0;color:#62738b;font-size:13px}
.kc-score{display:flex;flex-wrap:wrap;gap:8px 22px;background:#f5f8fc;padding:9px 12px;border-radius:9px;font-size:14px}
.kc-info{margin-top:6px;gap:6px 16px;font-size:14px;display:flex;align-items:center;flex-wrap:wrap}
.kc-info strong{font-size:23px}.kc-info small{font-size:13px}
@media(max-width:620px){dialog:has(.candles){padding:14px}.candles .kc-key{gap:5px}.candles button{padding:3px 7px;font-size:13px}.kc-values{gap:3px 9px!important}.kc-info{gap:4px 9px}}
`
document.head.append(style)
const colors=['#1a65de','#c77900','#8751cd'],red='#de4052',green='#009775'
let span=60,mask=[true,true,true],watch
window.showCandles=function(root,data,quote,amount,change){
 if(watch)watch.disconnect()
 if(!Array.isArray(data)||!data.length||data.some((a,i)=>!Array.isArray(a)||a.length!==6||!/^\d{4}-\d{2}-\d{2}$/.test(a[0])||i&&a[0]<=data[i-1][0]||!a.slice(1).every(Number.isFinite)||a[3]<Math.max(a[1],a[2])||a[4]>Math.min(a[1],a[2])||a[4]<=0||a[5]<0)){
 root.textContent='缺少完整的开高低收和成交量，无法绘制日 K。请使用新版程序生成含日线的入选报告。';return}
 const fmt=n=>Number.isFinite(n)?n.toFixed(2):'—',vol=n=>n>=10000?fmt(n/10000)+' 万手':n.toLocaleString('zh-CN',{maximumFractionDigits:2})+' 手'
 const n=data.length,periods=[5,20,60],means=periods.map(k=>data.map((r,i)=>i+1<k?null:data.slice(i+1-k,i+1).reduce((s,v)=>s+v[2],0)/k))
 const stamp=String(quote||'').slice(11,19),partial=stamp<'15:00:00'
 root.className='candles'
 root.innerHTML='<div class="kc-top"><b>日 K 线 · 前复权</b><div class="kc-opts">'+[20,60,120,250].map(k=>'<button data-days="'+k+'">'+(k===250?'近一年':k+'日')+'</button>').join('')+'</div></div><div class="kc-values"></div><div class="kc-key">'+periods.map((k,j)=>'<button title="显示或隐藏均线" data-ma="'+j+'" style="color:'+colors[j]+'"></button>').join('')+'</div><svg class="kc-canvas" role="img" tabindex="0" aria-label="日K线、均线和成交量，按左右方向键查看逐日行情"></svg><div class="kc-bottom"></div>'
 const svg=root.querySelector('svg'),readout=root.querySelector('.kc-values'),keys=[...root.querySelectorAll('[data-ma]')],ranges=[...root.querySelectorAll('[data-days]')]
 let start,index=n-1,w,spacing,X,cy,highlight,line,dot
 function select(i){
 index=Math.min(n-1,Math.max(start,i))
 const [date,o,c,h,l,v]=data[index],prev=data[index-1]?.[2],ch=index===n-1&&Number.isFinite(change)?change:prev?(c/prev-1)*100:null
 const pct=ch==null?'—':(ch>0?'+':'')+fmt(ch)+'%'
 readout.innerHTML='<b>'+date+(index===n-1&&partial?' 盘中':'')+'</b>'+[['开',o],['高',h],['低',l],['收',c]].map(([label,value])=>'<span>'+label+' <strong>'+fmt(value)+'</strong></span>').join('')+'<b style="color:'+(ch>0?red:ch<0?green:'#61728b')+'">'+pct+'</b><span>量 <strong>'+vol(v)+'</strong></span>'
 keys.forEach((btn,j)=>{btn.textContent='━ '+periods[j]+' 日 '+fmt(means[j][index]);btn.setAttribute('aria-pressed',mask[j])})
 let x=X(index),y=cy(c)
 line.setAttribute('d','M'+x+' 10V'+highlight+' M0 '+y+'H'+w)
 dot.setAttribute('cx',x);dot.setAttribute('cy',y)
 }
 function draw(){
 const size=Math.floor(root.clientWidth);if(size<140)return
 start=Math.max(0,n-span);const count=n-start
 w=size-62;spacing=w/count;X=i=>(i-start+.5)*spacing
 const y0=12,y1=size<580?194:232,base=y1+106,vt=y1+38
 highlight=base
 let max=-Infinity,min=Infinity,topVol=0
 for(let i=start;i<n;i++){
 const r=data[i];max=Math.max(max,r[3]);min=Math.min(min,r[4]);topVol=Math.max(topVol,r[5])
 means.forEach((ma,j)=>{if(mask[j]&&ma[i]!=null){max=Math.max(max,ma[i]);min=Math.min(min,ma[i])}})
 }
 const pad=Math.max(.01,(max-min)*.06);max+=pad;min-=pad
 cy=p=>y1-(p-min)/(max-min)*(y1-y0)
 let content='',bar=Math.max(.7,spacing*.68)
 for(let j=0;j<=4;j++){
 const y=y0+(y1-y0)*j/4
 content+='<path stroke="#e2e9f1" d="M0 '+y+'H'+w+'"/><text x="'+(w+7)+'" y="'+(y+4)+'">'+fmt(max-(max-min)*j/4)+'</text>'
 }
 content+='<text x="0" y="'+(y1+24)+'">成交量（手）</text><text x="'+w+'" y="'+(y1+24)+'" text-anchor="end">区间最高量 '+vol(topVol)+'</text><path stroke="#e2e9f1" d="M0 '+base+'H'+w+'"/>'
 for(let i=start;i<n;i++){
 const [,o,c,h,l,v]=data[i],color=c>o?red:c<o?green:'#73849b',x=X(i),vh=v/(topVol||1)*(base-vt)
 content+='<g fill="'+color+'"><path stroke="'+color+'" d="M'+x+' '+cy(h)+'V'+cy(l)+'"/><rect x="'+(x-bar/2)+'" y="'+cy(Math.max(o,c))+'" width="'+bar+'" height="'+Math.max(1,Math.abs(cy(c)-cy(o)))+'"/><rect opacity=".83" x="'+(x-bar/2)+'" y="'+(base-vh)+'" width="'+bar+'" height="'+vh+'"/></g>'
 }
 means.forEach((ma,j)=>{if(mask[j])content+='<polyline stroke="'+colors[j]+'" stroke-width="1.45" stroke-linejoin="round" fill="none" points="'+ma.slice(start).map((p,k)=>p==null?'':X(k+start)+','+cy(p)).join(' ')+'"/>'})
 const ticks=Math.min(count,size<550?3:6)
 for(let j=0;j<ticks;j++){
 const i=start+Math.round((count-1)*j/Math.max(1,ticks-1))
 content+='<text x="'+X(i)+'" y="'+(base+19)+'" text-anchor="'+(j===0?'start':j===ticks-1?'end':'middle')+'">'+data[i][0].slice(5).replace('-','/')+'</text>'
 }
 svg.setAttribute('viewBox','0 0 '+size+' '+(base+26))
 svg.innerHTML='<g fill="#61728b" font-size="12">'+content+'</g><path fill="none" stroke="#586b82" stroke-dasharray="3 4" opacity=".65"/><circle r="3.6" fill="#1d64dc" stroke="white"/>'
 line=svg.children[1];dot=svg.children[2]
 ranges.forEach(b=>b.setAttribute('aria-pressed',+b.dataset.days===span))
 root.querySelector('.kc-bottom').textContent='显示 '+count+' 个交易日 · 红涨绿跌（收盘对开盘） · 移动或点按查看每日数据'+(partial?' · 末根为盘中快照':'')+(Number.isFinite(amount)?' · 当日成交额 '+(amount>=10000?fmt(amount/10000)+' 亿元':fmt(amount)+' 万元'):'')
 select(index)
 }
 ranges.forEach(b=>b.onclick=()=>{span=+b.dataset.days;index=n-1;draw()})
 keys.forEach((btn,j)=>btn.onclick=()=>{mask[j]=!mask[j];draw()})
 svg.onpointerdown=svg.onpointermove=e=>{if(e.pointerType!=='touch'||e.type==='pointerdown'||e.buttons)select(start+Math.floor((e.clientX-svg.getBoundingClientRect().left)/spacing))}
 svg.onpointerleave=e=>{if(e.pointerType==='mouse')select(n-1)}
 svg.onkeydown=e=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();select(e.key==='Home'?start:e.key==='End'?n-1:index+(e.key==='ArrowLeft'?-1:1))}}
 draw();watch=new ResizeObserver(draw);watch.observe(root)
}
})()
