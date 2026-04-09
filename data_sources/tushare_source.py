"""
Tushare数据源实现
基于Tushare Pro API的数据获取
"""

import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd

try:
    import tushare as ts
except ImportError:
    ts = None

from data_sources.base import DataSource, StockBasic, DailyBar, LimitUpData, NewsData, SectorData
from utils.logger import get_logger


class TushareDataSource(DataSource):
    """Tushare数据源实现"""

    def __init__(self, config: Any):
        """
        初始化Tushare数据源

        Args:
            config: 数据源配置
        """
        super().__init__(config)
        self.logger = get_logger("tushare_data_source")

        if ts is None:
            raise ImportError("tushare未安装，请运行: pip install tushare")

        # 初始化API
        self.api = ts.pro_api(token=config.api_token)

        # 设置重试参数
        self.retry_times = config.retry
        self.request_interval = config.interval

    def _api_call_with_retry(self, func, *args, **kwargs):
        """
        带重试的API调用

        Args:
            func: API函数
            *args: 位置参数
            **kwargs: 关键字参数

        Returns:
            API调用结果
        """
        for i in range(self.retry_times):
            try:
                result = func(*args, **kwargs)
                time.sleep(self.request_interval)
                return result
            except Exception as e:
                self.logger.warning(f"API调用失败 (尝试 {i+1}/{self.retry_times}): {e}")
                if i < self.retry_times - 1:
                    time.sleep(self.request_interval * 2)
                else:
                    raise e

    def get_stock_basic(self, symbols: Optional[List[str]] = None) -> List[StockBasic]:
        """获取股票基本信息"""
        try:
            # 获取基础信息
            if symbols:
                df = self._api_call_with_retry(
                    self.api.stock_basic,
                    ts_code=','.join(symbols),
                    fields='ts_code,symbol,name,industry,market,list_date'
                )
            else:
                df = self._api_call_with_retry(
                    self.api.stock_basic,
                    fields='ts_code,symbol,name,industry,market,list_date'
                )

            if df is None or df.empty:
                return []

            stocks = []
            for _, row in df.iterrows():
                # 判断是否为ST股票
                is_st = 'ST' in str(row.get('name', '')) or '*ST' in str(row.get('name', ''))

                stock = StockBasic(
                    symbol=row['ts_code'],
                    name=row['name'],
                    industry=row.get('industry'),
                    market=row.get('market', 'A股'),
                    list_date=row.get('list_date'),
                    is_st=is_st
                )
                stocks.append(stock)

            return stocks

        except Exception as e:
            self.logger.error(f"获取股票基本信息失败: {e}")
            return []

    def get_daily_bars(self, symbols: List[str], start_date: str, end_date: str) -> List[DailyBar]:
        """获取日线数据"""
        try:
            bars = []

            # 分批获取数据，避免单次请求过多
            batch_size = 50
            for i in range(0, len(symbols), batch_size):
                batch_symbols = symbols[i:i+batch_size]

                df = self._api_call_with_retry(
                    self.api.daily,
                    ts_code=','.join(batch_symbols),
                    start_date=start_date.replace('-', ''),
                    end_date=end_date.replace('-', ''),
                    fields='ts_code,trade_date,open,high,low,close,vol,amount,pct_chg'
                )

                if df is not None and not df.empty:
                    for _, row in df.iterrows():
                        # 计算涨停价格（简化为前收盘价的10%）
                        # 实际应该从历史数据计算精确的涨停价
                        prev_close = row['close'] / (1 + row['pct_chg']/100) if row['pct_chg'] != 0 else row['close']
                        limit_up_price = prev_close * 1.1

                        is_limit_up = abs(row['close'] - limit_up_price) < 0.01
                        is_limit_down = row['pct_chg'] < -9.5  # 简化的跌停判断
                        is_one_word_limit = is_limit_up and row['open'] >= limit_up_price

                        bar = DailyBar(
                            symbol=row['ts_code'],
                            date=row['trade_date'],
                            open=float(row['open']),
                            high=float(row['high']),
                            low=float(row['low']),
                            close=float(row['close']),
                            volume=int(row['vol']),
                            amount=float(row['amount']),
                            pct_change=float(row['pct_chg']) if pd.notna(row['pct_chg']) else None,
                            is_limit_up=is_limit_up,
                            is_limit_down=is_limit_down,
                            is_one_word_limit=is_one_word_limit
                        )
                        bars.append(bar)

            return bars

        except Exception as e:
            self.logger.error(f"获取日线数据失败: {e}")
            return []

    def get_limit_up_data(self, date: str) -> List[LimitUpData]:
        """获取涨停板数据"""
        try:
            # 使用涨停板统计数据
            df = self._api_call_with_retry(
                self.api.limit_list,
                trade_date=date.replace('-', ''),
                fields='ts_code,trade_date,limit_up_count,seal_rate,first_limit_time,last_seal_time'
            )

            if df is None or df.empty:
                return []

            limit_data = []
            for _, row in df.iterrows():
                data = LimitUpData(
                    symbol=row['ts_code'],
                    date=row['trade_date'],
                    limit_up_count=int(row.get('limit_up_count', 0)),
                    seal_rate=float(row.get('seal_rate', 0.0)),
                    first_limit_time=row.get('first_limit_time'),
                    last_seal_time=row.get('last_seal_time')
                )
                limit_data.append(data)

            return limit_data

        except Exception as e:
            self.logger.error(f"获取涨停板数据失败: {e}")
            return []

    def get_news_data(self, symbols: List[str], start_date: str, end_date: str) -> List[NewsData]:
        """获取新闻公告数据"""
        try:
            news_data = []

            # 获取公告数据
            for symbol in symbols:
                df = self._api_call_with_retry(
                    self.api.announcements,
                    ts_code=symbol,
                    start_date=start_date.replace('-', ''),
                    end_date=end_date.replace('-', ''),
                    fields='ts_code,ann_date,title,content'
                )

                if df is not None and not df.empty:
                    for _, row in df.iterrows():
                        news = NewsData(
                            symbol=row['ts_code'],
                            date=row['ann_date'],
                            title=row['title'],
                            content=row.get('content'),
                            news_type='announcement'
                        )
                        news_data.append(news)

            return news_data

        except Exception as e:
            self.logger.error(f"获取新闻公告数据失败: {e}")
            return []

    def get_sector_data(self, date: str) -> List[SectorData]:
        """获取板块数据"""
        try:
            # 获取概念板块数据
            df = self._api_call_with_retry(
                self.api.concept_detail,
                date=date.replace('-', ''),
                fields='concept_name,ts_code'
            )

            if df is None or df.empty:
                return []

            sector_dict = {}
            for _, row in df.iterrows():
                concept_name = row['concept_name']
                ts_code = row['ts_code']

                if concept_name not in sector_dict:
                    sector_dict[concept_name] = []

                sector_dict[concept_name].append(ts_code)

            sectors = []
            for i, (name, stocks) in enumerate(sector_dict.items()):
                sector = SectorData(
                    sector_name=name,
                    sector_code=f"C{i:03d}",
                    stocks=stocks,
                    hot_score=0.5  # 简化的热度评分
                )
                sectors.append(sector)

            return sectors

        except Exception as e:
            self.logger.error(f"获取板块数据失败: {e}")
            return []

    def get_market_sentiment_data(self, date: str) -> Dict[str, Any]:
        """获取市场情绪数据"""
        try:
            limit_data = self.get_limit_up_data(date)

            if not limit_data:
                return {
                    'limit_up_count': 0,
                    'seal_rate': 0.0,
                    'profit_effect': 0.0
                }

            # 计算平均封板率
            total_seal_rate = sum(data.seal_rate for data in limit_data)
            avg_seal_rate = total_seal_rate / len(limit_data) if limit_data else 0.0

            # 计算赚钱效应（简化为成交量加权）
            # 实际应该计算更多指标
            profit_effect = min(1.0, avg_seal_rate * 1.2)

            return {
                'limit_up_count': len(limit_data),
                'seal_rate': avg_seal_rate,
                'profit_effect': profit_effect
            }

        except Exception as e:
            self.logger.error(f"获取市场情绪数据失败: {e}")
            return {
                'limit_up_count': 0,
                'seal_rate': 0.0,
                'profit_effect': 0.0
            }