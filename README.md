# 股票智能分析系统

## 当前实现状态

本项目已实现以下功能：

### 定时推送（北京时间）
| 推送 | 时间 | 内容 |
|------|------|------|
| 盘前 | 09:25 | 大盘指数、市场情绪、热点新闻、板块资金流、北向资金 |
| 午盘 | 11:40 | 大盘指数、涨跌统计、午间新闻 |
| 盘后 | 15:10 | 大盘指数、涨跌统计、涨跌停股、资金流向、自选股 |

### 飞书交互
| 命令 | 功能 |
|------|------|
| `股票名称` 或 `代码` | 查询股票完整分析（行情、技术面、资金面、基本面、估值） |
| `大盘` | 查看大盘概览和市场情绪 |
| `自选 列表` | 查看自选股列表 |
| `自选 添加 股票名称` | 添加股票到自选股 |
| `自选 删除 股票名称` | 从自选股删除 |

---

## 项目结构

```
src/
├── main.py              # 入口：定时任务 + Webhook 服务器
├── config.py            # 配置管理
├── data_fetcher.py      # AkShare/Tushare 数据获取
├── feishu_client.py     # 飞书 API 客户端
├── push_service.py      # 盘前/午盘/盘后推送服务
├── stock_query.py       # 交互查询逻辑
├── technical_analysis.py # MACD/KDJ/RSI/BOLL等技术指标
└── webhook_server.py    # Flask Webhook 服务器
```

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 配置（复制并编辑）
cp config/config.example.yaml config/config.yaml

# 启动服务
python src/main.py
```

## 配置说明

配置文件：`config/config.yaml`

- `feishu.app_id` / `feishu.app_secret` — 飞书应用凭证
- `feishu.chat_id` — 推送目标群 ID
- `push_time.pre_market` / `after_close` — 推送时间
- `watchlist` — 自选股列表

---

## 规划中的功能

以下功能在代码中尚未实现（可作为后续开发方向）：

- [ ] 涨停预测
- [ ] 每日复盘（AI生成）
- [ ] 持仓盈亏跟踪（用户录入成本）
- [ ] 价格/涨跌幅预警
- [ ] 财报追踪
- [ ] 事件驱动预警（解禁、公告等）
