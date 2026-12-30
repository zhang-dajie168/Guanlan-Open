from pathlib import Path
import csv,json,re,sys
out=Path(__file__).resolve().parents[1]/'results'/'本地行情'
out.mkdir(parents=True,exist_ok=True)
base=Path(sys.argv[1]).expanduser() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'data'
ind=base/'industry'
def read(f):
    with f.open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
stocks=read(base/'stocks/stock_universe.csv' if (base/'stocks/stock_universe.csv').exists() else Path(__file__).resolve().parents[1]/'cache/auto-pool.csv')
assert len(set(r['code'] for r in stocks))==len(stocks)
for name,subset in [('全部',stocks),('非ST',[x for x in stocks if x['is_st']=='False']),('银行试用',[x for x in stocks if x['class']=='银行' and x['is_st']=='False'])]:
    dest=out/('股票池_'+name+'.csv')
    with dest.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['代码','名称','行业'])
        for x in subset:
            assert re.fullmatch(r'\d{6}',x['code']) and x['class'] and x['name']
            w.writerow([x['code'],x['name'],x['class']])
    print(name,len(read(dest)))
if not any(ind.glob("industry_composite_ranking_*.csv")):
    raise SystemExit("未找到行业综合排名，请先按 README.md 生成排名或传入原项目 data 目录。")
rank=read(sorted(ind.glob('industry_composite_ranking_*.csv'))[-1])
data=[]
for x in rank:
    name=x['板块']
    assert '/' not in name
    h=sorted(read(ind/'history'/(name+'_daily.csv')),key=lambda r:r['date'])
    h=[[r['date'],float(r['close'])] for r in h if r['date']<=x['历史最新日期']]
    assert h[-1][0]==x['历史最新日期'] and abs(h[-1][1]-float(x['收盘价']))<.01
    assert abs(sum(v for d,v in h[-20:])/20-float(x['MA20']))<.01
    data.append(dict(n=name,i=int(x['综合排名']),v=[float(x[k]) for k in ['综合评分','历史趋势评分','实时预筛评分','趋势一致性评分','5日涨幅','20日涨幅']],s=x['综合状态'],yes=x['候选观察']=='True',h=h,t=x['获取时间']))
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>行业研究 · 本地快照</title>
<style>body{margin:auto;max-width:1250px;padding:3vw;background:#f2f5fa;font:16px/1.65 sans-serif;color:#192e47}h1,h2{margin:0}p{color:#526681;margin:5px 0 15px}section{padding:20px;background:white;border-radius:16px;margin:18px 0;overflow:auto}input,select,button{font:inherit;border:1px solid #dae2ed;background:white;border-radius:8px;padding:6px 12px;color:#194caa;margin:4px;max-width:92%}button,tr{cursor:pointer}button:hover,tr:hover,.active{background:#e9f2ff}svg{width:100%;max-height:275px;min-width:540px}table{width:100%;white-space:nowrap;text-align:right;border-collapse:collapse;font-size:15px}td,th{padding:10px;border-bottom:1px solid #eef1f4}th{color:#607188}strong{color:#1261c4}small{font-size:14px}</style>
<h1>行业研究 · 本地快照</h1><p id="meta"></p><section><h2 id="name"></h2><p id="stats"></p><select id="period"><option>60</option><option>120</option><option>239</option></select> 个交易日　<span style="color:#215dea">收盘</span>　<span style="color:#e18415">20日均线</span>　<span style="color:#009780">60日均线</span><div id="plot"></div></section>
<section><input id="q" placeholder="搜索行业"><select id="kind"><option>全部行业</option><option>候选观察</option></select><span id="count"></span><p>点击行业查看走势。综合评分按历史趋势 40%、实时预筛 40%、一致性 20% 加权。候选观察仅反映项目规则。</p>
<table><thead><tr><th>排名</th><th>行业</th><th>综合</th><th>历史趋势</th><th>实时预筛</th><th>一致性</th><th>5日涨幅</th><th>20日涨幅</th><th>状态</th></tr></thead><tbody></tbody></table></section>
<script>const data=DATAJSON,el=id=>document.getElementById(id),fmt=x=>x.toFixed(2),safe=t=>t.replaceAll('&','&amp;').replaceAll('<','&lt;')
let cur=data[0]
el('meta').textContent=data.length+' 个行业　日线截至 '+cur.h.at(-1)[0]+'　快照采集于 '+cur.t+'　·　离线数据'
function chart(){
let a=cur.h.map(([d,p],i,h)=>[d,p,...[20,60].map(n=>i+1<n?null:h.slice(i+1-n,i+1).reduce((s,r)=>s+r[1],0)/n)]).slice(-Number(el('period').value))
let v=a.flatMap(r=>r.slice(1)).filter(x=>x!==null),min=Math.min(...v),max=Math.max(...v),y=p=>220-200*(p-min)/(max-min||1),x=i=>85+i*885/(a.length-1||1)
el('name').textContent=cur.n+'　综合排名 '+cur.i
el('stats').textContent='收盘 '+fmt(a.at(-1)[1])+'　20日均线 '+fmt(a.at(-1)[2])+'　60日均线 '+fmt(a.at(-1)[3])+'　'+cur.s+(cur.yes?' · 候选观察':'')
el('plot').innerHTML='<svg viewBox="0 0 1000 260" fill="#68768b">'+[0,.25,.5,.75,1].map(f=>'<text x="1" y="'+(225-f*200)+'">'+fmt(min+f*(max-min))+'</text><path d="M85 '+(220-f*200)+'h885" stroke="#e1e6ed"/>').join('')+['#215dea','#e18415','#009780'].map((c,j)=>'<polyline fill="none" stroke="'+c+'" stroke-width="2.7" points="'+a.map((r,i)=>r[j+1]===null?'':x(i)+','+y(r[j+1])).join(' ')+'"/>').join('')+'<text x="85" y="252">'+a[0][0]+'</text><text x="880" y="252">'+a.at(-1)[0]+'</text></svg>'
}
function list(reset){
let a=data.filter(r=>r.n.includes(el('q').value.trim())&&(!el('kind').selectedIndex||r.yes))
if(reset&&a.length)cur=a[0]
el('count').textContent=a.length+' 个行业'
document.querySelector('tbody').innerHTML=a.map(r=>'<tr class="'+(r===cur?'active':'')+'" onclick="cur=data['+data.indexOf(r)+'];list(false)"><td>'+r.i+'</td><td><strong>'+safe(r.n)+'</strong></td>'+r.v.map((n,i)=>'<td>'+fmt(n)+(i>=4?'%':'')+'</td>').join('')+'<td>'+safe(r.s)+(r.yes?' · 候选':'')+'</td></tr>').join('')
document.querySelector('section').hidden=!a.length
if(a.length)chart()
}
el('period').onchange=chart
el('kind').onchange=el('q').oninput=()=>list(true)
list(true)</script></html>"""
(out/'行业看板.html').write_text(html.replace('DATAJSON',json.dumps(data,ensure_ascii=False,allow_nan=False).replace('<',r'\u003c')),encoding='utf8')
print('行业数',len(data))
