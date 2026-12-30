from datetime import datetime

import akshare as ak
import pandas as pd

from core.config import STOCK_DIR


UNIVERSE_FILE = STOCK_DIR / "stock_universe.csv"
QUALITY_FILE = STOCK_DIR / "stock_universe_quality.csv"

MARKET_PREFIXES = {
    "沪市主板": ("600", "601", "603", "605"),
    "科创板": ("688", "689"),
    "深市主板": ("000", "001", "002", "003"),
    "创业板": ("300", "301"),
}

ALL_PREFIXES = tuple(
    prefix
    for prefixes in MARKET_PREFIXES.values()
    for prefix in prefixes
)

NEW_COLUMNS = ["code", "name", "class", "market", "is_st"]


def _normalize_code(value):
    """统一A股股票代码为6位字符串。"""
    if pd.isna(value):
        return None

    code = str(value).strip()

    if code.endswith(".0"):
        code = code[:-2]

    if not code.isdigit() or len(code) > 6:
        return None

    return code.zfill(6)


def _add_labels(df):
    """为股票添加市场和ST标记。"""
    result = df.copy()

    result["code"] = result["code"].apply(_normalize_code)
    result["name"] = result["name"].astype("string").str.strip()
    result["class"] = result["class"].astype("string").str.strip()

    market = pd.Series(pd.NA, index=result.index, dtype="string")

    for market_name, prefixes in MARKET_PREFIXES.items():
        mask = result["code"].str.startswith(prefixes, na=False)
        market.loc[mask] = market_name

    result["market"] = market

    # 兼容 *ST、ST、S*ST 等常见名称写法。
    clean_name = (
        result["name"]
        .str.upper()
        .str.replace(" ", "", regex=False)
    )

    result["is_st"] = clean_name.str.contains(
        r"(?:\*?ST|S\*?ST)",
        regex=True,
        na=False,
    ).astype(bool)

    return result


def _validate_universe(df):
    """检查原始股票数据，过滤为沪深A股并生成质量报告。"""
    required = ["code", "name", "class"]

    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"缺少必要字段：{missing}")

    result = df[required].copy()

    result["code"] = result["code"].apply(_normalize_code)
    result["name"] = result["name"].astype("string").str.strip()
    result["class"] = result["class"].astype("string").str.strip()

    invalid_code = result["code"].isna()
    empty_name = result["name"].isna() | result["name"].eq("")
    empty_class = result["class"].isna() | result["class"].eq("")

    duplicate_count = int(
        result.loc[result["code"].notna(), "code"].duplicated().sum()
    )

    raw_quality = {
        "检查时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "原始记录数": len(df),
        "原始有效代码数": int(result["code"].nunique()),
        "无效代码数": int(invalid_code.sum()),
        "股票名称空值数": int(empty_name.sum()),
        "行业分类空值数": int(empty_class.sum()),
        "重复股票代码数": duplicate_count,
    }

    if any([
        raw_quality["无效代码数"],
        raw_quality["股票名称空值数"],
        raw_quality["行业分类空值数"],
        raw_quality["重复股票代码数"],
    ]):
        raise ValueError(f"原始股票数据质量检查失败：{raw_quality}")

    valid_market = result["code"].str.startswith(
        ALL_PREFIXES,
        na=False,
    )

    result = result.loc[valid_market].copy()

    if result.empty:
        raise ValueError("沪深A股代码过滤后股票池为空")

    result = _add_labels(result)

    result = result.sort_values("code").reset_index(drop=True)

    market_counts = result["market"].value_counts()

    quality = {
        **raw_quality,
        "沪深A股过滤后数量": len(result),
        "ST股票数量": int(result["is_st"].sum()),
        "非ST股票数量": int((~result["is_st"]).sum()),
        "行业分类数量": int(result["class"].nunique()),
        "沪市主板数量": int(market_counts.get("沪市主板", 0)),
        "深市主板数量": int(market_counts.get("深市主板", 0)),
        "科创板数量": int(market_counts.get("科创板", 0)),
        "创业板数量": int(market_counts.get("创业板", 0)),
    }

    if result["market"].isna().any():
        raise ValueError("存在未识别市场的股票代码")

    return result[NEW_COLUMNS], quality


def _load_cache():
    """读取本地缓存，并兼容旧版本缓存。"""
    df = pd.read_csv(
        UNIVERSE_FILE,
        dtype={"code": str},
        encoding="utf-8-sig",
    )

    required = ["code", "name", "class"]

    if not set(required).issubset(df.columns):
        raise ValueError("本地股票池缓存缺少必要字段")

    if not set(["market", "is_st"]).issubset(df.columns):
        print("检测到旧版股票池缓存，正在补充市场和ST标记...")
        df = _add_labels(df)

    df = df[NEW_COLUMNS].copy()

    return df


def get_stock_universe(refresh=False, save=True):
    """
    获取沪深A股基础股票池。

    refresh=False：优先使用本地缓存。
    refresh=True：尝试获取最新新浪申万行业分类。
    网络失败时回退本地缓存。

    返回字段：
        code、name、class、market、is_st
    """
    STOCK_DIR.mkdir(parents=True, exist_ok=True)

    if UNIVERSE_FILE.exists() and not refresh:
        try:
            df = _load_cache()

            print("股票池来源：本地缓存")
            print("股票数量：", len(df))
            print("ST股票数量：", int(df["is_st"].sum()))

            return df

        except Exception as exc:
            print("本地缓存读取或升级失败：", repr(exc))
            print("尝试重新获取在线数据...")

    try:
        print("正在获取新浪申万行业股票分类...")

        raw = ak.stock_classify_sina(symbol="申万行业")

        result, quality = _validate_universe(raw)

        if save:
            result.to_csv(
                UNIVERSE_FILE,
                index=False,
                encoding="utf-8-sig",
            )

            pd.DataFrame([quality]).to_csv(
                QUALITY_FILE,
                index=False,
                encoding="utf-8-sig",
            )

        print("股票池获取成功")
        print("沪深A股数量：", len(result))
        print("ST股票数量：", int(result["is_st"].sum()))
        print("行业分类数量：", result["class"].nunique())
        print("市场分布：")
        print(result["market"].value_counts().to_string())
        print("质量报告：", quality)

        return result

    except Exception as exc:
        print("在线股票池获取失败：", repr(exc))

        if UNIVERSE_FILE.exists():
            print("尝试回退到本地股票池缓存")

            try:
                df = _load_cache()
                print("本地缓存回退成功，股票数量：", len(df))
                return df
            except Exception as cache_exc:
                print("本地缓存也不可用：", repr(cache_exc))

        raise RuntimeError(
            "在线获取失败，且没有可用的本地股票池缓存"
        ) from exc


if __name__ == "__main__":
    universe = get_stock_universe(refresh=True)

    print("\n股票池前10条：")
    print(universe.head(10).to_string(index=False))

    print("\n行业股票数量前10名：")
    print(
        universe.groupby("class")["code"]
        .nunique()
        .sort_values(ascending=False)
        .head(10)
        .to_string()
    )
