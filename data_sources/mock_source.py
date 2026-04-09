"""
Mock数据源
提供模拟数据用于测试和演示
"""

import random
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd

from data_sources.base import DataSource, StockBasic, DailyBar, LimitUpData, NewsData, SectorData
from utils.logger import get_logger


class MockDataSource(DataSource):
    """Mock数据源实现"""

    def __init__(self, config: Any = None):
        """
        初始化Mock数据源

        Args:
            config: 配置对象
        """
        super().__init__(config)
        self.logger = get_logger("mock_data_source")

        # 生成模拟数据
        self._generate_mock_data()

    def _generate_mock_data(self) -> None:
        """生成模拟数据"""
        self.logger.info("生成Mock数据...")

        # 股票基本信息
        self.stocks = self._generate_stock_basic()

        # 日线数据
        self.daily_bars = self._generate_daily_bars()

        # 涨停数据
        self.limit_up_data = self._generate_limit_up_data()

        # 新闻数据
        self.news_data = self._generate_news_data()

        # 板块数据
        self.sector_data = self._generate_sector_data()

        self.logger.info("Mock数据生成完成")

    def _generate_stock_basic(self) -> List[StockBasic]:
        """生成股票基本信息"""
        stocks = [
            StockBasic("000001", "平安银行", "银行", "深市", "1991-04-03", False),
            StockBasic("000002", "万科A", "房地产", "深市", "1991-01-29", False),
            StockBasic("600000", "浦发银行", "银行", "沪市", "1999-11-10", False),
            StockBasic("600036", "招商银行", "银行", "沪市", "2002-04-09", False),
            StockBasic("000858", "五粮液", "白酒", "深市", "1998-04-27", False),
            StockBasic("600519", "贵州茅台", "白酒", "沪市", "2001-08-27", False),
            StockBasic("002594", "比亚迪", "汽车", "深市", "2011-06-30", False),
            StockBasic("300750", "宁德时代", "新能源", "创业板", "2018-06-11", False),
            StockBasic("000001", "*ST平安", "银行", "深市", "1991-04-03", True),  # ST股票
        ]
        return stocks

    def _generate_daily_bars(self) -> List[DailyBar]:
        """生成日线数据"""
        bars = []
        base_date = datetime(2023, 1, 1)

        # 生成30天的模拟数据
        for i in range(30):
            current_date = (base_date + timedelta(days=i)).strftime('%Y-%m-%d')

            for stock in self.stocks[:8]:  # 不包括ST股票
                # 生成随机价格数据
                base_price = random.uniform(10, 200)
                open_price = base_price + random.uniform(-2, 2)
                close_price = base_price + random.uniform(-5, 5)
                high_price = max(open_price, close_price) + random.uniform(0, 3)
                low_price = min(open_price, close_price) - random.uniform(0, 3)
                volume = random.randint(100000, 10000000)
                amount = volume * (open_price + close_price) / 2

                # 计算涨跌幅
                pct_change = ((close_price - open_price) / open_price) * 100

                # 随机设置涨停
                is_limit_up = random.random() < 0.1  # 10%概率涨停
                is_limit_down = random.random() < 0.05  # 5%概率跌停
                is_one_word_limit = is_limit_up and random.random() < 0.3  # 30%的一字板

                bar = DailyBar(
                    symbol=stock.symbol,
                    date=current_date,
                    open=round(open_price, 2),
                    high=round(high_price, 2),
                    low=round(low_price, 2),
                    close=round(close_price, 2),
                    volume=volume,
                    amount=round(amount, 2),
                    pct_change=round(pct_change, 2),
                    is_limit_up=is_limit_up,
                    is_limit_down=is_limit_down,
                    is_one_word_limit=is_one_word_limit
                )
                bars.append(bar)

        return bars

    def _generate_limit_up_data(self) -> Dict[str, List[LimitUpData]]:
        """生成涨停数据"""
        limit_data = {}
        base_date = datetime(2023, 1, 1)

        for i in range(30):
            current_date = (base_date + timedelta(days=i)).strftime('%Y-%m-%d')

            # 随机涨停家数
            limit_up_count = random.randint(20, 100)
            seal_rate = random.uniform(0.3, 0.9)

            stocks_data = []
            # 随机选择一些股票作为涨停股
            limit_stocks = random.sample(self.stocks[:8], min(10, len(self.stocks[:8])))

            for stock in limit_stocks:
                data = LimitUpData(
                    symbol=stock.symbol,
                    date=current_date,
                    limit_up_count=limit_up_count,
                    seal_rate=round(seal_rate, 2),
                    first_limit_time="09:30:00",
                    last_seal_time="14:30:00"
                )
                stocks_data.append(data)

            limit_data[current_date] = stocks_data

        return limit_data

    def _generate_news_data(self) -> Dict[str, List[NewsData]]:
        """生成新闻数据"""
        news = {}
        base_date = datetime(2023, 1, 1)

        news_templates = [
            "公司发布业绩预告",
            "获得政府扶持政策",
            "签订重大合作协议",
            "技术创新取得突破",
            "市场拓展取得进展"
        ]

        for i in range(30):
            current_date = (base_date + timedelta(days=i)).strftime('%Y-%m-%d')

            date_news = []
            # 为部分股票生成新闻
            news_stocks = random.sample(self.stocks[:8], random.randint(1, 3))

            for stock in news_stocks:
                news_item = NewsData(
                    symbol=stock.symbol,
                    date=current_date,
                    title=f"{stock.name}：{random.choice(news_templates)}",
                    content="详细内容...",
                    news_type="news" if random.random() < 0.7 else "announcement"
                )
                date_news.append(news_item)

            news[current_date] = date_news

        return news

    def _generate_sector_data(self) -> Dict[str, List[SectorData]]:
        """生成板块数据"""
        sectors = {}
        base_date = datetime(2023, 1, 1)

        sector_templates = [
            ("白酒板块", ["000858", "600519"]),
            ("新能源板块", ["002594", "300750"]),
            ("银行板块", ["000001", "600000", "600036"]),
            ("房地产板块", ["000002"])
        ]

        for i in range(30):
            current_date = (base_date + timedelta(days=i)).strftime('%Y-%m-%d')

            date_sectors = []
            for sector_name, stocks in sector_templates:
                sector = SectorData(
                    sector_name=sector_name,
                    sector_code=f"S{len(date_sectors):02d}",
                    stocks=stocks,
                    hot_score=random.uniform(0, 1)
                )
                date_sectors.append(sector)

            sectors[current_date] = date_sectors

        return sectors

    def get_stock_basic(self, symbols: Optional[List[str]] = None) -> List[StockBasic]:
        """获取股票基本信息"""
        if symbols is None:
            return self.stocks
        return [stock for stock in self.stocks if stock.symbol in symbols]

    def get_daily_bars(self, symbols: List[str], start_date: str, end_date: str) -> List[DailyBar]:
        """获取日线数据"""
        result = []
        for bar in self.daily_bars:
            if (bar.symbol in symbols and
                start_date <= bar.date <= end_date):
                result.append(bar)
        return result

    def get_limit_up_data(self, date: str) -> List[LimitUpData]:
        """获取涨停板数据"""
        return self.limit_up_data.get(date, [])

    def get_news_data(self, symbols: List[str], start_date: str, end_date: str) -> List[NewsData]:
        """获取新闻公告数据"""
        result = []
        for date in self.news_data:
            if start_date <= date <= end_date:
                for news_item in self.news_data[date]:
                    if news_item.symbol in symbols:
                        result.append(news_item)
        return result

    def get_sector_data(self, date: str) -> List[SectorData]:
        """获取板块数据"""
        return self.sector_data.get(date, [])

    def get_market_sentiment_data(self, date: str) -> Dict[str, Any]:
        """获取市场情绪数据"""
        limit_data = self.get_limit_up_data(date)
        if not limit_data:
            return {
                'limit_up_count': 0,
                'seal_rate': 0.0,
                'profit_effect': 0.0
            }

        # 使用第一条数据作为代表
        data = limit_data[0]
        return {
            'limit_up_count': data.limit_up_count,
            'seal_rate': data.seal_rate,
            'profit_effect': random.uniform(0, 1)  # 随机赚钱效应
        }
