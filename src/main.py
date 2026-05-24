"""股票分析系统 - 主入口"""
import sys
from pathlib import Path
from threading import Thread

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from src.config import get_config
from src.data_fetcher import StockDataFetcher
from src.feishu_client import FeishuClient
from src.push_service import AfterClosePushService, NoonPushService, PreMarketPushService
from src.webhook_server import run_server


def setup_logging():
    """配置日志"""
    log_dir = Path(__file__).parent.parent / "logs"
    log_dir.mkdir(exist_ok=True)

    logger.add(
        log_dir / "stock_analysis_{time:YYYY-MM-DD}.log",
        rotation="00:00",
        retention="30 days",
        level=get_config().log_level,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {message}",
    )


def job_pre_market_push():
    """盘前推送任务"""
    logger.info("执行盘前推送任务...")
    try:
        config = get_config()
        feishu = FeishuClient(config.feishu_app_id, config.feishu_app_secret)
        fetcher = StockDataFetcher()
        pusher = PreMarketPushService(feishu, fetcher)
        pusher.push(config.feishu_chat_id)
    except Exception as e:
        logger.error(f"盘前推送失败: {e}")


def job_after_close_push():
    """盘后推送任务"""
    logger.info("执行盘后推送任务...")
    try:
        config = get_config()
        feishu = FeishuClient(config.feishu_app_id, config.feishu_app_secret)
        fetcher = StockDataFetcher()
        pusher = AfterClosePushService(feishu, fetcher)
        pusher.push(config.feishu_chat_id)
    except Exception as e:
        logger.error(f"盘后推送失败: {e}")


def job_noon_push():
    """午盘推送任务"""
    logger.info("执行午盘推送任务...")
    try:
        config = get_config()
        feishu = FeishuClient(config.feishu_app_id, config.feishu_app_secret)
        fetcher = StockDataFetcher()
        pusher = NoonPushService(feishu, fetcher)
        pusher.push(config.feishu_chat_id)
    except Exception as e:
        logger.error(f"午盘推送失败: {e}")


def start_webhook_server():
    """启动Webhook服务器（在独立线程中）"""
    try:
        config = get_config()
        port = config._config.get("server", {}).get("port", 5000)
        logger.info(f"启动Webhook服务: http://0.0.0.0:{port}")
        run_server(host="0.0.0.0", port=port)
    except Exception as e:
        logger.error(f"Webhook服务启动失败: {e}")


def main():
    """主函数"""
    setup_logging()
    logger.info("股票分析系统启动...")

    # 启动Webhook服务（在独立线程中）
    webhook_thread = Thread(target=start_webhook_server, daemon=True)
    webhook_thread.start()
    logger.info("Webhook服务已启动 (用于飞书交互)")

    # 配置定时任务
    scheduler = BlockingScheduler()

    # 盘前推送: 09:25
    scheduler.add_job(
        job_pre_market_push,
        CronTrigger(hour=9, minute=25, timezone="Asia/Shanghai"),
        id="pre_market_push",
        name="盘前推送",
        replace_existing=True,
    )

    # 盘后推送: 15:10
    scheduler.add_job(
        job_after_close_push,
        CronTrigger(hour=15, minute=10, timezone="Asia/Shanghai"),
        id="after_close_push",
        name="盘后推送",
        replace_existing=True,
    )

    # 午盘推送: 11:40
    scheduler.add_job(
        job_noon_push,
        CronTrigger(hour=11, minute=40, timezone="Asia/Shanghai"),
        id="noon_push",
        name="午盘推送",
        replace_existing=True,
    )

    logger.info("定时任务已配置:")
    logger.info("  - 盘前推送: 09:25")
    logger.info("  - 午盘推送: 11:40")
    logger.info("  - 盘后推送: 15:10")
    logger.info("  - Webhook交互: 实时响应")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("系统停止...")
        scheduler.shutdown()


if __name__ == "__main__":
    main()
