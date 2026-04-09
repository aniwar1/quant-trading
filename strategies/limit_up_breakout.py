"""
A股2连板+竞价高开策略实现
基于市场情绪、封板强度、题材热度等因子的量化交易策略
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, time, timedelta
from dataclasses import dataclass
from enum import Enum

from core.context import context
from data_sources.base import DataSource, DailyBar
from indicators.market_sentiment import MarketSentiment
from indicators.limit_up import LimitUpAnalyzer
from utils.logger import get_logger
from utils.trading_calendar import is_trading_time, get_previous_trading_day


class BoardQuality(Enum):
    """涨停板质量枚举"""
    BAD_BOARD = "bad_board"      # 烂板：封板强度弱，有炸板
    GOOD_BOARD = "good_board"    # 好板：封板强度强，无炸板
    ONE_WORD = "one_word"        # 一字板


@dataclass
class StockSignal:
    """股票信号"""
    symbol: str
    signal_type: str  # 'buy', 'sell', 'hold'
    confidence: float  # 信号强度 [0,1]
    reason: str  # 信号原因
    data: Optional[Dict[str, Any]] = None


@dataclass
class PositionInfo:
    """持仓信息"""
    symbol: str
    entry_price: float
    entry_date: str
    quantity: int
    board_quality: BoardQuality
    stop_loss_price: float
    profit_taking_price: Optional[float] = None
    consecutive_limits: int = 0


@dataclass
class SectorHotness:
    """板块热度信息"""
    sector_name: str
    hotness_score: float  # 0-1之间
    avg_gain: float  # 平均涨幅
    fund_flow: float  # 资金流入
    stock_count: int  # 板块内股票数量


class LimitUpBreakoutStrategy:
    """2连板+竞价高开策略"""

    def __init__(self, data_source: Optional[DataSource] = None):
        """
        初始化2连板+竞价高开策略

        Args:
            data_source: 数据源实例
        """
        self.data_source = data_source or context.get_data_source()
        self.config = context.get_strategy_config()

        # 初始化指标计算器
        self.sentiment_analyzer = MarketSentiment(self.data_source)
        self.limit_up_analyzer = LimitUpAnalyzer(self.data_source)

        # 持仓管理
        self.positions: Dict[str, PositionInfo] = {}

        # 板块热度缓存
        self.sector_cache: Dict[str, SectorHotness] = {}
        self.cache_date: Optional[str] = None

        self.logger = get_logger("limit_up_breakout_strategy")

    def generate_signals(self, date: str) -> List[StockSignal]:
        """
        生成交易信号

        Args:
            date: 生成信号的日期

        Returns:
            List[StockSignal]: 交易信号列表
        """
        signals = []

        try:
            # 1. 检查市场情绪
            if not self._check_market_sentiment(date):
                self.logger.info(f"{date} 市场情绪不佳，跳过信号生成")
                return signals

            # 2. 获取候选股票（2连板股票）
            candidates = self._get_candidate_stocks(date)

            if not candidates:
                self.logger.info(f"{date} 无符合条件的候选股票")
                return signals

            # 3. 对每个候选股票进行详细分析
            for candidate in candidates:
                signal = self._analyze_stock(candidate, date)
                if signal:
                    signals.append(signal)

            # 4. 生成卖出信号
            sell_signals = self._generate_sell_signals(date)
            signals.extend(sell_signals)

            self.logger.info(f"{date} 共生成 {len(signals)} 个交易信号")

        except Exception as e:
            self.logger.error(f"生成信号失败: {e}")

        return signals

    def _check_market_sentiment(self, date: str) -> bool:
        """
        检查市场情绪是否符合要求

        Args:
            date: 检查日期

        Returns:
            bool: 是否符合要求
        """
        # 使用高级市场情绪评估
        sentiment_score = self._calculate_advanced_sentiment_score(date)
        threshold = self.config.market_sentiment.good_threshold

        is_good = sentiment_score >= threshold
        self.logger.debug(f"{date} 市场情绪分数: {sentiment_score:.3f}, 阈值: {threshold}, 结果: {is_good}")

        return is_good

    def _calculate_advanced_sentiment_score(self, date: str) -> float:
        """
        计算高级市场情绪分数

        Args:
            date: 计算日期

        Returns:
            float: 情绪分数 [0,1]
        """
        try:
            # 获取基础情绪数据
            sentiment_data = self.data_source.get_market_sentiment_data(date)

            # 1. 指数趋势分析
            index_trend_score = self._analyze_index_trend(date)

            # 2. MACD技术指标
            macd_score = self._analyze_macd_indicator(date)

            # 3. 涨跌停家数比
            limit_ratio_score = self._analyze_limit_ratio(date, sentiment_data)

            # 4. 成交额放大情况
            volume_score = self._analyze_volume_surge(date)

            # 加权计算综合分数
            weights = self.config.market_sentiment
            total_score = (
                index_trend_score * weights.index_trend_weight +
                macd_score * weights.macd_weight +
                limit_ratio_score * weights.limit_ratio_weight +
                volume_score * weights.volume_weight
            )

            return max(0.0, min(1.0, total_score))

        except Exception as e:
            self.logger.error(f"计算高级市场情绪失败: {e}")
            return 0.0

    def _analyze_index_trend(self, date: str) -> float:
        """
        分析指数趋势

        Args:
            date: 分析日期

        Returns:
            float: 趋势分数 [0,1]
        """
        try:
            # 获取主要指数数据（简化为上证指数）
            index_symbol = "000001.SH"  # 上证指数
            days = self.config.market_sentiment.technical_days

            start_date = self._get_date_before(date, days)
            bars = self.data_source.get_daily_bars([index_symbol], start_date, date)

            if len(bars) < days:
                return 0.5

            # 计算趋势：近期涨幅
            recent_prices = [bar.close for bar in bars[-days:]]
            if len(recent_prices) < 2:
                return 0.5

            total_return = (recent_prices[-1] - recent_prices[0]) / recent_prices[0]

            # 标准化到[0,1]：-5%到+5%的涨幅映射到0-1
            score = (total_return + 0.05) / 0.1
            return max(0.0, min(1.0, score))

        except Exception as e:
            self.logger.error(f"分析指数趋势失败: {e}")
            return 0.5

    def _analyze_macd_indicator(self, date: str) -> float:
        """
        分析MACD技术指标

        Args:
            date: 分析日期

        Returns:
            float: MACD分数 [0,1]
        """
        try:
            # 简化的MACD计算（实际应该使用专门的指标库）
            index_symbol = "000001.SH"
            days = 30  # MACD需要较长周期

            start_date = self._get_date_before(date, days)
            bars = self.data_source.get_daily_bars([index_symbol], start_date, date)

            if len(bars) < 26:  # MACD至少需要26天数据
                return 0.5

            # 简化的MACD逻辑：检查近期是否金叉
            recent_bars = bars[-10:]  # 检查最近10天

            # 计算简单移动平均作为趋势判断
            short_ma = sum(bar.close for bar in recent_bars[-5:]) / 5
            long_ma = sum(bar.close for bar in recent_bars) / len(recent_bars)

            if short_ma > long_ma:
                return 0.8  # 多头趋势
            elif short_ma < long_ma * 0.98:
                return 0.2  # 空头趋势
            else:
                return 0.5  # 震荡

        except Exception as e:
            self.logger.error(f"分析MACD指标失败: {e}")
            return 0.5

    def _analyze_limit_ratio(self, date: str, sentiment_data: Dict[str, Any]) -> float:
        """
        分析涨跌停家数比

        Args:
            date: 分析日期
            sentiment_data: 情绪数据

        Returns:
            float: 涨跌停比分数 [0,1]
        """
        try:
            limit_up_count = sentiment_data.get('limit_up_count', 0)
            limit_down_count = sentiment_data.get('limit_down_count', 0)

            if limit_down_count == 0:
                return 1.0 if limit_up_count > 0 else 0.5

            ratio = limit_up_count / limit_down_count

            # 标准化：0.1-2.0的比值映射到0-1
            score = (ratio - 0.1) / 1.9
            return max(0.0, min(1.0, score))

        except Exception as e:
            self.logger.error(f"分析涨跌停比失败: {e}")
            return 0.5

    def _analyze_volume_surge(self, date: str) -> float:
        """
        分析成交额放大情况

        Args:
            date: 分析日期

        Returns:
            float: 成交额分数 [0,1]
        """
        try:
            # 获取主要指数的成交额数据
            index_symbol = "000001.SH"
            days = self.config.market_sentiment.technical_days

            start_date = self._get_date_before(date, days)
            bars = self.data_source.get_daily_bars([index_symbol], start_date, date)

            if len(bars) < days:
                return 0.5

            # 计算成交额放大情况
            recent_amounts = [bar.amount for bar in bars[-days:]]
            avg_amount = sum(recent_amounts[:-1]) / (len(recent_amounts) - 1)
            today_amount = recent_amounts[-1]

            if avg_amount == 0:
                return 0.5

            surge_ratio = today_amount / avg_amount

            # 标准化：0.5-2.0的放大倍数映射到0-1
            score = (surge_ratio - 0.5) / 1.5
            return max(0.0, min(1.0, score))

        except Exception as e:
            self.logger.error(f"分析成交额放大失败: {e}")
            return 0.5

    def _get_candidate_stocks(self, date: str) -> List[str]:
        """
        获取候选股票（符合2连板条件的股票）

        Args:
            date: 当前日期

        Returns:
            List[str]: 候选股票列表
        """
        try:
            # 获取前一个交易日
            prev_date = self._get_previous_trading_day(date)
            if not prev_date:
                return []

            # 获取前一日的涨停股票
            limit_up_stocks = self.limit_up_analyzer.get_limit_up_stocks(prev_date)

            candidates = []

            for stock_info in limit_up_stocks:
                symbol = stock_info['symbol']

                # 检查是否2连板
                if not self.limit_up_analyzer.is_consecutive_limit_up(symbol, prev_date, 2):
                    continue

                # 检查封板强度
                if not self._check_limit_strength(symbol, prev_date):
                    continue

                # 检查市值范围
                if not self._check_market_cap(symbol):
                    continue

                # 检查是否属于主流题材
                if not self._is_mainstream_sector(symbol, prev_date):
                    continue

                # 检查是否有新闻/公告刺激
                if not self._has_news_or_announcement(symbol, prev_date):
                    continue

                # 检查基本面
                if not self._is_fundamentals_qualified(symbol):
                    continue

                candidates.append(symbol)

            self.logger.info(f"找到 {len(candidates)} 个符合条件的2连板候选股票")
            return candidates

        except Exception as e:
            self.logger.error(f"获取候选股票失败: {e}")
            return []

    def _check_limit_strength(self, symbol: str, date: str) -> bool:
        """
        检查封板强度

        Args:
            symbol: 股票代码
            date: 检查日期

        Returns:
            bool: 是否符合封板强度要求
        """
        try:
            # 获取当日详细数据
            bars = self.data_source.get_daily_bars([symbol], date, date)
            if not bars:
                return False

            bar = bars[0]
            if not bar.is_limit_up:
                return False

            # 检查封单金额占比（简化为成交额的估算）
            # 实际应该从Level-2数据获取精确的封单金额
            config = self.config.stock_criteria.previous_day

            # 估算换手率（成交额/流通市值）
            # 这里简化为成交额超过一定阈值
            if bar.amount < 50000000:  # 5000万成交额阈值
                return False

            # 检查是否为一字板（如果是则强度较弱）
            if self.limit_up_analyzer.is_one_word_limit(symbol, date):
                return False

            # 检查炸板情况（简化为成交量异常）
            if bar.volume > bar.amount * 0.1:  # 成交量过大可能表示炸板
                return False

            return True

        except Exception as e:
            self.logger.error(f"检查封板强度失败 {symbol}: {e}")
            return False

    def _check_market_cap(self, symbol: str) -> bool:
        """
        检查市值范围

        Args:
            symbol: 股票代码

        Returns:
            bool: 是否在合理市值范围内
        """
        try:
            # 获取股票基本信息
            stocks = self.data_source.get_stock_basic([symbol])
            if not stocks:
                return False

            # 这里简化为检查股票代码类型来估算市值
            # 实际应该从财务数据获取准确市值
            config = self.config.stock_criteria

            # 000开头和002开头的一般是中小盘
            # 300开头是创业板
            # 600开头和000开头可能是大盘
            code = symbol.split('.')[0]

            if code.startswith('000') and len(code) == 6:
                # 可能是大盘股，检查是否在合理范围内
                return True  # 暂时放宽条件
            elif code.startswith('002'):
                # 中小板，市值适中
                return True
            elif code.startswith('300'):
                # 创业板，市值相对较小
                return True
            elif code.startswith('6'):
                # 沪市，可能是大盘股
                return True

            return True  # 默认通过

        except Exception as e:
            self.logger.error(f"检查市值失败 {symbol}: {e}")
            return False

    def _analyze_stock(self, symbol: str, date: str) -> Optional[StockSignal]:
        """
        分析单个股票是否符合竞价高开买入条件

        Args:
            symbol: 股票代码
            date: 分析日期

        Returns:
            Optional[StockSignal]: 买入信号，如果不符合条件则返回None
        """
        try:
            # 获取前一日信息
            prev_date = self._get_previous_trading_day(date)
            if not prev_date:
                return None

            # 判断前一日涨停板质量
            board_quality = self._analyze_board_quality(symbol, prev_date)
            if board_quality == BoardQuality.ONE_WORD:
                # 一字板不参与第三天交易
                return None

            # 计算所需的高开阈值
            required_threshold = self._get_required_high_open_threshold(board_quality)

            # 获取当日行情数据
            bars = self.data_source.get_daily_bars([symbol], date, date)
            if not bars:
                return None

            bar = bars[0]

            # 检查竞价高开条件
            prev_close = self._get_previous_close(symbol, prev_date)
            if not prev_close:
                return None

            # 计算实际高开幅度
            actual_high_open = (bar.open - prev_close) / prev_close

            if actual_high_open < required_threshold:
                return None

            # 检查是否高于集合竞价尾价（简化为开盘后是否有明显拉升）
            if not self._check_call_auction_condition(bar):
                return None

            # 计算信号强度
            confidence = self._calculate_signal_confidence(symbol, date, board_quality, actual_high_open)

            signal = StockSignal(
                symbol=symbol,
                signal_type='buy',
                confidence=confidence,
                reason=self._generate_signal_reason(symbol, date, board_quality, actual_high_open),
                data={
                    'date': date,
                    'board_quality': board_quality.value,
                    'required_threshold': required_threshold,
                    'actual_high_open': actual_high_open,
                    'prev_close': prev_close,
                    'open_price': bar.open
                }
            )

            return signal

        except Exception as e:
            self.logger.error(f"分析股票失败 {symbol}: {e}")
            return None

    def _analyze_board_quality(self, symbol: str, date: str) -> BoardQuality:
        """
        分析涨停板质量

        Args:
            symbol: 股票代码
            date: 分析日期

        Returns:
            BoardQuality: 涨停板质量
        """
        try:
            # 检查是否为一字板
            if self.limit_up_analyzer.is_one_word_limit(symbol, date):
                return BoardQuality.ONE_WORD

            # 获取当日数据
            bars = self.data_source.get_daily_bars([symbol], date, date)
            if not bars:
                return BoardQuality.BAD_BOARD

            bar = bars[0]

            # 分析成交量和价格波动
            # 简化的判断逻辑
            if bar.volume > bar.amount * 0.05:  # 成交量较大，可能有炸板
                return BoardQuality.BAD_BOARD
            else:
                return BoardQuality.GOOD_BOARD

        except Exception as e:
            self.logger.error(f"分析涨停板质量失败 {symbol}: {e}")
            return BoardQuality.BAD_BOARD

    def _get_required_high_open_threshold(self, board_quality: BoardQuality) -> float:
        """
        获取所需的高开阈值

        Args:
            board_quality: 涨停板质量

        Returns:
            float: 高开阈值
        """
        config = self.config.call_auction

        if board_quality == BoardQuality.BAD_BOARD:
            return config.bad_board_threshold
        elif board_quality == BoardQuality.GOOD_BOARD:
            return config.good_board_threshold
        else:
            return config.bad_board_threshold  # 默认值

    def _get_previous_close(self, symbol: str, date: str) -> Optional[float]:
        """
        获取前一日的收盘价

        Args:
            symbol: 股票代码
            date: 日期

        Returns:
            Optional[float]: 前一日收盘价
        """
        try:
            bars = self.data_source.get_daily_bars([symbol], date, date)
            if bars:
                return bars[0].close
            return None
        except Exception as e:
            self.logger.error(f"获取前一日收盘价失败 {symbol}: {e}")
            return None

    def _check_call_auction_condition(self, bar: DailyBar) -> bool:
        """
        检查集合竞价条件

        Args:
            bar: 日线数据

        Returns:
            bool: 是否满足集合竞价条件
        """
        # 简化的检查：开盘后是否有拉升
        # 实际应该从集合竞价数据获取精确信息
        config = self.config.call_auction

        # 如果开盘价明显高于预期，认为是有效的高开
        return bar.open > bar.close * (1 - config.call_price_threshold)

    def _is_high_open(self, bar: DailyBar) -> bool:
        """
        判断是否高开

        Args:
            bar: 日线数据

        Returns:
            bool: 是否高开
        """
        # 简化的高开判断：开盘价比前收盘价高出一定幅度
        # 实际应该使用前一天的收盘价
        threshold = self.config.entry.third_day_high_open_threshold

        # 这里简化处理，假设pct_change包含了开盘涨幅信息
        # 实际实现中需要获取前一天收盘价进行精确计算
        return bar.pct_change is not None and bar.pct_change >= threshold

    def _is_open_higher_than_call_auction(self, bar: DailyBar) -> bool:
        """
        判断开盘价是否高于集合竞价尾价

        Args:
            bar: 日线数据

        Returns:
            bool: 是否高于集合竞价尾价
        """
        # 集合竞价尾价通常接近开盘价，这里简化为判断开盘后是否有拉升
        # 实际实现中需要真实的集合竞价数据
        threshold = self.config.entry.third_day_open_vs_call_threshold

        # 简化的判断：开盘价相对前收盘价的涨幅
        return bar.pct_change is not None and bar.pct_change >= threshold

    def _is_mainstream_sector(self, symbol: str, date: str) -> bool:
        """
        判断是否属于主流题材板块

        Args:
            symbol: 股票代码
            date: 日期

        Returns:
            bool: 是否属于主流题材
        """
        try:
            # 获取板块数据
            sectors = self.data_source.get_sector_data(date)

            for sector in sectors:
                if symbol in sector.stocks:
                    # 检查板块热度
                    if sector.hot_score >= self.config.sector.mainstream_threshold:
                        return True

            return False

        except Exception as e:
            self.logger.error(f"检查主流题材失败 {symbol}: {e}")
            return False

    def _has_news_or_announcement(self, symbol: str, date: str) -> bool:
        """
        检查是否有新闻或公告刺激

        Args:
            symbol: 股票代码
            date: 日期

        Returns:
            bool: 是否有新闻公告
        """
        try:
            # 获取近期的新闻公告数据
            start_date = self._get_date_before(date, self.config.news.check_days)
            news_data = self.data_source.get_news_data([symbol], start_date, date)

            return len(news_data) > 0

        except Exception as e:
            self.logger.error(f"检查新闻公告失败 {symbol}: {e}")
            return False

    def _is_fundamentals_qualified(self, symbol: str) -> bool:
        """
        检查基本面是否合格

        Args:
            symbol: 股票代码

        Returns:
            bool: 基本面是否合格
        """
        try:
            # 获取股票基本信息
            stocks = self.data_source.get_stock_basic([symbol])

            if not stocks:
                return False

            stock = stocks[0]

            # 检查是否ST
            if self.config.fundamentals.exclude_st and stock.is_st:
                return False

            # 这里可以添加更多基本面检查
            # 例如：连续亏损年数检查等
            # 实际实现中需要财务数据

            return True

        except Exception as e:
            self.logger.error(f"检查基本面失败 {symbol}: {e}")
            return False

    def _calculate_signal_confidence(self, symbol: str, date: str, bar: DailyBar) -> float:
        """
        计算信号置信度

        Args:
            symbol: 股票代码
            date: 日期
            bar: 日线数据

        Returns:
            float: 信号置信度 [0,1]
        """
        confidence = 0.5  # 基础置信度

        try:
            # 基于开盘涨幅调整置信度
            if bar.pct_change:
                if bar.pct_change >= 5.0:
                    confidence += 0.2
                elif bar.pct_change >= 2.0:
                    confidence += 0.1

            # 基于成交量调整置信度
            # 这里需要历史成交量数据进行比较

            # 基于板块热度调整置信度
            if self._is_mainstream_sector(symbol, date):
                confidence += 0.1

            # 基于新闻公告调整置信度
            if self._has_news_or_announcement(symbol, date):
                confidence += 0.1

        except Exception as e:
            self.logger.error(f"计算信号置信度失败 {symbol}: {e}")

        return max(0.0, min(1.0, confidence))

    def _generate_signal_reason(self, symbol: str, date: str, bar: DailyBar) -> str:
        """
        生成信号原因描述

        Args:
            symbol: 股票代码
            date: 日期
            bar: 日线数据

        Returns:
            str: 信号原因
        """
        reasons = []

        reasons.append(f"2连板突破")
        reasons.append(f"开盘涨幅: {bar.pct_change:.2f}%")

        if self._is_mainstream_sector(symbol, date):
            reasons.append("主流题材")

        if self._has_news_or_announcement(symbol, date):
            reasons.append("新闻刺激")

        return ", ".join(reasons)

    def _get_previous_trading_day(self, date: str) -> Optional[str]:
        """
        获取前一个交易日

        Args:
            date: 当前日期

        Returns:
            Optional[str]: 前一个交易日
        """
        # 简化的实现，实际应该使用交易日历
        from datetime import datetime, timedelta
        dt = datetime.strptime(date, '%Y-%m-%d')
        prev_dt = dt - timedelta(days=1)
        return prev_dt.strftime('%Y-%m-%d')

    def _get_date_before(self, date: str, days: int) -> str:
        """
        获取日期前的日期

        Args:
            date: 日期 (YYYY-MM-DD)
            days: 天数

        Returns:
            str: 结果日期
        """
        from datetime import datetime, timedelta
        dt = datetime.strptime(date, '%Y-%m-%d')
        result_dt = dt - timedelta(days=days)
        return result_dt.strftime('%Y-%m-%d')

    def _generate_sell_signals(self, date: str) -> List[StockSignal]:
        """
        生成卖出信号

        Args:
            date: 生成信号的日期

        Returns:
            List[StockSignal]: 卖出信号列表
        """
        signals = []

        try:
            for symbol, position in self.positions.items():
                sell_signal = self._analyze_sell_condition(symbol, position, date)
                if sell_signal:
                    signals.append(sell_signal)

        except Exception as e:
            self.logger.error(f"生成卖出信号失败: {e}")

        return signals

    def _analyze_sell_condition(self, symbol: str, position: PositionInfo, date: str) -> Optional[StockSignal]:
        """
        分析卖出条件

        Args:
            symbol: 股票代码
            position: 持仓信息
            date: 当前日期

        Returns:
            Optional[StockSignal]: 卖出信号
        """
        try:
            # 获取当日数据
            bars = self.data_source.get_daily_bars([symbol], date, date)
            if not bars:
                return None

            bar = bars[0]
            current_price = bar.close

            # 条件1: 买入当日未涨停 → 次日开盘卖出
            if self._should_sell_next_day_open(symbol, position, date):
                return StockSignal(
                    symbol=symbol,
                    signal_type='sell',
                    confidence=0.9,
                    reason="买入当日未涨停，次日开盘卖出",
                    data={'sell_type': 'next_day_open', 'current_price': current_price}
                )

            # 条件2: 买入当日涨停，次日10:30前未封板 → 卖出
            if self._should_sell_at_1030(symbol, position, date):
                return StockSignal(
                    symbol=symbol,
                    signal_type='sell',
                    confidence=0.8,
                    reason="次日10:30前未封板，执行止损",
                    data={'sell_type': '1030_stop_loss', 'current_price': current_price}
                )

            # 条件3: 止损触发（价格跌破-2%）
            if current_price <= position.stop_loss_price:
                return StockSignal(
                    symbol=symbol,
                    signal_type='sell',
                    confidence=0.95,
                    reason=".2%",
                    data={'sell_type': 'stop_loss', 'current_price': current_price}
                )

            # 检查9%条件单止盈
            if position.profit_taking_price and current_price >= position.profit_taking_price:
                return StockSignal(
                    symbol=symbol,
                    signal_type='sell',
                    confidence=0.85,
                    reason="触发9%条件单止盈",
                    data={'sell_type': 'profit_taking', 'current_price': current_price}
                )

            return None

        except Exception as e:
            self.logger.error(f"分析卖出条件失败 {symbol}: {e}")
            return None

    def _should_sell_next_day_open(self, symbol: str, position: PositionInfo, date: str) -> bool:
        """
        判断是否应该在次日开盘卖出（买入当日未涨停）

        Args:
            symbol: 股票代码
            position: 持仓信息
            date: 当前日期

        Returns:
            bool: 是否应该卖出
        """
        # 检查是否是买入后的第一个交易日
        if position.entry_date == date:
            return False  # 同一天不卖出

        # 检查买入当日的表现
        entry_date_bars = self.data_source.get_daily_bars([symbol], position.entry_date, position.entry_date)
        if not entry_date_bars:
            return False

        # 如果买入当日没有涨停，在次日开盘卖出
        return not entry_date_bars[0].is_limit_up

    def _should_sell_at_1030(self, symbol: str, position: PositionInfo, date: str) -> bool:
        """
        判断是否应该在10:30卖出

        Args:
            symbol: 股票代码
            position: 持仓信息
            date: 当前日期

        Returns:
            bool: 是否应该卖出
        """
        from datetime import datetime

        # 只有在买入当日涨停的情况下才适用此规则
        entry_date_bars = self.data_source.get_daily_bars([symbol], position.entry_date, position.entry_date)
        if not entry_date_bars or not entry_date_bars[0].is_limit_up:
            return False

        # 检查当前时间是否为10:30
        current_time = datetime.now().time()
        sell_time = time.fromisoformat(self.config.exit_conditions.next_day_sell_time)

        # 简化为检查是否已到卖出时间点
        if current_time >= sell_time:
            # 检查当日是否已封板涨停
            bars = self.data_source.get_daily_bars([symbol], date, date)
            if bars and not bars[0].is_limit_up:
                return True

        return False

    def update_position(self, symbol: str, signal: StockSignal):
        """
        更新持仓信息

        Args:
            symbol: 股票代码
            signal: 交易信号
        """
        try:
            if signal.signal_type == 'buy':
                # 建立新持仓
                board_quality = BoardQuality(signal.data['board_quality'])
                entry_price = signal.data['open_price']

                position = PositionInfo(
                    symbol=symbol,
                    entry_price=entry_price,
                    entry_date=signal.data['date'],
                    quantity=0,  # 由回测引擎设置
                    board_quality=board_quality,
                    stop_loss_price=entry_price * (1 + self.config.exit_conditions.stop_loss_ratio)
                )

                # 如果连续涨停达到阈值，设置9%条件单
                if self._should_set_profit_taking(symbol, signal.data['date']):
                    position.profit_taking_price = entry_price * (1 + self.config.exit_conditions.profit_taking_ratio)

                self.positions[symbol] = position
                self.logger.info(f"建立持仓: {symbol}, 价格: {entry_price:.2f}, 板质量: {board_quality.value}")

            elif signal.signal_type == 'sell':
                # 关闭持仓
                if symbol in self.positions:
                    del self.positions[symbol]
                    self.logger.info(f"关闭持仓: {symbol}")

        except Exception as e:
            self.logger.error(f"更新持仓失败 {symbol}: {e}")

    def _should_set_profit_taking(self, symbol: str, date: str) -> bool:
        """
        判断是否应该设置9%条件单

        Args:
            symbol: 股票代码
            date: 日期

        Returns:
            bool: 是否设置条件单
        """
        consecutive = self.limit_up_analyzer._calculate_consecutive_limit_up_days(symbol, date)
        return consecutive >= self.config.exit_conditions.consecutive_limit_threshold

    def _calculate_signal_confidence(self, symbol: str, date: str, board_quality: BoardQuality, high_open_ratio: float) -> float:
        """
        计算信号置信度

        Args:
            symbol: 股票代码
            date: 日期
            board_quality: 涨停板质量
            high_open_ratio: 高开幅度

        Returns:
            float: 信号置信度 [0,1]
        """
        confidence = 0.5  # 基础置信度

        try:
            # 基于高开幅度调整置信度
            if high_open_ratio >= 0.04:
                confidence += 0.3
            elif high_open_ratio >= 0.02:
                confidence += 0.2

            # 基于板质量调整置信度
            if board_quality == BoardQuality.GOOD_BOARD:
                confidence += 0.2
            elif board_quality == BoardQuality.BAD_BOARD:
                confidence += 0.1

            # 基于题材热度调整置信度
            if self._is_mainstream_sector(symbol, date):
                confidence += 0.1

            # 基于新闻公告调整置信度
            if self._has_news_or_announcement(symbol, date):
                confidence += 0.1

        except Exception as e:
            self.logger.error(f"计算信号置信度失败 {symbol}: {e}")

        return max(0.0, min(1.0, confidence))

    def _generate_signal_reason(self, symbol: str, date: str, board_quality: BoardQuality, high_open_ratio: float) -> str:
        """
        生成信号原因描述

        Args:
            symbol: 股票代码
            date: 日期
            board_quality: 涨停板质量
            high_open_ratio: 高开幅度

        Returns:
            str: 信号原因
        """
        reasons = []

        reasons.append("2连板竞价高开")
        reasons.append(".2%")
        reasons.append(f"板质量: {board_quality.value}")

        if self._is_mainstream_sector(symbol, date):
            reasons.append("主流题材")

        if self._has_news_or_announcement(symbol, date):
            reasons.append("新闻刺激")

        return ", ".join(reasons)