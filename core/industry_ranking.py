from datetime import datetime
import logging

import pandas as pd

from core.config import DATA_DIR
from core.industry import INDUSTRY_HISTORY_DIR
from core.industry_analysis import score_industry_history

logger = logging.getLogger(__name__)

INDUSTRY_DIR = DATA_DIR / "industry"


def load_all_industry_histories():
    """加载行业历史数据，并生成质量报告。"""
    files = sorted(INDUSTRY_HISTORY_DIR.glob("*_daily.csv"))

    if not files:
        raise FileNotFoundError("没有找到行业历史缓存")

    histories = {}
    quality_records = []

    for file in files:
        name = file.stem.replace("_daily", "")

        try:
            df = pd.read_csv(file, encoding="utf-8-sig")

            required = {"date", "close", "amount"}
            missing = required - set(df.columns)
            if missing:
                raise ValueError(f"缺少字段：{missing}")

            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df["close"] = pd.to_numeric(df["close"], errors="coerce")
            df["amount"] = pd.to_numeric(df["amount"], errors="coerce")

            df = (
                df.dropna(subset=["date", "close"])
                .sort_values("date")
                .drop_duplicates("date", keep="last")
                .reset_index(drop=True)
            )

            amount_rate = df["amount"].notna().mean() if len(df) else 0
            valid = len(df) >= 61 and amount_rate >= 0.8

            quality_records.append({
                "行业": name,
                "记录数": len(df),
                "最新日期": (
                    df["date"].max().strftime("%Y-%m-%d")
                    if not df.empty else ""
                ),
                "成交额有效率": round(amount_rate * 100, 2),
                "状态": "合格" if valid else "不合格",
            })

            if valid:
                histories[name] = df

        except Exception as e:
            quality_records.append({
                "行业": name,
                "记录数": 0,
                "最新日期": "",
                "成交额有效率": 0,
                "状态": f"读取失败：{e}",
            })

    return histories, pd.DataFrame(quality_records)


def run_industry_ranking(top_n=20, save=True):
    """执行全部行业历史趋势评分和排名。"""
    if top_n <= 0:
        raise ValueError("top_n必须大于0")

    histories, quality = load_all_industry_histories()

    if not histories:
        raise RuntimeError("没有可用于评分的行业数据")

    latest_dates = {
        pd.to_datetime(df["date"]).max()
        for df in histories.values()
    }

    if len(latest_dates) != 1:
        raise ValueError(f"行业历史日期不一致：{sorted(latest_dates)}")

    ranking = score_industry_history(histories)

    ranking = ranking.sort_values(
        "历史趋势评分", ascending=False
    ).reset_index(drop=True)

    ranking["历史趋势排名"] = range(1, len(ranking) + 1)
    top = ranking.head(top_n).copy()

    if save:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        ranking_file = INDUSTRY_DIR / f"industry_history_ranking_{timestamp}.csv"
        top_file = INDUSTRY_DIR / f"industry_history_top{top_n}_{timestamp}.csv"
        quality_file = INDUSTRY_DIR / f"industry_history_quality_{timestamp}.csv"

        ranking.to_csv(ranking_file, index=False, encoding="utf-8-sig")
        top.to_csv(top_file, index=False, encoding="utf-8-sig")
        quality.to_csv(quality_file, index=False, encoding="utf-8-sig")

        print("\\n报告已保存：")
        print("完整排名：", ranking_file)
        print("前20行业：", top_file)
        print("质量报告：", quality_file)

    print("\\n========== 行业历史趋势分析 ==========")
    print("缓存文件数：", len(list(INDUSTRY_HISTORY_DIR.glob("*_daily.csv"))))
    print("有效行业数：", len(histories))
    print("统一交易日期：", next(iter(latest_dates)).strftime("%Y-%m-%d"))
    print("排名数量：", len(ranking))

    columns = [
        "历史趋势排名", "板块", "历史趋势评分",
        "趋势结构得分", "5日涨幅", "20日涨幅",
        "成交额活跃度", "趋势状态",
    ]

    print("\\n========== 历史趋势前20名 ==========")
    print(top[columns].to_string(index=False))

    return ranking, top, quality


if __name__ == "__main__":
    run_industry_ranking(top_n=20, save=True)
