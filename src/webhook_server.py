"""飞书Webhook服务 - 处理交互请求（企业自建应用）"""
import json
import re
import time
from typing import Any, Dict, Set, Tuple
from threading import Lock

from flask import Flask, jsonify, request
from loguru import logger

from src.config import get_config
from src.feishu_client import FeishuClient
from src.stock_query import StockQueryService


app = Flask(__name__)

# 消息去重：记录最近处理过的message_id（防止飞书重试）
_processed_messages: Set[str] = set()
_processed_messages_lock = Lock()
_MESSAGE_CACHE_TTL = 60  # 60秒后清理记录


class FeishuWebhookHandler:
    """飞书Webhook处理器"""

    def __init__(self):
        self.query_service = StockQueryService()
        self.config = get_config()
        self.feishu = FeishuClient(
            app_id=self.config.feishu_app_id,
            app_secret=self.config.feishu_app_secret
        )

    def parse_command(self, text: str) -> Tuple[str, str]:
        """解析命令"""
        text = text.strip()

        # 帮助
        if text in ["帮助", "help", "?"]:
            return "help", ""

        # 大盘
        if text in ["大盘", "指数", "市场"]:
            return "market", ""

        # 自选股列表
        if text.startswith("自选"):
            parts = text.split()
            if len(parts) == 2 and parts[1] == "列表":
                return "watchlist", "list"
            elif len(parts) == 3:
                action = parts[1]
                stock = parts[2]
                if action in ["添加", "加", "add"]:
                    return "watchlist", f"add:{stock}"
                elif action in ["删除", "移除", "remove", "del"]:
                    return "watchlist", f"remove:{stock}"
            return "watchlist", "unknown"

        # 查询股票（去掉"查询"二字）
        if text.startswith("查询"):
            stock = text[2:].strip()
            return "query", stock

        # 直接输入股票代码或名称
        if re.match(r"^\d{6}$", text):
            return "query", text

        # 可能是股票名称（简短的中文）
        if len(text) <= 10 and not text.startswith(" "):
            return "query", text

        return "unknown", text

    def get_help_text(self) -> str:
        """返回帮助文本"""
        return """
**📊 股票分析机器人 - 使用帮助**

**基础命令：**
• `查询 股票名称/代码` - 查询股票完整分析
  示例：`查询 贵州茅台`
  示例：`查询 600519`

• `大盘` - 查看当前大盘指数

• `帮助` - 显示此帮助信息

**自选股管理：**
• `自选 列表` - 查看自选股列表
• `自选 添加 股票名称` - 添加自选股
• `自选 删除 股票名称` - 删除自选股
"""

    def handle(self, data: Dict) -> str:
        """处理请求并返回响应文本"""
        try:
            # 解析飞书消息格式
            msg_type = data.get("msg_type", "")
            if msg_type == "text":
                text = data.get("text", {}).get("content", "")
            else:
                return "暂不支持此消息类型"

            command, param = self.parse_command(text)

            if command == "help":
                return self.get_help_text()

            elif command == "market":
                return self.query_service.get_market_summary()

            elif command == "query":
                if not param:
                    return "请输入要查询的股票名称或代码\n例如：`查询 贵州茅台` 或 `查询 600519`"
                result = self.query_service.query_stock(param)
                if result:
                    return result
                else:
                    return f"未找到股票: {param}\n请检查股票代码或名称是否正确"

            elif command == "watchlist":
                return self._handle_watchlist(param)

            else:
                return f"未知命令: {text}\n输入 `帮助` 查看可用命令"

        except Exception as e:
            logger.error(f"处理请求失败: {e}")
            return f"处理失败: {str(e)}"

    def _handle_watchlist(self, action: str) -> str:
        """处理自选股命令"""
        if action == "list":
            watchlist = self.config.watchlist
            if not watchlist:
                return "**【自选股列表】**\n\n暂无自选股"
            content = "**【自选股列表】**\n\n"
            for code in watchlist:
                quote = self.query_service.fetcher.get_realtime_quote(code)
                if quote:
                    trend = "📈" if quote["change_pct"] >= 0 else "📉"
                    content += f"{trend} {quote['name']} ({code}): {quote['price']} ({quote['change_pct']:+.2f}%)\n"
                else:
                    content += f"❓ {code}\n"
            return content

        elif action.startswith("add:"):
            stock_name = action[4:].strip()
            # 搜索股票代码
            quote = self.query_service.fetcher.get_realtime_quote(stock_name)
            if not quote:
                return f"未找到股票: {stock_name}\n请检查股票名称或代码是否正确"
            code = quote["code"]
            # 检查是否已在自选股列表
            if code in self.config.watchlist:
                return f"**{quote['name']}** ({code}) 已在自选股列表中"
            # 添加到自选股
            if self.config.add_to_watchlist(code):
                return f"✅ 已添加 **{quote['name']}** ({code}) 到自选股"
            else:
                return f"❌ 添加失败，请稍后重试"

        elif action.startswith("remove:"):
            stock_name = action[7:].strip()
            # 搜索股票代码
            quote = self.query_service.fetcher.get_realtime_quote(stock_name)
            if not quote:
                return f"未找到股票: {stock_name}\n请检查股票名称或代码是否正确"
            code = quote["code"]
            # 检查是否在自选股列表
            if code not in self.config.watchlist:
                return f"**{quote['name']}** ({code}) 不在自选股列表中"
            # 从自选股删除
            if self.config.remove_from_watchlist(code):
                return f"✅ 已删除 **{quote['name']}** ({code})"
            else:
                return f"❌ 删除失败，请稍后重试"

        else:
            return "自选股命令格式：\n• `自选 列表`\n• `自选 添加 股票名称`\n• `自选 删除 股票名称`"

    def send_reply(self, receive_id: str, content: str) -> bool:
        """发送回复消息"""
        return self.feishu.send_markdown(content, receive_id, receive_id_type="chat_id")


