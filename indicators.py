import numpy as np
import pandas as pd

TECHNICAL_CONFIG = dict(ma_short=5,ma_middle=20,ma_long=60,rsi_period=14,atr_period=14,volume_period=20)


def calculate_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    计算股票技术指标。

    输入字段：
    日期、开盘、收盘、最高、最低、成交量

    返回：
    原始行情 + MA、MACD、RSI、ATR、成交量均线、
    20日和60日高低点。
    """

    if df is None or df.empty:
        raise ValueError("输入行情数据为空")

    required = ["收盘", "最高", "最低", "成交量"]
    missing = [c for c in required if c not in df.columns]

    if missing:
        raise ValueError(f"缺少必要行情字段：{missing}")

    result = df.copy()

    for col in required:
        result[col] = pd.to_numeric(
            result[col],
            errors="coerce",
        )

    result = result.sort_values(
        "日期"
    ).reset_index(drop=True) if "日期" in result.columns else result

    close = result["收盘"]
    high = result["最高"]
    low = result["最低"]
    volume = result["成交量"]

    # 均线
    ma_short = TECHNICAL_CONFIG["ma_short"]
    ma_middle = TECHNICAL_CONFIG["ma_middle"]
    ma_long = TECHNICAL_CONFIG["ma_long"]

    result["MA5"] = close.rolling(ma_short).mean()
    result["MA20"] = close.rolling(ma_middle).mean()
    result["MA60"] = close.rolling(ma_long).mean()

    # MACD
    ema12 = close.ewm(
        span=12,
        adjust=False,
    ).mean()

    ema26 = close.ewm(
        span=26,
        adjust=False,
    ).mean()

    result["DIF"] = ema12 - ema26
    result["DEA"] = result["DIF"].ewm(
        span=9,
        adjust=False,
    ).mean()

    result["MACD"] = (
        result["DIF"] - result["DEA"]
    ) * 2

    # RSI
    rsi_period = TECHNICAL_CONFIG["rsi_period"]

    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)

    avg_gain = gain.ewm(
        alpha=1 / rsi_period,
        adjust=False,
        min_periods=rsi_period,
    ).mean()

    avg_loss = loss.ewm(
        alpha=1 / rsi_period,
        adjust=False,
        min_periods=rsi_period,
    ).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)

    result["RSI14"] = 100 - (100 / (1 + rs))

    result.loc[
        (avg_loss == 0) & (avg_gain > 0),
        "RSI14",
    ] = 100

    result.loc[
        (avg_loss == 0) & (avg_gain == 0),
        "RSI14",
    ] = 50

    # ATR
    atr_period = TECHNICAL_CONFIG["atr_period"]

    prev_close = close.shift(1)

    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)

    result["ATR14"] = tr.ewm(
        alpha=1 / atr_period,
        adjust=False,
        min_periods=atr_period,
    ).mean()

    # 成交量均线
    volume_period = TECHNICAL_CONFIG["volume_period"]

    result["VOL_MA20"] = volume.rolling(
        volume_period
    ).mean()

    result["VOL_RATIO"] = (
        volume / result["VOL_MA20"].replace(0, np.nan)
    )

    # 历史高低点：排除当前K线，避免把当前收盘价与包含自身的高点比较
    result["HIGH_20"] = high.shift(1).rolling(20).max()
    result["LOW_20"] = low.shift(1).rolling(20).min()

    result["HIGH_60"] = high.shift(1).rolling(60).max()
    result["LOW_60"] = low.shift(1).rolling(60).min()

    # 趋势判断
    result["TREND_BULLISH"] = (
        (result["MA5"] > result["MA20"]) &
        (result["MA20"] > result["MA60"])
    )

    result["MACD_BULLISH"] = (
        result["DIF"] > result["DEA"]
    )

    result["RSI_STRONG"] = (
        (result["RSI14"] >= 50) &
        (result["RSI14"] <= 75)
    )

    result["VOLUME_EXPANSION"] = (
        result["VOL_RATIO"] >= 1.5
    )

    return result


def get_latest_indicators(df: pd.DataFrame) -> dict:
    """获取最新交易日技术指标。"""

    result = calculate_indicators(df)

    if result.empty:
        raise ValueError("无法获取技术指标")

    latest = result.iloc[-1]

    return {
        "日期": str(latest["日期"]) if "日期" in result.columns else None,
        "收盘": latest["收盘"],
        "MA5": latest["MA5"],
        "MA20": latest["MA20"],
        "MA60": latest["MA60"],
        "DIF": latest["DIF"],
        "DEA": latest["DEA"],
        "MACD": latest["MACD"],
        "RSI14": latest["RSI14"],
        "ATR14": latest["ATR14"],
        "VOL_RATIO": latest["VOL_RATIO"],
        "HIGH_20": latest["HIGH_20"],
        "LOW_20": latest["LOW_20"],
        "HIGH_60": latest["HIGH_60"],
        "LOW_60": latest["LOW_60"],
        "TREND_BULLISH": bool(latest["TREND_BULLISH"]),
        "MACD_BULLISH": bool(latest["MACD_BULLISH"]),
        "RSI_STRONG": bool(latest["RSI_STRONG"]),
        "VOLUME_EXPANSION": bool(latest["VOLUME_EXPANSION"]),
    }
