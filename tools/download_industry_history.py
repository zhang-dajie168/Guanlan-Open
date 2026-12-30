import argparse
import time
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# 将项目根目录加入Python模块搜索路径
BASE_DIR = Path(__file__).resolve().parents[1]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pandas as pd

from core.industry import get_industry_history, INDUSTRY_HISTORY_DIR


BASE_DIR = Path(__file__).resolve().parents[1]
IND = BASE_DIR / "data" / "industry"
TODAY = datetime.now(timezone(timedelta(hours=8))).date()
START_DATE = (TODAY - timedelta(days=365)).strftime("%Y%m%d")
END_DATE = TODAY.strftime("%Y%m%d")

REQUEST_INTERVAL = 3
BATCH_INTERVAL = 5


def load_industries():
    latest = max(IND.glob("industry_summary_*.csv"), default=None)
    if latest:
        df = pd.read_csv(latest, encoding="utf-8-sig")
    else:
        df = pd.read_csv(IND / "industry_mapping_manual.csv", encoding="utf-8-sig")
        df = df.rename(columns={"ths_industry": "板块"})

    if "板块" not in df.columns:
        raise ValueError("行业名单缺少板块字段")

    names = (
        df["板块"]
        .dropna()
        .astype(str)
        .str.strip()
        .drop_duplicates()
        .tolist()
    )

    if not names or any("/" in n or chr(92) in n or n in (".", "..", "") for n in names):
        raise ValueError("行业名单为空或包含无效名称")

    return names


def check_cache(name):
    path = INDUSTRY_HISTORY_DIR / f"{name}_daily.csv"

    if not path.exists():
        return False, "没有缓存"

    try:
        df = pd.read_csv(path, encoding="utf-8-sig")

        required = {"date", "close", "amount"}
        if not required.issubset(df.columns):
            return False, "缺少必要字段"

        dates = pd.to_datetime(df["date"], errors="coerce").dropna()
        unique_dates = dates.drop_duplicates()

        if len(unique_dates) < 61:
            return False, f"记录不足61条：{len(unique_dates)}"

        if dates.min() > pd.Timestamp(START_DATE) + pd.Timedelta(days=10):
            return False, "历史起始日期不完整"

        if dates.max() < pd.Timestamp(END_DATE):
            return False, "历史最新日期不完整"

        amount = pd.to_numeric(df["amount"], errors="coerce")

        if amount.notna().mean() < 0.8:
            return False, "成交额有效率不足80%"

        return True, f"合格缓存：{len(unique_dates)}条"

    except Exception as e:
        return False, f"缓存读取异常：{e}"


def main():
    parser = argparse.ArgumentParser(
        description="行业历史日线批量缓存工具"
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只检查任务，不联网",
    )

    parser.add_argument(
        "--batch-size",
        type=int,
        default=5,
        help="每批行业数量，默认5",
    )

    parser.add_argument(
        "--max-batches",
        type=int,
        default=0,
        help="最多执行几批，0表示全部",
    )

    global START_DATE, END_DATE
    parser.add_argument("--start", default=START_DATE, help="起始日期 YYYYMMDD")
    parser.add_argument("--end", default=END_DATE, help="截止交易日 YYYYMMDD")
    args = parser.parse_args()
    START_DATE, END_DATE = args.start, args.end
    if datetime.strptime(START_DATE,"%Y%m%d") > datetime.strptime(END_DATE,"%Y%m%d"):
        parser.error("起始日期晚于截止日期")

    if args.batch_size <= 0:
        raise ValueError("batch-size必须大于0")

    INDUSTRY_HISTORY_DIR.mkdir(parents=True, exist_ok=True)

    names = load_industries()

    cached = []
    pending = []

    print("=" * 65)
    print("行业历史数据批量任务")
    print("=" * 65)

    for name in names:
        valid, message = check_cache(name)

        if valid:
            cached.append(name)
        else:
            pending.append(name)

    print("行业总数：", len(names))
    print("已有合格缓存：", len(cached))
    print("待处理行业：", len(pending))

    print("\n已有缓存行业：")
    print("、".join(cached))

    if args.dry_run:
        print("\n========== 模拟下载任务 ==========")

        for i, name in enumerate(pending, 1):
            print(f"{i:02d}. {name}")

        print("\n模拟模式结束：没有发起网络请求，也没有修改缓存。")
        return

    batches = [
        pending[i:i + args.batch_size]
        for i in range(0, len(pending), args.batch_size)
    ]

    if args.max_batches > 0:
        batches = batches[:args.max_batches]

    print("\n计划执行批次：", len(batches))
    print("每批数量：", args.batch_size)

    success = []
    failed = []
    skipped = []

    for batch_index, batch in enumerate(batches, 1):
        print("\n" + "=" * 65)
        print(f"开始第 {batch_index}/{len(batches)} 批")
        print("=" * 65)

        for item_index, name in enumerate(batch, 1):
            # 再次检查，避免重复下载
            valid, message = check_cache(name)

            if valid:
                print(f"[跳过] {name}：{message}")
                skipped.append(name)
                continue

            print(f"\n[{item_index}/{len(batch)}] 获取：{name}")

            try:
                df = get_industry_history(
                    symbol=name,
                    start_date=START_DATE,
                    end_date=END_DATE,
                    save=True,
                )

                valid, message = check_cache(name)

                if not valid:
                    raise ValueError(
                        f"下载后缓存验收失败：{message}"
                    )

                print(f"[成功] {name}：{len(df)}条，{message}")
                success.append(name)

            except Exception as e:
                error = repr(e)
                print(f"[失败] {name}：{error}")

                failed.append({
                    "行业": name,
                    "错误": error,
                    "失败时间": datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                })

            if item_index < len(batch):
                time.sleep(REQUEST_INTERVAL)

        if batch_index < len(batches):
            time.sleep(BATCH_INTERVAL)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    report = {
        "任务时间": timestamp,
        "本次成功": len(success),
        "本次失败": len(failed),
        "本次跳过": len(skipped),
        "成功行业": "、".join(success),
        "失败行业": "、".join(x["行业"] for x in failed),
    }

    report_file = (
        BASE_DIR
        / "data/industry"
        / f"industry_download_report_{timestamp}.csv"
    )

    pd.DataFrame([report]).to_csv(
        report_file,
        index=False,
        encoding="utf-8-sig",
    )

    if failed:
        failure_file = (
            BASE_DIR
            / "data/industry"
            / f"industry_download_failures_{timestamp}.csv"
        )

        pd.DataFrame(failed).to_csv(
            failure_file,
            index=False,
            encoding="utf-8-sig",
        )

        print("失败清单：", failure_file)

    total_cache = len(
        list(INDUSTRY_HISTORY_DIR.glob("*_daily.csv"))
    )

    print("\n========== 本次任务总结 ==========")
    print("成功：", len(success))
    print("失败：", len(failed))
    print("跳过：", len(skipped))
    print("当前缓存文件数：", total_cache)
    print("任务报告：", report_file)


if __name__ == "__main__":
    main()
