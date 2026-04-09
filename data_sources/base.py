"""
数据源基类
定义数据源接口，抽象不同数据提供商的实现
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
import pandas as pd


@dataclass
class StockBasic:
    """股票基本信息"""
    symbol: str
    name: str
    industry: Optional[str] = None
    market: str = "A股"  # 沪市/深市
    list_date: Optional[str] = None
    is_st: bool = False


@dataclass
class DailyBar:
    """日线数据"""
    symbol: str
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int
    amount: float
    pct_change: Optional[float] = None  # 涨跌幅
    is_limit_up: bool = False  # 是否涨停
    is_limit_down: bool = False  # 是否跌停
    is_one_word_limit: bool = False  # 是否一字板


@dataclass
class LimitUpData:
    """涨停板数据"""
    symbol: str
    date: str
    limit_up_count: int  # 当日涨停家数
    seal_rate: float  # 封板率
    first_limit_time: Optional[str] = None  # 首次涨停时间
    last_seal_time: Optional[str] = None  # 最后封板时间


@dataclass
class NewsData:
    """新闻公告数据"""
    symbol: str
    date: str
    title: str
    content: Optional[str] = None
    news_type: str = "news"  # news/announcement/research
    url: Optional[str] = None


@dataclass
class SectorData:
    """板块数据"""
    sector_name: str
    sector_code: str
    stocks: List[str]  # 板块内股票列表
    hot_score: float = 0.0  # 热度评分


class DataSource(ABC):
    """数据源抽象基类"""

    def __init__(self, config: Any):
        """
        初始化数据源

        Args:
            config: 数据源配置
        """
        self.config = config

    @abstractmethod
    def get_stock_basic(self, symbols: Optional[List[str]] = None) -> List[StockBasic]:
        """
        获取股票基本信息

        Args:
            symbols: 股票代码列表，为None时获取全部

        Returns:
            List[StockBasic]: 股票基本信息列表
        """
        pass

    @abstractmethod
    def get_daily_bars(self, symbols: List[str], start_date: str, end_date: str) -> List[DailyBar]:
        """
        获取日线数据

        Args:
            symbols: 股票代码列表
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)

        Returns:
            List[DailyBar]: 日线数据列表
        """
        pass

    @abstractmethod
    def get_limit_up_data(self, date: str) -> List[LimitUpData]:
        """
        获取涨停板数据

        Args:
            date: 日期 (YYYY-MM-DD)

        Returns:
            List[LimitUpData]: 涨停板数据列表
        """
        pass

    @abstractmethod
    def get_news_data(self, symbols: List[str], start_date: str, end_date: str) -> List[NewsData]:
        """
        获取新闻公告数据

        Args:
            symbols: 股票代码列表
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)

        Returns:
            List[NewsData]: 新闻公告数据列表
        """
        pass

    @abstractmethod
    def get_sector_data(self, date: str) -> List[SectorData]:
        """
        获取板块数据

        Args:
            date: 日期 (YYYY-MM-DD)

        Returns:
            List[SectorData]: 板块数据列表
        """
        pass

    @abstractmethod
    def get_market_sentiment_data(self, date: str) -> Dict[str, Any]:
        """
        获取市场情绪数据

        Args:
            date: 日期 (YYYY-MM-DD)

        Returns:
            Dict[str, Any]: 市场情绪数据
        """
        pass

    def get_daily_bars_df(self, symbols: List[str], start_date: str, end_date: str) -> pd.DataFrame:
        """
        获取日线数据DataFrame

        Args:
            symbols: 股票代码列表
            start_date: 开始日期
            end_date: 结束日期

        Returns:
            pd.DataFrame: 日线数据DataFrame
        """
        bars = self.get_daily_bars(symbols, start_date, end_date)

        if not bars:
            return pd.DataFrame()

        data = []
        for bar in bars:
            data.append({
                'symbol': bar.symbol,
                'date': bar.date,
                'open': bar.open,
                'high': bar.high,
                'low': bar.low,
                'close': bar.close,
                'volume': bar.volume,
                'amount': bar.amount,
                'pct_change': bar.pct_change,
                'is_limit_up': bar.is_limit_up,
                'is_limit_down': bar.is_limit_down,
                'is_one_word_limit': bar.is_one_word_limit
            })

        df = pd.DataFrame(data)
        df['date'] = pd.to_datetime(df['date'])
        return df

    def get_consecutive_limit_ups(self, symbol: str, date: str, days: int = 2) -> bool:
        """
        判断是否连续涨停

        Args:
            symbol: 股票代码
            date: 日期 (YYYY-MM-DD)
            days: 连续天数

        Returns:
            bool: 是否连续涨停
        """
        # 获取历史数据
        end_date = date
        start_date = self._get_date_before(date, days * 2)  # 多获取一些数据

        bars = self.get_daily_bars([symbol], start_date, end_date)
        if not bars:
            return False

        # 按日期排序
        bars.sort(key=lambda x: x.date, reverse=True)

        # 检查最近days个交易日是否都涨停
        consecutive_count = 0
        for bar in bars[:days]:
            if bar.is_limit_up:
                consecutive_count += 1
            else:
                break

        return consecutive_count >= days

    def get_market_sentiment_score(self, date: str) -> float:
        """
        获取市场情绪分数

        Args:
            date: 日期 (YYYY-MM-DD)

        Returns:
            float: 情绪分数 [0,1]
        """
        sentiment_data = self.get_market_sentiment_data(date)

        # 计算情绪分数（示例实现）
        limit_up_count = sentiment_data.get('limit_up_count', 0)
        seal_rate = sentiment_data.get('seal_rate', 0.0)
        profit_effect = sentiment_data.get('profit_effect', 0.0)

        # 简化的情绪计算
        score = min(1.0, (limit_up_count / 100.0 + seal_rate + profit_effect) / 3.0)
        return max(0.0, score)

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

    def cache_data(self, key: str, data: Any) -> None:
        """
        缓存数据

        Args:
            key: 缓存键
            data: 数据
        """
        # 简化的内存缓存实现，实际项目中可以使用redis或文件缓存
        if not hasattr(self, '_cache'):
            self._cache = {}
        self._cache[key] = data

    def get_cached_data(self, key: str) -> Optional[Any]:
        """
        获取缓存数据

        Args:
            key: 缓存键

        Returns:
            Optional[Any]: 缓存数据
        """
        if hasattr(self, '_cache'):
            return self._cache.get(key)
        return None