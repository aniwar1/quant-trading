"""
上下文管理模块
提供全局上下文，管理配置、数据源、投资组合等
"""

import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass

from core.portfolio import Portfolio
from data_sources.base import DataSource
from utils.logger import get_logger


@dataclass
class StrategyConfig:
    """策略配置"""
    # 市场情绪参数
    market_sentiment_threshold: float
    limit_up_count_weight: float
    seal_rate_weight: float
    profit_effect_weight: float
    profit_effect_days: int

    # 连板判断参数
    consecutive_days: int
    exclude_one_word_limit: bool

    # 题材概念参数
    mainstream_threshold: float
    hot_duration_days: int

    # 新闻公告参数
    check_days: int

    # 基本面参数
    exclude_st: bool
    max_consecutive_losses: int

    # 买入条件参数
    third_day_high_open_threshold: float
    third_day_open_vs_call_threshold: float

    # 卖出条件参数
    next_day_sell_time: str

    # 回测参数
    initial_capital: float
    position_size: float
    transaction_fee: float
    stamp_tax: float
    slippage: float

    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> 'StrategyConfig':
        """从字典创建配置"""
        market_sentiment = config_dict.get('market_sentiment', {})
        limit_up = config_dict.get('limit_up', {})
        sector = config_dict.get('sector', {})
        news = config_dict.get('news', {})
        fundamentals = config_dict.get('fundamentals', {})
        entry = config_dict.get('entry', {}).get('third_day', {})
        exit_config = config_dict.get('exit', {})
        backtest = config_dict.get('backtest', {})

        return cls(
            market_sentiment_threshold=market_sentiment.get('good_threshold', 0.7),
            limit_up_count_weight=market_sentiment.get('limit_up_count_weight', 0.4),
            seal_rate_weight=market_sentiment.get('seal_rate_weight', 0.4),
            profit_effect_weight=market_sentiment.get('profit_effect_weight', 0.2),
            profit_effect_days=market_sentiment.get('profit_effect_days', 5),

            consecutive_days=limit_up.get('consecutive_days', 2),
            exclude_one_word_limit=limit_up.get('exclude_one_word_limit', True),

            mainstream_threshold=sector.get('mainstream_threshold', 0.1),
            hot_duration_days=sector.get('hot_duration_days', 3),

            check_days=news.get('check_days', 3),

            exclude_st=fundamentals.get('exclude_st', True),
            max_consecutive_losses=fundamentals.get('max_consecutive_losses', 2),

            third_day_high_open_threshold=entry.get('high_open_threshold', 0.02),
            third_day_open_vs_call_threshold=entry.get('open_vs_call_threshold', 0.01),

            next_day_sell_time=exit_config.get('next_day_sell_time', '10:30:00'),

            initial_capital=backtest.get('initial_capital', 1000000),
            position_size=backtest.get('position_size', 0.1),
            transaction_fee=backtest.get('transaction_fee', 0.003),
            stamp_tax=backtest.get('stamp_tax', 0.001),
            slippage=backtest.get('slippage', 0.001)
        )


@dataclass
class DataSourceConfig:
    """数据源配置"""
    api_token: str
    cache_path: str
    db_path: str
    csv_cache: bool
    timeout: int
    retry: int
    interval: float

    @classmethod
    def from_dict(cls, config_dict: Dict[str, Any]) -> 'DataSourceConfig':
        """从字典创建配置"""
        api = config_dict.get('api', {})
        storage = config_dict.get('storage', {})
        request = config_dict.get('request', {})

        return cls(
            api_token=config_dict.get('api_token', ''),
            cache_path=storage.get('cache_path', 'data/raw'),
            db_path=storage.get('db_path', 'data/processed/trading.db'),
            csv_cache=storage.get('csv_cache', True),
            timeout=request.get('timeout', 30),
            retry=request.get('retry', 3),
            interval=request.get('interval', 0.5)
        )


