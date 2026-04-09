"""
事件驱动回测引擎
基于事件系统的量化策略回测框架
"""

from datetime import datetime, time, timedelta
from typing import Dict, List, Optional, Any, Callable
import pandas as pd

from core.context import context
from core.event import (
    EventEngine, EventType, MarketOpenEvent, MarketCloseEvent,
    BarEvent, OrderEvent, FillEvent, SignalEvent, TimerEvent
)
from core.portfolio import Portfolio, TradeRecord
from strategies.limit_up_breakout import LimitUpBreakoutStrategy, StockSignal
from data_sources.base import DataSource
from utils.logger import get_logger
from utils.trading_calendar import trading_calendar, is_trading_time


class Backtester:
    """回测引擎"""

    def __init__(self, strategy: LimitUpBreakoutStrategy,
                 data_source: Optional[DataSource] = None,
                 start_date: str = "2023-01-01",
                 end_date: str = "2023-12-31"):
        """
        初始化回测引擎

        Args:
            strategy: 策略实例
            data_source: 数据源实例
            start_date: 回测开始日期
            end_date: 回测结束日期
        """
        self.strategy = strategy
        self.data_source = data_source or context.get_data_source()
        self.start_date = start_date
        self.end_date = end_date

        # 事件引擎
        self.event_engine = EventEngine()

        # 当前状态
        self.current_date = start_date
        self.current_time = None

        # 持仓管理
        self.positions = {}  # symbol -> position_info

        # 订单管理
        self.pending_orders = {}  # order_id -> order_info
        self.order_id_counter = 0

        # 日志
        self.logger = get_logger("backtester")

        # 注册事件处理器
        self._register_event_handlers()

    def _register_event_handlers(self):
        """注册事件处理器"""
        # 市场事件
        self.event_engine.register_handler(EventType.MARKET_OPEN, self._handle_market_open)
        self.event_engine.register_handler(EventType.MARKET_CLOSE, self._handle_market_close)

        # 信号事件
        self.event_engine.register_handler(EventType.SIGNAL, self._handle_signal)

        # 订单事件
        self.event_engine.register_handler(EventType.ORDER, self._handle_order)

        # 成交事件
        self.event_engine.register_handler(EventType.FILL, self._handle_fill)

        # 定时器事件
        self.event_engine.register_handler(EventType.TIMER, self._handle_timer)

    def run_backtest(self) -> Dict[str, Any]:
        """
        运行回测

        Returns:
            Dict[str, Any]: 回测结果
        """
        self.logger.info(f"开始回测: {self.start_date} -> {self.end_date}")

        try:
            # 初始化投资组合
            context.initialize_portfolio()

            # 获取交易日历
            trading_days = trading_calendar.get_trading_days_in_range(
                self.start_date, self.end_date
            )

            self.logger.info(f"共 {len(trading_days)} 个交易日")

            # 按交易日推进
            for date in trading_days:
                self._process_trading_day(date)

            # 计算绩效指标
            metrics = self._calculate_metrics()

            self.logger.info("回测完成")
            return metrics

        except Exception as e:
            self.logger.error(f"回测失败: {e}")
            raise

    def _process_trading_day(self, date: str):
        """
        处理单个交易日

        Args:
            date: 交易日期
        """
        self.logger.info(f"处理交易日: {date}")
        self.current_date = date

        try:
            # 1. 市场开盘事件
            market_open_time = trading_calendar.get_market_open_time(date)
            market_open_event = MarketOpenEvent(market_open_time, date)
            self.event_engine.put_event(market_open_event)

            # 2. 生成交易信号
            signals = self.strategy.generate_signals(date)
            for signal in signals:
                signal_event = SignalEvent(
                    timestamp=market_open_time,
                    symbol=signal.symbol,
                    signal_type=signal.signal_type,
                    strength=signal.confidence,
                    data={
                        'reason': signal.reason,
                        'signal_data': signal.data
                    }
                )
                self.event_engine.put_event(signal_event)

            # 3. 处理集合竞价后的开盘
            open_time = datetime.strptime(f"{date} 09:30:00", '%Y-%m-%d %H:%M:%S')
            self.current_time = open_time

            # 4. 模拟盘中交易（简化为几个关键时间点）
            key_times = [
                time(10, 0),   # 开盘后30分钟
                time(10, 30),  # 卖出检查时间
                time(14, 30),  # 收盘前30分钟
            ]

            for t in key_times:
                check_time = datetime.combine(datetime.strptime(date, '%Y-%m-%d').date(), t)
                self.current_time = check_time

                # 检查持仓是否需要卖出
                self._check_exit_conditions(check_time)

                # 定时器事件
                timer_event = TimerEvent(check_time, f"timer_{date}_{t}", 1)
                self.event_engine.put_event(timer_event)

            # 5. 市场收盘事件
            market_close_time = trading_calendar.get_market_close_time(date)
            market_close_event = MarketCloseEvent(market_close_time, date)
            self.event_engine.put_event(market_close_event)

            # 6. 执行事件循环
            self.event_engine.run()

        except Exception as e:
            self.logger.error(f"处理交易日失败 {date}: {e}")

    def _handle_market_open(self, event):
        """
        处理市场开盘事件

        Args:
            event: 市场开盘事件
        """
        self.logger.debug(f"市场开盘: {event.data['date']}")

    def _handle_market_close(self, event):
        """
        处理市场收盘事件

        Args:
            event: 市场收盘事件
        """
        self.logger.debug(f"市场收盘: {event.data['date']}")

        # 更新持仓市值
        self._update_portfolio_values(event.data['date'])

    def _handle_signal(self, event):
        """
        处理交易信号事件

        Args:
            event: 信号事件
        """
        data = event.data
        symbol = data['symbol']
        signal_type = data['signal_type']

        if signal_type == 'buy':
            self._execute_buy_order(symbol, event.timestamp, data)
        elif signal_type == 'sell':
            self._execute_sell_order(symbol, event.timestamp, data)

    def _handle_order(self, event):
        """
        处理订单事件

        Args:
            event: 订单事件
        """
        # 简化的订单处理，直接成交
        order_data = event.data
        order_id = order_data['order_id']

        # 创建成交事件
        fill_event = FillEvent(
            timestamp=event.timestamp,
            order_id=order_id,
            symbol=order_data['symbol'],
            quantity=order_data['quantity'],
            price=order_data['price'],
            commission=self._calculate_commission(order_data['quantity'], order_data['price'])
        )

        self.event_engine.put_event(fill_event)

    def _handle_fill(self, event):
        """
        处理成交事件

        Args:
            event: 成交事件
        """
        fill_data = event.data
        symbol = fill_data['symbol']
        quantity = fill_data['quantity']
        price = fill_data['price']
        commission = fill_data['commission']

        # 更新投资组合
        portfolio = context.get_portfolio()
        portfolio.update_position(
            symbol=symbol,
            quantity=quantity,
            price=price,
            timestamp=event.timestamp,
            commission=commission
        )

        self.logger.info(
            f"成交: {symbol} {quantity}股 @ {price:.2f}, "
            f"佣金: {commission:.2f}"
        )

    def _handle_timer(self, event):
        """
        处理定时器事件

        Args:
            event: 定时器事件
        """
        # 可以在这里添加定时任务
        pass

    def _execute_buy_order(self, symbol: str, timestamp: datetime, signal_data: Dict[str, Any]):
        """
        执行买入订单

        Args:
            symbol: 股票代码
            timestamp: 时间戳
            signal_data: 信号数据
        """
        try:
            # 获取当前价格（使用开盘价作为买入价）
            bars = self.data_source.get_daily_bars([symbol], self.current_date, self.current_date)
            if not bars:
                return

            price = bars[0].open
            portfolio = context.get_portfolio()

            # 计算买入数量
            quantity = context.get_position_size(price)

            if quantity <= 0:
                return

            # 检查可用资金
            total_cost = quantity * price * (1 + context.config.transaction_fee)
            if portfolio.cash < total_cost:
                quantity = int(portfolio.cash / (price * (1 + context.config.transaction_fee)))
                if quantity <= 0:
                    return

            # 生成订单ID
            order_id = self._generate_order_id()

            # 创建订单事件
            order_event = OrderEvent(
                timestamp=timestamp,
                order_id=order_id,
                symbol=symbol,
                order_type='buy',
                quantity=quantity,
                price=price
            )

            self.event_engine.put_event(order_event)

            self.logger.info(f"买入信号: {symbol} {quantity}股 @ {price:.2f}")

        except Exception as e:
            self.logger.error(f"执行买入订单失败 {symbol}: {e}")

    def _execute_sell_order(self, symbol: str, timestamp: datetime, signal_data: Dict[str, Any]):
        """
        执行卖出订单

        Args:
            symbol: 股票代码
            timestamp: 时间戳
            signal_data: 信号数据
        """
        try:
            # 获取当前价格
            bars = self.data_source.get_daily_bars([symbol], self.current_date, self.current_date)
            if not bars:
                return

            price = bars[0].close  # 使用收盘价作为卖出价
            portfolio = context.get_portfolio()

            # 获取持仓数量
            position = portfolio.get_position(symbol)
            if position.quantity <= 0:
                return

            quantity = -position.quantity  # 全仓卖出

            # 生成订单ID
            order_id = self._generate_order_id()

            # 创建订单事件
            order_event = OrderEvent(
                timestamp=timestamp,
                order_id=order_id,
                symbol=symbol,
                order_type='sell',
                quantity=quantity,
                price=price
            )

            self.event_engine.put_event(order_event)

            self.logger.info(f"卖出信号: {symbol} {abs(quantity)}股 @ {price:.2f}")

        except Exception as e:
            self.logger.error(f"执行卖出订单失败 {symbol}: {e}")

    def _check_exit_conditions(self, timestamp: datetime):
        """
        检查卖出条件

        Args:
            timestamp: 检查时间
        """
        try:
            portfolio = context.get_portfolio()
            current_time = timestamp.time()

            for symbol, position in portfolio.positions.items():
                if position.quantity <= 0:
                    continue

                # 条件1: 买入当日未涨停，次日集合竞价卖出
                if self._should_sell_next_day(symbol, timestamp):
                    self._execute_sell_order(symbol, timestamp, {})
                    continue

                # 条件2: 买入当日涨停，前一日涨停，10:30前未封板卖出
                if self._should_sell_at_1030(symbol, timestamp):
                    self._execute_sell_order(symbol, timestamp, {})
                    continue

        except Exception as e:
            self.logger.error(f"检查卖出条件失败: {e}")

    def _should_sell_next_day(self, symbol: str, timestamp: datetime) -> bool:
        """
        判断是否应该在次日卖出（买入当日未涨停）

        Args:
            symbol: 股票代码
            timestamp: 当前时间

        Returns:
            bool: 是否应该卖出
        """
        # 简化的实现：如果持有时间超过1天且当日未涨停则卖出
        # 实际应该根据具体买入日期和当日表现判断
        return True  # 临时实现

    def _should_sell_at_1030(self, symbol: str, timestamp: datetime) -> bool:
        """
        判断是否应该在10:30卖出（当日涨停但10:30前未封板）

        Args:
            symbol: 股票代码
            timestamp: 当前时间

        Returns:
            bool: 是否应该卖出
        """
        current_time = timestamp.time()
        target_time = time(10, 30)

        # 只在10:30时检查
        if current_time != target_time:
            return False

        # 检查是否涨停但未封板
        bars = self.data_source.get_daily_bars([symbol], self.current_date, self.current_date)
        if not bars:
            return False

        bar = bars[0]
        # 简化的判断：如果当前时间是10:30且股价未涨停则卖出
        return not bar.is_limit_up

    def _update_portfolio_values(self, date: str):
        """
        更新投资组合市值

        Args:
            date: 日期
        """
        try:
            portfolio = context.get_portfolio()

            # 获取所有持仓股票的价格
            symbols = [symbol for symbol, pos in portfolio.positions.items() if pos.quantity > 0]
            if not symbols:
                return

            bars = self.data_source.get_daily_bars(symbols, date, date)
            prices = {bar.symbol: bar.close for bar in bars}

            portfolio.update_market_prices(prices)

        except Exception as e:
            self.logger.error(f"更新投资组合市值失败: {e}")

    def _generate_order_id(self) -> str:
        """
        生成订单ID

        Returns:
            str: 订单ID
        """
        self.order_id_counter += 1
        return f"ORDER_{self.current_date}_{self.order_id_counter:04d}"

    def _calculate_commission(self, quantity: int, price: float) -> float:
        """
        计算手续费

        Args:
            quantity: 数量
            price: 价格

        Returns:
            float: 手续费
        """
        amount = abs(quantity) * price
        return context.calculate_transaction_cost(amount, quantity > 0)

    def _calculate_metrics(self) -> Dict[str, Any]:
        """
        计算回测绩效指标

        Returns:
            Dict[str, Any]: 绩效指标
        """
        portfolio = context.get_portfolio()

        # 计算最大回撤
        portfolio.calculate_max_drawdown()

        # 获取组合摘要
        summary = portfolio.get_portfolio_summary()

        # 计算胜率等指标
        trade_df = portfolio.get_trade_history_df()
        win_rate = self._calculate_win_rate(trade_df)

        metrics = {
            'total_return': summary['total_return'],
            'total_pnl': summary['total_pnl'],
            'max_drawdown': summary['max_drawdown'],
            'win_rate': win_rate,
            'total_trades': summary['trade_count'],
            'final_value': summary['total_value'],
            'trade_history': trade_df.to_dict('records') if not trade_df.empty else []
        }

        return metrics

    def _calculate_win_rate(self, trade_df: pd.DataFrame) -> float:
        """
        计算胜率

        Args:
            trade_df: 交易历史DataFrame

        Returns:
            float: 胜率
        """
        if trade_df.empty:
            return 0.0

        # 简化的胜率计算：盈利交易占比
        profitable_trades = 0
        total_trades = 0

        # 按交易配对计算（买入-卖出）
        grouped = trade_df.groupby('symbol')

        for symbol, group in grouped:
            trades = group.sort_values('timestamp')
            for i in range(0, len(trades) - 1, 2):
                if i + 1 < len(trades):
                    buy_trade = trades.iloc[i]
                    sell_trade = trades.iloc[i + 1]

                    if buy_trade['side'] == 'buy' and sell_trade['side'] == 'sell':
                        pnl = (sell_trade['price'] - buy_trade['price']) * buy_trade['quantity']
                        if pnl > 0:
                            profitable_trades += 1
                        total_trades += 1

        return profitable_trades / total_trades if total_trades > 0 else 0.0