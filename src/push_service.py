"""推送服务模块"""
from datetime import datetime
from typing import Dict, List

from loguru import logger

from src.config import get_config
from src.data_fetcher import StockDataFetcher
from src.feishu_client import FeishuClient


class PreMarketPushService:
    """盘前推送服务"""

    def __init__(self, feishu_client: FeishuClient, data_fetcher: StockDataFetcher):
        self.feishu = feishu_client
        self.fetcher = data_fetcher

    def generate_report(self) -> str:
        """生成盘前报告"""
        content = "**📊 今日市场早报**\n"
        content += f"更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"

        # 大盘指数
        content += "**【大盘概览】**\n"
        indices = [
            ("000001", "上证指数"),
            ("399001", "深证成指"),
            ("399006", "创业板指"),
        ]
        for code, name in indices:
            quote = self.fetcher.get_index_quote(code)
            if quote:
                trend = "🔴" if quote["change_pct"] < 0 else "🟢"
                content += f"{trend} {name}: {quote['price']} ({quote['change_pct']:+.2f}%)\n"
        content += "\n"

        # 市场情绪
        content += "**【市场情绪】**\n"
        limit_up = self.fetcher.get_limit_up_list()
        limit_down = self.fetcher.get_limit_down_list()
        if limit_up or limit_down:
            total = len(limit_up) + len(limit_down)
            if total > 0:
                up_ratio = len(limit_up) / total * 100
                if up_ratio > 70:
                    content += "🔥 情绪偏热（贪婪）\n"
                elif up_ratio < 30:
                    content += "❄️ 情绪低迷（恐慌）\n"
                else:
                    content += "⚖️ 情绪中性\n"
        content += f"涨停: {len(limit_up)} 家 | 跌停: {len(limit_down)} 家\n\n"

        # 热点新闻
        content += "**【热点新闻】**\n"
        news = self.fetcher.get_market_news()
        for i, item in enumerate(news[:5], 1):
            content += f"{i}. {item['title']}\n"
        content += "\n"

        # 板块资金流向
        content += "**【板块资金流TOP10】**\n"
        flows = self.fetcher.get_sector_flow()
        for item in flows[:10]:
            trend = "↑" if item["change_pct"] > 0 else "↓"
            content += f"{trend} {item['name']}: {item['change_pct']:+.2f}%\n"
        content += "\n"

        # 北向资金
        content += "**【北向资金】**\n"
        north = self.fetcher.get_north_flow()
        for item in north[:10]:
            content += f"  {item['name']}: 净流入 {item['net_inflow']:.2f}亿\n"

        return content

    def push(self, receive_id: str = None) -> bool:
        """执行盘前推送"""
        try:
            logger.info("生成盘前报告...")
            content = self.generate_report()
            title = "📈 盘前速递 | " + datetime.now().strftime("%m-%d")
            return self.feishu.send_stock_report(title, content, receive_id)
        except Exception as e:
            logger.error(f"盘前推送失败: {e}")
            return False


