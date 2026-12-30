let feed=window.preloadedQuotes||null,liveBusy=false,liveScope='',liveCut=80,liveMode='全部结果',liveText='',liveRows=[],liveFail='',liveAbort
function restoreQuotes(){if(!db)return;let r=db.transaction('data').objectStore('data').get('live');r.onsuccess=()=>{if(r.result&&(!feed||r.result.stamp>feed.stamp))feed=r.result;if(page===11)liveView()}}
function liveScore(row){
 let {h,ch}=row
 if(h.length<Math.max(60,S.params[1])||h.at(-1)[0]!==row.t.slice(0,10)||h.some((r,i)=>!/^\d{4}-\d\d-\d\d$/.test(r[0])||i&&r[0]<=h[i-1][0]||r.length<6||r.slice(1,6).some((v,j)=>!Number.isFinite(v)||v<0||j<4&&!v)))return null
 const ma=(n,j=2)=>+avg(h.slice(-n).map(r=>r[j])).toFixed(10),m5=ma(5),m20=ma(20),m60=ma(60),p=h.at(-1)[2],v=h.at(-1)[5],vr=v/ma(20,5),vol5=v/avg(h.slice(-6,-1).map(r=>r[5]))
 if(!(v>0&&Number.isFinite(vol5)&&Number.isFinite(ch)))return null
 let a=h[0][2],b=a,dea=0,dif=0,gain=0,loss=0,atr=0
 h.forEach((r,i)=>{
 let price=r[2],prev=h[i-1]?.[2]??price,delta=price-prev,tr=Math.max(r[3]-r[4],Math.abs(r[3]-prev),Math.abs(r[4]-prev))
 a+=(price-a)*2/13;b+=(price-b)*2/27;dif=a-b;dea+=(dif-dea)*.2
 if(i){gain+=(Math.max(delta,0)-gain)/(i===1?1:14);loss+=(Math.max(-delta,0)-loss)/(i===1?1:14)}
 atr+=(tr-atr)/(i?14:1)
 })
 let rsi=gain+loss?100*gain/(gain+loss):50,risk=atr/p
 let parts=[15*(m5>m20)+10*(m20>m60),15*(dif>dea)+10*(rsi>=45&&rsi<=70),Math.max(0,Math.min(25,Math.floor(vr*16))),Math.max(0,25-Math.floor(risk*500))]
 let score=parts.reduce((s,v)=>s+v),[short,long,min,vol]=S.params,checks=[ma(short)>ma(long),ch>=min,vol5>=vol]
 return {...row,p,m5,m20,m60,rsi,atr,parts,score,vol5,vr,checks,old:checks.every(Boolean),grade:score>=80?'A':score>=70?'B':score>=60?'C':'D',macd:2*(dif-dea)}
}
function liveView(){
 let sectors=unique((project?.stocks||[]).map(x=>x.class)).sort(),pool=S.demo?[]:S.stocks
 if(!liveScope)liveScope=feed?.scope||(sectors.includes('银行')?'银行':sectors[0]||'我的股票池')
 main.innerHTML='<header><div><div class="tools"><button id="menu" onclick="side.className=\'show\'">'+ic(14)+'</button><h1>实时个股筛选</h1>'+tag(feed?'行情快照':'等待读取',feed?'blue':'gold')+'</div><div class="sub">腾讯行情 · 前复权日线 · 北京时间</div></div><div class="tools">'+btn('导入快照','importFeed()','',7)+btn('刷新并筛选','refreshLive()','primary',10)+'</div></header><section><div class="tools"><span>筛选范围</span><select id="universe" onchange="liveScope=this.value">'+opts(unique([...(pool.length?['我的股票池']:[]),...sectors,...(sectors.length||pool.length?[]:['我的股票池'])]),liveScope)+'</select>'+btn('读取项目名单','go(10)','link')+'</div><p style="margin-bottom:0">申万行业剔除名单中的 ST 股。刷新仅向行情源发送证券代码。报价可能延迟，盘中成交量未按时间折算。</p><div id="progress"></div></section><div id="liveBody"></div>'
 $('#universe').value=liveScope;if(!$('#universe').value)$('#universe').selectedIndex=0
 if(liveBusy)$('#progress').textContent='正在更新，完成后自动显示结果。'
 if(liveFail)$('#progress').textContent=liveFail
 if(!feed){$('#liveBody').innerHTML=blank('请读取项目名单或添加自选股票，然后刷新行情。也可导入本地个股快照。');return}
 const last=feed.rows.map(x=>x.t.slice(0,10)).sort().at(-1)
 liveRows=feed.rows.filter(r=>r.t.startsWith(last)).map(liveScore).filter(Boolean).sort((a,b)=>b.score-a.score||b.ch-a.ch||a.c.localeCompare(b.c))
 let ts=feed.rows.map(x=>x.t).sort(),n=liveRows.length
 $('#liveBody').innerHTML='<div class="row" style="margin-bottom:14px"><h3>'+esc(feed.scope)+' · 筛选结果</h3>'+tag((last===now().slice(0,10)?'当日快照':'历史快照')+'　'+esc(ts[0])+' 至 '+esc(ts.at(-1)),last===now().slice(0,10)?'blue':'gold')+'</div><div id="totals" class="metrics"></div><section class="table"><h3>个股排名<div class="tools"><label style="display:flex;align-items:center;margin:0">最低分<input type="number" min="0" max="100" style="width:80px" value="'+liveCut+'" onchange="liveCut=Math.max(0,Math.min(100,+this.value));this.value=liveCut;liveGrid()"></label><select aria-label="筛选结果" id="liveFilter" onchange="liveMode=this.value;liveGrid()">'+opts(['全部结果','达到分数','示例策略通过','同时通过'],liveMode)+'</select><input placeholder="代码或名称" style="width:126px" value="'+esc(liveText)+'" oninput="liveText=this.value.trim();liveGrid()">'+btn('导出','exportLive()','',11)+'</div></h3><div id="liveTable"></div></section><section><h3>筛选口径</h3><p>示例评分中趋势、动能、成交量和风险各占 25 分。技术分用当日累计量与含当日的 20 日均量比较。80 分起为 A 级，未做大盘或财务调整。</p><p>示例策略要求 '+S.params[0]+' 日均线高于 '+S.params[1]+' 日均线，涨跌幅 ≥ '+S.params[2]+'%，累计成交量 / 前五日均量 ≥ '+S.params[3]+'。同时通过表示满足示例策略且技术分达标。</p><small>本次请求 '+feed.total+' 只，缺报价、日期不同、成交量为零或历史不足的 '+(feed.total-n)+' 只已排除。报价时间取自行情源。技术分按最多 250 根日线计算。</small></section>'
 liveGrid()
}
function livePick(){return liveRows.filter(r=>(r.n+r.c).includes(liveText)&&(liveMode==='全部结果'||liveMode==='达到分数'&&r.score>=liveCut||liveMode==='示例策略通过'&&r.old||liveMode==='同时通过'&&r.old&&r.score>=liveCut))}
function liveGrid(){
 let a=livePick(),passed=liveRows.filter(x=>x.score>=liveCut)
 $('#totals').innerHTML=[['有效个股',liveRows.length,1,'blue'],['技术分 ≥ '+liveCut,passed.length,3,'green'],['示例策略通过',liveRows.filter(r=>r.old).length,4,'gold'],['同时通过',passed.filter(r=>r.old).length,8,'blue']].map(([t,v,i,c])=>'<section class="metric"><div class="tools"><span class="ico '+c+'">'+ic(i)+'</span>'+t+'</div><div class="big">'+v+' <small>只</small></div></section>').join('')
 $('#liveTable').innerHTML='<div class="pad" style="padding-top:0"><small>符合当前筛选 '+a.length+' 只 · 点击股票查看评分及未通过原因</small></div>'+(a.length?'<div id="rankRows">'+table(['股票','代码','技术分','最新价','涨跌幅','量比（5日）','示例策略','同时通过','报价时间'],a.map(r=>[btn(esc(r.n),'liveDetail('+liveRows.indexOf(r)+')','link'),r.c,tag(r.score+' · '+r.grade,r.score>=liveCut?'blue':''),fix(r.p),color(r.ch),fix(r.vol5),r.old?'通过':'未通过',r.old&&r.score>=liveCut?tag('通过','green'):'—',esc(r.t.slice(11))]))+'</div>':blank('当前条件没有匹配股票'))
}
function liveDetail(i){
 let r=liveRows[i],h=r.h.slice(-60).map(v=>[v[0],v[2]]),[a,b,m,v]=S.params
 modal(esc(r.n)+' · '+r.c,'<p>'+esc(r.t)+'　'+fix(r.p)+' 元　'+color(r.ch)+'　技术分 '+r.score+'</p><div id="stockCurve"></div>'+table(['趋势 / 25','动能 / 25','成交量 / 25','风险 / 25'],[r.parts])+'<p>5 / 20 / 60 日均线　'+[r.m5,r.m20,r.m60].map(x=>x.toFixed(3)).join(' / ')+'<br>相对强弱指数 '+fix(r.rsi)+'　平均真实波幅 '+fix(r.atr)+'　20 日量比 '+fix(r.vr)+'</p>'+table(['示例策略条件','实际值','结果'],[[a+' 日均线高于 '+b+' 日均线',[a,b].map(n=>avg(r.h.slice(-n).map(v=>v[2])).toFixed(3)).join(' / ')],['涨跌幅 ≥ '+m+'%',pct(r.ch)],['5 日量比 ≥ '+v,fix(r.vol5)]].map((x,j)=>[...x,r.checks[j]?'通过':'未通过'])))
 showCandles($('#stockCurve'),r.h,r.t,r.amount,r.ch)
}
function exportLive(){download(livePick().map(r=>[r.c,r.n,r.g,r.t,r.p,pct(r.ch),r.score,r.grade,...r.parts,fix(r.vol5),fix(r.vr),r.old?'通过':'未通过',r.old&&r.score>=liveCut?'通过':'未通过',liveCut,S.params.join('/')]),['代码','名称','行业','报价时间','最新价','涨跌幅','技术分','评级','趋势','动能','成交量','风险','5日量比','20日量比','示例策略','同时通过','最低技术分','示例策略参数'],'实时个股筛选')}
function setFeed(next){
 if(!next.rows?.length||!Number.isInteger(next.total)||next.rows.length>next.total||new Set(next.rows.map(x=>x.c)).size!==next.rows.length||next.rows.some(x=>!/^\d{6}$/.test(x.c)||!/^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d$/.test(x.t)||!Array.isArray(x.h)||typeof x.n!=='string'))throw Error('无有效行情，请检查数据源')
 next.rows.forEach(liveScore)
 feed=next;liveFail='';liveText='';liveMode='全部结果';liveScope=feed.scope
 if(db){let tx=db.transaction('data','readwrite');tx.objectStore('data').put(feed,'live');tx.onabort=()=>toast('行情缓存写入失败')}
 if(page===11)liveView()
}
function importFeed(){modal('导入个股快照','<p>选择本地“刷新个股.py”生成的个股快照文件（JSON）。脚本读取本地项目股票池，在脚本同级生成个股快照。<br><a class="link" href="refresh.py" download="刷新个股.py">下载本地刷新脚本</a><code>python3 刷新个股.py 银行</code></p><input id="jsonFeed" type="file" accept=".json"><p id="feedErr"></p>');$('#jsonFeed').onchange=async e=>{try{setFeed(JSON.parse(await e.target.files[0].text()));dlg.close()}catch{$('#feedErr').textContent='无法解析个股快照，请检查文件格式'}}}
async function refreshLive(){
 if(liveBusy)return
 let scope=$('#universe').value,stocks=scope==='我的股票池'?(S.demo?[]:S.stocks):(project?.stocks||[]).filter(s=>s.class===scope&&s.is_st.toLowerCase()==='false').map(s=>({c:s.code,n:s.name,g:s.class}))
 if(!stocks.length)return toast('请先读取项目或建立自己的股票池')
 if(stocks.length>600)return toast('一次最多刷新 600 只，请按行业筛选')
 liveBusy=true;liveFail=''
 let prior=new Map((feed?.rows||[]).filter(r=>r.t.startsWith(now().slice(0,10))).map(r=>[r.c,r.h]))
 let ctrl=liveAbort=new AbortController(),rows=[],map=new Map(),done=0,j=0
 let progress=t=>{if($('#progress'))$('#progress').innerHTML='<p>'+t+'　'+btn('取消更新','liveAbort.abort()','link')+'</p>'}
 let symbol=c=>(c.startsWith('6')?'sh':'sz')+c
 async function read(url){let res=await fetch(url,{cache:'no-store',referrerPolicy:'no-referrer',signal:AbortSignal.any([ctrl.signal,AbortSignal.timeout(12000)])});if(!res.ok)throw Error('接口暂不可用');return res}
 try{
 progress('正在核对日线缓存…')
 async function worker(){while(j<stocks.length&&!ctrl.signal.aborted){
 let {c}=stocks[j++],k=symbol(c)
 if(prior.has(c)){map.set(c,prior.get(c));done++;continue}
 try{let data=(await (await read('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param='+k+',day,,,250,qfq')).json()).data[k]
 let h=data.qfqday||data.day
 if(h?.length)map.set(c,h.map(v=>[v[0],...v.slice(1,6).map(Number)]))}catch{}
 progress('已检查 '+(++done)+' / '+stocks.length+' 只');if(done>=12&&!map.size)throw Error('日线接口无法访问');await new Promise(r=>setTimeout(r,180))
 }}
 await Promise.all(Array.from({length:4},worker))
 progress('正在获取最新报价…')
 for(let i=0;i<stocks.length;i+=60){
 let batch=stocks.slice(i,i+60),raw=await (await read('https://qt.gtimg.cn/q='+batch.map(s=>symbol(s.c)).join(','))).arrayBuffer()
 for(let l of new TextDecoder('gb18030').decode(raw).split(';')){
 let q=l.split('~'),c=q[2],h=map.get(c),item=batch.find(x=>x.c===c)
 if(!item||!h||!/^\d{14}$/.test(q[30]))continue
 let t=q[30].replace(/^(....)(..)(..)(..)(..)(..)$/,'$1-$2-$3 $4:$5:$6'),d=t.slice(0,10)
 if(h.at(-1)[0]>d||prior.has(c)&&h.at(-1)[0]!==d)continue
 h=h.filter(v=>v[0]<d);h.push([d,+q[5],+q[3],+q[33],+q[34],+q[6]/(c.startsWith('68')?100:1)])
 rows.push({c,n:q[1],g:item.g,t,h,ch:+q[32],amount:+q[37]})
 }}
 if(ctrl.signal.aborted||rows.length===0)throw Error()
 setFeed({scope,rows,total:stocks.length,stamp:now()})
 }catch(e){liveFail=(ctrl.signal.aborted?'已取消':'行情连接失败，请通过“导入快照”下载本地刷新脚本')+'。保留此前结果。';ctrl.abort()}
 finally{liveBusy=false;if(page===11)liveView()}
}
