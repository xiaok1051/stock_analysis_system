"""技术分析模块"""
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd


class TechnicalAnalyzer:
    """技术分析器"""

    @staticmethod
    def calculate_ma(prices: pd.Series, period: int) -> float:
        """计算移动平均线"""
        return round(prices.tail(period).mean(), 2)

    @staticmethod
    def calculate_ema(prices: pd.Series, period: int) -> float:
        """计算指数移动平均线"""
        return round(prices.ewm(span=period).mean().iloc[-1], 2)

    @staticmethod
    def calculate_macd(
        prices: pd.Series,
        fast: int = 12,
        slow: int = 26,
        signal: int = 9
    ) -> Tuple[float, float, str]:
        """计算MACD指标"""
        ema_fast = prices.ewm(span=fast).mean()
        ema_slow = prices.ewm(span=slow).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal).mean()
        histogram = macd_line - signal_line

        macd_value = round(macd_line.iloc[-1], 2)
        signal_value = round(signal_line.iloc[-1], 2)
        hist_value = round(histogram.iloc[-1], 2)

        # 判断信号
        if hist_value > 0 and macd_value > signal_value:
            signal = "金叉（看涨）"
        elif hist_value < 0 and macd_value < signal_value:
            signal = "死叉（看跌）"
        elif hist_value > 0:
            signal = "多头排列"
        else:
            signal = "空头排列"

        return macd_value, signal_value, signal

    @staticmethod
    def calculate_kdj(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series,
        n: int = 9,
        m1: int = 3,
        m2: int = 3
    ) -> Tuple[float, float, str]:
        """计算KDJ指标"""
        lowest_low = low.rolling(window=n).min()
        highest_high = high.rolling(window=n).max()

        rsv = (close - lowest_low) / (highest_high - lowest_low) * 100
        K = rsv.ewm(com=m1 - 1, adjust=False).mean()
        D = K.ewm(com=m2 - 1, adjust=False).mean()
        J = 3 * K - 2 * D

        k_value = round(K.iloc[-1], 2)
        d_value = round(D.iloc[-1], 2)
        j_value = round(J.iloc[-1], 2)

        # 判断信号
        if k_value > d_value and j_value < 80:
            signal = "偏多"
        elif k_value < d_value and j_value > 20:
            signal = "偏空"
        elif j_value > 80:
            signal = "超买"
        elif j_value < 20:
            signal = "超卖"
        else:
            signal = "中性"

        return k_value, d_value, signal

    @staticmethod
    def calculate_rsi(prices: pd.Series, period: int = 14) -> Tuple[float, str]:
        """计算RSI指标"""
        delta = prices.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        rsi_value = round(rsi.iloc[-1], 2)

        # 判断信号
        if rsi_value > 70:
            signal = "超买"
        elif rsi_value < 30:
            signal = "超卖"
        elif rsi_value > 50:
            signal = "偏多"
        else:
            signal = "偏空"

        return rsi_value, signal

    @staticmethod
    def calculate_support_resistance(
        high: pd.Series,
        low: pd.Series,
        close: pd.Series
    ) -> Dict[str, float]:
        """计算支撑位和压力位"""
        # 简单方法：使用近期高低点
        recent_high = high.tail(20).max()
        recent_low = low.tail(20).min()

        # pivot point
        pivot = (high.iloc[-1] + low.iloc[-1] + close.iloc[-1]) / 3

        return {
            "resistance_1": round(recent_high, 2),
            "resistance_2": round(pivot * 2 - recent_low, 2),
            "support_1": round(recent_low, 2),
            "support_2": round(pivot * 2 - recent_high, 2),
        }

    @staticmethod
    def calculate_boll(prices: pd.Series, period: int = 20, std_dev: int = 2) -> Dict:
        """计算布林带指标"""
        middle = prices.rolling(window=period).mean()
        std = prices.rolling(window=period).std()
        upper = middle + std_dev * std
        lower = middle - std_dev * std

        upper_val = round(upper.iloc[-1], 2)
        middle_val = round(middle.iloc[-1], 2)
        lower_val = round(lower.iloc[-1], 2)
        bandwidth = round((upper_val - lower_val) / middle_val * 100, 2)

        # 当前价格在布林带中的位置
        current = prices.iloc[-1]
        if current > upper_val:
            position = "突破上轨"
        elif current < lower_val:
            position = "跌破下轨"
        else:
            position = "轨道内"

        return {
            "upper": upper_val,
            "middle": middle_val,
            "lower": lower_val,
            "bandwidth": bandwidth,
            "position": position,
        }

    @staticmethod
    def calculate_wr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> Tuple[float, str]:
        """计算威廉指标"""
        highest_high = high.rolling(window=period).max()
        lowest_low = low.rolling(window=period).min()

        wr = -100 * (highest_high - close) / (highest_high - lowest_low)
        wr_value = round(wr.iloc[-1], 2)

        # 信号判断
        if wr_value > -20:
            signal = "超买"
        elif wr_value < -80:
            signal = "超卖"
        elif wr_value > -50:
            signal = "偏空"
        else:
            signal = "偏多"

        return wr_value, signal

    def analyze(self, df: pd.DataFrame) -> Dict:
        """综合技术分析"""
        if df is None or len(df) < 30:
            return {}

        close = df["close"]
        high = df["high"]
        low = df["low"]

        # 均线
        ma5 = self.calculate_ma(close, 5)
        ma10 = self.calculate_ma(close, 10)
        ma20 = self.calculate_ma(close, 20)
        ma60 = self.calculate_ma(close, 60)

        # MACD
        macd_val, macd_sig, macd_signal = self.calculate_macd(close)

        # KDJ
        k_val, d_val, kdj_signal = self.calculate_kdj(high, low, close)

        # RSI
        rsi_val, rsi_signal = self.calculate_rsi(close)

        # 支撑压力
        sr_levels = self.calculate_support_resistance(high, low, close)

        # 布林带
        boll = self.calculate_boll(close)

        # 威廉指标
        wr_val, wr_signal = self.calculate_wr(high, low, close)

        return {
            "ma": {
                "MA5": ma5,
                "MA10": ma10,
                "MA20": ma20,
                "MA60": ma60,
            },
            "macd": {
                "value": macd_val,
                "signal_line": macd_sig,
                "signal": macd_signal,
            },
            "kdj": {
                "K": k_val,
                "D": d_val,
                "signal": kdj_signal,
            },
            "rsi": {
                "value": rsi_val,
                "signal": rsi_signal,
            },
            "boll": boll,
            "wr": {
                "value": wr_val,
                "signal": wr_signal,
            },
            "support_resistance": sr_levels,
        }