class AfterClosePushService:
    """盘后推送服务"""

    def __init__(self, feishu_client: FeishuClient, data_fetcher: StockDataFetcher):
        self.feishu = feishu_client
        self.fetcher = data_fetcher

    def generate_report(self) -> str:
        """生成盘后报告"""
        content = "**📉 今日市场晚报**\n"
        content += f"更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"

        # 大盘指数
        content += "**【今日大盘】**\n"
        indices = [
            ("000001", "上证指数"),
            ("399001", "深证成指"),
            ("399006", "创业板指"),
        ]
        for code, name in indices:
            quote = self.fetcher.get_index_quote(code)
            if quote:
                trend = "🔴" if quote["change_pct"] < 0 else "🟢"
                content += f"{trend} {name}: {quote['price']} ({quote['change_pct']:+.2f}%)\n"

        # 涨跌家数统计
        stats = self.fetcher.get_market_stats()
        if stats:
            content += f"上涨: {stats.get('rising', 0)} 家 | 下跌: {stats.get('falling', 0)} 家 | 平盘: {stats.get('flat', 0)} 家\n"

        # 涨跌停家数
        limit_up = self.fetcher.get_limit_up_list()
        limit_down = self.fetcher.get_limit_down_list()
        content += f"涨停: {len(limit_up)} 家 | 跌停: {len(limit_down)} 家\n"
        content += "\n"

        # 涨停股 - 按连板数分组
        content += "**【强势股（涨停）】**\n"
        # 按连板数分组
        consecutive = {}
        for item in limit_up[:20]:
            key = int(item.get("boards", 1))
            if key not in consecutive:
                consecutive[key] = []
            consecutive[key].append(item)

        for board_count in sorted(consecutive.keys(), reverse=True):
            stocks = consecutive[board_count]
            board_label = f"连板({board_count})" if board_count > 1 else "首板"
            content += f"📌 {board_label}，共{len(stocks)}只:\n"
            for item in stocks[:5]:
                content += f"  🔺 {item['name']} ({item['code']}) {item['change_pct']:+.2f}%\n"
        content += "\n"

        # 跌停股
        content += "**【弱势股（跌停）】**\n"
        for item in limit_down[:10]:
            content += f"🔻 {item['name']} ({item['code']}) {item['change_pct']:+.2f}%\n"
        content += "\n"

        # 资金流向 TOP10
        content += "**【主力资金流向TOP10】**\n"
        flows = self.fetcher.get_sector_flow()
        for item in flows[:10]:
            trend = "流入" if item["change_pct"] > 0 else "流出"
            content += f"  {item['name']}: {trend} {abs(item['net_inflow']):.2f}亿\n"

        # 自选股
        config = get_config()
        watchlist = config.watchlist
        if watchlist:
            content += "\n**【自选股】**\n"
            watchlist_data = []
            for code in watchlist:
                quote = self.fetcher.get_realtime_quote(code)
                if quote:
                    watchlist_data.append(quote)
            # 按涨跌幅排序
            watchlist_data.sort(key=lambda x: x.get("change_pct", 0), reverse=True)
            for quote in watchlist_data:
                trend = "📈" if quote.get("change_pct", 0) >= 0 else "📉"
                content += f"{trend} {quote['name']} ({quote['code']}): {quote['price']} ({quote['change_pct']:+.2f}%)\n"

        return content

    def push(self, receive_id: str = None) -> bool:
        """执行盘后推送"""
        try:
            logger.info("生成盘后报告...")
            content = self.generate_report()
            title = "📊 盘后总结 | " + datetime.now().strftime("%m-%d")
            return self.feishu.send_stock_report(title, content, receive_id)
        except Exception as e:
            logger.error(f"盘后推送失败: {e}")
            return False


class NoonPushService:
    """午盘推送服务"""

    def __init__(self, feishu_client: FeishuClient, data_fetcher: StockDataFetcher):
        self.feishu = feishu_client
        self.fetcher = data_fetcher

    def generate_report(self) -> str:
        """生成午盘报告"""
        content = "**☀️ 午盘速递**\n"
        content += f"更新时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"

        # 大盘指数
        content += "**【上午大盘】**\n"
        indices = [
            ("000001", "上证指数"),
            ("399001", "深证成指"),
            ("399006", "创业板指"),
        ]
        for code, name in indices:
            quote = self.fetcher.get_index_quote(code)
            if quote:
                trend = "🔴" if quote["change_pct"] < 0 else "🟢"
                content += f"{trend} {name}: {quote['price']} ({quote['change_pct']:+.2f}%)\n"

        # 涨跌家数统计
        stats = self.fetcher.get_market_stats()
        if stats:
            content += f"上涨: {stats.get('rising', 0)} 家 | 下跌: {stats.get('falling', 0)} 家 | 平盘: {stats.get('flat', 0)} 家\n"

        # 涨跌停家数
        limit_up = self.fetcher.get_limit_up_list()
        limit_down = self.fetcher.get_limit_down_list()
        content += f"涨停: {len(limit_up)} 家 | 跌停: {len(limit_down)} 家\n\n"

        # 热点新闻
        content += "**【午间新闻】**\n"
        news = self.fetcher.get_market_news()
        for i, item in enumerate(news[:5], 1):
            content += f"{i}. {item['title']}\n"

        return content

    def push(self, receive_id: str = None) -> bool:
        """执行午盘推送"""
        try:
            logger.info("生成午盘报告...")
            content = self.generate_report()
            title = "☀️ 午盘速递 | " + datetime.now().strftime("%m-%d")
            return self.feishu.send_stock_report(title, content, receive_id)
        except Exception as e:
            logger.error(f"午盘推送失败: {e}")
            return False
