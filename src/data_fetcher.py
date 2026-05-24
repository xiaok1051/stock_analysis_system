"""数据获取模块 - 基于新浪/东方财富多数据源"""
import re
import time
from typing import Dict, List, Optional
from threading import Lock

import requests
import pandas as pd
from loguru import logger


class StockDataFetcher:
    """股票数据获取器"""

    # 新浪股票接口配置
    SINA_HEADERS = {
        "Referer": "https://finance.sina.com.cn",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    def __init__(self):
        self._stock_name_to_code = {}  # 股票名称->代码映射缓存
        self._stock_code_to_name = {}  # 股票代码->名称映射缓存
        self._last_request_time = 0
        self._min_request_interval = 1  # 最小请求间隔（秒）
        self._lock = Lock()

    def _request_with_retry(self, url: str, max_retries: int = 3, **kwargs) -> Optional[requests.Response]:
        """带重试的HTTP请求"""
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    time.sleep(2)
                response = requests.get(url, timeout=10, **kwargs)
                if response.status_code == 200 and response.text:
                    return response
            except Exception as e:
                logger.warning(f"请求失败 (尝试 {attempt+1}/{max_retries}): {e}")
        return None

    def _get_sina_quote(self, symbol: str) -> Optional[Dict]:
        """通过新浪接口获取股票/指数行情"""
        # 确定市场前缀：沪市用sh，深市用sz，指数代码可能是sh或sz前缀
        if symbol.startswith(("sh", "sz")):
            # 已经是完整代码（如 sh000001, sz399001）
            market, code = symbol[:2], symbol[2:]
        elif symbol.startswith(("6", "5", "9")):
            # 沪市股票
            market, code = "sh", symbol
        else:
            # 深市股票或指数
            market, code = "sz", symbol

        url = f"https://hq.sinajs.cn/list={market}{code}"
        resp = self._request_with_retry(url, headers=self.SINA_HEADERS)
        if not resp:
            return None

        text = resp.text
        # 解析 var hq_str_sh600519="贵州茅台,..." 或 var hq_str_sh000001="上证指数,..."
        match = re.search(r'hq_str_\w+="(.+)"', text)
        if not match:
            return None

        fields = match.group(1).split(",")
        # 指数字段数可能少于32
        if len(fields) < 10:
            logger.warning(f"数据字段不足 {symbol}: {fields}")
            return None

        # 新浪数据格式：
        # 0: 名称, 1: 开盘价, 2: 昨收, 3: 当前价, 4: 最高, 5: 最低,
        # 6: 买一价, 7: 卖一价, 8: 成交量, 9: 成交额,
        # 10-19: 买1-5价/量, 20-29: 卖1-5价/量, 30: 日期, 31: 时间
        try:
            name = fields[0]
            open_price = float(fields[1])
            prev_close = float(fields[2])
            price = float(fields[3])
            high = float(fields[4])
            low = float(fields[5])
            volume = float(fields[8])  # 成交量（股）
            amount = float(fields[9])  # 成交额（元）
            change_pct = (price - prev_close) / prev_close * 100 if prev_close else 0

            return {
                "code": symbol,
                "name": name,
                "price": price,
                "change_pct": change_pct,
                "volume": volume,
                "amount": amount,
                "high": high,
                "low": low,
                "open": open_price,
                "close": prev_close,
            }
        except (ValueError, IndexError) as e:
            logger.warning(f"解析新浪行情数据失败 {symbol}: {e}")
            return None

    def _search_stock_by_name(self, name: str) -> Optional[str]:
        """根据股票名称搜索股票代码"""
        # 缓存命中
        if name in self._stock_name_to_code:
            return self._stock_name_to_code[name]

        # 使用东方财富搜索接口
        try:
            url = f"https://searchapi.eastmoney.com/api/suggest/get"
            params = {
                "input": name,
                "type": "14",
                "token": "D43BF722C8E33BDC906FB84D85E326E8",
                "count": 5
            }
            resp = self._request_with_retry(url, params=params)
            if resp:
                import json
                data = resp.json()
                items = data.get("QuotationCodeTable", {}).get("Data", [])
                for item in items:
                    if name in item.get("Name", ""):
                        code = item.get("Code", "")
                        self._stock_name_to_code[name] = code
                        self._stock_code_to_name[code] = item.get("Name", "")
                        return code
        except Exception as e:
            logger.warning(f"搜索股票失败 {name}: {e}")

        return None

    def get_realtime_quote(self, symbol: str) -> Optional[Dict]:
        """获取实时行情（单只股票）"""
        # 如果是股票名称，先搜索代码
        if not symbol.isdigit():
            code = self._search_stock_by_name(symbol)
            if code:
                symbol = code
            else:
                logger.warning(f"未找到股票: {symbol}")
                return None

        # 限制请求频率
        with self._lock:
            elapsed = time.time() - self._last_request_time
            if elapsed < self._min_request_interval:
                time.sleep(self._min_request_interval - elapsed)
            self._last_request_time = time.time()

        # 使用新浪接口获取行情
        return self._get_sina_quote(symbol)

    def get_index_quote(self, symbol: str = "000001") -> Optional[Dict]:
        """获取指数行情"""
        # 新浪指数代码格式：sh000001（上证）、sz399001（深证）、sz399006（创业板）
        symbol_map = {
            "000001": "sh000001",
            "399001": "sz399001",
            "399006": "sz399006",
        }
        sina_code = symbol_map.get(symbol, "sh000001")
        return self._get_sina_quote(sina_code)

    def get_historical_data(self, symbol: str, period: str = "daily", adjust: str = "") -> Optional[pd.DataFrame]:
        """获取历史K线数据（使用新浪接口）"""
        try:
            # 确定市场前缀
            if symbol.startswith(("6", "5", "9")):
                market = "sh"
            else:
                market = "sz"

            # 新浪K线接口
            scale_map = {"daily": 240, "weekly": 240, "monthly": 240}
            scale = scale_map.get(period, 240)

            url = f"https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData"
            params = {
                "symbol": f"{market}{symbol}",
                "scale": scale,
                "ma": "no",
                "datalen": 100
            }

            resp = self._request_with_retry(url, params=params, headers=self.SINA_HEADERS)
            if not resp:
                return None

            data = resp.json()
            if not data:
                return None

            # 转换为 DataFrame
            df = pd.DataFrame(data)
            df.columns = ["date", "open", "high", "low", "close", "volume"]
            df["date"] = pd.to_datetime(df["date"])
            for col in ["open", "high", "low", "close", "volume"]:
                df[col] = pd.to_numeric(df[col])
            return df
        except Exception as e:
            logger.error(f"获取历史数据失败 {symbol}: {e}")
            return None

    def get_stock_basic_info(self, symbol: str) -> Optional[Dict]:
        """获取股票基本信息（使用东方财富）"""
        try:
            import akshare as ak
            df = ak.stock_individual_info_em(symbol=symbol)
            info = {}
            for _, row in df.iterrows():
                info[row["item"]] = row["value"]
            return info
        except Exception as e:
            logger.error(f"获取股票基本信息失败 {symbol}: {e}")
            return None

    def get_market_news(self, date: Optional[str] = None) -> List[Dict]:
        """获取市场新闻（使用东方财富）"""
        try:
            import akshare as ak
            df = ak.stock_news_em()
            news_list = []
            for _, row in df.head(10).iterrows():
                news_list.append({
                    "title": row["新闻标题"],
                    "url": row["新闻链接"],
                    "datetime": row["发布时间"],
                    "source": row["文章来源"],
                })
            return news_list
        except Exception as e:
            logger.error(f"获取市场新闻失败: {e}")
            return []

    def get_limit_up_list(self) -> List[Dict]:
        """获取涨停股列表（使用东方财富）"""
        try:
            import akshare as ak
            from datetime import datetime
            today = datetime.now().strftime("%Y%m%d")
            df = ak.stock_zt_pool_em(date=today)
            zt_list = []
            for _, row in df.head(20).iterrows():
                zt_list.append({
                    "code": row["代码"],
                    "name": row["名称"],
                    "close": row["最新价"],
                    "change_pct": row["涨跌幅"],
                    "boards": row["连板数"],
                    "reason": row.get("涨停统计", ""),
                })
            return zt_list
        except Exception as e:
            logger.error(f"获取涨停股列表失败: {e}")
            return []

    def get_limit_down_list(self) -> List[Dict]:
        """获取跌停股列表（使用东方财富）"""
        try:
            import akshare as ak
            from datetime import datetime, timedelta
            today = datetime.now().strftime("%Y%m%d")
            df = ak.stock_zt_pool_dtgc_em(date=today)
            dt_list = []
            for _, row in df.head(20).iterrows():
                dt_list.append({
                    "code": row["代码"],
                    "name": row["名称"],
                    "close": row["最新价"],
                    "change_pct": row["涨跌幅"],
                })
            return dt_list
        except Exception as e:
            logger.error(f"获取跌停股列表失败: {e}")
            return []

    def get_sector_flow(self) -> List[Dict]:
        """获取板块资金流向（使用东方财富）"""
        try:
            import akshare as ak
            df = ak.stock_fund_flow_industry()
            flow_list = []
            for _, row in df.head(10).iterrows():
                flow_list.append({
                    "name": row["行业"],
                    "change_pct": row["行业-涨跌幅"],
                    "net_inflow": row["净额"],
                    "flow_type": "主力",
                })
            return flow_list
        except Exception as e:
            logger.error(f"获取板块资金流向失败: {e}")
            return []

    def get_north_flow(self) -> List[Dict]:
        """获取北向资金流向（使用东方财富）"""
        try:
            import akshare as ak
            df = ak.stock_hsgt_fund_flow_summary_em()
            north_list = []
            for _, row in df.iterrows():
                if row.get("资金方向") == "北向":
                    north_list.append({
                        "name": row["板块"],
                        "code": "",
                        "net_inflow": row["成交净买额"],
                        "close": row.get("指数涨跌幅", 0),
                    })
            return north_list
        except Exception as e:
            logger.error(f"获取北向资金流向失败: {e}")
            return []

    def get_individual_fund_flow(self, symbol: str) -> Optional[Dict]:
        """获取个股资金流向"""
        try:
            import akshare as ak
            if symbol.startswith(("6", "5", "9")):
                market = "sh"
            else:
                market = "sz"
            df = ak.stock_individual_fund_flow(stock=symbol, market=market)
            if df is not None and not df.empty:
                latest = df.iloc[0]
                return {
                    "main_inflow": latest.get("主力净流入-净额", 0),
                    "main_ratio": latest.get("主力净流入-净占比", 0),
                    "change_pct": latest.get("涨跌幅", 0),
                }
            return None
        except Exception as e:
            logger.error(f"获取个股资金流向失败 {symbol}: {e}")
            return None

    def get_financial_metrics(self, symbol: str) -> Optional[Dict]:
        """获取财务指标（使用新浪财经）"""
        try:
            import akshare as ak
            df = ak.stock_financial_abstract(symbol=symbol)
            if df is None or df.empty:
                return None

            # 最新报告期
            date_col = "20251231"
            if date_col not in df.columns:
                # 尝试其他可用日期
                for col in df.columns[2:]:
                    if col.startswith("20"):
                        date_col = col
                        break

            # 构建指标字典
            metrics = {}
            for _, row in df.iterrows():
                indicator = row["指标"]
                value = row.get(date_col)
                if value is not None and not pd.isna(value):
                    metrics[indicator] = value

            # 提取关键指标
            result = {}
            # 基本每股收益
            eps = metrics.get("基本每股收益")
            if eps is not None:
                result["eps"] = round(float(eps), 2)
            # 净资产收益率(ROE)
            roe = metrics.get("净资产收益率(ROE)")
            if roe is not None:
                result["roe"] = round(float(roe), 2)
            # 毛利率
            gross = metrics.get("毛利率")
            if gross is not None:
                result["gross_margin"] = round(float(gross), 2)
            # 资产负债率
            debt = metrics.get("资产负债率")
            if debt is not None:
                result["debt_ratio"] = round(float(debt), 2)
            # 营业总收入
            revenue = metrics.get("营业总收入")
            if revenue is not None:
                result["revenue"] = self._format_value(revenue)
            # 净利润
            profit = metrics.get("净利润")
            if profit is not None:
                result["net_profit"] = self._format_value(profit)
            # 营收增长率
            revenue_growth = metrics.get("营业总收入增长率")
            if revenue_growth is not None:
                result["revenue_growth"] = round(float(revenue_growth), 2)
            # 净利润增长率
            profit_growth = metrics.get("归属母公司净利润增长率")
            if profit_growth is not None:
                result["profit_growth"] = round(float(profit_growth), 2)
            # 每股净资产
            bvps = metrics.get("每股净资产")
            if bvps is not None:
                result["bvps"] = round(float(bvps), 2)

            return result if result else None
        except Exception as e:
            logger.error(f"获取财务指标失败 {symbol}: {e}")
            return None

    def _format_value(self, value: float) -> str:
        """格式化数值"""
        if abs(value) >= 1e8:
            return f"{value/1e8:.2f}亿"
        elif abs(value) >= 1e4:
            return f"{value/1e4:.2f}万"
        else:
            return f"{value:.2f}"

    def get_stock_profile(self, symbol: str) -> Optional[Dict]:
        """获取股票公司概况（使用巨潮资讯）"""
        try:
            import akshare as ak
            df = ak.stock_profile_cninfo(symbol=symbol)
            if df is None or df.empty:
                return None
            row = df.iloc[0]
            return {
                "name": row.get("公司名称", ""),
                "industry": row.get("所属行业", ""),
                "main_business": row.get("主营业务", ""),
                "business_scope": row.get("经营范围", ""),
            }
        except Exception as e:
            logger.error(f"获取公司概况失败 {symbol}: {e}")
            return None

    def get_pe_pb_ratio(self, symbol: str) -> Optional[Dict]:
        """获取股票的市盈率、市净率及历史分位"""
        try:
            import akshare as ak
            df = ak.stock_value_em(symbol=symbol)
            if df is None or df.empty:
                return None
            latest = df.iloc[0]

            result = {}
            # PE(TTM)
            pe_ttm = latest.get("PE(TTM)")
            if pe_ttm is not None and not pd.isna(pe_ttm):
                result["pe_ttm"] = round(float(pe_ttm), 2)
            # PE(静)
            pe_static = latest.get("PE(静)")
            if pe_static is not None and not pd.isna(pe_static):
                result["pe_static"] = round(float(pe_static), 2)
            # PB
            pb = latest.get("市净率")
            if pb is not None and not pd.isna(pb):
                result["pb"] = round(float(pb), 2)

            # 计算历史分位
            pe_series = df["PE(TTM)"].dropna()
            pb_series = df["市净率"].dropna()
            if len(pe_series) > 0:
                current_pe = pe_series.iloc[0]
                result["pe_percentile"] = round((pe_series < current_pe).sum() / len(pe_series) * 100, 1)
                result["pe_historic_min"] = round(float(pe_series.min()), 2)
                result["pe_historic_max"] = round(float(pe_series.max()), 2)
            if len(pb_series) > 0:
                current_pb = pb_series.iloc[0]
                result["pb_percentile"] = round((pb_series < current_pb).sum() / len(pb_series) * 100, 1)
                result["pb_historic_min"] = round(float(pb_series.min()), 2)
                result["pb_historic_max"] = round(float(pb_series.max()), 2)

            return result if result else None
        except Exception as e:
            logger.error(f"获取PE/PB失败 {symbol}: {e}")
            return None

    def get_market_stats(self) -> Dict:
        """获取市场涨跌统训"""
        try:
            import akshare as ak
            df = ak.stock_zh_a_spot()
            if df is None or df.empty:
                return {}
            rising = int(len(df[df["涨跌幅"] > 0]))
            falling = int(len(df[df["涨跌幅"] < 0]))
            flat = int(len(df[df["涨跌幅"] == 0]))
            total = len(df)
            return {
                "rising": rising,
                "falling": falling,
                "flat": flat,
                "total": total,
            }
        except Exception as e:
            logger.error(f"获取市场统计失败: {e}")
            return {}
