from datetime import datetime
from pathlib import Path
import logging

import pandas as pd

from core.config import DATA_DIR
from core.industry_analysis import score_industry_summary

logger = logging.getLogger(__name__)

INDUSTRY_DIR = DATA_DIR / "industry"

# 综合评分权重
HISTORY_WEIGHT = 0.40
REALTIME_WEIGHT = 0.40
CONSISTENCY_WEIGHT = 0.20

# 候选观察门槛：不是买入信号
CANDIDATE_HISTORY_MIN = 50
CANDIDATE_REALTIME_MIN = 60
CANDIDATE_CONSISTENCY_MIN = 55

# 明显短期强、中期弱的背离识别门槛
DIVERGENCE_HISTORY_MAX = 50
DIVERGENCE_REALTIME_MIN = 70


def _latest_file(pattern):
    """获取指定模式下最新的CSV文件。"""
    files = sorted(INDUSTRY_DIR.glob(pattern))

    if not files:
        raise FileNotFoundError(
            f"没有找到文件：{INDUSTRY_DIR / pattern}"
        )

    return files[-1]


def _validate_unique_names(df, column, source_name):
    """检查行业名称是否为空或重复。"""
    if column not in df.columns:
        raise KeyError(
            f"{source_name}缺少必要字段：{column}"
        )

    if df[column].isna().any():
        raise ValueError(
            f"{source_name}存在行业名称空值"
        )

    if df[column].astype(str).str.strip().eq("").any():
        raise ValueError(
            f"{source_name}存在空白行业名称"
        )

    duplicated = df[column].duplicated()

    if duplicated.any():
        names = df.loc[duplicated, column].tolist()
        raise ValueError(
            f"{source_name}存在重复行业名称：{names[:10]}"
        )


def _calculate_consistency(history_score, realtime_score):
    """
    双周期一致性评分。

    50%：两个周期评分的接近程度。
    50%：两个周期中较弱一方的得分。

    这样既奖励方向一致，也要求两个周期本身具有一定强度。
    """
    difference = abs(history_score - realtime_score)

    alignment_score = max(0.0, 100.0 - difference)
    weaker_score = min(history_score, realtime_score)

    return (
        alignment_score * 0.50
        + weaker_score * 0.50
    )


def _classify_industry(row):
    """判断行业综合状态，严格区分短期强势与中期趋势。"""
    history_score = row["历史趋势评分"]
    realtime_score = row["实时预筛评分"]
    consistency_score = row["趋势一致性评分"]
    trend_state = row["趋势状态"]
    return_20d = row["20日涨幅"]

    # 短期强势，但中期趋势尚未恢复
    if (
        history_score < DIVERGENCE_HISTORY_MAX
        and realtime_score >= DIVERGENCE_REALTIME_MIN
    ):
        return "短期强势/中期偏弱"

    # 双周期共振：中期趋势必须真正转强
    if (
        history_score >= 60
        and realtime_score >= 60
        and consistency_score >= 65
        and trend_state == "强势趋势"
        and return_20d >= 0
    ):
        return "双周期共振"

    if (
        history_score >= 50
        and realtime_score >= 50
        and consistency_score >= 55
    ):
        return "趋势改善观察"

    if realtime_score >= 70 and history_score < 50:
        return "短期反弹观察"

    return "弱势/等待"


def _classify_risk(row):
    """生成行业背离风险提示。"""
    history_score = row["历史趋势评分"]
    realtime_score = row["实时预筛评分"]
    consistency_score = row["趋势一致性评分"]

    if (
        history_score < DIVERGENCE_HISTORY_MAX
        and realtime_score >= DIVERGENCE_REALTIME_MIN
    ):
        return "高：短期与中期明显背离"

    if consistency_score < 40:
        return "较高：双周期评分差异较大"

    if history_score < 40:
        return "中高：中期趋势偏弱"

    if realtime_score < 40:
        return "中：当日实时强度偏弱"

    return "一般：继续跟踪"


def _is_candidate(row):
    """严格筛选候选观察行业，不代表买入信号。"""
    if row["综合评分"] < 65:
        return False

    if row["历史趋势评分"] < 60:
        return False

    if row["实时预筛评分"] < 60:
        return False

    if row["趋势一致性评分"] < 65:
        return False

    if row["趋势状态"] != "强势趋势":
        return False

    if row["20日涨幅"] < 0:
        return False

    if row["综合状态"] != "双周期共振":
        return False

    return True


