import sys,csv,json,time,datetime,re,urllib.request
from pathlib import Path
import concurrent.futures
project=Path(__file__).resolve().parents[1]
out=Path(__file__).resolve().parents[1]/'results'/'本地行情'
out.mkdir(parents=True,exist_ok=True)
sector=sys.argv[1] if len(sys.argv)>1 else '银行'
pool={x['code']:x for x in csv.DictReader((project/('cache/auto-pool.csv' if (project/'cache/auto-pool.csv').exists() else 'data/stocks/stock_universe.csv')).open(encoding='utf-8-sig')) if x['class']==sector and x['is_st']=='False' and re.fullmatch('[0-9]{6}',x['code'])}
if not pool:raise SystemExit('行业为空')
def get(url):
    for i in range(3):
        try:
            with urllib.request.urlopen(url,timeout=10) as r:return r.read()
        except Exception:
            if i==2:raise
            time.sleep(1)
def sym(c):return ('sh' if c[0]=='6' else 'sz')+c
cache=out/'个股快照.json'
today=str(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date())
prior={x['c']:x['h'] for x in json.loads(cache.read_text(encoding='utf8'))['rows'] if x['t'][:10]==today} if cache.exists() else {}
def hist(c):
    if c in prior:return prior[c]
    try:
        time.sleep(.19)
        key=sym(c)
        data=json.loads(get('https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param='+key+',day,,,250,qfq'))['data'][key]
        return (data.get('qfqday') or data['day'])[-250:]
    except Exception as e:print(c,e);return []
with concurrent.futures.ThreadPoolExecutor(4) as t: hs=dict(zip(pool,t.map(hist,pool)))
codes=list(pool)
qs={}
for i in range(0,len(codes),60):
    for line in get('https://qt.gtimg.cn/q='+','.join(map(sym,codes[i:i+60]))).decode('gb18030').splitlines():
        a=line.split('~')
        if len(a)>34:qs[a[2]]=a
stamp=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
rows=[]
for c,s in pool.items():
    q=qs.get(c)
    if not q or not hs[c]:print('缺行情',c);continue
    p=float(q[3]);v=float(q[6]);d=datetime.datetime.strptime(q[30],'%Y%m%d%H%M%S')
    h=[[r[0],*map(float,r[1:6])] for r in hs[c] if r[0]<d.date().isoformat()]
    h.append([str(d.date()),float(q[5]),p,float(q[33]),float(q[34]),v])
    rows.append(dict(c=c,n=q[1],g=sector,h=h,t=str(d),ch=float(q[32])))
if not rows:raise SystemExit('接口未返回有效行情，保留原快照')
print('读取',stamp,len(rows),len(pool),min(r['t'] for r in rows),max(r['t'] for r in rows))
(out/'个股快照.json').write_text(json.dumps(dict(rows=rows,stamp=stamp,scope=sector,total=len(pool)),ensure_ascii=False),encoding="utf8")
