"""使用 AKShare 同步股票池到独立 CSV。历史和盘中均不复权。"""
import argparse
import csv
import datetime as dt
import os
from pathlib import Path
import time
import math

def main():
    import akshare as ak
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--目录', type=Path, default=Path('缓存'))
    p.add_argument('--股票池', type=Path, default=Path('股票池.csv'))
    p.add_argument('--模式', choices=['历史', '快照'], default='历史')
    p.add_argument('--起始', default='20240101')
    args = p.parse_args()
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    with args.股票池.open(encoding='utf-8-sig', newline='') as f:
        pool = {r['代码'].strip().zfill(6): (r['名称'], r['行业']) for r in csv.DictReader(f)}
    if not pool or not all(c.isdigit() and len(c)==6 for c in pool):
        raise ValueError('请检查股票池代码')
    args.目录.mkdir(exist_ok=True, parents=True)
    out = args.目录 / '行情.csv'
    fields = ['日期','代码','名称','行业','收盘','成交量']
    rows = {}
    if out.exists():
        with out.open(encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != fields:
                raise ValueError('已有文件格式不同，请改用其他缓存目录')
            for r in reader:
                rows[r['代码'],r['日期']] = [r[k] for k in fields]
    snap = {}
    if args.模式 == '快照':
        if today.weekday() >= 5:
            raise ValueError('周末请使用历史模式')
        snap = {str(r['代码']).zfill(6):r for r in ak.stock_zh_a_spot_em().to_dict('records')}
    count = 0
    for c,(name,sector) in pool.items():
        try:
            if args.模式 == '快照':
                data = [{'日期':today,'收盘':snap[c]['最新价'],'成交量':snap[c]['成交量']}]
            else:
                time.sleep(0.4)
                data = ak.stock_zh_a_hist(symbol=c,period='daily',start_date=args.起始,
                    end_date=today.strftime('%Y%m%d'),adjust='').to_dict('records')
            if not data:
                raise ValueError('无行情')
            for r in data:
                day = dt.date.fromisoformat(str(r['日期'])[:10]).isoformat()
                price,volume = float(r['收盘']),float(r['成交量'])
                if not (math.isfinite(price) and math.isfinite(volume) and price>0 and volume>=0):
                    raise ValueError('价格或成交量无效')
                rows[c,day] = [day,c,name,sector,price,volume]
                count += 1
        except Exception as error:
            print(c,'更新异常',error)
    if not count:
        raise SystemExit('未取得新行情，原缓存未修改')
    temp = out.with_suffix('.csv.tmp')
    with temp.open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(fields)
        writer.writerows(rows[key] for key in sorted(rows) if key[0] in pool)
    os.replace(temp,out)
    print('写入',count,'条，请在网站导入',out)
if __name__ == '__main__':
    main()
