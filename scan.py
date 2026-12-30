"""收集快照、逐股核对、生成独立的全市场报告。"""
import argparse,os
from collections import Counter
from level2 import classify
import pandas as pd
from indicators import calculate_indicators
from scoring import calculate_stock_score
from market import cached_daily,ROOT,CACHE,quotes,now,valid,reason,universe,load_daily,write_json,math,csv,json,Path

RESULTS=ROOT/'results'
RESULTS.mkdir(exist_ok=True)
HEAD='代码 名称 行业 二级行业 报价时间 最新价 涨跌幅% 成交额万元 技术分 评级 MA5 MA20 MA60 五日量比 二十日量比 RSI14 MACD ATR14 趋势分 动能分 成交量分 风险分 结果 原因'.split()
def settings():
    cfg=json.loads((ROOT/('config.json' if (ROOT/'config.json').exists() else 'config.example.json')).read_text(encoding='utf-8-sig'))
    if not (0<=cfg['min_score']<=100 and 0<=cfg['min_price']<=cfg['max_price'] and cfg['min_volume_ratio']>=0 and cfg['min_amount']>=0 and cfg['source'] in ('sina','akshare') and cfg['history_mode'] in ('eligible','all') and 1<=cfg['workers']<=5):
        raise ValueError('请检查 config.json 参数范围')
    return cfg

def volume_lots(q):
    # 腾讯快照存在股和手两种单位。用成交额 / 成交量校验，日线统一为手。
    if q['v']<=0 or q['p']<=0:raise ValueError('无有效成交量')
    ratio=q['amt']/q['v']/q['p']
    if .45<ratio<2:return q['v']/100
    if 45<ratio<200:return q['v']
    raise ValueError('快照成交量单位无法确认')

def evaluate(row,q,history,cfg):
    q=dict(q,v=volume_lots(q))
    h=history[-249:]+[[q['t'][:10],q['op'],q['p'],q['high'],q['low'],q['v']]]
    if len(h)<60:raise ValueError('不足60根日线')
    if any((i and v[0]<=h[i-1][0]) or not all(math.isfinite(p) and p>0 for p in v[1:5]) or not math.isfinite(v[5]) or v[5]<0 for i,v in enumerate(h)):
        raise ValueError('日期或价格异常')
    df=calculate_indicators(pd.DataFrame(h,columns=['日期','开盘','收盘','最高','最低','成交量']))
    x=df.iloc[-1]
    s=calculate_stock_score(df)
    if s['指标覆盖率']!=100:raise ValueError('指标不全')
    base=sum(v[5] for v in h[-6:-1])/5
    if not base:raise ValueError('前五日无量')
    ratio=q['v']/base
    row.update({'技术分':s['技术评分'],'评级':s['评级'],'五日量比':round(ratio,5),'二十日量比':round(x.VOL_RATIO,5),
                **{k:round(float(x[k]),6) for k in ['MA5','MA20','MA60','RSI14','MACD','ATR14']},
                **{k+'分':s[k+'评分'] for k in ['趋势','动能','成交量','风险']}})
    why=[]
    if s['技术评分']<cfg['min_score']:why.append('技术分不足')
    if round(x.MA5,10)<=round(x.MA20,10):why.append('短均线未高于长均线')
    if ratio<cfg['min_volume_ratio']:why.append('五日量比不足')
    return why

def save_csv(f,rows):
    with f.open('w',encoding='utf-8-sig',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=HEAD)
        writer.writeheader()
        for row in rows:
            writer.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v) for k,v in row.items()})