# 全局处理器
handler: FeishuWebhookHandler = None


@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    """处理飞书Webhook请求"""
    global handler, _processed_messages
    try:
        # 确保handler已初始化
        if handler is None:
            logger.warning("handler未初始化，正在初始化...")
            init_handler()
            logger.warning(f"handler初始化完成: {handler}")

        data = request.get_json() or {}
        logger.info(f"收到Webhook请求")

        # 检查是否是飞书URL验证请求
        challenge = data.get("challenge") or request.args.get("challenge", "")
        if challenge:
            logger.info("飞书URL验证通过")
            return jsonify({"challenge": challenge})

        # 检查是否是事件回调
        event = data.get("event", {})
        logger.info(f"event: {event}")
        if event:
            # 消息去重：基于message_id
            message_id = event.get("message", {}).get("message_id", "")
            if message_id:
                with _processed_messages_lock:
                    if message_id in _processed_messages:
                        logger.info(f"忽略重复消息: {message_id}")
                        return jsonify({"code": 0, "msg": "duplicate"})
                    _processed_messages.add(message_id)
                    # 清理过期记录
                    if len(_processed_messages) > 1000:
                        _processed_messages.clear()

            # 获取消息内容
            msg_type = event.get("message", {}).get("message_type", "")
            # 获取消息内容
            msg_type = event.get("message", {}).get("message_type", "")
            text = event.get("message", {}).get("content", "")
            logger.info(f"原始text: {text}")

            # 解析JSON格式的content
            try:
                content_obj = json.loads(text)
                text = content_obj.get("text", "")
                logger.info(f"解析后text: {text}")
            except:
                pass

            # 去掉机器人提及标记（如 @_user_1）
            text = re.sub(r'@_user_\d+\s*', '', text).strip()
            logger.info(f"处理后text: {text}")

            # 获取群chat_id（用于回复到群）
            chat_id = event.get("message", {}).get("chat_id", "")
            logger.info(f"chat_id: {chat_id}")

            # 处理消息
            logger.info(f"开始处理消息，handler: {handler}")
            response_text = handler.handle({"msg_type": msg_type, "text": {"content": text}})
            logger.info(f"处理完成，response: {response_text[:100] if response_text else 'None'}...")

            # 发送回复到群
            if chat_id:
                logger.info(f"准备发送回复到: {chat_id}")
                result = handler.send_reply(chat_id, response_text)
                logger.info(f"发送结果: {result}")

        return jsonify({"code": 0, "msg": "success"})

    except Exception as e:
        logger.error(f"Webhook处理失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"code": 1, "msg": str(e)}), 500


@app.route("/health", methods=["GET"])
def health():
    """健康检查"""
    return jsonify({"status": "ok"})


def init_handler():
    """初始化处理器"""
    global handler
    handler = FeishuWebhookHandler()


def run_server(host="0.0.0.0", port=5000):
    """启动Webhook服务器"""
    init_handler()
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    run_server()
