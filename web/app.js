const $=s=>document.querySelector(s),main=$('main'),side=$('aside'),dlg=$('dialog')
const icons=['M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z','M3 5h18v14H3z M3 10h18 M9 10v9','M12 3l10 5-10 5L2 8z M2 12l10 5 10-5 M2 16l10 5 10-5','M3 20V4 M3 20h18 M6 15l5-6 4 3 6-8','M3 4h18l-7 9v6l-4 2v-8z','M6 3v5m0 4v9M3 8h6v4H3z M17 3v10m0 4v4m-3-8h6v4h-6z','M4 6v5h5 M4 11a8 8 0 1 1 2 7 M12 8v5l3 2','M4 6a8 3 0 1 0 16 0a8 3 0 1 0-16 0v12a8 3 0 0 0 16 0V6 M4 12a8 3 0 0 0 16 0','M12 2l9 4v6q-1 7-9 10-8-3-9-10V6z M8 12l3 3 5-6','M5 3h14v18H5z M9 8h6 M9 12h6 M9 16h3','M20 10a8 8 0 0 0-14-4L3 9m0-5v5h5M4 14a8 8 0 0 0 14 4l3-3m0 5v-5h-5','M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5','M10 3a7 7 0 1 0 0 14a7 7 0 1 0 0-14M15 15l6 6','M6 4l14 8-14 8z','M3 6h18M3 12h18M3 18h18','M5 5l14 14M5 19L19 5','M3 4h18v17H3zM3 10h18M8 2v5m8-5v5']
const ic=i=>'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[i]+'"/></svg>',btn=(t,f,c='',i)=>'<button class="'+c+'" onclick="'+f+'">'+(i==null?'':ic(i))+t+'</button>',tag=(t,c='')=>'<span class="tag '+c+'">'+t+'</span>',esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const pages=['工作台概览','股票池','行业池','行情数据','选股信号','策略参数','策略回测','接口与缓存','完整性检查','异常日志']
let page=/\/live(\.html)?\/?$/.test(location.pathname)||window.preloadedQuotes?11:10,period=30,industry='',query='',date='',signal='',timer,offset=0,db,handle
const avg=a=>a.reduce((n,x)=>n+x,0)/a.length,fix=x=>Number.isFinite(x)?x.toFixed(2):'—',pct=x=>Number.isFinite(x)?(x>0?'+':'')+fix(x)+'%':'—',tone=x=>x>0?'up':x<0?'down':'',color=x=>'<span class="'+tone(x)+'">'+pct(x)+'</span>',now=()=>new Date().toLocaleString('sv-SE',{timeZone:'Asia/Shanghai'}),unique=a=>[...new Set(a)],defaults=[5,20,0,1]
function empty(){return {stocks:[],groups:[],params:[...defaults],logs:[],stamp:'尚未更新',source:'尚未导入'}}
function demo(){
 let s=empty(),seed=32,r=()=>((seed=seed*16807%2147483647)/2147483647),days=[]
 for(let d=new Date('2025-06-20');days.length<125;d.setUTCDate(d.getUTCDate()-1))if(d.getUTCDay()%6)days.unshift(d.toISOString().slice(0,10))
 ;['半导体 688981中芯国际 603986兆易创新 002371北方华创 688012中微公司 603501韦尔股份','新能源 300750宁德时代 002594比亚迪 300274阳光电源 601012隆基绿能','医药生物 600276恒瑞医药 300760迈瑞医疗 603259药明康德 000538云南白药','消费电子 002475立讯精密 300433蓝思科技 002241歌尔股份','汽车 601633长城汽车 600104上汽集团 000625长安汽车','银行 600036招商银行 601398工商银行 601288农业银行','食品饮料 600519贵州茅台 000858五粮液 600887伊利股份','有色金属 601899紫金矿业 603993洛阳钼业 600111北方稀土'].forEach((str,j)=>{
 let [g,...names]=str.split(' ');s.groups.push(g)
 let moves=days.map((d,k)=>k===124?[3.26,2.54,1.86,1.32,.87,-.46,-1.15,-1.72][j]:(r()-.48)*3+[.38,.18,-.2,.1,.05,-.1,.1,-.1][j])
 names.forEach((n,i)=>{let v=15+r()*110;s.stocks.push({c:n.slice(0,6),n:n.slice(6),g,h:days.map((d,k)=>[d,+(v*=1+(moves[k]+(k===124?(i-(names.length-1)/2)*.85:(r()-.5)*3))/100).toFixed(2),Math.round(100000+r()*900000)])})})
 });s.source='模拟行情';s.stamp='2025-06-20 15:00:00';s.demo=true;return s
}
let S=demo()
function toast(t){clearTimeout(timer);$('#toast').textContent=t;timer=setTimeout(()=>$('#toast').textContent='',3500)}
function save(msg){try{let tx=db.transaction('data','readwrite');tx.objectStore('data').put(S,'state');tx.onabort=()=>toast('保存失败，请检查浏览器存储空间');tx.oncomplete=()=>msg&&toast(msg)}catch{toast('浏览器存储不可用，仅本次有效')}render()}
let openDB=indexedDB.open('guanlan-stock',1);openDB.onupgradeneeded=()=>openDB.result.createObjectStore('data');openDB.onsuccess=()=>{db=openDB.result;let req=db.transaction('data').objectStore('data').get('state');req.onsuccess=()=>{S=req.result||S;restoreProject();restoreQuotes()}};openDB.onerror=()=>{if(window.projectInput)project=buildProject(window.projectInput);render();toast('无法读取本地缓存')}
function modal(title,content){dlg.innerHTML='<div class="row"><h2>'+title+'</h2>'+btn('','dlg.close()','link',15)+'</div>'+content;dlg.showModal()}
function go(i,g=''){page=i;industry=g;query=date=signal='';offset=0;render();scrollTo(0,0)}
function dates(){return unique(S.stocks.flatMap(s=>s.h.map(x=>x[0]))).sort()}
function stats(h,i=h.length-1){
 let [a,b,m,l]=S.params,p=h[i]?.[1],v=h[i]?.[2],d=h[i]?.[0],ch=(p/h[i-1]?.[1]-1)*100,ma=n=>i+1<n?NaN:avg(h.slice(i+1-n,i+1).map(x=>x[1])),short=ma(a),long=ma(b),vr=i<5?NaN:v/avg(h.slice(i-5,i).map(x=>x[2])),ok=[short>long,ch>=m,vr>=l],sig=!Number.isFinite(long)||!Number.isFinite(vr)?'数据不足':ok.every(Boolean)?'入选':ok.filter(Boolean).length===2?'观察':'未入选'
 return {p,v,d,ch,short,long,vr,sig,ok}
}
function group(g){let members=S.stocks.filter(s=>s.g===g),map=new Map()
 for(let s of members)s.h.forEach(([d,p,v],i)=>{if(!map.has(d))map.set(d,[[],0]);let a=map.get(d);if(i)a[0].push(p/s.h[i-1][1]-1);a[1]+=v})
 let value=100;return {g,n:g,c:'',h:[...map.keys()].sort().map(d=>{let [a,v]=map.get(d);return [d,value*=1+(avg(a)||0),v]})}
}
let groups,all,day,rows
function render(){
 if(page<10){all=dates();day=date||all.at(-1)||'';groups=S.groups.map(group)}
 side.innerHTML='<div class="brand"><svg viewBox="0 0 38 38"><path fill="#468cff" d="M1 31L13 7h8L9 31z"/><path fill="#71d9f8" d="M13 31L27 3h8L21 31z"/><path fill="#468cff" d="M25 31l7-14 5 14z"/></svg>观澜量化</div><div style="height:20px;flex:none"></div>'+btn('全市场扫描',"location.href='"+('/')+"'",'',12)+btn('项目分析','go(10)',page===10?'active':'',3)+btn('实时个股','go(11)',page===11?'active':'',4)+pages.map((t,i)=>({0:'<small>总览</small>',1:'<small>市场数据</small>',4:'<small>策略研究</small>',7:'<small>系统运维</small>'}[i]||'')+btn(t,'go('+i+')',i===page?'active':'',i)).join('')+'<div class="foot">'+btn('<b>本</b> 本地工作区','workspace()')+'</div>';side.className=''
 if(page===10)return projectPage();if(page===11)return liveView()
 let actions=page===1||page===2?btn('新增'+(page===1?'股票':'行业'),'edit(-1)','primary'):page===5?btn('恢复默认','resetParams()'):page===6?btn('运行回测','test()','primary',13):page===8?btn('重新检查','audit()','primary',8):page===9?btn('导出日志','download(S.logs,logHead)','','11'):btn('更新数据','sync()','',10)+btn('运行选股','run()','primary',13)
 main.innerHTML='<header><div><div class="tools"><button id="menu" onclick="side.className=\'show\'">'+ic(14)+'</button><h1>'+pages[page]+'</h1></div><div class="sub">'+tag('<i class="dot"></i>'+(S.demo?'演示数据':S.source),S.demo?'gold':'blue')+'<span>最近更新　'+S.stamp+'</span></div></div><div class="tools">'+actions+'</div></header><div id="body"></div>'
 let body=$('#body')
 if(!page)body.innerHTML=overview()
 if(page<=4){body.insertAdjacentHTML('beforeend','<section class="table"><h3>'+(page===0?'选股信号': ['','股票列表','行业指标','历史与实时行情','筛选结果'][page])+'<div class="tools">'+filters()+'</div></h3><div id="grid"></div></section>');grid()}
 if(page===5)params()
 if(page===6)back()
 if(page>=7)ops()
}
document.addEventListener('click',e=>{if(!side.contains(e.target)&&!e.target.closest('#menu'))side.className=''})
function spark(a,c,id){let min=Math.min(...a),range=Math.max(...a)-min||1,points=a.map((x,i)=>i*100/(a.length-1)+','+(43-37*(x-min)/range)).join(' ');return a.length<2?'':'<svg class="spark" viewBox="0 0 100 50" preserveAspectRatio="none"><defs><linearGradient id="s'+id+'" x2="0" y2="1"><stop stop-color="'+c+'" stop-opacity=".23"/><stop offset="1" stop-color="'+c+'" stop-opacity="0"/></linearGradient></defs><polygon fill="url(#s'+id+')" points="0,50 '+points+' 100,50"/><polyline points="'+points+'" stroke="'+c+'" stroke-width="2" fill="none" stroke-linejoin="round"/></svg>'}
function overview(){
 let a=all.slice(-23).map(d=>{let calc=s=>stats(s.h,s.h.findIndex(x=>x[0]===d)),ss=S.stocks.map(calc),gs=groups.map(calc);return [ss.filter(x=>x.sig==='入选').length,ss.filter(x=>x.ch>0).length,gs.filter(x=>x.ch>0).length,avg(ss.map(x=>x.ch).filter(Number.isFinite))]})
 let ranking=groups.map((s,i)=>({...stats(s.h),i,g:s.g})).filter(x=>x.d===day&&Number.isFinite(x.ch)).sort((a,b)=>b.ch-a.ch),max=Math.max(.01,...ranking.map(x=>Math.abs(x.ch)))
 return '<div class="metrics">'+['入选股票','上涨股票','上涨行业','池内平均涨幅'].map((t,i)=>{let c=['#2869ef','#ee525e','#8a59ea','#0caf9a'][i],n=a.at(-1)?.[i];return '<section class="metric"><div class="tools"><span class="ico" style="color:'+c+';background:'+c+'15">'+ic([4,3,2,6][i])+'</span>'+t+'</div><div class="big">'+(i===3?pct(n):n??0)+'</div><small>'+['股票池共 '+S.stocks.length+' 只','下跌 '+S.stocks.filter(s=>s.h.at(-1)?.[0]===day&&stats(s.h).ch<0).length+' 只','行业池共 '+groups.length+' 个','按个股等权计算'][i]+'</small>'+spark(a.map(x=>x[i]).filter(Number.isFinite),c,i)+'</section>'}).join('')+'</div><div class="pair"><section><h3>行业走势<div class="tabs">'+[5,20,30,60].map(n=>btn(n+'日','period='+n+';render()',period===n?'on':'')).join('')+'</div></h3><div id="chart"></div></section><section><h3>行业涨跌幅'+btn('全部行业','go(2)','link')+'</h3><div class="ranks">'+(ranking.slice(0,8).map(x=>'<button class="rank" onclick="go(4,S.groups['+x.i+'])"><span>'+esc(x.g)+'</span><i style="width:'+Math.abs(x.ch)/max*100+'%;background:'+(x.ch>=0?'#f56a72':'#28b894')+'"></i>'+color(x.ch)+'</button>').join('')||blank())+'</div></section></div>'+chartLater()
}
function blank(t='暂无数据，请更新行情或导入文件'){return '<div class="empty">'+t+'</div>'}
function chartLater(){queueMicrotask(()=>{if($('#chart'))plot($('#chart'),all.slice(-period),groups.filter(g=>g.h.length>1).slice(0,3))});return ''}
let plotted
function plot(el,ds,list){
 if(ds.length<2||!list.length){el.innerHTML=blank('至少需要两个行情日期');return}
 let colors=['#2868f4','#06b89a','#f59b32'],series=list.map(s=>{let map=new Map(s.h),base,last;return ds.map(d=>{last=map.get(d)??last;base??=last;return last?(last/base-1)*100:0})}),vals=series.flat(),lo=Math.floor(Math.min(...vals)),hi=Math.ceil(Math.max(...vals))||1,w=el.clientWidth-66,x=i=>i*w/(ds.length-1),y=v=>9+193*(hi-v)/(hi-lo),labels=Math.min(ds.length,w<400?4:6)
 plotted={ds,list,series,w}
 el.innerHTML='<div class="legend">'+list.map((s,i)=>'<span><i style="background:'+colors[i]+'"></i>'+esc(s.n)+'</span>').join('')+'</div><div class="plot" onmousemove="hover(event,this)" onmouseleave="this.lastChild.hidden=true"><svg viewBox="0 0 '+(w+66)+' 235" preserveAspectRatio="none"><g transform="translate(44 0)" font-size="12" fill="#778599">'+Array.from({length:5},(_,i)=>{let v=lo+i*(hi-lo)/4;return '<path d="M0 '+y(v)+'h'+w+'" stroke="#dfe5ef" stroke-dasharray="4 4"/><text x="-9" y="'+(y(v)+4)+'" text-anchor="end">'+(+v.toFixed(1))+'%</text>'}).join('')+Array.from({length:labels},(_,i)=>{let k=Math.round(i*(ds.length-1)/(labels-1));return '<text x="'+x(k)+'" y="228" text-anchor="middle">'+ds[k].slice(5).replace('-','/')+'</text>'}).join('')+series.map((a,i)=>'<polyline fill="none" stroke-linejoin="round" stroke-width="2.6" stroke="'+colors[i]+'" points="'+a.map((v,j)=>x(j)+','+y(v)).join(' ')+'"/><circle cx="'+w+'" cy="'+y(a.at(-1))+'" r="4" stroke="white" stroke-width="1.5" fill="'+colors[i]+'"/>').join('')+'</g></svg><div class="tip" hidden></div></div>'
}
function hover(e,el){let {ds,list,series,w}=plotted,pos=e.clientX-el.getBoundingClientRect().left,k=Math.max(0,Math.min(ds.length-1,Math.round((pos-44)/w*(ds.length-1)))),tip=el.lastChild;tip.hidden=false;tip.innerHTML=ds[k]+list.map((s,i)=>'<br>'+esc(s.n)+'　'+pct(series[i][k])).join('');tip.style.left=Math.max(0,Math.min(w-85,pos+8))+'px'}
function opts(a,v){return a.map(x=>'<option '+(x===v?'selected':'')+'>'+esc(x)+'</option>').join('')}
function filters(){return (page===1?'': '<select aria-label="行情日期" onchange="date=this.value;offset=0;grid()"><option value="">'+(page===3?'全部日期':all.at(-1)||'最新日期')+'</option>'+opts((page===3?[...all]:all.slice(0,-1)).reverse(),date)+'</select>')+'<select aria-label="行业" onchange="industry=this.value;offset=0;grid()"><option value="">全部行业</option>'+opts(S.groups,industry)+'</select>'+(page===2?'':'<div class="search">'+ic(12)+'<input placeholder="搜索代码或名称" value="'+esc(query)+'" oninput="query=this.value.trim();offset=0;grid()"></div>')+([2,4].includes(page)?'<select aria-label="信号" onchange="signal=this.value;offset=0;grid()"><option value="">全部信号</option>'+opts(['入选','观察','未入选','数据不足'],signal)+'</select>':'')+btn('导出','exportRows()','',11)}
function table(head,a){return '<div class="scroll"><table><thead><tr>'+head.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+a.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>'}
const heads=['股票名称','股票代码','所属行业','最新价','涨跌幅','短期均线','长期均线','量比','信号','行情日期']
function values(x){return [x.n,x.c,x.g,fix(x.p),pct(x.ch),fix(x.short),fix(x.long),fix(x.vr),x.sig,x.d||'—']}
function grid(){
 day=date||all.at(-1);rows=[]
 ;(page===2?groups:S.stocks).forEach((s,k)=>{
 if((industry&&s.g!==industry)||!(s.n+s.c).includes(query))return
 let add=i=>{let x=stats(s.h,i);if(!signal||x.sig===signal)rows.push({...s,...x,k})}
 if(page===3&&!date)s.h.forEach((_,i)=>add(i));else {let i=page===1?s.h.length-1:s.h.findIndex(x=>x[0]===day);if(i>=0||page===1||page===2)add(i)}
 })
 rows.sort((a,b)=>page===3?b.d.localeCompare(a.d):(['入选','观察','未入选','数据不足'].indexOf(a.sig)-['入选','观察','未入选','数据不足'].indexOf(b.sig))||b.ch-a.ch)
 let indices=page===2?[0,3,4,5,6,7,8,9]:page===3?[9,0,1,2,3,4,10,8]:page===1?[0,1,2,3,4,9]:[0,1,2,3,4,5,6,7,8],n=page===0?8:20
 let data=rows.slice(offset,offset+n).map((x,i)=>{let v=values(x).map(esc);v[0]='<b>'+v[0]+'</b>';v[4]=color(x.ch);v[8]=tag(x.sig,({'入选':'red','观察':'blue'})[x.sig]);v[10]=x.v??'—';return [...indices.map(j=>v[j]),btn('详情','detail('+(i+offset)+')','link')+([1,2].includes(page)?'　'+btn('编辑','edit('+x.k+')','link'):'')]})
 $('#grid').innerHTML=table([...indices.map(i=>page===2&&i===0?'行业名称':page===2&&i===3?'等权指数':i===5?S.params[0]+'日均线':i===6?S.params[1]+'日均线':i===10?'成交量（手）':heads[i]),'操作'],data)+(rows.length?'<div class="row pad"><small>共 '+rows.length+' 条 · 第 '+(1+offset/n)+' 页</small><div class="tools">'+(offset?btn('上一页','offset-='+n+';grid()'):'')+(offset+n<rows.length?btn('下一页','offset+='+n+';grid()'):'')+'</div></div>':blank('没有符合条件的记录'))
}
function detail(i){let x=rows[i],[a,b,m,l]=S.params;modal(esc(x.n)+' '+esc(x.c),'<p>'+esc(x.g)+'　'+(x.d||'无行情')+'　'+fix(x.p)+'　'+color(x.ch)+'　'+tag(x.sig,'blue')+'</p><div id="detailChart"></div>'+table(['筛选条件','计算值','结果'],[ [a+'日均线高于'+b+'日均线',fix(x.short)+' / '+fix(x.long)],['涨跌幅 ≥ '+m+'%',pct(x.ch)],['量比 ≥ '+l,fix(x.vr)]].map((r,j)=>[...r,x.ok[j]?'通过':'未通过']))+'<p>量比为当日成交量除以前五日平均成交量。行业指数从 100 起算，逐日等权合成可用成分股收益。图表展示区间累计涨幅。<br>行情更新于 '+S.stamp+'</p>');let h=x.h.filter(r=>r[0]<=x.d).slice(-30);plot($('#detailChart'),h.map(r=>r[0]),[x])}
function download(a,h,name=pages[page]){if(!a.length)return toast('没有可导出的数据');let blob=new Blob(['\ufeff'+[h,...a].map(row=>row.map(v=>'"'+String(v??'').replace(/^[\s]*[=+@-](?!\d)/,"'$&").replaceAll('"','""')+'"').join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'}),link=document.createElement('a');link.href=URL.createObjectURL(blob);link.download=name+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),2000)}
function exportRows(){let h=[...heads];if(page===2){h[0]='行业名称';h[3]='等权指数'}download(rows.map(x=>[...values(x),x.v,S.stamp,S.source]),[...h,'成交量','更新时间','来源'])}
function run(){let t=now();go(4);toast(t.slice(11)+' 选股完成，共入选 '+rows.filter(x=>x.sig==='入选').length+' 只')}
function edit(i){let stock=page===1,x=S.stocks[i];if(stock&&!S.groups.length)return toast('请先在行业池新增行业')
 modal((i<0?'新增':'编辑')+(stock?'股票':'行业'),'<form id="edit">'+(stock?'<label>股票代码<input required pattern="[0-9]{6}" name="c" placeholder="六位代码" value="'+(x?.c||'')+'" '+(x?'readonly':'')+'></label><label>所属行业<select name="g">'+opts(S.groups,x?.g)+'</select></label>':'')+'<label>名称<input name="n" maxlength="25" required value="'+esc(stock?x?.n:S.groups[i])+'"></label><p id="error" class="up"></p><div class="row">'+(i>=0?'<button type="button" onclick="removeItem('+i+')">删除</button>':'')+'<button class="primary">保存</button></div></form>')
 $('#edit').onsubmit=e=>{e.preventDefault();let {c,g,n}=Object.fromEntries(new FormData(e.target));n=n.trim();if(!n|| (stock?S.stocks.some((s,j)=>s.c===c&&j!==i):S.groups.some((s,j)=>s===n&&j!==i)))return $('#error').textContent='名称为空或记录重复'
 if(stock)S.stocks[i<0?S.stocks.length:i]={c,g,n,h:x?.h||[]};else{S.stocks.filter(s=>s.g===S.groups[i]).forEach(s=>s.g=n);S.groups[i<0?S.groups.length:i]=n}dlg.close();industry=query='';offset=0;save('已保存')}
}
function removeItem(i){if(page===2&&S.stocks.some(s=>s.g===S.groups[i]))return $('#error').textContent='请先移出行业内的股票';if(confirm('删除这条记录及其本地行情？')){(page===1?S.stocks:S.groups).splice(i,1);dlg.close();industry='';offset=0;save('已删除')}}
function params(){ $('#body').innerHTML='<section><h3>均线与量价策略</h3><p>三个条件全部满足时入选，满足两项时标为观察。个股和行业使用相同规则。</p><form id="params"><div class="fields">'+['短期均线（交易日）','长期均线（交易日）','最低涨跌幅（%）','最低量比（倍）'].map((t,i)=>'<label>'+t+'<input type="number" required min="'+[1,2,-100,0][i]+'" max="1000" step="'+(i<2?1:.01)+'" value="'+S.params[i]+'"></label>').join('')+'</div><p>短期均线需高于长期均线。量比按前五日平均成交量计算，盘中数据未经时段折算。</p><button class="primary">保存并运行选股</button></form></section>';$('#params').onsubmit=e=>{e.preventDefault();let a=[...e.target.querySelectorAll('input')].map(el=>+el.value);if(a[0]>=a[1])return toast('短期均线天数必须小于长期均线');S.params=a;save();run()}}
function resetParams(){S.params=[...defaults];save('已恢复默认参数')}
function back(){$('#body').innerHTML='<section><h3>等权组合回测</h3><p>收盘产生信号，下一交易日收盘等权买入，再下一交易日收盘卖出。空仓收益为零。仅纳入连续三日有报价的股票，未模拟停牌、涨跌停限制或滑点。请使用已收盘且复权口径一致的历史数据。</p><div class="tools"><label>开始日期<input id="from" type="date" value="'+(all[0]||'')+'"></label><label>结束日期<input id="to" type="date" value="'+(all.at(-1)||'')+'"></label><label>行业<select id="sector"><option value="">全部行业</option>'+opts(S.groups)+'</select></label><label>每笔往返成本（%）<input id="cost" type="number" min="0" max="10" step=".01" value="0.10"></label></div></section><div id="result">'+blank('选择区间后运行回测')+'</div>'}
let report=[],rh=['日期','持仓数','当日收益','累计收益','最大回撤','股票代码']
function test(){
 let ds=all.filter(d=>d>=$('#from').value&&d<=$('#to').value),cost=+$('#cost').value/100,g=$('#sector').value,ss=S.stocks.filter(s=>!g||g===s.g).map(s=>({...s,map:new Map(s.h.map(([d],i)=>[d,i]))})),nav=1,peak=1,dd=0,wins=0,count=0,h=[],valid=false;report=[]
 if(ds.length<3||!$('#cost').value||!$('#cost').checkValidity())return $('#result').innerHTML=blank('请检查成本，并选择至少三个交易日')
 ds.forEach((d,k)=>{let a=[],names=[];if(k>=2)for(let s of ss){let i=s.map.get(ds[k-2]);if(i==null||s.h[i+1]?.[0]!==ds[k-1]||s.h[i+2]?.[0]!==d)continue;let z=stats(s.h,i);if(z.sig!=='数据不足')valid=true;if(z.sig==='入选'){a.push(s.h[i+2][1]/s.h[i+1][1]-1-cost);names.push(s.c)}}
 let r=avg(a)||0;nav*=1+r;peak=Math.max(nav,peak);dd=Math.min(dd,nav/peak-1);wins+=+(r>0);count+=+(a.length>0);h.push([d,nav]);report.push([d,a.length,pct(r*100),pct((nav-1)*100),pct(dd*100),names.join(' ')])})
 if(!valid)return $('#result').innerHTML=blank('有效行情不足，请补齐均线周期和后续两日行情')
 $('#result').innerHTML='<section><h3>累计收益 '+color((nav-1)*100)+btn('导出回测','download(report,rh)','','11')+'</h3><p>最大回撤 '+pct(dd*100)+'　持仓 '+count+' 日　持仓日胜率 '+(count?fix(wins/count*100)+'%':'—')+'</p><div id="equity"></div></section><section class="table">'+table(rh,report.slice().reverse().slice(0,30).map(r=>r.map(esc)))+'</section>';plot($('#equity'),ds,[{n:'组合收益',h}])
}
const logHead=['北京时间','事件','说明']
function log(type,t){S.logs.unshift([now(),type,t]);S.logs=S.logs.slice(0,300)}
function workspace(){modal('本地工作区','<p>数据和参数保存在当前浏览器。清除网站数据会移除本地缓存。演示模式首次导入时将替换示例池。若要手动建池，请先新建空白工作区。</p><div class="tools">'+btn('导出行情缓存','cacheExport()')+btn('新建空白工作区','switchMode(false)')+btn('载入演示','switchMode(true)')+'</div>')}
function switchMode(b){if(confirm('将替换当前股票池、行情、参数和日志，是否继续？')){S=b?demo():empty();handle=null;dlg.close();go(0);save('已切换工作区')}}
function cacheExport(){download(S.stocks.flatMap(s=>s.h.map(([d,p,v])=>[d,s.c,s.n,s.g,p,v])),['日期','代码','名称','行业','收盘','成交量'],'行情缓存')}
function poolExport(){download(S.stocks.map(s=>[s.c,s.n,s.g]),['代码','名称','行业'],'股票池')}
function sync(){modal('更新行情数据','<p>'+btn('读取本地行业项目','dlg.close();go(10)','link')+'</p>'+'<p>导入日线或盘中快照，按代码和日期合并，同日覆盖。首次导入会移除演示数据。支持多个文件，数据仅保存于当前浏览器。</p><div class="tools">'+btn('下载行情模板','template()')+btn('导出股票池','poolExport()')+'<a class="button" href="同步行情.py" download>下载同步脚本</a></div><p>支持 UTF-8 或国标编码的 CSV。必填日期、代码、收盘（或最新价）、成交量（手）。名称和行业可沿用已有股票池。单股日线可用六位代码命名文件。也可仅导入代码、名称、行业三列建池。</p><label>选择本地文件<input id="files" type="file" accept=".csv" multiple></label><label>快照日期（文件没有日期时使用）<input type="date" id="fallback"></label>'+(S.demo?'<label style="display:flex;align-items:center"><input id="replace" style="width:auto;height:auto" type="checkbox">确认用导入文件替换演示池及其编辑内容</label>':'')+'<div id="error" class="up"></div><div class="tools">'+btn('导入文件','readFiles([...$(\'#files\').files])','primary')+(window.showOpenFilePicker?btn(handle?'重新读取缓存':'关联缓存文件','linkFile()'):'')+'</div><details><summary style="margin-top:18px;cursor:pointer">使用 Python 和 AKShare 更新</summary><p>将股票池和脚本放在项目目录，运行以下命令后导入 缓存/行情.csv。盘中快照需在交易日执行。免费接口可能限流或延迟。历史与快照均为不复权价格。</p><code>python -m pip install -U akshare\npython 同步行情.py --模式 历史\npython 同步行情.py --模式 快照</code><p>可加 --目录 指定缓存目录，或用 --股票池 指定文件路径。网站不会后台访问本地文件。</p></details>')}
function template(){download([['2025-06-19','000001','平安银行','银行',11,200000],['2025-06-20','000001','平安银行','银行',11.2,240000]],['日期','代码','名称','行业','收盘','成交量'],'行情示例')}
async function linkFile(){try{if(!handle)[handle]=await showOpenFilePicker();await readFiles([await handle.getFile()])}catch(e){handle=null;if(e.name!=='AbortError')$('#error').textContent='无法关联，请使用上方文件选择框。'}}
function parse(text,file,fallback,s,seen){
 let lines=text.replace(/^\uFEFF/,'').split(/\r?\n/).filter(x=>x.trim()),split=x=>x.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/).map(t=>t.trim().replace(/^"|"$/g,'').replaceAll('""','"').trim()),head=split(lines.shift()||'')
 if(!lines.length)throw Error('文件没有数据')
 let pool=!head.some(t=>['收盘','最新价','收盘价','close','最新'].includes(t))&&head.includes('行业')&&head.includes('名称')&&head.length===3
 let index=new Map(s.stocks.map(x=>[x.c,x])),maps=new Map(),duplicates=0
 lines.forEach((line,i)=>{
 let r=split(line),get=(...args)=>args.map(k=>r[head.indexOf(k)]).find(Boolean)||'',fail=t=>{throw Error(file+' 第 '+(i+2)+' 行，'+t)}
 let raw=get('代码','股票代码','code','symbol')||file.match(/\d{6}/)?.[0]||'',c=raw.replace(/^(sh|sz|bj)[.]?/i,'').replace(/\.(sh|sz|bj)$/i,'').padStart(6,'0')
 if(!raw||!/^\d{6}$/.test(c)||c==='000000')fail('请检查六位代码')
 let x=index.get(c),n=get('名称','股票名称','name'),g=get('行业','所属行业','industry')
 if(!x){x={c,n:n||c,g:g||'未分类',h:[]};index.set(c,x);s.stocks.push(x)}
 if(n)x.n=n;if(g)x.g=g;if(pool)return
 let d=(get('日期','交易日期','行情日期','date','时间')||fallback).split(/[ T]/)[0].replaceAll('/','-').replace(/^(\d{4})(\d{2})(\d{2})$/,'$1-$2-$3')
 if(!/^\d{4}-\d\d-\d\d$/.test(d)||isNaN(Date.parse(d))||new Date(d).toISOString().slice(0,10)!==d)fail('缺少或无效日期，请填写快照日期')
 let p=+get('收盘','最新价','收盘价','close','最新'),v=get('成交量','volume','成交量（手）')
 if(!(p>0&&Number.isFinite(p))||!v||!Number.isFinite(+v)||+v<0)fail('收盘价或成交量无效')
 if(!maps.has(c))maps.set(c,new Map(x.h.map(r=>[r[0],r])))
 let key=c+d;if(seen.has(key))duplicates++;seen.add(key);maps.get(c).set(d,[d,p,+v])
 })
 for(let [c,m] of maps)index.get(c).h=[...m.values()].sort((a,b)=>a[0].localeCompare(b[0]))
 s.groups=unique([...s.groups,...s.stocks.map(x=>x.g)]);return duplicates
}
async function readFiles(files){
 if(!files.length)return $('#error').textContent='请先选择文件'
 if(S.demo&&!$('#replace').checked)return $('#error').textContent='请确认替换演示池'
 let s=S.demo?empty():structuredClone(S),duplicates=0,seen=new Set(),fallback=$('#fallback').value;s.params=S.params;s.logs=S.logs.slice()
 try{for(let f of files){let b=await f.arrayBuffer(),t;try{t=new TextDecoder('utf-8',{fatal:true}).decode(b)}catch{t=new TextDecoder('gb18030').decode(b)}duplicates+=parse(t,f.name,fallback,s,seen)}
 S=s;S.source='本地导入';if(seen.size){S.stamp=now();S.lastCount=seen.size}if(duplicates)log('重复行情',duplicates+' 条已按最后一条合并');dlg.close();go(3);save('已导入 '+seen.size+' 条行情，股票池共 '+S.stocks.length+' 只')
 }catch(e){let t=e.message||'无法读取文件';$('#error').textContent=t;log('导入失败',t);save()}
}
function ops(){let body=$('#body')
 if(page===7)body.innerHTML='<section><h3>数据接口</h3><p>当前来源为'+S.source+'。本地脚本运行后需重新导入，网站无法读取脚本运行状态。</p>'+table(['来源','用途','状态'],[['AKShare · 东方财富','历史日线',tag('本地脚本更新','gold')],['AKShare · 东方财富','实时快照',tag('本地脚本更新','gold')],['本地表格','批量导入',tag(S.lastCount?'上次成功导入 '+S.lastCount+' 条':'可用','green')]])+'</section><section><h3>浏览器缓存'+btn('导出缓存','cacheExport()','','11')+'</h3><p>'+S.stocks.reduce((n,s)=>n+s.h.length,0)+' 条行情　'+(all[0]||'—')+' 至 '+(all.at(-1)||'—')+'　最近更新 '+S.stamp+'</p><div class="tools">'+btn('导出股票池','poolExport()')+btn('工作区管理','workspace()')+'</div></section>'
 if(page===8)check()
 if(page===9)body.innerHTML='<section class="table"><h3>异常记录<small>保留最近 300 条</small></h3>'+(S.logs.length?table(logHead,S.logs.map(r=>r.map(esc))):blank('暂无异常记录'))+'</section>'
}
function check(){let issues=[]
 for(let s of S.stocks){let a=[],missing=all.filter(d=>d>=s.h[0]?.[0]&&d<=s.h.at(-1)?.[0]).length-s.h.length;if(s.h.length<Math.max(6,S.params[1]))a.push('样本不足');if(!s.h.length||s.h.at(-1)[0]!==day)a.push('缺最新行情');if(missing)a.push('缺 '+missing+' 日');if(s.h.some(r=>!r[2]))a.push('存在零成交量');if(s.g==='未分类')a.push('缺行业');if(a.length)issues.push([s.c,esc(s.n),s.h.length,a.join('、')])}
 $('#body').innerHTML='<section><h3>完整性检查 · '+(S.stocks.length-issues.length)+' / '+S.stocks.length+' 只通过</h3><p>按池内日期并集核对首末报价之间的缺口和最新日期，停牌可能产生提示。无法识别全池共同缺失的交易日。</p>'+(issues.length?table(['代码','名称','行情条数','待核查项'],issues):blank(S.stocks.length?'未发现异常':'请先建立股票池'))+'</section>';return issues.length}
function audit(){let n=check();if(n)log('完整性检查',n+' 只股票待核查');save('检查完成，'+n+' 只待核查')}