def run(pool_path=None,reuse=False,offline=False,refresh=True):
    if not pool_path:
        from daily import POOL,BASE
        pool_path=POOL if POOL.exists() else BASE
    if not pool_path.is_file():
        raise SystemExit('请先运行 python daily.py pool 或通过 --pool 指定自有名单')
    pool=universe(pool_path)
    cfg=settings()
    def save_quotes(qs):
        if os.getenv('GUANLAN_DAY'):
            day=os.environ['GUANLAN_DAY']
            stamp=os.environ.get('GUANLAN_MIN','09:30')
            if sum(valid(q,day) and q['t'][11:16]>=stamp for q in qs.values())<len(pool)*.90:
                raise RuntimeError('当日报价时间或有效覆盖率不足九成，保留上次结果')
        write_json(CACHE/'quotes.json',qs)
    if reuse or offline:
        qs=json.loads((CACHE/'quotes.json').read_text(encoding='utf8'))
    else:
        qs=quotes(pool)
        save_quotes(qs)
    qs={k:r for k,r in qs.items() if k in pool}
    if not qs:raise RuntimeError('快照与股票池无交集')
    date=Counter(x['t'][:10] for x in qs.values()).most_common(1)[0][0]
    secondary,classification=classify(pool,date,not offline)
    def refill():
        codes=[c for c,r in qs.items() if not reason(r,date,cfg) or (cfg['history_mode']=='all' and valid(r,date))]
        print('请求历史范围',len(codes),flush=True)
        load_daily(codes,date,cfg['workers'],cfg['source'])
    if not offline:
        refill()
        if refresh:
            new=quotes(pool)
            if len(new)>=len(qs)*.98 and max(x['t'][:10] for x in new.values())==date:
                qs=new
                save_quotes(qs)
                refill()
            else:print('二次报价覆盖不足或跨日，使用首次快照')
    print('正在核对日线并评分',flush=True)
    data=[]
    files=CACHE/cfg['source']/date
    hist={}
    for c in qs:
        p=files/(c+'.json')
        if p.is_file():
            try:hist[c]=json.loads(p.read_text(encoding='utf8'))
            except (ValueError,OSError):pass
    prev=Counter(h[-1][0] for h in hist.values() if h).most_common(1)
    for c,meta in pool.items():
        q=qs.get(c)
        why=reason(q,date,cfg)
        row={'代码':c,'名称':meta['name'],'行业':meta['class'],'二级行业':secondary.get(c,'未分类'),'结果':'初筛剔除','原因':why}
        if q:row.update({'名称':q['n'],'报价时间':q['t'],'最新价':q['p'],'涨跌幅%':q['ch'],'成交额万元':round(q['amt']/10000,2)})
        if why in ('缺报价','日期或行情无效'):row['结果']='报价不可用'
        elif not why or cfg['history_mode']=='all':
            try:
                h=hist.get(c)
                if not h:raise ValueError('日线不可用')
                if prev and h[-1][0]!=prev[0][0]:raise ValueError('日线末日不一致')
                fails=evaluate(row,q,h,cfg)
                if not why:row.update({'结果':'未入选' if fails else '入选','原因':'、'.join(fails) or '全部通过'})
            except Exception as e:
                if not why:row.update({'结果':'待核验','原因':str(e)[:80]})
        data.append(row)
    data.sort(key=lambda r:(['入选','未入选','待核验','初筛剔除','报价不可用'].index(r['结果']),-r.get('技术分',-1),-r.get('涨跌幅%',-1000),r['代码']))
    ts=[q['t'] for q in qs.values() if valid(q,date)]
    if not ts:raise RuntimeError('无有效行情，保留历史结果')
    summary=dict(classification=classification,total=len(data),quoted=len(qs),valid=len(ts),date=date,first=min(ts),last=max(ts),generated=now(),prev=prev[0][0] if prev else None,counts=dict(Counter(r['结果'] for r in data)),config=cfg,scored=sum('技术分' in r for r in data))
    # 复用已取得的日线，包括未入选和此前扫描过的股票。
    candles={}
    for row in data:
        c=row['代码']
        if c not in hist or row['结果']=='报价不可用':continue
        history=cached_daily(files/(c+'.json'),date)
        if not history:continue
        q=qs[c]
        try:lots=volume_lots(q)
        except ValueError:continue
        if not q['low']<=q['op']<=q['high']:continue
        candles[c]=history[-249:]+[[date,q['op'],q['p'],q['high'],q['low'],lots]]
    if os.getenv('GUANLAN_DAY') and summary['counts'].get('待核验',0)>max(0,summary['scored']*.10):
        raise RuntimeError('待核验日线过多，保留上次成功报告')
    report=dict(summary=summary,rows=data,candles=candles)
    name=summary['generated'].replace('-','').replace(' ','_').replace(':','')
    folder=RESULTS/name
    folder.mkdir(exist_ok=True)
    save_csv(folder/'全市场明细.csv',data)
    save_csv(folder/'最终入选.csv',[r for r in data if r['结果']=='入选'])
    save_csv(folder/'异常清单.csv',[r for r in data if r['结果'] in ('待核验','报价不可用')])
    write_json(folder/'summary.json',summary)
    tpl=ROOT/'web/index.html'
    if tpl.exists():
        page=tpl.read_text(encoding='utf8').replace('<script src="candles.js?v=8"></script>', '<script>'+(ROOT/'web/candles.js').read_text(encoding='utf8')+'</script>').replace('/*REPORT*/null',json.dumps(report,ensure_ascii=False,allow_nan=False).replace('<','\\u003c'))
        (folder/'全市场报告.html').write_text(page,encoding='utf8')
    write_json(RESULTS/'latest.json',report)
    print(summary,flush=True)
    return summary
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--pool',type=Path)
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--reuse',action='store_true')
    parser.add_argument('--single',action='store_true')
    args=parser.parse_args()
    run(args.pool,args.reuse,args.offline,not args.single)
