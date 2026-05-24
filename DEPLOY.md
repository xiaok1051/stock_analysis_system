# 部署指南

## 服务器要求

| 项目 | 最低配置 | 推荐配置 |
|------|----------|----------|
| CPU | 1核 | 2核 |
| 内存 | 1GB | 2GB |
| 带宽 | 1Mbps | 1Mbps |
| 系统 | Ubuntu 22.04 LTS | Ubuntu 22.04 LTS |
| 数据盘 | 20GB | 40GB |

## 部署步骤

### 方式一：手动部署

#### 1. 初始化服务器
```bash
# 以root身份执行初始化脚本
chmod +x scripts/init_server.sh
./scripts/init_server.sh
```

#### 2. 配置项目
```bash
cd /opt/stock-analysis-system

# 复制配置文件
cp config/config.example.yaml config/config.yaml

# 编辑配置（填写飞书Webhook等）
nano config/config.yaml
```

#### 3. 配置飞书机器人
1. 打开飞书 → 工作台 → 创建企业自建应用
2. 添加「机器人」应用能力
3. 在应用配置中添加工具栏，获取 Webhook 地址
4. 将 Webhook URL 填入 config.yaml

#### 4. 启动服务
```bash
# 启用开机自启
systemctl enable stock-analysis

# 启动服务
systemctl start stock-analysis

# 查看状态
systemctl status stock-analysis
```

#### 5. 查看日志
```bash
# 实时查看日志
tail -f /opt/stock-analysis-system/logs/stock_analysis_$(date +%Y-%m-%d).log
```

### 方式二：使用Docker（可选）

```bash
# 构建镜像
docker build -t stock-analysis .

# 运行容器
docker run -d \
  --name stock-analysis \
  -v /opt/stock-analysis/config:/app/config \
  -v /opt/stock-analysis/logs:/app/logs \
  stock-analysis
```

## 验证部署

### 测试盘前推送
```bash
# 手动触发盘前推送
cd /opt/stock-analysis-system
source venv/bin/activate
python -c "
from src.feishu_client import FeishuClient
from src.push_service import PreMarketPushService
from src.data_fetcher import StockDataFetcher
from src.config import get_config

config = get_config()
feishu = FeishuClient(config.feishu_webhook_url)
fetcher = StockDataFetcher()
pusher = PreMarketPushService(feishu, fetcher)
pusher.push()
"
```

### 检查定时任务
```bash
# 查看已配置的定时任务
python -c "
from apscheduler.schedulers.blocking import BlockingScheduler
from src.main import job_pre_market_push, job_after_close_push

scheduler = BlockingScheduler()
scheduler.add_job(job_pre_market_push, 'cron', hour=9, minute=15, timezone='Asia/Shanghai')
scheduler.add_job(job_after_close_push, 'cron', hour=15, minute=15, timezone='Asia/Shanghai')
print('定时任务:')
for job in scheduler.get_jobs():
    print(f'  - {job.name}: {job.next_run_time}')
"
```

## 常见问题

### Q: 服务启动失败
检查日志：`journalctl -u stock-analysis -n 50`

### Q: 收不到推送
1. 确认飞书Webhook地址正确
2. 确认服务器时间正确（`timedatectl`）
3. 检查网络能否访问外网

### Q: 数据获取失败
AkShare数据源可能不稳定，可以：
1. 检查网络连接
2. 等待几分钟后重试
3. 查看AkShare官方状态
