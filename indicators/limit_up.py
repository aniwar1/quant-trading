"""
涨停板指标计算
判断股票是否连续涨停，排除一字板等
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta

from data_sources.base import DataSource, DailyBar
from core.context import context
from utils.logger import get_logger
from utils.trading_calendar import get_previous_trading_day


class LimitUpAnalyzer:
    """涨停板分析器"""

    def __init__(self, data_source: Optional[DataSource] = None):
        """
        初始化涨停板分析器

        Args:
            data_source: 数据源实例
        """
        self.data_source = data_source or context.get_data_source()
        self.logger = get_logger("limit_up_analyzer")
        self.config = context.get_strategy_config()

    def is_consecutive_limit_up(self, symbol: str, date: str, days: Optional[int] = None) -> bool:
        """
        判断是否连续涨停

        Args:
            symbol: 股票代码
            date: 判断日期 (YYYY-MM-DD)
            days: 连续天数，默认使用配置值

        Returns:
            bool: 是否连续涨停
        """
        if days is None:
            days = self.config.consecutive_days

        try:
            # 获取历史数据
            start_date = self._get_date_before(date, days * 2)  # 多获取一些数据
            bars = self.data_source.get_daily_bars([symbol], start_date, date)

            if not bars:
                return False

            # 按日期排序（最新的在前面）
            bars.sort(key=lambda x: x.date, reverse=True)

            # 检查最近days个交易日是否都涨停
            consecutive_count = 0
            for bar in bars[:days]:
                if bar.is_limit_up:
                    consecutive_count += 1
                else:
                    break

            result = consecutive_count >= days

            self.logger.debug(
                f"{symbol} 在 {date} 是否连续{days}日涨停: {result} "
                f"(实际连续天数: {consecutive_count})"
            )

            return result

        except Exception as e:
            self.logger.error(f"判断连续涨停失败 {symbol}: {e}")
            return False

    def is_one_word_limit(self, symbol: str, date: str) -> bool:
        """
        判断是否为一字板

        Args:
            symbol: 股票代码
            date: 判断日期

        Returns:
            bool: 是否为一字板
        """
        try:
            bars = self.data_source.get_daily_bars([symbol], date, date)

            if not bars:
                return False

            bar = bars[0]

            # 一字板判断条件：
            # 1. 涨停
            # 2. 开盘价等于收盘价且等于最高价最低价（或非常接近）
            # 3. 成交量相对较小（可选）

            is_limit_up = bar.is_limit_up
            is_one_word = (
                is_limit_up and
                abs(bar.open - bar.close) < 0.01 and  # 开盘收盘价相同
                abs(bar.high - bar.low) < 0.01        # 最高最低价相同
            )

            return is_one_word

        except Exception as e:
            self.logger.error(f"判断一字板失败 {symbol}: {e}")
            return False

    def get_limit_up_info(self, symbol: str, date: str) -> Dict[str, Any]:
        """
        获取涨停板详细信息

        Args:
            symbol: 股票代码
            date: 日期

        Returns:
            Dict[str, Any]: 涨停板信息
        """
        try:
            bars = self.data_source.get_daily_bars([symbol], date, date)

            if not bars:
                return {
                    'symbol': symbol,
                    'date': date,
                    'is_limit_up': False,
                    'is_one_word_limit': False,
                    'consecutive_days': 0
                }

            bar = bars[0]

            # 计算连续涨停天数
            consecutive_days = self._calculate_consecutive_limit_up_days(symbol, date)

            return {
                'symbol': symbol,
                'date': date,
                'is_limit_up': bar.is_limit_up,
                'is_one_word_limit': self.is_one_word_limit(symbol, date),
                'consecutive_days': consecutive_days,
                'close_price': bar.close,
                'pct_change': bar.pct_change
            }

        except Exception as e:
            self.logger.error(f"获取涨停板信息失败 {symbol}: {e}")
            return {
                'symbol': symbol,
                'date': date,
                'is_limit_up': False,
                'is_one_word_limit': False,
                'consecutive_days': 0
            }

    def _calculate_consecutive_limit_up_days(self, symbol: str, date: str) -> int:
        """
        计算连续涨停天数

        Args:
            symbol: 股票代码
            date: 起始日期

        Returns:
            int: 连续涨停天数
        """
        try:
            max_check_days = 10  # 最多检查10天
            start_date = self._get_date_before(date, max_check_days)

            bars = self.data_source.get_daily_bars([symbol], start_date, date)
            if not bars:
                return 0

            # 按日期排序（最新的在前面）
            bars.sort(key=lambda x: x.date, reverse=True)

            consecutive_days = 0
            for bar in bars:
                if bar.date > date:  # 跳过未来的数据
                    continue
                if bar.is_limit_up:
                    consecutive_days += 1
                else:
                    break

            return consecutive_days

        except Exception as e:
            self.logger.error(f"计算连续涨停天数失败 {symbol}: {e}")
            return 0

    def get_limit_up_stocks(self, date: str) -> List[Dict[str, Any]]:
        """
        获取当日涨停股票列表

        Args:
            date: 日期

        Returns:
            List[Dict[str, Any]]: 涨停股票信息列表
        """
        try:
            # 获取市场主要股票
            stocks = self.data_source.get_stock_basic()
            symbols = [stock.symbol for stock in stocks if not stock.is_st][:200]  # 限制数量

            limit_up_stocks = []

            # 分批处理避免请求过多
            batch_size = 50
            for i in range(0, len(symbols), batch_size):
                batch_symbols = symbols[i:i+batch_size]

                bars = self.data_source.get_daily_bars(batch_symbols, date, date)

                for bar in bars:
                    if bar.is_limit_up:
                        info = self.get_limit_up_info(bar.symbol, date)
                        limit_up_stocks.append(info)

            # 按涨停时间排序（简化为按成交量排序）
            limit_up_stocks.sort(key=lambda x: x.get('pct_change', 0), reverse=True)

            return limit_up_stocks

        except Exception as e:
            self.logger.error(f"获取涨停股票列表失败: {e}")
            return []

    def filter_valid_limit_up_stocks(self, date: str) -> List[Dict[str, Any]]:
        """
        筛选有效的涨停股票（排除一字板等）

        Args:
            date: 日期

        Returns:
            List[Dict[str, Any]]: 有效的涨停股票列表
        """
        limit_up_stocks = self.get_limit_up_stocks(date)

        valid_stocks = []

        for stock_info in limit_up_stocks:
            # 排除一字板
            if self.config.exclude_one_word_limit and stock_info['is_one_word_limit']:
                continue

            # 可以添加更多筛选条件
            # 例如：排除ST股票、排除新股等

            valid_stocks.append(stock_info)

        self.logger.info(f"筛选有效涨停股票: {len(limit_up_stocks)} -> {len(valid_stocks)}")

        return valid_stocks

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