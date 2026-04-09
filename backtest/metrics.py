"""
回测绩效指标计算
计算各种量化策略的绩效指标
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
from datetime import datetime


class BacktestMetrics:
    """回测绩效指标计算器"""

    @staticmethod
    def calculate_metrics(portfolio_values: List[float],
                         trade_records: List[Dict[str, Any]],
                         benchmark_returns: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        计算完整的绩效指标

        Args:
            portfolio_values: 投资组合每日价值序列
            trade_records: 交易记录列表
            benchmark_returns: 基准收益率序列（可选）

        Returns:
            Dict[str, Any]: 绩效指标字典
        """
        if not portfolio_values:
            return BacktestMetrics._empty_metrics()

        # 基础指标
        total_return = BacktestMetrics.calculate_total_return(portfolio_values)
        annualized_return = BacktestMetrics.calculate_annualized_return(portfolio_values)
        max_drawdown = BacktestMetrics.calculate_max_drawdown(portfolio_values)
        sharpe_ratio = BacktestMetrics.calculate_sharpe_ratio(portfolio_values)
        sortino_ratio = BacktestMetrics.calculate_sortino_ratio(portfolio_values)

        # 交易指标
        trade_metrics = BacktestMetrics.calculate_trade_metrics(trade_records)

        # 风险指标
        volatility = BacktestMetrics.calculate_volatility(portfolio_values)
        var_95 = BacktestMetrics.calculate_var(portfolio_values, 0.95)

        # 基准对比指标
        benchmark_metrics = {}
        if benchmark_returns:
            benchmark_metrics = BacktestMetrics.calculate_benchmark_metrics(
                portfolio_values, benchmark_returns
            )

        return {
            'total_return': total_return,
            'annualized_return': annualized_return,
            'max_drawdown': max_drawdown,
            'sharpe_ratio': sharpe_ratio,
            'sortino_ratio': sortino_ratio,
            'volatility': volatility,
            'var_95': var_95,
            **trade_metrics,
            **benchmark_metrics
        }

    @staticmethod
    def calculate_total_return(portfolio_values: List[float]) -> float:
        """
        计算总收益率

        Args:
            portfolio_values: 投资组合价值序列

        Returns:
            float: 总收益率
        """
        if len(portfolio_values) < 2:
            return 0.0

        initial_value = portfolio_values[0]
        final_value = portfolio_values[-1]

        if initial_value == 0:
            return 0.0

        return (final_value - initial_value) / initial_value

    @staticmethod
    def calculate_annualized_return(portfolio_values: List[float],
                                  trading_days: int = 252) -> float:
        """
        计算年化收益率

        Args:
            portfolio_values: 投资组合价值序列
            trading_days: 年交易日数量

        Returns:
            float: 年化收益率
        """
        if len(portfolio_values) < 2:
            return 0.0

        total_return = BacktestMetrics.calculate_total_return(portfolio_values)
        days = len(portfolio_values) - 1

        if days <= 0 or total_return <= -1:
            return 0.0

        return (1 + total_return) ** (trading_days / days) - 1

    @staticmethod
    def calculate_max_drawdown(portfolio_values: List[float]) -> float:
        """
        计算最大回撤

        Args:
            portfolio_values: 投资组合价值序列

        Returns:
            float: 最大回撤比例
        """
        if len(portfolio_values) < 2:
            return 0.0

        # 计算累计收益率
        returns = [0]
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            returns.append(ret)

        cumulative = np.cumprod(1 + np.array(returns))

        # 计算回撤
        peak = cumulative[0]
        max_dd = 0.0

        for value in cumulative:
            if value > peak:
                peak = value
            dd = (peak - value) / peak
            max_dd = max(max_dd, dd)

        return max_dd

    @staticmethod
    def calculate_sharpe_ratio(portfolio_values: List[float],
                              risk_free_rate: float = 0.03,
                              trading_days: int = 252) -> float:
        """
        计算夏普比率

        Args:
            portfolio_values: 投资组合价值序列
            risk_free_rate: 无风险利率
            trading_days: 年交易日数量

        Returns:
            float: 夏普比率
        """
        if len(portfolio_values) < 2:
            return 0.0

        # 计算日收益率
        returns = []
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            returns.append(ret)

        if not returns:
            return 0.0

        returns = np.array(returns)
        avg_return = np.mean(returns)
        std_return = np.std(returns, ddof=1)

        if std_return == 0:
            return 0.0

        # 年化处理
        annualized_return = avg_return * trading_days
        annualized_volatility = std_return * np.sqrt(trading_days)

        return (annualized_return - risk_free_rate) / annualized_volatility

    @staticmethod
    def calculate_sortino_ratio(portfolio_values: List[float],
                               risk_free_rate: float = 0.03,
                               trading_days: int = 252) -> float:
        """
        计算索提诺比率

        Args:
            portfolio_values: 投资组合价值序列
            risk_free_rate: 无风险利率
            trading_days: 年交易日数量

        Returns:
            float: 索提诺比率
        """
        if len(portfolio_values) < 2:
            return 0.0

        # 计算日收益率
        returns = []
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            returns.append(ret)

        if not returns:
            return 0.0

        returns = np.array(returns)
        avg_return = np.mean(returns)

        # 计算下行波动率（只考虑负收益）
        downside_returns = returns[returns < 0]
        if len(downside_returns) == 0:
            return 0.0

        downside_std = np.std(downside_returns, ddof=1)

        if downside_std == 0:
            return 0.0

        # 年化处理
        annualized_return = avg_return * trading_days
        annualized_downside_volatility = downside_std * np.sqrt(trading_days)

        return (annualized_return - risk_free_rate) / annualized_downside_volatility

    @staticmethod
    def calculate_volatility(portfolio_values: List[float],
                           trading_days: int = 252) -> float:
        """
        计算波动率

        Args:
            portfolio_values: 投资组合价值序列
            trading_days: 年交易日数量

        Returns:
            float: 年化波动率
        """
        if len(portfolio_values) < 2:
            return 0.0

        # 计算日收益率
        returns = []
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            returns.append(ret)

        if not returns:
            return 0.0

        returns = np.array(returns)
        daily_volatility = np.std(returns, ddof=1)

        return daily_volatility * np.sqrt(trading_days)

    @staticmethod
    def calculate_var(portfolio_values: List[float], confidence: float = 0.95) -> float:
        """
        计算VaR（在险价值）

        Args:
            portfolio_values: 投资组合价值序列
            confidence: 置信水平

        Returns:
            float: VaR值
        """
        if len(portfolio_values) < 2:
            return 0.0

        # 计算日收益率
        returns = []
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            returns.append(ret)

        if not returns:
            return 0.0

        returns = np.array(returns)
        var = np.percentile(returns, (1 - confidence) * 100)

        return abs(var)  # 返回正值

    @staticmethod
    def calculate_trade_metrics(trade_records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        计算交易相关指标

        Args:
            trade_records: 交易记录列表

        Returns:
            Dict[str, Any]: 交易指标
        """
        if not trade_records:
            return {
                'total_trades': 0,
                'win_rate': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'profit_factor': 0.0,
                'avg_holding_period': 0.0
            }

        # 转换为DataFrame便于计算
        df = pd.DataFrame(trade_records)

        # 计算每笔交易的盈亏（配对的买入卖出）
        trades_pnl = []
        holding_periods = []

        # 按股票分组计算
        for symbol, group in df.groupby('symbol'):
            group = group.sort_values('timestamp')
            trades = group.to_dict('records')

            for i in range(0, len(trades) - 1, 2):
                if i + 1 < len(trades):
                    buy_trade = trades[i]
                    sell_trade = trades[i + 1]

                    if (buy_trade['side'] == 'buy' and sell_trade['side'] == 'sell'):
                        # 计算盈亏
                        pnl = (sell_trade['price'] - buy_trade['price']) * buy_trade['quantity']
                        trades_pnl.append(pnl)

                        # 计算持有期
                        buy_time = pd.to_datetime(buy_trade['timestamp'])
                        sell_time = pd.to_datetime(sell_trade['timestamp'])
                        holding_period = (sell_time - buy_time).days
                        holding_periods.append(holding_period)

        if not trades_pnl:
            return {
                'total_trades': len(trade_records),
                'win_rate': 0.0,
                'avg_win': 0.0,
                'avg_loss': 0.0,
                'profit_factor': 0.0,
                'avg_holding_period': 0.0
            }

        trades_pnl = np.array(trades_pnl)
        winning_trades = trades_pnl[trades_pnl > 0]
        losing_trades = trades_pnl[trades_pnl < 0]

        # 胜率
        win_rate = len(winning_trades) / len(trades_pnl)

        # 平均盈利和亏损
        avg_win = np.mean(winning_trades) if len(winning_trades) > 0 else 0.0
        avg_loss = abs(np.mean(losing_trades)) if len(losing_trades) > 0 else 0.0

        # 盈利因子
        total_win = np.sum(winning_trades)
        total_loss = abs(np.sum(losing_trades))
        profit_factor = total_win / total_loss if total_loss > 0 else float('inf')

        # 平均持有期
        avg_holding_period = np.mean(holding_periods) if holding_periods else 0.0

        return {
            'total_trades': len(trades_pnl),
            'win_rate': win_rate,
            'avg_win': avg_win,
            'avg_loss': avg_loss,
            'profit_factor': profit_factor,
            'avg_holding_period': avg_holding_period
        }

    @staticmethod
    def calculate_benchmark_metrics(portfolio_values: List[float],
                                  benchmark_returns: List[float]) -> Dict[str, Any]:
        """
        计算基准对比指标

        Args:
            portfolio_values: 投资组合价值序列
            benchmark_returns: 基准收益率序列

        Returns:
            Dict[str, Any]: 基准对比指标
        """
        if len(portfolio_values) < 2 or len(benchmark_returns) != len(portfolio_values) - 1:
            return {
                'benchmark_return': 0.0,
                'alpha': 0.0,
                'beta': 0.0,
                'information_ratio': 0.0
            }

        # 计算策略收益率
        strategy_returns = []
        for i in range(1, len(portfolio_values)):
            ret = (portfolio_values[i] - portfolio_values[i-1]) / portfolio_values[i-1]
            strategy_returns.append(ret)

        strategy_returns = np.array(strategy_returns)
        benchmark_returns = np.array(benchmark_returns)

        # 基准总收益率
        benchmark_return = np.prod(1 + benchmark_returns) - 1

        # Alpha和Beta（简化的CAPM模型）
        if len(strategy_returns) > 1 and np.std(benchmark_returns) > 0:
            covariance = np.cov(strategy_returns, benchmark_returns)[0, 1]
            beta = covariance / np.var(benchmark_returns)
            alpha = np.mean(strategy_returns) - beta * np.mean(benchmark_returns)
        else:
            alpha = 0.0
            beta = 0.0

        # 信息比率
        tracking_error = np.std(strategy_returns - benchmark_returns)
        information_ratio = (np.mean(strategy_returns) - np.mean(benchmark_returns)) / tracking_error \
                           if tracking_error > 0 else 0.0

        return {
            'benchmark_return': benchmark_return,
            'alpha': alpha,
            'beta': beta,
            'information_ratio': information_ratio
        }

    @staticmethod
    def _empty_metrics() -> Dict[str, Any]:
        """返回空的指标字典"""
        return {
            'total_return': 0.0,
            'annualized_return': 0.0,
            'max_drawdown': 0.0,
            'sharpe_ratio': 0.0,
            'sortino_ratio': 0.0,
            'volatility': 0.0,
            'var_95': 0.0,
            'total_trades': 0,
            'win_rate': 0.0,
            'avg_win': 0.0,
            'avg_loss': 0.0,
            'profit_factor': 0.0,
            'avg_holding_period': 0.0
        }

    @staticmethod
    def format_metrics(metrics: Dict[str, Any]) -> str:
        """
        格式化指标输出

        Args:
            metrics: 绩效指标字典

        Returns:
            str: 格式化的指标字符串
        """
        lines = [
            "=" * 50,
            "回测绩效报告",
            "=" * 50,
            "",
            "收益指标:",
            ".2%",
            ".2%",
            ".2%",
            "",
            "风险指标:",
            ".2%",
            ".2f",
            ".2%",
            ".2%",
            "",
            "交易指标:",
            f"总交易次数: {metrics.get('total_trades', 0)}",
            ".1%",
            ".2f",
            ".2f",
            ".2f",
            ".1f",
            "",
        ]

        # 添加基准对比指标（如果有）
        if 'benchmark_return' in metrics:
            lines.extend([
                "基准对比:",
                ".2%",
                ".4f",
                ".4f",
                ".4f",
                "",
            ])

        lines.append("=" * 50)

        return "\n".join(lines)