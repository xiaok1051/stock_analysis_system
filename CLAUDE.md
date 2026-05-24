# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

股票分析系统，通过飞书（Lark）机器人在每个交易日的盘前（09:25）、午盘（11:40）和盘后（15:10）发送市场分析推送，并通过 Webhook 提供股票查询交互功能。

## 代码架构

```
src/
├── __init__.py
├── main.py              # 程序入口，APScheduler 定时任务配置
├── config.py            # 配置管理，从 config/config.yaml 读取
├── data_fetcher.py      # AkShare 数据获取
├── feishu_client.py     # 飞书 API 客户端
├── push_service.py      # 盘前/午盘/盘后推送服务
├── stock_query.py       # 交互查询逻辑（Webhook 处理器调用）
├── technical_analysis.py # TA-Lib 技术指标（MACD/KDJ/RSI）
├── webhook_server.py    # Flask Webhook 服务器
```

## 常用命令

```bash
# 安装依赖
pip install -r requirements.txt

# 启动服务（定时推送 + Webhook 服务器）
source venv/bin/activate && python src/main.py

# 手动触发盘前推送
python -c "
from src.feishu_client import FeishuClient
from src.push_service import PreMarketPushService
from src.data_fetcher import StockDataFetcher
from src.config import get_config
config = get_config()
feishu = FeishuClient(config.feishu_app_id, config.feishu_app_secret)
fetcher = StockDataFetcher()
pusher = PreMarketPushService(feishu, fetcher)
pusher.push(config.feishu_chat_id)
"
```

## 配置说明

配置文件：`config/config.yaml`

- `feishu.app_id` / `feishu.app_secret` — 飞书应用凭证
- `feishu.chat_id` — 主动推送的目标群 ID
- `push_time.pre_market` — 盘前推送时间（北京时间，默认 09:25）
- `push_time.after_close` — 盘后推送时间（北京时间，默认 15:10）
- `watchlist` — 自选股列表
- `alert.price_change_threshold` — 涨跌幅预警阈值（默认 0.05）
- `alert.enabled` — 是否启用实时预警（默认 false）
- `data_source.akshare_priority` — 优先使用 AkShare（默认 true）
- `data_source.tushare_token` — Tushare Token（可选）
- `log.level` — 日志级别（默认 INFO）
- `server.host` — 服务监听地址（默认 0.0.0.0）
- `server.port` — Webhook 服务端口（默认 5000）

## 数据源

- **AkShare**（主要）：免费股票数据、指数、资金流、新闻
- **Tushare**（备用）：需要 Token，用于稳定性优先场景

## 关键行为

- 定时任务：盘前 09:25、午盘 11:40、盘后 15:10（北京时间）
- 定时器使用时区 `Asia/Shanghai`
- 日志写入 `logs/stock_analysis_YYYY-MM-DD.log`，每天 00:00 轮转，保留 30 天
- Webhook 服务器以守护线程运行
- 交互查询响应飞书 @机器人 或斜杠命令

## 飞书交互命令

| 命令 | 功能 |
|------|------|
| `股票名称` 或 `代码` | 查询股票完整分析 |
| `大盘` | 查看大盘概览和市场情绪 |
| `自选 列表` | 查看自选股列表 |
| `自选 添加 股票名称` | 添加股票到自选股（持久化到 config.yaml） |
| `自选 删除 股票名称` | 从自选股删除 |
| `帮助` | 查看所有可用命令 |
