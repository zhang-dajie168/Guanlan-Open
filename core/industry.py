import logging
from datetime import datetime

import akshare as ak
import pandas as pd

from core.config import DATA_DIR

logger = logging.getLogger(__name__)

# 行业数据独立存储，避免与个股行情混在一起
INDUSTRY_DIR = DATA_DIR / "industry"
INDUSTRY_HISTORY_DIR = INDUSTRY_DIR / "history"
INDUSTRY_DIR.mkdir(parents=True, exist_ok=True)
INDUSTRY_HISTORY_DIR.mkdir(parents=True, exist_ok=True)


def _save_csv(df: pd.DataFrame, path):
    """以 UTF-8 BOM 格式保存 CSV，便于 Excel 打开。"""
    df.to_csv(path, index=False, encoding="utf-8-sig")


def _to_numeric(df: pd.DataFrame, columns):
    """安全转换数值字段。"""
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def get_industry_summary(save: bool = True) -> pd.DataFrame:
    """
    获取同花顺行业综合排名。

    原始字段包括：
    序号、板块、涨跌幅、总成交量、总成交额、净流入、
    上涨家数、下跌家数、均价、领涨股等。

    注意：成交量、成交额、净流入暂时保留接口原始单位，
    不在未核实单位前进行换算。
    """
    logger.info("开始获取同花顺行业综合排名")

    df = ak.stock_board_industry_summary_ths()

    if df is None or df.empty:
        raise RuntimeError("同花顺行业综合排名返回空数据")

    required = ["板块", "涨跌幅", "上涨家数", "下跌家数"]
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise RuntimeError(f"行业综合排名缺少必要字段：{missing}")

    result = df.copy()

    numeric_columns = [
        "序号", "涨跌幅", "总成交量", "总成交额", "净流入",
        "上涨家数", "下跌家数", "均价",
        "领涨股-最新价", "领涨股-涨跌幅",
    ]
    result = _to_numeric(result, numeric_columns)

    result["板块"] = result["板块"].astype(str).str.strip()

    # 行业广度：上涨家数 / (上涨家数 + 下跌家数)
    total = result["上涨家数"] + result["下跌家数"]
    result["上涨家数占比"] = (
        result["上涨家数"] / total.where(total > 0)
    ) * 100

    result["数据源"] = "同花顺"
    result["获取时间"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    result = result.drop_duplicates(
        subset=["板块"]
    ).reset_index(drop=True)

    if save:
        filename = INDUSTRY_DIR / (
            "industry_summary_" +
            datetime.now().strftime("%Y%m%d_%H%M%S") +
            ".csv"
        )
        _save_csv(result, filename)
        logger.info("行业综合排名已保存：%s", filename)

    result.attrs["data_source"] = "同花顺"
    result.attrs["fetch_time"] = datetime.now().isoformat()

    logger.info("行业综合排名获取成功：%s 个行业", len(result))
    return result


def get_industry_history(
    symbol: str,
    start_date: str = "20250101",
    end_date: str = None,
    save: bool = True,
) -> pd.DataFrame:
    """
    获取同花顺行业指数历史日线，支持本地缓存和增量更新。

    第一次调用：下载并保存。
    后续调用：读取缓存，从缓存最后日期开始增量更新。
    接口失败：已有缓存有效时返回缓存，不覆盖原文件。
    """
    symbol = str(symbol).strip()

    if not symbol:
        raise ValueError("行业名称不能为空")

    start_date = str(start_date)
    if len(start_date) != 8 or not start_date.isdigit():
        raise ValueError("start_date 必须为 YYYYMMDD 格式")

    if end_date is None:
        end_date = datetime.now().strftime("%Y%m%d")
    else:
        end_date = str(end_date)

    if len(end_date) != 8 or not end_date.isdigit():
        raise ValueError("end_date 必须为 YYYYMMDD 格式")

    if start_date > end_date:
        raise ValueError("start_date 不能晚于 end_date")

    safe_name = "".join(
        c for c in symbol if c.isalnum() or "\u4e00" <= c <= "\u9fff"
    )
    filename = INDUSTRY_HISTORY_DIR / f"{safe_name}_daily.csv"

    column_map = {
        "日期": "date",
        "开盘价": "open",
        "最高价": "high",
        "最低价": "low",
        "收盘价": "close",
        "成交量": "volume",
        "成交额": "amount",
    }

    def normalize_history(raw):
        if raw is None or raw.empty:
            raise RuntimeError(f"行业 {symbol} 历史行情为空")

        result = raw.rename(columns=column_map).copy()

        required = ["date", "open", "high", "low", "close"]
        missing = [col for col in required if col not in result.columns]

        if missing:
            raise RuntimeError(
                f"行业 {symbol} 历史行情缺少字段：{missing}"
            )

        result["date"] = pd.to_datetime(
            result["date"], errors="coerce"
        )

        result = _to_numeric(
            result,
            ["open", "high", "low", "close", "volume", "amount"],
        )

        result = result.dropna(
            subset=["date", "close"]
        )

        result = result.sort_values(
            "date"
        ).drop_duplicates(
            subset=["date"], keep="last"
        ).reset_index(drop=True)

        if result.empty:
            raise RuntimeError(f"行业 {symbol} 没有有效历史数据")

        result["行业"] = symbol
        result["数据源"] = "同花顺"

        return result

    cached = None

    if filename.exists():
        try:
            cached_raw = pd.read_csv(filename)
            cached = normalize_history(cached_raw)
            logger.info(
                "读取行业缓存：%s，共 %s 条",
                symbol, len(cached)
            )
        except Exception as exc:
            logger.warning(
                "行业缓存读取失败：%s，原因：%s",
                symbol, repr(exc)
            )
            cached = None

    requested_start = pd.to_datetime(start_date)
    requested_end = pd.to_datetime(end_date)

    if cached is not None:
        cache_start = cached["date"].min()
        cache_end = cached["date"].max()

        # 缓存覆盖请求区间，直接返回，不请求网络。
        if cache_start <= requested_start and cache_end >= requested_end:
            result = cached[
                (cached["date"] >= requested_start)
                & (cached["date"] <= requested_end)
            ].copy().reset_index(drop=True)

            result.attrs["data_source"] = "本地缓存"
            result.attrs["industry"] = symbol
            return result

        # 请求历史范围比缓存更早，重新下载完整请求区间。
        if requested_start < cache_start:
            fetch_start = start_date
            merge_cache = False
        else:
            # 从缓存最后日期开始请求，确保最后一个交易日可被修正。
            fetch_start = max(
                start_date,
                cache_end.strftime("%Y%m%d")
            )
            merge_cache = True
    else:
        fetch_start = start_date
        merge_cache = False

    logger.info(
        "获取行业历史行情：%s，区间：%s - %s",
        symbol, fetch_start, end_date
    )

    try:
        raw = ak.stock_board_industry_index_ths(
            symbol=symbol,
            start_date=fetch_start,
            end_date=end_date,
        )

        fresh = normalize_history(raw)

        if merge_cache and cached is not None:
            combined = pd.concat(
                [cached, fresh],
                ignore_index=True
            )
        else:
            combined = fresh

        # 完整合并结果用于保存缓存，不能因本次请求起始日期而丢失旧历史。
        full_result = combined.sort_values(
            "date"
        ).drop_duplicates(
            subset=["date"], keep="last"
        ).reset_index(drop=True)

        # 返回值只包含用户本次请求的日期范围。
        result = full_result[
            (full_result["date"] >= requested_start)
            & (full_result["date"] <= requested_end)
        ].copy().reset_index(drop=True)

        if result.empty:
            raise RuntimeError(f"行业 {symbol} 合并后没有有效数据")

        if save:
            _save_csv(full_result, filename)
            logger.info(
                "行业历史缓存已更新：%s，共 %s 条",
                filename, len(full_result)
            )

        result.attrs["data_source"] = "同花顺"
        result.attrs["industry"] = symbol

        return result

    except Exception as exc:
        logger.warning(
            "行业 %s 网络更新失败：%s",
            symbol, repr(exc)
        )

        if cached is not None:
            fallback = cached[
                (cached["date"] >= requested_start)
                & (cached["date"] <= requested_end)
            ].copy().reset_index(drop=True)

            if not fallback.empty:
                fallback.attrs["data_source"] = "本地缓存（网络更新失败）"
                fallback.attrs["industry"] = symbol
                logger.warning("返回行业本地缓存：%s", symbol)
                return fallback

        raise

def get_sina_industry_stocks(save: bool = True) -> pd.DataFrame:
    """
    获取新浪申万行业分类及股票行情。

    class 字段代表新浪接口返回的行业分类名称。
    不将其与同花顺行业名称直接强行匹配。
    """
    logger.info("开始获取新浪申万行业分类")

    df = ak.stock_classify_sina(symbol="申万行业")

    if df is None or df.empty:
        raise RuntimeError("新浪申万行业分类返回空数据")

    required = ["code", "name", "class"]
    missing = [col for col in required if col not in df.columns]

    if missing:
        raise RuntimeError(f"新浪行业分类缺少必要字段：{missing}")

    result = df.copy()

    result["code"] = (
        result["code"]
        .astype(str)
        .str.replace(r"\D", "", regex=True)
        .str.zfill(6)
    )

    result["class"] = result["class"].astype(str).str.strip()
    result["name"] = result["name"].astype(str).str.strip()

    result = result.drop_duplicates(
        subset=["code"]
    ).reset_index(drop=True)

    if save:
        filename = INDUSTRY_DIR / "sina_industry_stocks.csv"
        _save_csv(result, filename)
        logger.info("新浪行业分类已保存：%s", filename)

    result.attrs["data_source"] = "新浪"
    result.attrs["fetch_time"] = datetime.now().isoformat()

    logger.info("新浪行业分类获取成功：%s 只股票", len(result))
    return result
