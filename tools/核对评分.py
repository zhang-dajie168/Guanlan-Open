from pathlib import Path
import sys,json,csv,pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from scoring import calculate_stock_score
from indicators import calculate_indicators
out=Path(__file__).resolve().parents[1]/'results'/'本地行情'
out.mkdir(parents=True,exist_ok=True)
a=[]
for x in json.loads((out/'个股快照.json').read_text(encoding='utf8'))['rows']:
 df=calculate_indicators(pd.DataFrame(x['h'],columns=['日期','开盘','收盘','最高','最低','成交量']))
 r=df.iloc[-1]
 s=calculate_stock_score(df)
 ratio=r.成交量/df.成交量.iloc[-6:-1].mean()
 passold=r.MA5>r.MA20 and x['ch']>=0 and ratio>=1
 a.append([x['c'],x['n'],s['最终评分'],s['评级'],r.收盘,x['ch'],round(r.MA5,3),round(r.MA20,3),round(r.MA60,3),round(r.VOL_RATIO,3),round(ratio,3),'通过' if passold else '未通过',x['t'],s['趋势评分'],s['动能评分'],s['成交量评分'],s['风险评分']])
a.sort(key=lambda v:(-v[2],-v[5]))
with (out/'个股筛选.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow('代码 名称 技术分 评级 最新价 涨跌幅百分比 MA5 MA20 MA60 当日量除20日均量 当日量除前五日均量 原策略 报价时间 趋势 动能 成交量 风险'.split());w.writerows(a)
print('A级',sum(x[2]>=80 for x in a),'原策略',sum(x[11]=='通过' for x in a))
for x in a[:10]:print(*x)
