"""股票查询服务"""
from typing import Dict, Optional

import pandas as pd
from loguru import logger

from src.data_fetcher import StockDataFetcher
from src.technical_analysis import TechnicalAnalyzer


class StockQueryService:
    """股票查询服务"""

    def __init__(self):
        self.fetcher = StockDataFetcher()
        self.technical = TechnicalAnalyzer()

    def query_stock(self, symbol: str) -> Optional[str]:
        """查询股票完整信息"""
        # 先获取实时行情
        quote = self.fetcher.get_realtime_quote(symbol)
        if not quote:
            return None

        # 使用行情中的股票代码（确保一致性）
        code = quote["code"]

        # 获取历史数据用于技术分析
        hist_data = self.fetcher.get_historical_data(code, period="daily", adjust="qfq")
        tech_analysis = self.technical.analyze(hist_data) if hist_data is not None else {}

        # 获取基本面信息
        financial_metrics = self.fetcher.get_financial_metrics(code)
        stock_profile = self.fetcher.get_stock_profile(code)

        # 获取资金流
        north_flow = self.fetcher.get_north_flow()
        individual_flow = self.fetcher.get_individual_fund_flow(code)

        # 获取 PE/PB
        pe_pb = self.fetcher.get_pe_pb_ratio(code)

        # 构建响应
        content = self._build_stock_report(quote, tech_analysis, financial_metrics, stock_profile, north_flow, individual_flow, pe_pb)
        return content

    def _build_stock_report(
        self,
        quote: Dict,
        tech_analysis: Dict,
        financial_metrics: Optional[Dict],
        stock_profile: Optional[Dict],
        north_flow: list,
        individual_flow: Optional[Dict] = None,
        pe_pb: Optional[Dict] = None
    ) -> str:
        """构建股票报告"""
        name = quote["name"]
        code = quote["code"]
        price = quote["price"]
        change_pct = quote["change_pct"]

        # 涨跌符号
        change_sign = "+" if change_pct >= 0 else ""
        trend = "📈" if change_pct >= 0 else "📉"

        content = f"{trend} **{name}** ({code})\n\n"

        # 公司概况
        if stock_profile and stock_profile.get("main_business"):
            content += "**【公司概况】**\n"
            if stock_profile.get("industry"):
                content += f"- 行业: {stock_profile['industry']}\n"
            content += f"- 主营业务: {stock_profile['main_business']}\n\n"

        # 基本行情
        content += "**【基本行情】**\n"
        content += f"- 当前价: **{price}** {change_sign}{change_pct:.2f}%\n"
        content += f"- 今开: {quote.get('open', '-')}\n"
        content += f"- 最高: {quote.get('high', '-')}\n"
        content += f"- 最低: {quote.get('low', '-')}\n"
        content += f"- 成交量: {quote.get('volume', 0):,.0f}手\n"
        content += f"- 成交额: {quote.get('amount', 0):,.0f}万\n\n"

        # 技术分析
        if tech_analysis:
            content += "**【技术面】**\n"

            # 均线位置
            if "ma" in tech_analysis:
                ma = tech_analysis["ma"]
                content += "- 均线: "
                content += f"MA5={ma.get('MA5', '-')} "
                content += f"MA10={ma.get('MA10', '-')} "
                content += f"MA20={ma.get('MA20', '-')} "
                content += f"MA60={ma.get('MA60', '-')}\n"

                # 均线多空排列
                ma_order = []
                for key in ["MA5", "MA10", "MA20", "MA60"]:
                    if key in ma and price > ma[key]:
                        ma_order.append(key)
                if len(ma_order) >= 3:
                    content += f"✅ 多头排列（价格{len(ma_order)}条均线上方）\n"
                elif len(ma_order) == 0:
                    content += f"❌ 空头排列（价格在各均线下方）\n"

            # MACD
            if "macd" in tech_analysis:
                macd = tech_analysis["macd"]
                content += f"- MACD: {macd.get('value', '-')} (信号线: {macd.get('signal_line', '-')}) {macd.get('signal', '')}\n"

            # KDJ
            if "kdj" in tech_analysis:
                kdj = tech_analysis["kdj"]
                content += f"- KDJ: K={kdj.get('K', '-')} D={kdj.get('D', '-')} {kdj.get('signal', '')}\n"

            # RSI
            if "rsi" in tech_analysis:
                rsi = tech_analysis["rsi"]
                content += f"- RSI: {rsi.get('value', '-')} {rsi.get('signal', '')}\n"

            # BOLL
            if "boll" in tech_analysis:
                boll = tech_analysis["boll"]
                content += f"- BOLL: 上轨={boll.get('upper', '-')} 中轨={boll.get('middle', '-')} 下轨={boll.get('lower', '-')}\n"
                content += f"  股价位置: {boll.get('position', '-')}\n"

            # WR威廉指标
            if "wr" in tech_analysis:
                wr = tech_analysis["wr"]
                content += f"- WR: {wr.get('value', '-')} {wr.get('signal', '')}\n"

            # 支撑压力位
            if "support_resistance" in tech_analysis:
                sr = tech_analysis["support_resistance"]
                content += f"- 压力位: {sr.get('resistance_1', '-')} / {sr.get('resistance_2', '-')}\n"
                content += f"- 支撑位: {sr.get('support_1', '-')} / {sr.get('support_2', '-')}\n"

            content += "\n"

        # 资金面
        content += "**【资金面】**\n"
        # 北向资金
        has_data = False
        for item in north_flow:
            if item.get("net_inflow", 0) != 0:
                trend = "↑" if item["net_inflow"] > 0 else "↓"
                content += f"- {item['name']}: {trend}净流入 {item['net_inflow']:.2f}亿\n"
                has_data = True
        if not has_data:
            content += "- 今日暂无北向资金数据\n"
        # 个股资金流
        if individual_flow:
            main = individual_flow.get("main_inflow", 0)
            if main is not None and main != 0:
                trend = "↑" if main > 0 else "↓"
                ratio = individual_flow.get("main_ratio", 0)
                content += f"- 主力资金: {trend}净流入 {abs(main)/1e8:.2f}亿 (占比{ratio:.1f}%)\n"
            else:
                content += "- 主力资金: 今日无明显异动\n"
        content += "\n"

        # 基本面
        if financial_metrics:
            content += "**【基本面】**\n"
            if "eps" in financial_metrics:
                content += f"- 每股收益(EPS): {financial_metrics['eps']}元\n"
            if "roe" in financial_metrics:
                content += f"- 净资产收益率(ROE): {financial_metrics['roe']}%\n"
            if "gross_margin" in financial_metrics:
                content += f"- 毛利率: {financial_metrics['gross_margin']}%\n"
            if "debt_ratio" in financial_metrics:
                content += f"- 资产负债率: {financial_metrics['debt_ratio']}%\n"
            if "revenue" in financial_metrics:
                content += f"- 营业总收入: {financial_metrics['revenue']}\n"
            if "net_profit" in financial_metrics:
                content += f"- 净利润: {financial_metrics['net_profit']}\n"
            if "revenue_growth" in financial_metrics:
                content += f"- 营收增长率: {financial_metrics['revenue_growth']}%\n"
            if "profit_growth" in financial_metrics:
                content += f"- 净利润增长率: {financial_metrics['profit_growth']}%\n"
            if "bvps" in financial_metrics:
                content += f"- 每股净资产: {financial_metrics['bvps']}元\n"
            content += "\n"

        # 估值指标
        if pe_pb:
            content += "**【估值指标】**\n"
            pe_ttm = pe_pb.get("pe_ttm")
            pe_static = pe_pb.get("pe_static")
            pb = pe_pb.get("pb")
            pe_percentile = pe_pb.get("pe_percentile")
            pb_percentile = pe_pb.get("pb_percentile")

            def pe_level(pct):
                if pct is None:
                    return ""
                if pct < 20:
                    return "⚠️极低"
                elif pct < 40:
                    return "↓偏低"
                elif pct < 60:
                    return "→适中"
                elif pct < 80:
                    return "↑偏高"
                else:
                    return "↑↑极高"

            def pb_level(pct):
                if pct is None:
                    return ""
                if pct < 20:
                    return "⚠️极低"
                elif pct < 40:
                    return "↓偏低"
                elif pct < 60:
                    return "→适中"
                elif pct < 80:
                    return "↑偏高"
                else:
                    return "↑↑极高"

            if pe_ttm is not None:
                level_str = pe_level(pe_percentile)
                if pe_percentile is not None:
                    content += f"- 市盈率(PE-TTM): {pe_ttm:.2f} (历史分位 {pe_percentile:.1f}%, {level_str})\n"
                else:
                    content += f"- 市盈率(PE-TTM): {pe_ttm:.2f}\n"
            else:
                content += "- 市盈率(PE-TTM): 暂无\n"
            if pe_static is not None:
                content += f"- 市盈率(PE-静): {pe_static:.2f}\n"
            if pb is not None:
                level_str = pb_level(pb_percentile)
                if pb_percentile is not None:
                    content += f"- 市净率(PB): {pb:.2f} (历史分位 {pb_percentile:.1f}%, {level_str})\n"
                else:
                    content += f"- 市净率(PB): {pb:.2f}\n"
            else:
                content += "- 市净率(PB): 暂无\n"
            content += "\n"

        # 投资建议
        content += "**【综合建议】**\n"
        recommendation = self._generate_recommendation(quote, tech_analysis)
        content += recommendation

        return content

    def _generate_recommendation(self, quote: Dict, tech_analysis: Dict) -> str:
        """生成投资建议"""
        change_pct = quote.get("change_pct", 0)

        # 简单评分逻辑
        score = 50  # 基础分

        # 涨跌幅评分
        if change_pct > 5:
            score -= 20
            advice = "⚠️ 今日涨幅过大，谨慎追高"
        elif change_pct > 2:
            score -= 5
            advice = "💡 今日表现强势，可关注"
        elif change_pct < -5:
            score += 20
            advice = "💡 今日跌幅较大，可关注是否超跌"
        elif change_pct < -2:
            score += 5
            advice = "💡 今日偏弱，注意风险"
        else:
            advice = "📊 今日表现平稳"

        # 技术面调整
        if tech_analysis:
            macd_sig = tech_analysis.get("macd", {}).get("signal", "")
            rsi_sig = tech_analysis.get("rsi", {}).get("signal", "")
            kdj_sig = tech_analysis.get("kdj", {}).get("signal", "")

            if "金叉" in macd_sig:
                score += 15
                advice += "\n✅ MACD出现金叉信号"
            elif "死叉" in macd_sig:
                score -= 15
                advice += "\n⚠️ MACD出现死叉信号"

            if rsi_sig == "超卖":
                score += 10
                advice += "\n✅ RSI处于超卖区间"
            elif rsi_sig == "超买":
                score -= 10
                advice += "\n⚠️ RSI处于超买区间"

            if kdj_sig == "超卖":
                score += 5
                advice += "\n✅ KDJ处于超卖区间"
            elif kdj_sig == "超买":
                score -= 5
                advice += "\n⚠️ KDJ处于超买区间"

            wr_sig = tech_analysis.get("wr", {}).get("signal", "")
            if wr_sig == "超卖":
                score += 5
                advice += "\n✅ WR处于超卖区间"
            elif wr_sig == "超买":
                score -= 5
                advice += "\n⚠️ WR处于超买区间"

        # 限制范围
        score = max(0, min(100, score))

        # 风险等级
        if score >= 70:
            risk = "🟢 低风险"
        elif score >= 40:
            risk = "🟡 中风险"
        else:
            risk = "🔴 高风险"

        result = f"综合评分: **{score}/100** ({risk})\n"
        result += f"{advice}\n"
        result += "\n_以上仅供参考，不构成投资建议_"

        return result

    def get_market_summary(self) -> str:
        """获取大盘概要"""
        indices = [
            ("000001", "上证指数"),
            ("399001", "深证成指"),
            ("399006", "创业板指"),
        ]

        content = "**【大盘概览】**\n\n"

        for code, name in indices:
            quote = self.fetcher.get_index_quote(code)
            if quote:
                trend = "📈" if quote["change_pct"] >= 0 else "📉"
                change_sign = "+" if quote["change_pct"] >= 0 else ""
                content += f"{trend} {name}: {quote['price']} ({change_sign}{quote['change_pct']:.2f}%)\n"
                content += f"   成交额: {quote.get('amount', 0):,.0f}亿\n\n"

        # 市场情绪（简单估算）
        content += "**【市场情绪】**\n"
        content += "基于涨跌停家数比估算市场情绪\n"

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

        content += f"\n涨停: {len(limit_up)} 家 | 跌停: {len(limit_down)} 家\n"

        return content
