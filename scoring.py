"""公开示例：趋势、动能、成交量和风险各占 25 分。"""
import math

def calculate_stock_score(indicator_df,market_environment=None):
    if indicator_df.empty:
        raise ValueError('缺少指标')
    r=indicator_df.iloc[-1]
    keys=['收盘','MA5','MA20','MA60','RSI14','DIF','DEA','ATR14','VOL_RATIO']
    if not all(math.isfinite(float(r[k])) for k in keys) or r['收盘']<=0:
        raise ValueError('示例评分所需指标不全')
    parts={
        '趋势评分':15*int(r.MA5>r.MA20)+10*int(r.MA20>r.MA60),
        '动能评分':15*int(r.DIF>r.DEA)+10*int(45<=r.RSI14<=70),
        '成交量评分':max(0,min(25,int(r.VOL_RATIO*16))),
        '风险评分':max(0,min(25,25-int(r.ATR14/r['收盘']*500)))
    }
    score=sum(parts.values())
    return dict(parts,技术评分=score,最终评分=score,指标覆盖率=100,
                评级='A' if score>=80 else 'B' if score>=70 else 'C' if score>=60 else 'D')
