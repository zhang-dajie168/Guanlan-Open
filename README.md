# 观澜量化 · Guanlan Open

在本机运行的中文沪深 A 股研究工作台。用 Python 获取行情，在浏览器中按行业、代码和筛选结果查看股票，点开个股即可对照日 K、成交量和评分依据。

[MIT 许可证](LICENSE) · Windows / Ubuntu · Python 3.10–3.12

## 快速开始

下载仓库并解压，或克隆后进入项目目录。在已安装 Python 和 venv 的电脑上启动。

| 系统 | 启动方法 |
| --- | --- |
| Windows | 双击 start-windows.cmd，建议使用 Python 3.11 |
| Ubuntu | 在项目根目录运行 `bash start-ubuntu.sh` |
| 已有 Python 环境 | 执行 `python -m pip install -r requirements.txt`，再执行 `python server.py` |

首次安装需要联网。在浏览器打开 [本地工作台](http://127.0.0.1:8765/)，保持终端开启。端口被占用时可使用 `python server.py --port 8770`。服务只监听本机，不要直接暴露到公网。

1. 点击「刷新并扫描全市场」。首次扫描会尝试获取股票池、报价和日线。扫描期间上次报告仍可用。先检查时间、覆盖率和待核验数量。
2. 按一级、二级行业筛选，切换「入选」「未入选」或「全部」。点名称查看日线，缺少缓存时可按需补充。结果可导出 CSV。
3. 点击「今日计划」，按需更新日历、名单和行业排名。自动任务默认暂停，点击「恢复自动任务」后按北京时间运行，电脑需保持开机和联网。点击「收盘复盘」查看名单变化和跨交易日表现。
4. 在 results 下查看按时间归档的报告。可在 web/market.html 中打开 results/latest.json，离线查看已保存的图表。仅导入可信数据。

## 配置与数据

- 将 config.example.json 复制为 config.json，按需调整筛选阈值。公开版使用教学评分，趋势、动能、成交量与风险各占 25 分，详见 [scoring.py](scoring.py)。示例参数未经收益优化。
- 执行 `python daily.py pool` 可尝试更新沪深名单。自备名单用 `python server.py --pool 名单.csv`，UTF-8 编码，至少包含 code、name、class、is_st 四列。代码保留六位，class 为一级行业，is_st 填 True 或 False。
- 可选二级分类。将自己有权使用的 CSV 放在 cache/二级行业.csv，表头为「代码,一级行业,二级行业」，一级行业应和名单一致。也可提供 cache/行业代码.csv，表头为「行业代码,一级行业,二级行业」，使用六位申万二级行业代码。程序会尝试按报价日匹配申万个股归属。未匹配的股票显示「未分类」。
- [行业分析](core/) · [本地工具](tools/) · [前端页面](web/)。首次生成有效扫描后，可用 `python scan.py --offline` 根据已有缓存复算。手工指定名单时请同时传入 --pool。
- 可选登录自启。先关闭前台服务，再使用安装依赖的 Python 执行 `python autostart.py`。使用当前用户的 systemd 或 Windows 任务计划程序。移除时执行 `python autostart.py --remove`。
- 本项目不附带真实股票名单、行情、行业代码表或扫描结果。外部数据来自 AKShare 及腾讯、新浪、申万、同花顺等接口。联网功能会向相关服务发送请求，包括所查询的证券代码。使用前请确认数据授权、访问频率与适用范围。第三方数据和依赖不在本仓库的 MIT 授权范围内。

## 测试与贡献

在项目根目录运行 `python -m unittest discover`。欢迎通过 Issue 和 Pull Request 提交问题与改进。请勿提交真实账户资料、密钥、私人配置、整份行情或个人选股结果。

本工具只用于研究和学习，不执行交易。免费行情可能存在缺失和延迟。复盘统计使用未复权收盘价，不包含分红、费用和滑点，不能代表实际投资收益。
