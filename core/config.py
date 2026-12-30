from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).resolve().parent.parent

# 数据目录
DATA_DIR = BASE_DIR / "data"
MARKET_DIR = DATA_DIR / "market"
STOCK_DIR = DATA_DIR / "stocks"
FUNDAMENTALS_DIR = DATA_DIR / "fundamentals"

# 输出目录
REPORT_DIR = BASE_DIR / "reports"
LOG_DIR = BASE_DIR / "logs"
BACKUP_DIR = BASE_DIR / "backups"

# 自动创建必要目录
for directory in [
    MARKET_DIR,
    STOCK_DIR,
    FUNDAMENTALS_DIR,
    REPORT_DIR,
    LOG_DIR,
    BACKUP_DIR,
]:
    directory.mkdir(parents=True, exist_ok=True)
