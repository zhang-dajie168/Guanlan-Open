"""沪深快照与日线缓存。仅使用数字证券代码调用公开行情接口。"""
import csv, time, datetime as dt, re, json, math, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
ROOT=Path(__file__).resolve().parent
CACHE=ROOT/'cache'
CACHE.mkdir(exist_ok=True)
TZ=dt.timezone(dt.timedelta(hours=8))
def now():
    return dt.datetime.now(TZ).strftime('%Y-%m-%d %H:%M:%S')
def write_json(path,data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')),encoding='utf8')
    tmp.replace(path)
def universe(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        a=list(csv.DictReader(f))
    if not a or not {'code','name','class','is_st'}.issubset(a[0]):raise ValueError('请使用原项目 stock_universe.csv')
    rows={r['code']:r for r in a if re.fullmatch('[036][0-9]{5}',r['code'])}
    if not rows:raise ValueError('未找到沪深股票代码')
    return rows
def symbol(c):
    return ('sh' if c.startswith('6') else 'sz')+c
def decode_quotes(text,pool):
    out={}
    for l in text.split(';'):
        a=l.strip().split('~')
        if len(a)<39 or a[2] not in pool:continue
        c=a[2]
        try:
            t=str(dt.datetime.strptime(a[30],'%Y%m%d%H%M%S'))
            r=dict(c=c,n=a[1],g=pool[c]['class'],t=t,st=pool[c]['is_st'].lower()!='false' or 'ST' in a[1].upper(),p=float(a[3]),op=float(a[5]),v=float(a[6]),ch=float(a[32]),high=float(a[33]),low=float(a[34]),amt=float(a[37])*10000)
            if all(math.isfinite(x) for x in r.values() if type(x)==float):out[c]=r
        except (ValueError,IndexError):continue
    return out
def quotes(pool):
    codes=list(pool)
    data={}
    for i in range(0,len(codes),75):
        batch=codes[i:i+75]
        for retry in range(2):
            try:
                with urllib.request.urlopen('https://qt.gtimg.cn/q='+','.join(map(symbol,batch)),timeout=8) as r:
                    data.update(decode_quotes(r.read().decode('gb18030'),pool))
                break
            except Exception as e:
                print('快照批次异常',i,str(e),flush=True)
                time.sleep(.8)
        if i%750==0:print('已获取报价',len(data),flush=True)
        if i>=225 and not data:raise RuntimeError('腾讯报价不可用，旧结果已保留')
        time.sleep(.12)
    if not data:raise RuntimeError('行情为空')
    return data
def valid(q,date):
    return q['t'][:10]==date and q['p']>0 and q['high']>=q['p']>=q['low']>0 and q['v']>0
def reason(q,date,cfg):
    if not q:return '缺报价'
    if not valid(q,date):return '日期或行情无效'
    if cfg['exclude_st'] and q['st']:return 'ST剔除'
    if not cfg['min_price']<=q['p']<=cfg['max_price']:return '价格不符'
    if q['amt']<cfg['min_amount']:return '成交额不足'
    if q['ch']<cfg['min_change']:return '涨幅不足'
    return ''
def sina_daily(c,date,old=None):
    key=symbol(c)
    url='https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol='+key+'&scale=240&ma=no&datalen='+('12' if old else '250')
    with urllib.request.urlopen(url,timeout=9) as r:
        raw=json.load(r)
    if not raw:raise ValueError('无日线')
    with urllib.request.urlopen('https://finance.sina.com.cn/realstock/company/'+key+'/qfq.js',timeout=9) as r:
        body=r.read().decode('utf8',errors='replace')
    obj=json.JSONDecoder().raw_decode(body.split('=',1)[1].lstrip())[0]
    factors=sorted((x['d'],float(x['f'])) for x in obj['data'] if x['d']<=date)
    if not factors:raise ValueError('缺前复权因子')
    out=[]
    for bar in raw:
        d=bar['day']
        if d>=date:continue
        f=next((v for day,v in reversed(factors) if day<=d),None)
        if not f:continue
        out.append([d,*[round(float(bar[k])/f,2) for k in ['open','close','high','low']],float(bar['volume'])/100])
    if not out:raise ValueError('无复权日线')
    if old:
        merged=join_daily(old,out)
        if merged is None:
            return sina_daily(c,date)
        return merged
    return out[-249:]

def join_daily(old,fresh):
    # 复权调整或数据修订导致重合区间不一致时，重新获取整个窗口。
    before={x[0]:x for x in old}
    overlap=[x for x in fresh if x[0]<=old[-1][0]]
    if len(overlap)<2 or overlap[-1][0]!=old[-1][0] or any(before.get(x[0])!=x for x in overlap):
        return None
    return (old+[x for x in fresh if x[0]>old[-1][0]])[-249:]

def cached_daily(path,date):
    try:
        a=json.loads(path.read_text(encoding='utf8'))
        if a and all(len(b)==6 and dt.date.fromisoformat(b[0]).isoformat()<date and
                (i==0 or b[0]>a[i-1][0]) and all(math.isfinite(x) for x in b[1:]) and
                0<b[4]<=min(b[1:3])<=max(b[1:3])<=b[3] and b[5]>=0 for i,b in enumerate(a)):
            return a
    except (OSError,ValueError,TypeError,KeyError,IndexError):
        pass
    return None
def load_daily(codes,date,workers=3,source='sina',*,interactive=False):
    if source=='akshare':import akshare as ak
    path=CACHE/source/date
    path.mkdir(exist_ok=True,parents=True)
    beg=(dt.date.fromisoformat(date)-dt.timedelta(days=420)).strftime('%Y%m%d')
    stop=Event()
    errors={}
    previous=sorted((p for p in path.parent.iterdir() if p.is_dir() and p.name<date),reverse=True)[:5]
    def one(c):
        if stop.is_set():return False
        for attempt in range(2):
            if attempt:time.sleep(1)
            if fetch(c):
                errors.pop(c,None)
                return True
        return False
    def fetch(c):
        f=path/(c+'.json')
        if f.exists() and cached_daily(f,date):return True
        if stop.is_set():return False
        try:
            time.sleep(.23)
            if source=='sina':
                old=None
                for d in previous:
                    if (d/f.name).exists():
                        old=cached_daily(d/f.name,date)
                        if old and len(old)>=249:break
                        old=None
                write_json(f,sina_daily(c,date,old))
                return True
            df=ak.stock_zh_a_hist(symbol=c,period='daily',start_date=beg,end_date=date.replace('-',''),adjust='qfq',timeout=9)
            if df.empty:raise ValueError('空日线')
            h=[[str(d)[:10],float(o),float(p),float(hi),float(lo),float(v)] for d,o,p,hi,lo,v in df[['日期','开盘','收盘','最高','最低','成交量']].tail(251).values]
            if h[-1][0]!=date:raise ValueError('日线未更新到报价日')
            write_json(f,h[:-1][-249:])
            return True
        except Exception as e:
            errors[c]=str(e)[:130]
            return False
    n=bad=0
    with ThreadPoolExecutor(max_workers=workers) as t:
        for ok in t.map(one,codes):
            n+=int(ok)
            bad=0 if ok else bad+1
            if bad>=12:stop.set()
            if n and n%100==0 and ok:print('有效历史缓存',n,'/',len(codes),flush=True)
    print('日线完成',n,'/',len(codes),'失败示例',list(errors.items())[:2],flush=True)
    if not interactive:write_json(CACHE/'errors.json',errors)