def run_industry_composite(top_n=20, save=True):
    """
    运行90行业综合评分。

    返回：
        ranking：完整综合排名
        top：综合评分前N名
        candidates：通过候选观察门槛的行业
        quality：数据质量报告
    """
    if not isinstance(top_n, int) or top_n <= 0:
        raise ValueError("top_n必须是正整数")

    # 1. 读取最新历史排名和实时行业汇总
    history_file = _latest_file(
        "industry_history_ranking_*.csv"
    )

    realtime_file = _latest_file(
        "industry_summary_*.csv"
    )

    history = pd.read_csv(
        history_file,
        encoding="utf-8-sig"
    )

    realtime_raw = pd.read_csv(
        realtime_file,
        encoding="utf-8-sig"
    )

    # 2. 检查必要字段
    history_required = {
        "板块",
        "历史最新日期",
        "历史趋势评分",
        "趋势状态",
        "评分覆盖权重",
    }

    realtime_required = {
        "板块",
        "涨跌幅",
        "净流入",
        "总成交额",
        "上涨家数占比",
    }

    missing_history = history_required - set(history.columns)
    missing_realtime = realtime_required - set(realtime_raw.columns)

    if missing_history:
        raise KeyError(
            f"历史排名缺少字段：{sorted(missing_history)}"
        )

    if missing_realtime:
        raise KeyError(
            f"实时行业数据缺少字段：{sorted(missing_realtime)}"
        )

    # 3. 检查行业名称
    _validate_unique_names(
        history, "板块", "历史排名数据"
    )

    _validate_unique_names(
        realtime_raw, "板块", "实时行业数据"
    )

    # 4. 计算实时评分
    realtime = score_industry_summary(
        realtime_raw.copy()
    )

    if "实时预筛评分" not in realtime.columns:
        raise KeyError(
            "实时评分结果缺少实时预筛评分字段"
        )

    _validate_unique_names(
        realtime, "板块", "实时评分结果"
    )

    # 5. 检查历史和实时行业匹配情况
    history_names = set(history["板块"].astype(str))
    realtime_names = set(realtime["板块"].astype(str))

    history_only = sorted(history_names - realtime_names)
    realtime_only = sorted(realtime_names - history_names)

    if history_only or realtime_only:
        raise ValueError(
            "历史与实时行业名单不一致。\n"
            f"仅存在于历史排名：{history_only[:20]}\n"
            f"仅存在于实时数据：{realtime_only[:20]}"
        )

    # 6. 合并数据
    realtime_columns = [
        "板块",
        "涨跌幅",
        "净流入",
        "总成交额",
        "上涨家数占比",
        "实时预筛评分",
        "评分覆盖权重",
        "预筛排名",
        "预筛评级",
        "获取时间",
    ]

    realtime_columns = [
        column for column in realtime_columns
        if column in realtime.columns
    ]

    # 避免合并后评分覆盖权重字段重名
    realtime_merge = realtime[
        realtime_columns
    ].copy()

    realtime_merge = realtime_merge.rename(
        columns={
            "评分覆盖权重": "实时评分覆盖权重",
            "预筛排名": "实时预筛排名",
        }
    )

    merged = history.merge(
        realtime_merge,
        on="板块",
        how="inner",
        validate="one_to_one",
    )

    if len(merged) != len(history):
        raise ValueError(
            f"合并行业数量异常：历史{len(history)}，"
            f"合并后{len(merged)}"
        )

    # 7. 数值清洗
    score_columns = [
        "历史趋势评分",
        "实时预筛评分",
    ]

    for column in score_columns:
        merged[column] = pd.to_numeric(
            merged[column],
            errors="coerce"
        )

    if merged[score_columns].isna().any().any():
        raise ValueError(
            "历史评分或实时评分存在缺失值，停止综合排名"
        )

    for column in score_columns:
        if not merged[column].between(0, 100).all():
            raise ValueError(
                f"{column}存在0至100范围之外的数值"
            )

    # 8. 计算双周期一致性评分
    merged["趋势一致性评分"] = merged.apply(
        lambda row: _calculate_consistency(
            row["历史趋势评分"],
            row["实时预筛评分"],
        ),
        axis=1,
    )

    # 9. 计算综合评分
    merged["综合评分"] = (
        merged["历史趋势评分"] * HISTORY_WEIGHT
        + merged["实时预筛评分"] * REALTIME_WEIGHT
        + merged["趋势一致性评分"] * CONSISTENCY_WEIGHT
    ).round(2)

    merged["趋势一致性评分"] = (
        merged["趋势一致性评分"].round(2)
    )

    # 10. 生成综合状态和风险提示
    merged["综合状态"] = merged.apply(
        _classify_industry,
        axis=1,
    )

    merged["风险提示"] = merged.apply(
        _classify_risk,
        axis=1,
    )

    merged["候选观察"] = merged.apply(
        _is_candidate,
        axis=1,
    )

    # 11. 排名
    ranking = merged.sort_values(
        by=[
            "综合评分",
            "历史趋势评分",
            "实时预筛评分",
        ],
        ascending=[False, False, False],
    ).reset_index(drop=True)

    ranking.insert(
        0,
        "综合排名",
        range(1, len(ranking) + 1),
    )

    top = ranking.head(top_n).copy()

    candidates = ranking[
        ranking["候选观察"]
    ].copy()

    # 12. 数据质量报告
    quality = pd.DataFrame([
        {
            "检查项目": "历史行业数量",
            "结果": len(history),
            "状态": "通过",
        },
        {
            "检查项目": "实时行业数量",
            "结果": len(realtime),
            "状态": "通过",
        },
        {
            "检查项目": "合并后行业数量",
            "结果": len(ranking),
            "状态": "通过",
        },
        {
            "检查项目": "历史评分缺失数量",
            "结果": int(ranking["历史趋势评分"].isna().sum()),
            "状态": "通过",
        },
        {
            "检查项目": "实时评分缺失数量",
            "结果": int(ranking["实时预筛评分"].isna().sum()),
            "状态": "通过",
        },
        {
            "检查项目": "行业名称重复数量",
            "结果": int(ranking["板块"].duplicated().sum()),
            "状态": "通过",
        },
        {
            "检查项目": "候选观察行业数量",
            "结果": len(candidates),
            "状态": "统计",
        },
    ])

    # 13. 保存结果
    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S"
    )

    if save:
        INDUSTRY_DIR.mkdir(
            parents=True,
            exist_ok=True,
        )

        ranking_file = INDUSTRY_DIR / (
            f"industry_composite_ranking_{timestamp}.csv"
        )

        top_file = INDUSTRY_DIR / (
            f"industry_composite_top{top_n}_{timestamp}.csv"
        )

        candidates_file = INDUSTRY_DIR / (
            f"industry_composite_candidates_{timestamp}.csv"
        )

        quality_file = INDUSTRY_DIR / (
            f"industry_composite_quality_{timestamp}.csv"
        )

        ranking.to_csv(
            ranking_file,
            index=False,
            encoding="utf-8-sig",
        )

        top.to_csv(
            top_file,
            index=False,
            encoding="utf-8-sig",
        )

        candidates.to_csv(
            candidates_file,
            index=False,
            encoding="utf-8-sig",
        )

        quality.to_csv(
            quality_file,
            index=False,
            encoding="utf-8-sig",
        )

        print("\n综合评分报告已保存：")
        print("完整排名：", ranking_file.resolve())
        print("前N行业：", top_file.resolve())
        print("候选观察：", candidates_file.resolve())
        print("质量报告：", quality_file.resolve())

    # 14. 打印结果
    print("\n========== 行业综合评分 ==========")
    print("历史数据文件：", history_file.name)
    print("实时数据文件：", realtime_file.name)
    print("历史行业数量：", len(history))
    print("实时行业数量：", len(realtime))
    print("综合排名数量：", len(ranking))
    print("候选观察行业：", len(candidates))

    print("\n========== 综合排名前20 ==========")

    display_columns = [
        "综合排名",
        "板块",
        "综合评分",
        "历史趋势评分",
        "实时预筛评分",
        "趋势一致性评分",
        "5日涨幅",
        "20日涨幅",
        "涨跌幅",
        "趋势状态",
        "综合状态",
        "风险提示",
        "候选观察",
    ]

    display_columns = [
        column for column in display_columns
        if column in ranking.columns
    ]

    print(
        ranking[display_columns]
        .head(top_n)
        .to_string(index=False)
    )

    print("\n========== 综合状态统计 ==========")
    print(
        ranking["综合状态"]
        .value_counts()
        .to_string()
    )

    print("\n========== 候选观察行业 ==========")

    if candidates.empty:
        print("当前没有行业达到候选观察门槛。")
    else:
        print(
            candidates[
                [
                    "综合排名",
                    "板块",
                    "综合评分",
                    "历史趋势评分",
                    "实时预筛评分",
                    "趋势一致性评分",
                    "综合状态",
                ]
            ].to_string(index=False)
        )

    return ranking, top, candidates, quality


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    run_industry_composite(
        top_n=20,
        save=True,
    )
