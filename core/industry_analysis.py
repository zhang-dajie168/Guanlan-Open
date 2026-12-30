import logging
from datetime import datetime

import pandas as pd

from core.industry import get_industry_summary, INDUSTRY_DIR

logger = logging.getLogger(__name__)

# 实时预筛评分权重
REALTIME_WEIGHTS = {
    "涨跌幅": 35,
    "净流入": 20,
    "总成交额": 20,
    "上涨家数占比": 25,
}


def score_industry_summary(summary: pd.DataFrame) -> pd.DataFrame:
    """
    对行业实时排名进行相对评分。

    注意：
    1. 这是实时预筛分数，不代表完整趋势评分。
    2. 净流入仅用于同一数据源内部排序。
    3. 缺失指标不按0分处理，而是按有效指标重新分配权重。
    """
    if summary is None or summary.empty:
        raise ValueError("行业排名数据为空")

    required = ["板块", "涨跌幅", "上涨家数占比"]
    missing = [c for c in required if c not in summary.columns]

    if missing:
        raise ValueError(f"行业排名缺少必要字段：{missing}")

    result = summary.copy()

    score_columns = []

    for column, weight in REALTIME_WEIGHTS.items():
        if column not in result.columns:
            continue

        values = pd.to_numeric(result[column], errors="coerce")

        # 相对百分位：数值越高，排名分数越高
        percentile = values.rank(pct=True, method="average") * 100

        score_column = f"{column}_得分"
        result[score_column] = percentile
        score_columns.append((score_column, weight))

    if not score_columns:
        raise RuntimeError("没有可用于评分的有效指标")

    weighted_sum = pd.Series(0.0, index=result.index)
    available_weight = pd.Series(0.0, index=result.index)

    for column, weight in score_columns:
        valid = result[column].notna()
        weighted_sum.loc[valid] += result.loc[valid, column] * weight
        available_weight.loc[valid] += weight

    result["实时预筛评分"] = (
        weighted_sum / available_weight.where(available_weight > 0)
    ).round(2)

    result["评分覆盖权重"] = available_weight
    result["预筛排名"] = (
        result["实时预筛评分"]
        .rank(ascending=False, method="min")
        .astype("Int64")
    )

    def get_grade(score):
        if pd.isna(score):
            return "数据不足"
        if score >= 80:
            return "强势"
        if score >= 65:
            return "偏强"
        if score >= 50:
            return "中性"
        return "偏弱"

    result["预筛评级"] = result["实时预筛评分"].apply(get_grade)

    result = result.sort_values(
        ["实时预筛评分", "涨跌幅"],
        ascending=[False, False],
    ).reset_index(drop=True)

    result["评分类型"] = "实时预筛评分"
    result["评分时间"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    return result


def get_top_industries(
    top_n: int = 20,
    summary: pd.DataFrame = None,
    save: bool = True,
) -> pd.DataFrame:
    """
    获取实时预筛排名靠前的行业。

    summary不传入时，自动获取同花顺行业综合排名。
    """
    if top_n <= 0:
        raise ValueError("top_n必须大于0")

    if summary is None:
        summary = get_industry_summary(save=True)

    ranked = score_industry_summary(summary)

    result = ranked.head(top_n).copy()

    if save:
        filename = INDUSTRY_DIR / (
            "industry_preliminary_top"
            + str(top_n)
            + "_"
            + datetime.now().strftime("%Y%m%d_%H%M%S")
            + ".csv"
        )

        result.to_csv(
            filename,
            index=False,
            encoding="utf-8-sig",
        )

        logger.info("行业预筛排名已保存：%s", filename)

    return result


def score_industry_history(
    histories: dict,
) -> pd.DataFrame:
    """
    对多个行业历史日线进行横向趋势评分。

    histories格式：
    {
        "软件开发": DataFrame,
        "IT服务": DataFrame,
    }

    历史评分维度：
    趋势结构30分、中短期动能30分、成交活跃度15分。

    注意：行业间百分位评分依赖本次传入的行业样本，
    小样本测试结果不能直接当作90行业最终排名。
    """
    if not histories:
        raise ValueError("行业历史数据不能为空")

    records = []

    for name, df in histories.items():
        if df is None or df.empty:
            continue

        required = ["date", "close", "amount"]
        missing = [c for c in required if c not in df.columns]

        if missing:
            logger.warning("%s 缺少字段：%s", name, missing)
            continue

        data = df.copy()
        data["date"] = pd.to_datetime(data["date"], errors="coerce")

        for col in ["close", "amount"]:
            data[col] = pd.to_numeric(data[col], errors="coerce")

        data = (
            data.dropna(subset=["date", "close"])
            .sort_values("date")
            .drop_duplicates("date", keep="last")
            .reset_index(drop=True)
        )

        if len(data) < 61:
            logger.warning("%s 历史数据不足61条", name)
            continue

        close = data["close"]
        amount = data["amount"]

        latest = data.iloc[-1]
        last_close = float(latest["close"])

        ma20 = close.rolling(20).mean().iloc[-1]
        ma60 = close.rolling(60).mean().iloc[-1]

        ret5 = (last_close / close.iloc[-6] - 1) * 100
        ret20 = (last_close / close.iloc[-21] - 1) * 100

        # 最近交易日成交额 / 前20个交易日平均成交额
        previous_amount = amount.iloc[-21:-1].dropna()
        latest_amount = latest["amount"]

        if (
            pd.notna(latest_amount)
            and latest_amount > 0
            and len(previous_amount) >= 15
            and previous_amount.mean() > 0
        ):
            amount_ratio = float(
                latest_amount / previous_amount.mean()
            )
        else:
            amount_ratio = float("nan")

        # 趋势结构：收盘价高于MA20占50%，高于MA60占30%，
        # MA20高于MA60占20%。
        trend_score = (
            (50 if last_close > ma20 else 0)
            + (30 if last_close > ma60 else 0)
            + (20 if ma20 > ma60 else 0)
        )

        records.append({
            "板块": name,
            "历史最新日期": latest["date"],
            "收盘价": last_close,
            "MA20": float(ma20),
            "MA60": float(ma60),
            "5日涨幅": float(ret5),
            "20日涨幅": float(ret20),
            "成交额活跃度": amount_ratio,
            "趋势结构得分": trend_score,
            "收盘在MA20上方": last_close > ma20,
            "收盘在MA60上方": last_close > ma60,
            "MA20在MA60上方": ma20 > ma60,
        })

    if not records:
        raise RuntimeError("没有足够有效的行业历史数据")

    result = pd.DataFrame(records)

    # 横向百分位：仅在本次有效样本内比较。
    result["5日动能得分"] = (
        result["5日涨幅"].rank(pct=True) * 100
    )
    result["20日动能得分"] = (
        result["20日涨幅"].rank(pct=True) * 100
    )
    result["中短期动能得分"] = (
        result["5日动能得分"] + result["20日动能得分"]
    ) / 2

    result["成交活跃度得分"] = (
        result["成交额活跃度"].rank(pct=True) * 100
    )

    weights = {
        "趋势结构得分": 30,
        "中短期动能得分": 30,
        "成交活跃度得分": 15,
    }

    weighted_sum = pd.Series(0.0, index=result.index)
    available_weight = pd.Series(0.0, index=result.index)

    for column, weight in weights.items():
        valid = result[column].notna()
        weighted_sum.loc[valid] += result.loc[valid, column] * weight
        available_weight.loc[valid] += weight

    result["历史趋势评分"] = (
        weighted_sum / available_weight.where(available_weight > 0)
    ).round(2)

    result["评分覆盖权重"] = available_weight
    result["历史趋势排名"] = (
        result["历史趋势评分"]
        .rank(ascending=False, method="min")
        .astype("Int64")
    )

    def get_trend_status(row):
        if (
            row["收盘在MA20上方"]
            and row["收盘在MA60上方"]
            and row["MA20在MA60上方"]
        ):
            return "强势趋势"

        if (
            row["收盘在MA20上方"]
            or row["5日涨幅"] > 0
        ):
            return "反弹观察"

        return "弱势趋势"

    result["趋势状态"] = result.apply(get_trend_status, axis=1)

    result = result.sort_values(
        "历史趋势评分",
        ascending=False,
    ).reset_index(drop=True)

    result["评分类型"] = "历史趋势评分"

    return result
