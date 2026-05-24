"""飞书消息推送模块 - 使用企业自建应用API"""
import json
from typing import Any, Dict, Optional

import requests
from loguru import logger


class FeishuClient:
    """飞书客户端 - 企业自建应用方式"""

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self.base_url = "https://open.feishu.cn/open-apis"
        self._tenant_access_token = None

    def get_tenant_access_token(self) -> Optional[str]:
        """获取 tenant_access_token"""
        url = f"{self.base_url}/auth/v3/tenant_access_token/internal/"
        payload = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }

        try:
            response = requests.post(url, json=payload, timeout=30)
            result = response.json()

            if result.get("code") == 0:
                self._tenant_access_token = result.get("tenant_access_token")
                logger.info("获取tenant_access_token成功")
                return self._tenant_access_token
            else:
                logger.error(f"获取tenant_access_token失败: {result}")
                return None

        except Exception as e:
            logger.error(f"获取tenant_access_token异常: {e}")
            return None

    def send_text(self, text: str, receive_id: str = None) -> bool:
        """发送文本消息"""
        # 如果没有指定接收者，尝试获取会话ID
        payload = {
            "receive_id": receive_id or "oc_xxxxx",  # 需要替换为实际的open_id或chat_id
            "msg_type": "text",
            "content": json.dumps({"text": text})
        }
        return self._send_message(payload)

    def send_markdown(self, content: str, receive_id: str = None, receive_id_type: str = "chat_id") -> bool:
        """发送Markdown格式消息（通过卡片）"""
        payload = {
            "receive_id": receive_id or "oc_xxxxx",
            "msg_type": "interactive",
            "content": json.dumps({
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {"tag": "plain_text", "content": "📈 股票分析"},
                    "template": "blue"
                },
                "elements": [
                    {
                        "tag": "markdown",
                        "content": content
                    }
                ]
            })
        }
        return self._send_message(payload, receive_id_type)

    def send_stock_report(self, title: str, content: str, receive_id: str = None, receive_id_type: str = "chat_id") -> bool:
        """发送股票报告（带标题）"""
        payload = {
            "receive_id": receive_id or "oc_xxxxx",
            "msg_type": "interactive",
            "content": json.dumps({
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {"tag": "plain_text", "content": title},
                    "template": "blue" if "盘前" in title else "green"
                },
                "elements": [
                    {
                        "tag": "markdown",
                        "content": content
                    }
                ]
            })
        }
        return self._send_message(payload, receive_id_type)

    def _send_message(self, payload: Dict[str, Any], receive_id_type: str = "chat_id") -> bool:
        """发送消息到飞书"""
        # 获取token
        token = self.get_tenant_access_token()
        if not token:
            logger.error("未获取到token，发送失败")
            return False

        # 调用发消息API
        url = f"{self.base_url}/im/v1/messages?receive_id_type={receive_id_type}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            result = response.json()

            if result.get("code") == 0:
                logger.info("飞书消息发送成功")
                return True
            else:
                logger.error(f"飞书消息发送失败: {result}")
                return False

        except Exception as e:
            logger.error(f"飞书请求异常: {e}")
            return False


class StockQueryResponse:
    """股票查询响应构建器"""

    @staticmethod
    def build_stock_info(
        name: str,
        code: str,
        price: float,
        change_pct: float,
        volume: float,
        market_cap: float,
        pe: Optional[float] = None,
        pb: Optional[float] = None,
        roe: Optional[float] = None,
        macd_signal: Optional[str] = None,
        kdj_signal: Optional[str] = None,
        recommendation: Optional[str] = None
    ) -> str:
        """构建股票信息Markdown"""
        trend = "📈" if change_pct >= 0 else "📉"
        change_sign = "+" if change_pct >= 0 else ""

        content = f"""
{trend} **{name}** ({code})

当前价: **{price}** {change_sign}{change_pct}%

---
**行情数据**
- 成交量: {volume:,.0f}手
- 市值: {market_cap:,.2f}亿

"""

        if pe:
            content += f"**基本面**\n- 市盈率(PE): {pe}\n"
        if pb:
            content += f"- 市净率(PB): {pb}\n"
        if roe:
            content += f"- 净资产收益率(ROE): {roe}%\n"

        content += "\n"

        if macd_signal or kdj_signal:
            content += "**技术指标**\n"
            if macd_signal:
                content += f"- MACD: {macd_signal}\n"
            if kdj_signal:
                content += f"- KDJ: {kdj_signal}\n"
            content += "\n"

        if recommendation:
            content += f"**投资建议**: {recommendation}\n"

        return content
