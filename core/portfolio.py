"""
投资组合管理模块
管理账户资金、持仓、交易记录等
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Any
import pandas as pd


@dataclass
class Position:
    """持仓信息"""
    symbol: str
    quantity: int = 0
    avg_cost: float = 0.0
    market_value: float = 0.0
    unrealized_pnl: float = 0.0
    realized_pnl: float = 0.0

    def update_market_value(self, current_price: float) -> None:
        """
        更新市值和未实现盈亏

        Args:
            current_price: 当前价格
        """
        self.market_value = self.quantity * current_price
        self.unrealized_pnl = self.market_value - (self.quantity * self.avg_cost)

    def add_position(self, quantity: int, price: float) -> None:
        """
        增加持仓

        Args:
            quantity: 数量
            price: 价格
        """
        if self.quantity + quantity == 0:
            # 清仓
            self.quantity = 0
            self.avg_cost = 0.0
            self.market_value = 0.0
            self.unrealized_pnl = 0.0
        else:
            # 计算新的平均成本
            total_cost = self.quantity * self.avg_cost + quantity * price
            self.quantity += quantity
            if self.quantity != 0:
                self.avg_cost = total_cost / self.quantity
            else:
                self.avg_cost = 0.0

    def close_position(self, quantity: int, price: float) -> float:
        """
        关闭持仓

        Args:
            quantity: 关闭数量
            price: 成交价格

        Returns:
            float: 实现的盈亏
        """
        if abs(quantity) > abs(self.quantity):
            raise ValueError("关闭数量不能超过持仓数量")

        # 计算实现的盈亏
        realized_pnl = quantity * (price - self.avg_cost)
        self.realized_pnl += realized_pnl

        # 更新持仓
        self.quantity -= quantity

        if self.quantity == 0:
            self.avg_cost = 0.0
            self.market_value = 0.0
            self.unrealized_pnl = 0.0

        return realized_pnl


@dataclass
class TradeRecord:
    """交易记录"""
    timestamp: datetime
    symbol: str
    side: str  # 'buy' or 'sell'
    quantity: int
    price: float
    commission: float = 0.0
    order_id: Optional[str] = None

    @property
    def total_cost(self) -> float:
        """总成本（含手续费）"""
        return self.quantity * self.price + self.commission

    @property
    def direction(self) -> int:
        """交易方向（多头1，空头-1）"""
        return 1 if self.side == 'buy' else -1


@dataclass
class Portfolio:
    """投资组合"""
    initial_capital: float
    cash: float = field(init=False)
    positions: Dict[str, Position] = field(default_factory=dict)
    trade_history: List[TradeRecord] = field(default_factory=list)

    # 绩效指标
    total_value: float = field(init=False)
    total_return: float = field(init=False)
    total_pnl: float = field(init=False)
    max_drawdown: float = field(init=False)

    def __post_init__(self):
        self.cash = self.initial_capital
        self._update_portfolio_value()

    def _update_portfolio_value(self) -> None:
        """更新组合总价值"""
        positions_value = sum(pos.market_value for pos in self.positions.values())
        self.total_value = self.cash + positions_value

        # 更新总收益率
        if self.initial_capital > 0:
            self.total_return = (self.total_value - self.initial_capital) / self.initial_capital

        # 计算总盈亏
        self.total_pnl = self.total_value - self.initial_capital

    def get_position(self, symbol: str) -> Position:
        """
        获取持仓信息

        Args:
            symbol: 股票代码

        Returns:
            Position: 持仓对象
        """
        if symbol not in self.positions:
            self.positions[symbol] = Position(symbol=symbol)
        return self.positions[symbol]

    def update_position(self, symbol: str, quantity: int, price: float,
                       timestamp: datetime, commission: float = 0.0,
                       order_id: Optional[str] = None) -> None:
        """
        更新持仓

        Args:
            symbol: 股票代码
            quantity: 数量（正数买入，负数卖出）
            price: 成交价格
            timestamp: 交易时间
            commission: 手续费
            order_id: 订单ID
        """
        position = self.get_position(symbol)
        side = 'buy' if quantity > 0 else 'sell'

        # 记录交易
        trade = TradeRecord(
            timestamp=timestamp,
            symbol=symbol,
            side=side,
            quantity=abs(quantity),
            price=price,
            commission=commission,
            order_id=order_id
        )
        self.trade_history.append(trade)

        # 更新现金
        cash_change = -quantity * price - commission
        self.cash += cash_change

        # 更新持仓
        position.add_position(quantity, price)

        # 更新组合价值
        self._update_portfolio_value()

    def close_position(self, symbol: str, price: float, timestamp: datetime,
                      commission: float = 0.0, order_id: Optional[str] = None) -> float:
        """
        平仓

        Args:
            symbol: 股票代码
            price: 平仓价格
            timestamp: 平仓时间
            commission: 手续费
            order_id: 订单ID

        Returns:
            float: 实现的盈亏
        """
        position = self.get_position(symbol)
        if position.quantity == 0:
            return 0.0

        quantity = -position.quantity  # 卖出所有持仓
        realized_pnl = position.close_position(abs(quantity), price)

        # 记录交易
        trade = TradeRecord(
            timestamp=timestamp,
            symbol=symbol,
            side='sell',
            quantity=abs(quantity),
            price=price,
            commission=commission,
            order_id=order_id
        )
        self.trade_history.append(trade)

        # 更新现金
        cash_change = abs(quantity) * price - commission
        self.cash += cash_change

        # 更新组合价值
        self._update_portfolio_value()

        return realized_pnl

    def update_market_prices(self, prices: Dict[str, float]) -> None:
        """
        更新市场价格

        Args:
            prices: 股票价格字典 {symbol: price}
        """
        for symbol, price in prices.items():
            if symbol in self.positions:
                self.positions[symbol].update_market_value(price)

        self._update_portfolio_value()

    def calculate_max_drawdown(self) -> float:
        """
        计算最大回撤

        Returns:
            float: 最大回撤比例
        """
        if not self.trade_history:
            return 0.0

        # 计算每日净值
        daily_values = []
        current_value = self.initial_capital

        # 按时间排序
        sorted_trades = sorted(self.trade_history, key=lambda x: x.timestamp)

        for trade in sorted_trades:
            # 简化的净值计算（实际应该按日计算）
            current_value += trade.direction * trade.quantity * trade.price - trade.commission
            daily_values.append(current_value)

        if not daily_values:
            return 0.0

        # 计算最大回撤
        peak = daily_values[0]
        max_dd = 0.0

        for value in daily_values:
            if value > peak:
                peak = value
            dd = (peak - value) / peak
            max_dd = max(max_dd, dd)

        self.max_drawdown = max_dd
        return max_dd

    def get_portfolio_summary(self) -> Dict[str, Any]:
        """
        获取组合摘要

        Returns:
            Dict[str, Any]: 组合摘要信息
        """
        positions_summary = []
        for symbol, position in self.positions.items():
            if position.quantity != 0:
                positions_summary.append({
                    'symbol': symbol,
                    'quantity': position.quantity,
                    'avg_cost': position.avg_cost,
                    'market_value': position.market_value,
                    'unrealized_pnl': position.unrealized_pnl,
                    'realized_pnl': position.realized_pnl
                })

        return {
            'cash': self.cash,
            'total_value': self.total_value,
            'total_return': self.total_return,
            'total_pnl': self.total_pnl,
            'positions': positions_summary,
            'trade_count': len(self.trade_history),
            'max_drawdown': self.max_drawdown
        }

    def get_trade_history_df(self) -> pd.DataFrame:
        """
        获取交易历史DataFrame

        Returns:
            pd.DataFrame: 交易历史数据框
        """
        if not self.trade_history:
            return pd.DataFrame()

        data = []
        for trade in self.trade_history:
            data.append({
                'timestamp': trade.timestamp,
                'symbol': trade.symbol,
                'side': trade.side,
                'quantity': trade.quantity,
                'price': trade.price,
                'commission': trade.commission,
                'total_cost': trade.total_cost
            })

        return pd.DataFrame(data)