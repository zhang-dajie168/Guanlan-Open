"""申万 2021 二级行业。只按个股生效日匹配，不从一级行业推断。"""
import csv,io,json,sys,datetime as dt
from pathlib import Path
from market import CACHE,now,write_json

SOURCE='https://www.swsresearch.com/swindex/pdf/SwClass2021/StockClassifyUse_stock.xls'
FILE=CACHE/'sw-history.json'
MANUAL=CACHE/'二级行业.csv'
# 代码表由使用者在本地提供，不随项目再分发。
def local_codes():
    path=CACHE/'行业代码.csv'
    if not path.exists():return {}
    with path.open(encoding='utf-8-sig',newline='') as f:
        return {x['行业代码'][:4]:(x['一级行业'],x['二级行业']) for x in csv.DictReader(f)
                if x.get('二级行业') and x.get('行业代码','').endswith('00')}

def prepare(df):
    import pandas as pd
    columns=['股票代码','计入日期','行业代码','更新日期']
    data=df[columns].copy()
    for column in ('计入日期','更新日期'):
        data[column]=pd.to_datetime(data[column],errors='coerce').dt.strftime('%Y-%m-%d')
    data=data.dropna().sort_values(['计入日期','更新日期'])
    items={}
    for c,start,code,updated in data.itertuples(index=False,name=None):
        c=str(c).zfill(6)
        if c.isdigit() and len(c)==6 and c[0] in '036':
            items.setdefault(c,[]).append([start,str(code)[:4]])
    return dict(fetched=now(),updated=data['更新日期'].max(),items=items)

def match(dataset,pool,day):
    result={}
    codes=local_codes()
    for c,meta in pool.items():
        history=dataset.get('items',{}).get(c,[])
        key=next((key for start,key in reversed(history) if start<=day),None)
        parent,name=codes.get(key,(None,None))
        if parent and parent==meta['class']:
            result[c]=name
    return result

def save(data,pool):
    today=now()[:10]
    result=match(data,pool,today)
    if len(result)<.95*len(pool) or len(data['items'])<4000:
        raise ValueError('申万分类覆盖不足，保留上次缓存')
    if FILE.exists():
        try:old=json.loads(FILE.read_text(encoding='utf8'))
        except (ValueError,OSError):old={}
        if old.get('updated','')>data['updated']:raise ValueError('接口数据早于现有缓存')
    write_json(FILE,data)
    return data

def fetch(pool):
    import pandas as pd,requests
    from akshare.utils.cons import headers
    r=requests.get(SOURCE,headers=headers,timeout=(6,16))
    r.raise_for_status()
    return save(prepare(pd.read_excel(io.BytesIO(r.content),dtype=str)),pool)

def classify(pool,day,online=False):
    try:data=json.loads(FILE.read_text(encoding='utf8'))
    except (ValueError,OSError):data={}
    status='' if local_codes() else '按需导入二级行业表，见 README'
    if online and local_codes() and data.get('fetched','')[:10]!=now()[:10]:
        try:data=fetch(pool)
        except Exception as e:
            print('二级行业更新异常',type(e).__name__,flush=True)
            status='更新失败，使用已有分类' if data else '更新失败，暂无分类'
    result=match(data,pool,day)
    manual={}
    allowed=set(local_codes().values())
    if MANUAL.exists():
        try:
            with MANUAL.open(encoding='utf-8-sig',newline='') as f:
                for row in csv.DictReader(f):
                    c=row['代码'].strip().zfill(6)
                    first=row['一级行业'].strip()
                    second=row['二级行业'].strip()
                    if c in pool and first==pool[c]['class'] and (not allowed or (first,second) in allowed) and second and len(second)<=40 and not any(x in second for x in '<>'):
                        if c in manual and manual[c]!=second:raise ValueError('重复代码')
                        manual[c]=second
        except (KeyError,AttributeError,ValueError,OSError):
            manual={}
            status='手工分类文件异常，已忽略'
    result.update(manual)
    return result,dict(matched=len(result),count=len(set(result.values())),updated=data.get('updated'),
                       manual=len(manual),status=status)

if __name__=='__main__':
    import pandas as pd
    from market import universe
    pool=universe(CACHE/'auto-pool.csv' if (CACHE/'auto-pool.csv').exists() else Path(__file__).parent/'data/stocks/stock_universe.csv')
    if len(sys.argv)>1:
        p=Path(sys.argv[1])
        source=pd.read_csv(p,dtype=str) if p.suffix=='.csv' else pd.read_excel(p,dtype=str)
        save(prepare(source),pool)
    else:fetch(pool)
    print(classify(pool,now()[:10])[1])
