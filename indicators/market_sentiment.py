"""
市场情绪指标计算
计算市场情绪分数，包括涨停家数、封板率、赚钱效应等
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import pandas as pd

from data_sources.base import DataSource
from core.context import context
from utils.logger import get_logger
from utils.trading_calendar import get_previous_trading_day


class MarketSentiment:
    """市场情绪指标计算器"""

    def __init__(self, data_source: Optional[DataSource] = None):
        """
        初始化市场情绪计算器

        Args:
            data_source: 数据源实例
        """
        self.data_source = data_source or context.get_data_source()
        self.logger = get_logger("market_sentiment")
        self.config = context.get_strategy_config()

    def calculate_sentiment_score(self, date: str) -> float:
        """
        计算市场情绪分数

        Args:
            date: 计算日期 (YYYY-MM-DD)

        Returns:
            float: 情绪分数 [0,1]
        """
        try:
            # 获取当日市场情绪数据
            sentiment_data = self.data_source.get_market_sentiment_data(date)

            # 获取权重配置
            weights = {
                'limit_up_count': self.config.limit_up_count_weight,
                'seal_rate': self.config.seal_rate_weight,
                'profit_effect': self.config.profit_effect_weight
            }

            # 计算各项指标的标准化分数
            scores = {}

            # 涨停家数分数（标准化到[0,1]）
            limit_up_count = sentiment_data.get('limit_up_count', 0)
            scores['limit_up_count'] = min(1.0, limit_up_count / 100.0)  # 假设100家为满分

            # 封板率分数（已经是[0,1]范围）
            scores['seal_rate'] = sentiment_data.get('seal_rate', 0.0)

            # 赚钱效应分数
            scores['profit_effect'] = self._calculate_profit_effect(date)

            # 加权计算总情绪分数
            total_score = sum(scores[key] * weights[key] for key in scores.keys())
            total_weight = sum(weights.values())

            if total_weight > 0:
                final_score = total_score / total_weight
            else:
                final_score = 0.0

            # 确保分数在[0,1]范围内
            final_score = max(0.0, min(1.0, final_score))

            self.logger.debug(
                ".3f"
                ".3f"
            )

            return final_score

        except Exception as e:
            self.logger.error(f"计算市场情绪分数失败: {e}")
            return 0.0

    def _calculate_profit_effect(self, date: str) -> float:
        """
        计算赚钱效应

        Args:
            date: 计算日期

        Returns:
            float: 赚钱效应分数 [0,1]
        """
        try:
            days = self.config.profit_effect_days

            # 获取近N日的所有股票数据
            end_date = date
            start_date = self._get_date_before(date, days)

            # 获取市场主要股票的日线数据（简化实现）
            major_symbols = self._get_major_symbols()

            if not major_symbols:
                return 0.0

            bars = self.data_source.get_daily_bars(major_symbols, start_date, end_date)

            if not bars:
                return 0.0

            # 转换为DataFrame便于计算
            df = self.data_source.get_daily_bars_df(major_symbols, start_date, end_date)

            if df.empty:
                return 0.0

            # 计算每日平均涨跌幅
            daily_returns = df.groupby('date')['pct_change'].mean()

            # 计算赚钱效应（上涨天数占比）
            positive_days = (daily_returns > 0).sum()
            total_days = len(daily_returns)

            if total_days == 0:
                return 0.0

            profit_effect = positive_days / total_days

            # 也可以计算平均涨幅等更复杂的指标
            # avg_return = daily_returns.mean()
            # profit_effect = max(0, min(1, (avg_return + 10) / 20))  # 标准化处理

            return profit_effect

        except Exception as e:
            self.logger.error(f"计算赚钱效应失败: {e}")
            return 0.0

    def _get_major_symbols(self, limit: int = 50) -> List[str]:
        """
        获取主要股票代码（简化实现）

        Args:
            limit: 返回股票数量限制

        Returns:
            List[str]: 主要股票代码列表
        """
        try:
            # 获取基础股票信息
            stocks = self.data_source.get_stock_basic()

            # 过滤掉ST股票，选择主要股票
            major_stocks = [
                stock.symbol for stock in stocks
                if not stock.is_st and stock.market in ['沪市', '深市']
            ]

            return major_stocks[:limit]

        except Exception as e:
            self.logger.error(f"获取主要股票失败: {e}")
            # 返回一些默认的主要股票
            return [
                '000001.SZ', '000002.SZ', '600000.SH', '600036.SH',
                '000858.SZ', '600519.SH', '002594.SZ', '300750.SZ'
            ]

    def _get_date_before(self, date: str, days: int) -> str:
        """
        获取日期前的日期

        Args:
            date: 日期 (YYYY-MM-DD)
            days: 天数

        Returns:
            str: 结果日期
        """
        dt = datetime.strptime(date, '%Y-%m-%d')
        result_dt = dt - timedelta(days=days)
        return result_dt.strftime('%Y-%m-%d')

    def is_market_sentiment_good(self, date: str) -> bool:
        """
        判断市场情绪是否良好

        Args:
            date: 判断日期

        Returns:
            bool: 是否良好
        """
        score = self.calculate_sentiment_score(date)
        return score >= self.config.market_sentiment_threshold

    def get_sentiment_analysis(self, date: str) -> Dict[str, Any]:
        """
        获取详细的情绪分析

        Args:
            date: 分析日期

        Returns:
            Dict[str, Any]: 情绪分析结果
        """
        score = self.calculate_sentiment_score(date)
        sentiment_data = self.data_source.get_market_sentiment_data(date)

        return {
            'date': date,
            'sentiment_score': score,
            'is_good': self.is_market_sentiment_good(date),
            'limit_up_count': sentiment_data.get('limit_up_count', 0),
            'seal_rate': sentiment_data.get('seal_rate', 0.0),
            'profit_effect': self._calculate_profit_effect(date),
            'threshold': self.config.market_sentiment_threshold
        }