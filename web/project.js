let project=null,chosen=0,span=60,filterText='',mode='',order=0,projectFolder
const projectCols=['板块','综合评分','历史趋势评分','实时预筛评分','趋势一致性评分','涨跌幅','5日涨幅','20日涨幅','综合状态','候选观察','历史最新日期','获取时间']
function readTable(t){
 const lines=t.replace(/^\uFEFF/,'').trim().split(/\r?\n/),split=l=>l.split(/,(?=(?:[^"]*"[^"]*")*[^"]*$)/).map(x=>x.trim().replace(/^"|"$/g,'').replaceAll('""','"')),keys=split(lines.shift())
 return lines.filter(Boolean).map(l=>{let v=split(l);return Object.fromEntries(keys.map((k,i)=>[k,v[i]||'']))})
}
function buildProject(files){
 const file=Object.keys(files).filter(k=>/^industry_composite_ranking_\d{8}_\d{6}\.csv$/.test(k)).sort().pop()
 if(!file)throw Error('未找到综合排名，请选择包含 industry 的 data 目录，或单独选择 industry 目录。')
 const raw=readTable(files[file])
 if(!raw.length||raw.some(r=>projectCols.some(k=>!r[k])||projectCols.slice(1,8).some(k=>!Number.isFinite(+r[k]))))throw Error('综合排名字段不完整，请检查项目导出文件。')
 let problems=[],names=new Set()
 const list=raw.map((r,id)=>{
 let name=r.板块
 if(names.has(name))throw Error('排名出现重复行业，未覆盖上次分析。')
 names.add(name)
 let hist=readTable(files[name+'_daily.csv']||'').filter(x=>x.date&&x.date<=r.历史最新日期&&Number(x.close)>0).map(x=>[x.date,+x.close]).sort((a,b)=>a[0].localeCompare(b[0]))
 if(hist.length<60||hist.at(-1)?.[0]!==r.历史最新日期||new Set(hist.map(v=>v[0])).size!==hist.length)problems.push(name+' 日线缺失、重复或未对齐')
 let tests=[['综合评分 ≥ 65',+r.综合评分>=65],['历史趋势 ≥ 60',+r.历史趋势评分>=60],['实时预筛 ≥ 60',+r.实时预筛评分>=60],['一致性 ≥ 65',+r.趋势一致性评分>=65],['强势趋势',r.趋势状态==='强势趋势'],['20 日涨幅 ≥ 0',+r['20日涨幅']>=0],['双周期共振',r.综合状态==='双周期共振']]
 let yes=/^(true|1|是)$/i.test(r.候选观察)
 if(tests.every(t=>t[1])!==yes)problems.push(name+' 本地候选标记与参考条件不同，采用原标记')
 return {r,id,name,hist,tests,yes}
 })
 let stocks=readTable(files['stock_universe.csv']||'').filter(x=>/^\d{6}$/.test(x.code)&&x.name&&x.class),mapping=readTable(files['industry_mapping_manual.csv']||'')
 if(stocks.length!==new Set(stocks.map(x=>x.code)).size)throw Error('股票池代码重复，请检查原始文件。')
 if(new Set(raw.map(r=>r.获取时间)).size>1||new Set(raw.map(r=>r.历史最新日期)).size>1)problems.push('各行业数据时间不一致，请查看原表。')
 return {file,list,stocks,pending:mapping.filter(x=>x.status==='待人工确认').length,problems}
}
function restoreProject(){

 let req=db.transaction('data').objectStore('data').get('analysis')
 req.onsuccess=()=>{project=req.result||null;if(window.projectInput){try{let bundled=buildProject(window.projectInput);if(!project||project.file<=bundled.file)project=bundled}catch(e){toast(e.message)}}render()};req.onerror=()=>render()
}
const wanted=n=>/^(industry_composite_ranking_\d{8}_\d{6}|industry_mapping_manual|stock_universe|.+_daily)\.csv$/.test(n)&&!/^\d{6}_daily/.test(n)
async function loadProject(items){
 let msg=$('#projectMessage')
 msg.textContent='正在检查项目文件…'
 try{
 let files={}
 for(let f of items)if(wanted(f.name))files[f.name]=await f.text()
 let next=buildProject(files)
 if(project&&next.file<project.file&&!confirm('所选排名早于当前版本，确认查看旧版本？'))return msg.textContent='保留当前分析'
 project=next;chosen=order=0;mode=filterText='';render()
 if(db){let tx=db.transaction('data','readwrite');tx.objectStore('data').put(project,'analysis');tx.oncomplete=()=>toast('已读取 '+project.list.length+' 个行业');tx.onabort=()=>toast('本次分析有效，浏览器未保存缓存')}
 }catch(e){msg.textContent=e.message||'目录读取失败，请改用选择目录'}
}
async function refreshProject(){
 try{
 if(!projectFolder)projectFolder=await window.showDirectoryPicker({mode:'read'})
 let files=[]
 async function scan(dir){for await(let item of dir.values()){
 if(item.kind==='directory'&&['industry','history','stocks','data'].includes(item.name))await scan(item)
 if(item.kind==='file'&&wanted(item.name))files.push(await item.getFile())
 }}
 await scan(projectFolder);await loadProject(files)
 }catch(e){projectFolder=null;if(e.name!=='AbortError')$('#projectMessage').textContent='无法关联，请使用“选择目录”读取 data。'}
}
function projectPage(){
 const directory='<label class="button" style="margin:0">'+ic(7)+'选择目录<input type="file" webkitdirectory multiple hidden style="display:none" onchange="loadProject([...this.files]);this.value=\'\'"></label><label class="button" style="margin:0">选择文件<input type="file" multiple accept=".csv" style="display:none" onchange="loadProject([...this.files]);this.value=\'\'"></label>'
 main.innerHTML='<header><div><div class="tools"><button id="menu" onclick="side.className=\'show\'">'+ic(14)+'</button><h1>行业分析</h1>'+tag(project?'本地快照':'等待读取',project?'green':'gold')+'</div><div class="sub" id="asof"></div></div><div class="tools">'+directory+(window.showDirectoryPicker?btn(projectFolder?'重新读取':'关联目录','refreshProject()','primary',10):'')+'</div></header><div id="projectMessage" class="up"></div><div id="analysis"></div>'
 let root=$('#analysis')
 if(!project){$('#asof').textContent='观澜量化 · 本地项目'
 root.innerHTML='<section class="welcome"><div class="ico blue">'+ic(2)+'</div><h2>读取本地行业排名与日线</h2><p>选择项目中的 <b>data</b> 目录，可同时读取行业排名、日线和股票名单。只选择 <b>industry</b> 也能分析行业。文件在浏览器中处理，不上传。</p>'+directory+'<p>自动采用文件名时间最新的综合排名，按原项目候选标记展示。数据与个股工作区分开保存。</p></section><section><h3>个股工作区'+btn('进入工作台概览','go(0)','link')+'</h3><p>已有个股行情、参数和回测功能仍可单独使用。行业分析不会改写个股股票池。</p></section>';return}
 let {list,stocks,pending,problems,file}=project,n=list.length,first=list[0].r,count=fn=>list.filter(x=>fn(x.r)).length,up=count(r=>+r.涨跌幅>0),down=count(r=>+r.涨跌幅<0),neg=count(r=>+r.涨跌幅>0&&+r['20日涨幅']<0),positive=count(r=>+r['20日涨幅']>0),ma=count(r=>r['收盘在MA20上方']==='True'),yes=list.filter(x=>x.yes),best=list.slice().sort((a,b)=>b.r.涨跌幅-a.r.涨跌幅)[0],div=count(r=>r.综合状态==='短期强势/中期偏弱')
 $('#asof').textContent='日线截至 '+first.历史最新日期+'　行情快照 '+first.获取时间
 root.innerHTML='<div class="metrics">'+[['快照上涨',up,'下跌 '+down+' · 持平 '+(n-up-down),3,'red'],['20 日涨幅为正',positive,'收盘高于 20 日均线 '+ma,2,'blue'],['短强中弱',div,'按项目综合状态统计',6,'gold'],['候选观察',yes.length,'共 '+n+' 个行业',4,'green']].map(([t,v,m,i,c])=>'<section class="metric"><div class="tools"><span class="ico '+c+'">'+ic(i)+'</span>'+t+'</div><div class="big">'+v+' <small>个行业</small></div><small>'+m+'</small></section>').join('')+'</div><section class="conclusion"><h3>本期解读'+btn('只看候选','candidateOnly()','link')+'</h3><p>'+ (up?up+' 个上涨行业中，<b>'+neg+' 个</b>近 20 日累计下跌（日线口径）。':'本期没有上涨行业。')+'快照涨幅排名第一的是 <b>'+esc(best.name)+'</b>（'+color(+best.r.涨跌幅)+'），其历史 20 日涨幅为 '+color(+best.r['20日涨幅'])+'。'+(yes.length?'项目筛出的观察行业为 <b>'+yes.map(x=>esc(x.name)).join('、')+'</b>。':'没有行业通过全部观察条件。')+'</p><small>历史趋势占 40%，实时预筛占 40%，趋势一致性占 20%。候选标记取自本地综合排名。快照涨跌幅未计入较早的日线。</small></section><div id="focus"></div><section class="table"><h3>行业综合排名<div class="tools"><input aria-label="搜索行业" style="width:135px" id="findSector" placeholder="搜索行业" oninput="filterText=this.value.trim();ranking()"><select aria-label="综合状态" id="stage" onchange="mode=this.value;ranking()"><option value="">全部状态</option>'+opts(['候选观察',...unique(list.map(x=>x.r.综合状态))],mode)+'</select><select aria-label="排序" onchange="order=this.selectedIndex;ranking()" id="sortBy">'+opts(['综合排名','快照涨幅','20日涨幅','历史趋势','实时预筛'])+'</select>'+btn('导出','exportRank()','',11)+'</div></h3><div id="rankRows"></div></section><section><h3>数据核对'+btn('清除项目缓存','clearProject()','link')+'</h3><p>'+esc(file)+'<br>已载入 '+list.reduce((a,x)=>a+x.hist.length,0)+' 条行业日线。'+(problems.length?esc(problems.join('，')):'日线日期与排名已对齐。')+'</p><p>'+(stocks.length?'个股名单 '+stocks.length+' 只，申万行业 '+unique(stocks.map(x=>x.class)).length+' 个。':'未加载股票名单，选择上级 data 目录可补充。')+(pending?pending+' 项行业映射待确认。':'')+'行业指数与个股分开处理，股票名单不含个股价格。</p>'+(stocks.length?'<div class="tools">'+btn('导出非 ST 股票池','projectStocks(true)')+btn('导出全部股票池','projectStocks(false)')+btn('选取股票建池','pickPool()','primary')+'</div>':'')+'</section>'
 $('#findSector').value=filterText;$('#sortBy').selectedIndex=order;focusSector(chosen,false);ranking()
}
function clearProject(){if(confirm('仅清除浏览器中的项目分析，保留个股工作区和本地文件？')){if(db)db.transaction('data','readwrite').objectStore('data').delete('analysis');project=null;projectFolder=null;render()}}
function projectStocks(noST){download(project.stocks.filter(x=>!noST||x.is_st.toLowerCase()==='false').map(x=>[x.code,x.name,x.class]),['代码','名称','行业'],noST?'非ST股票池':'股票池')}
function candidateOnly(){mode='候选观察';filterText='';$('#findSector').value='';$('#stage').value=mode;ranking();if(filtered().length)focusSector(filtered()[0].id,true);else $('#rankRows').scrollIntoView()}
function filtered(){let by=['综合排名','涨跌幅','20日涨幅','历史趋势评分','实时预筛评分'][order];return project.list.filter(x=>x.name.includes(filterText)&&(!mode||(mode==='候选观察'?x.yes:x.r.综合状态===mode))).sort((a,b)=>order?b.r[by]-a.r[by]:a.id-b.id)}
function exportRank(){let a=filtered(),keys=Object.keys(project.list[0].r);download(a.map(x=>keys.map(k=>x.r[k])),keys,'行业排名')}
function ranking(){
 let a=filtered();$('#rankRows').innerHTML=a.length?table(['行业','综合分','历史趋势','实时预筛','一致性','快照涨幅','5日涨幅','20日涨幅','综合状态'],a.map(x=>[btn((x.id+1)+'　'+esc(x.name),'focusSector('+x.id+',true)','link'),'<b>'+fix(+x.r.综合评分)+'</b>',...[ '历史趋势评分','实时预筛评分','趋势一致性评分'].map(k=>fix(+x.r[k])),...['涨跌幅','5日涨幅','20日涨幅'].map(k=>color(+x.r[k])),tag(esc(x.r.综合状态),x.yes?'green':'')])):blank('没有匹配行业')
}
function focusSector(i,jump){
 chosen=i;let {r,hist,name,tests,yes}=project.list[i],fail=tests.filter(x=>!x[1]).map(x=>x[0]),h=hist.slice(-span)
 let target=$('#focus')
 target.innerHTML='<div class="pair"><section><h3>'+esc(name)+' · 走势<div class="tabs">'+[20,60,120,240].map(n=>btn(n===240?'近一年':n+'日','span='+n+';focusSector(chosen,false)',n===span?'on':'')).join('')+'</div></h3><p>收盘 '+fix(+r.收盘价)+'　20 日均线 '+fix(+r.MA20)+'　60 日均线 '+fix(+r.MA60)+'</p><div id="curve"></div></section><section><h3>候选条件 '+tag(yes?'候选观察':'未入选',yes?'green':'')+'</h3><p>'+esc(name)+' · 综合 '+fix(+r.综合评分)+' 分 · '+esc(r.趋势状态)+'</p>'+tests.map(([t,ok])=>'<div class="row criterion">'+t+tag(ok?'通过':'未通过',ok?'green':'gold')+'</div>').join('')+'<small>按本地项目当前七项条件核对</small></section></div>'
 plot($('#curve'),h.map(x=>x[0]),[{n:'区间累计涨幅',h}])
 if(jump)target.scrollIntoView({behavior:'smooth'})
}
function pickPool(){
 modal('从项目名单选取股票','<p>按申万行业筛选。行业分类与同花顺板块不完全对应，未自动套用行业信号。'+(S.demo?'确认后将移除演示池。':'与现有股票按代码合并，已有股票保留原名称、分类和行情。')+'</p><label>申万行业<select id="pickClass" onchange="poolSize()"><option value="">全部行业</option>'+opts(unique(project.stocks.map(x=>x.class)).sort())+'</select></label><label>范围<select id="pickST" onchange="poolSize()"><option>仅非 ST 股票</option><option>全部股票</option></select></label><p id="sizeNote"></p>'+btn('确认建池','applyPool()','primary'))
 poolSize()
}
function poolSize(){
 let a=project.stocks.filter(x=>(!$('#pickClass').value||$('#pickClass').value===x.class)&&($('#pickST').selectedIndex||x.is_st.toLowerCase()==='false'))
 $('#sizeNote').textContent='符合条件 '+a.length+' 只。仅导入名单，选股和回测需另行导入个股日线。'
 return a
}
function applyPool(){
 let items=poolSize()
 if(!items.length)return
 if(S.demo){let params=S.params;S=empty();S.params=params}
 let seen=new Set(S.stocks.map(x=>x.c))
 for(let x of items)if(!seen.has(x.code))S.stocks.push({n:x.name,c:x.code,g:x.class,h:[]})
 S.groups=unique([...S.groups,...S.stocks.map(x=>x.g)])
 if(S.source==='尚未导入')S.source='本地股票名单'
 dlg.close();go(1);save('已合并项目股票名单')
}
