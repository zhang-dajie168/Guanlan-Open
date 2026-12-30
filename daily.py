"""自动任务与收盘复盘。所有数据留在项目目录。"""
import sys, json, csv, datetime as dt, time
from collections import Counter
from market import ROOT, CACHE, now, write_json, universe
OUT=ROOT/'results'
OUT.mkdir(exist_ok=True)
CAL=CACHE/'calendar.json'
POOL=CACHE/'auto-pool.csv'
BASE=ROOT/'data/stocks/stock_universe.csv'
PLAN={'08:30':'更新股票池','09:35':'开盘扫描','10:00':'早盘扫描','11:30':'午间扫描',
      '14:30':'尾盘扫描','15:15':'收盘扫描','16:00':'行业排名','16:30':'每日复盘'}

def read(path,default):
    try:return json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):return default

def calendar():
    import akshare as ak
    dates=sorted(set(str(d)[:10] for d in ak.tool_trade_date_hist_sina()['trade_date']))
    today=now()[:10]
    if len(dates)<1000 or dates[-1]<today or len([d for d in dates if d[:4]==today[:4]])<150:
        raise ValueError('交易日历覆盖不足')
    write_json(CAL,{'updated':today,'days':dates})
    print('交易日历已更新至',dates[-1])

def trading(day,dates):
    if dt.date.fromisoformat(day).weekday()>4:return False
    if not dates or not dates[0]<=day<=dates[-1]:return None
    return day in dates

def pool():
    import akshare as ak
    from core.stock_universe import _validate_universe
    data,_=_validate_universe(ak.stock_classify_sina(symbol='申万行业'))
    old=universe(POOL) if POOL.exists() else {}
    if len(data)<max(4000,len(old)*.95) or data['class'].nunique()<20:
        raise ValueError('股票池覆盖不足，保留旧名单')
    tmp=POOL.with_suffix('.tmp')
    data.to_csv(tmp,index=False,encoding='utf-8-sig')
    if len(universe(tmp))!=len(data):raise ValueError('股票池代码异常')
    tmp.replace(POOL)
    print('已核验股票池',len(data),'只，新增',len(set(data.code)-set(old)),'只')

def industry():
    from core.industry import get_industry_summary,get_industry_history
    from core.industry_ranking import run_industry_ranking
    from core.industry_composite import run_industry_composite
    import pandas as pd
    day=now()[:10]
    days=[d for d in read(CAL,{})['days'] if d<=day]
    if not days or days[-1]!=day:raise ValueError('今日交易日未确认')
    names=get_industry_summary()['板块'].dropna().unique()
    if len(names)<30:raise ValueError('行业覆盖异常')
    bad=[]
    for i,name in enumerate(names,1):
        if '/' in name or chr(92) in name:raise ValueError('无效行业名称')
        try:
            h=get_industry_history(symbol=name,start_date=days[-240].replace('-',''),end_date=day.replace('-',''))
            if len(h)<61 or str(h.date.max())[:10]!=day:bad.append(name)
        except Exception:bad.append(name)
        print('行业日线',i,'/',len(names),'待核验',len(bad),flush=True)
        if len(bad)>=8:break
        time.sleep(2)
    if bad:raise ValueError('行业日线未齐：'+'、'.join(bad))
    run_industry_ranking()
    ranking=run_industry_composite()[0]
    if any(pd.to_datetime(ranking['历史最新日期']).dt.strftime('%Y-%m-%d')!=day):
        raise ValueError('行业排名含旧日线')
    write_json(OUT/'industry.json',dict(date=day,top=ranking['板块'].head(8).tolist()))
    print('行业排名已生成',len(ranking),'个行业')

def closes():
    # 只使用实际报价时间，避免将重复运行或盘中报告当作多个交易日。
    found={}
    for path in sorted(OUT.glob('????????_??????/summary.json')):
        s=read(path,{})
        day=s.get('date')
        csvpath=path.parent/'全市场明细.csv'
        if not day or not csvpath.exists() or s.get('valid',0)<.9*s['total']:continue
        if s.get('counts',{}).get('待核验'):continue
        if s['first'][:16]<day+' 15:00' or s['last'][:10]!=day:continue
        if day not in found or s['last']>=found[day][0]:found[day]=(s['last'],csvpath)
    return found

def review(required=None):
    dates=read(CAL,{}).get('days',[])
    files=closes()
    anchors=sorted(set(files)&set(dates))
    if not anchors or (required and anchors[-1]!=required):raise ValueError('尚无当日完整收盘报告，请在收盘后扫描')
    day=anchors[-1]
    dates=dates[:dates.index(day)+1]
    snapshots={}
    for d in dates[-11:]:
        if d not in files:continue
        with files[d][1].open(encoding='utf-8-sig') as f:
            snapshots[d]={r['代码']:r for r in csv.DictReader(f) if r['结果']!='报价不可用' and r['最新价']}
    def picks(d):
        return {c for c,r in snapshots[d].items() if r['结果']=='入选'}
    selected=picks(day)
    prior=dates[-2] if len(dates)>1 and dates[-2] in snapshots else None
    valid=set(snapshots[day])&set(snapshots[prior]) if prior else set()
    previously=picks(prior) if prior else set()
    changes={'新增':sorted((selected-previously)&valid),'连续':sorted(previously&selected),
             '退出':sorted((previously-selected)&valid),'缺少对照':sorted((previously|selected)-valid)}
    stats=[]
    detail=[]
    for n in (1,3,5,10):
        base=dates[-1-n] if len(dates)>n else None
        values=[]
        if base in snapshots:
            for code in sorted(picks(base)):
                old=snapshots[base][code]
                current=snapshots[day].get(code)
                change=None
                if current:
                    change=(float(current['最新价'])/float(old['最新价'])-1)*100
                    values.append(change)
                detail.append([day,n,base,code,old['名称'],old['最新价'],current['最新价'] if current else '',round(change,3) if current else ''])
        stats.append(dict(n=n,base=base,count=len(values),total=len(picks(base)) if base in snapshots else None,
                          mean=round(sum(values)/len(values),2) if values else None))
    groups=Counter(snapshots[day][c]['行业'] for c in selected)
    data=dict(date=day,prior=prior,total=len(selected),changes=changes,stats=stats,groups=groups.most_common(8))
    folder=OUT/'复盘'/day
    folder.mkdir(parents=True,exist_ok=True)
    for name,rows in [('历史表现',[['截止日','交易日数','入选日','代码','名称','入选收盘价','当前收盘价','价格变化%']]+detail),
                      ('名单变化',[['状态','代码','名称']]+[[k,c,(snapshots[day].get(c) or snapshots[prior][c])['名称']] for k,a in changes.items() for c in a])]:
        with (folder/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            csv.writer(f).writerows([["'"+v if isinstance(v,str) and v.startswith(('=','+','@','-')) else v for v in line] for line in rows])
    write_json(folder/'复盘.json',data)
    write_json(OUT/'review.json',data)
    print('复盘完成',day,len(selected),'只入选')
if __name__=='__main__':
    {'calendar':calendar,'pool':pool,'industry':industry,'review':lambda:review(now()[:10])}[sys.argv[1]]()
