"""配置管理模块"""
import os
from pathlib import Path
from typing import List, Optional

import yaml


class Config:
    """系统配置类"""

    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = os.environ.get(
                "STOCK_CONFIG_PATH",
                Path(__file__).parent.parent / "config" / "config.yaml"
            )

        self.config_path = Path(config_path)
        self._config = self._load_config()

    def _load_config(self) -> dict:
        """加载配置文件"""
        if not self.config_path.exists():
            raise FileNotFoundError(f"配置文件不存在: {self.config_path}")

        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    # 飞书配置
    @property
    def feishu_app_id(self) -> str:
        return self._config.get("feishu", {}).get("app_id", "")

    @property
    def feishu_app_secret(self) -> str:
        return self._config.get("feishu", {}).get("app_secret", "")

    @property
    def feishu_chat_id(self) -> str:
        return self._config.get("feishu", {}).get("chat_id", "")

    # 推送时间
    @property
    def pre_market_time(self) -> str:
        return self._config.get("push_time", {}).get("pre_market", "09:15")

    @property
    def after_close_time(self) -> str:
        return self._config.get("push_time", {}).get("after_close", "15:15")

    # 自选股
    @property
    def watchlist(self) -> List[str]:
        return self._config.get("watchlist", [])

    # 预警配置
    @property
    def price_change_threshold(self) -> float:
        return self._config.get("alert", {}).get("price_change_threshold", 0.05)

    @property
    def alert_enabled(self) -> bool:
        return self._config.get("alert", {}).get("enabled", False)

    # 日志配置
    @property
    def log_level(self) -> str:
        return self._config.get("log", {}).get("level", "INFO")

    # 自选股管理
    def add_to_watchlist(self, stock_code: str) -> bool:
        """添加自选股"""
        try:
            watchlist = self._config.get("watchlist", [])
            if stock_code not in watchlist:
                watchlist.append(stock_code)
                self._config["watchlist"] = watchlist
                self._save_config()
            return True
        except Exception as e:
            import traceback
            traceback.print_exc()
            return False

    def remove_from_watchlist(self, stock_code: str) -> bool:
        """删除自选股"""
        try:
            watchlist = self._config.get("watchlist", [])
            if stock_code in watchlist:
                watchlist.remove(stock_code)
                self._config["watchlist"] = watchlist
                self._save_config()
            return True
        except Exception as e:
            import traceback
            traceback.print_exc()
            return False

    def _save_config(self):
        """保存配置到文件"""
        with open(self.config_path, "w", encoding="utf-8") as f:
            yaml.safe_dump(self._config, f, allow_unicode=True, default_flow_style=False)


# 全局配置实例
_config: Optional[Config] = None


def get_config() -> Config:
    """获取配置实例"""
    global _config
    if _config is None:
        _config = Config()
    return _config