class Context:
    """全局上下文管理器"""

    def __init__(self, config_path: str = "config"):
        """
        初始化上下文

        Args:
            config_path: 配置文件路径
        """
        self.logger = get_logger("quant_trading.context")
        self.config_path = Path(config_path)

        # 配置
        self.strategy_config: Optional[StrategyConfig] = None
        self.data_config: Optional[DataSourceConfig] = None

        # 运行时对象
        self.portfolio: Optional[Portfolio] = None
        self.data_source: Optional[DataSource] = None

        # 运行状态
        self.current_date: Optional[str] = None
        self.is_backtest_mode: bool = False

        # 加载配置
        self._load_configs()

    def _load_configs(self) -> None:
        """加载配置文件"""
        try:
            # 加载策略配置
            strategy_config_path = self.config_path / "strategy.yaml"
            if strategy_config_path.exists():
                with open(strategy_config_path, 'r', encoding='utf-8') as f:
                    strategy_config_dict = yaml.safe_load(f)
                self.strategy_config = StrategyConfig.from_dict(strategy_config_dict)
                self.logger.info("策略配置加载成功")
            else:
                self.logger.warning(f"策略配置文件不存在: {strategy_config_path}")

            # 加载数据源配置
            data_config_path = self.config_path / "tushare.yaml"
            if data_config_path.exists():
                with open(data_config_path, 'r', encoding='utf-8') as f:
                    data_config_dict = yaml.safe_load(f)
                self.data_config = DataSourceConfig.from_dict(data_config_dict)
                self.logger.info("数据源配置加载成功")
            else:
                self.logger.warning(f"数据源配置文件不存在: {data_config_path}")

        except Exception as e:
            self.logger.error(f"加载配置失败: {e}")
            raise

    def initialize_portfolio(self) -> None:
        """初始化投资组合"""
        if self.strategy_config is None:
            raise ValueError("策略配置未加载")

        self.portfolio = Portfolio(
            initial_capital=self.strategy_config.initial_capital
        )
        self.logger.info(f"投资组合初始化完成，初始资金: {self.strategy_config.initial_capital}")

    def set_data_source(self, data_source: DataSource) -> None:
        """
        设置数据源

        Args:
            data_source: 数据源实例
        """
        self.data_source = data_source
        self.logger.info("数据源设置完成")

    def set_current_date(self, date: str) -> None:
        """
        设置当前日期

        Args:
            date: 当前日期 (YYYY-MM-DD)
        """
        self.current_date = date

    def set_backtest_mode(self, is_backtest: bool) -> None:
        """
        设置回测模式

        Args:
            is_backtest: 是否为回测模式
        """
        self.is_backtest_mode = is_backtest

    def get_portfolio(self) -> Portfolio:
        """
        获取投资组合

        Returns:
            Portfolio: 投资组合实例

        Raises:
            ValueError: 如果投资组合未初始化
        """
        if self.portfolio is None:
            raise ValueError("投资组合未初始化")
        return self.portfolio

    def get_data_source(self) -> DataSource:
        """
        获取数据源

        Returns:
            DataSource: 数据源实例

        Raises:
            ValueError: 如果数据源未设置
        """
        if self.data_source is None:
            raise ValueError("数据源未设置")
        return self.data_source

    def get_strategy_config(self) -> StrategyConfig:
        """
        获取策略配置

        Returns:
            StrategyConfig: 策略配置

        Raises:
            ValueError: 如果策略配置未加载
        """
        if self.strategy_config is None:
            raise ValueError("策略配置未加载")
        return self.strategy_config

    def get_data_config(self) -> DataSourceConfig:
        """
        获取数据源配置

        Returns:
            DataSourceConfig: 数据源配置

        Raises:
            ValueError: 如果数据源配置未加载
        """
        if self.data_config is None:
            raise ValueError("数据源配置未加载")
        return self.data_config

    def calculate_transaction_cost(self, amount: float, is_buy: bool) -> float:
        """
        计算交易成本

        Args:
            amount: 交易金额
            is_buy: 是否为买入

        Returns:
            float: 交易成本
        """
        if self.strategy_config is None:
            return 0.0

        # 交易费用（双边）
        commission = amount * self.strategy_config.transaction_fee

        # 印花税（卖出时）
        stamp_tax = amount * self.strategy_config.stamp_tax if not is_buy else 0.0

        # 滑点成本
        slippage_cost = amount * self.strategy_config.slippage

        return commission + stamp_tax + slippage_cost

    def get_position_size(self, price: float) -> int:
        """
        计算持仓数量

        Args:
            price: 股票价格

        Returns:
            int: 持仓数量
        """
        if self.portfolio is None or self.strategy_config is None:
            return 0

        # 可用资金
        available_cash = self.portfolio.cash * self.strategy_config.position_size

        # 计算可买入数量
        quantity = int(available_cash / (price * (1 + self.strategy_config.transaction_fee)))

        return max(quantity, 0)  # 确保不为负数

    def log_status(self) -> None:
        """记录当前状态"""
        if self.portfolio:
            summary = self.portfolio.get_portfolio_summary()
            self.logger.info(
                f"当前状态 - 现金: {summary['cash']:.2f}, "
                f"总价值: {summary['total_value']:.2f}, "
                f"收益率: {summary['total_return']:.2%}"
            )


# 全局上下文实例
context = Context()