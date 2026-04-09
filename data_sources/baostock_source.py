"""
Baostock数据源实现
基于Baostock免费API的数据获取，完全免费、无需注册
"""

import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import pandas as pd

try:
    import baostock as bs
except ImportError:
    bs = None

from data_sources.base import DataSource, StockBasic, DailyBar, LimitUpData, NewsData, SectorData
from utils.logger import get_logger


class BaostockDataSource(DataSource):
    """Baostock数据源实现"""

    def __init__(self, config: Any):
        """
        初始化Baostock数据源

        Args:
            config: 数据源配置
        """
        super().__init__(config)
        self.logger = get_logger("baostock_data_source")

        if bs is None:
            raise ImportError("baostock未安装，请运行: pip install baostock")

        # 初始化连接
        self._init_connection()

        # 设置重试参数
        self.retry_times = config.retry
        self.request_interval = config.interval

    def _init_connection(self):
        """初始化Baostock连接"""
        try:
            # 登录系统（完全免费，无需token）
            lg = bs.login()
            if lg.error_code != '0':
                # 如果登录失败，尝试重新登录
                self.logger.warning(f"Baostock登录失败: {lg.error_msg}，尝试重新登录")
                import time
                time.sleep(2)
                lg = bs.login()
                if lg.error_code != '0':
                    raise ConnectionError(f"Baostock登录失败: {lg.error_msg}")

            self.logger.info("Baostock连接成功")
        except Exception as e:
            self.logger.error(f"Baostock连接失败: {e}")
            # 不抛出异常，让数据源管理器处理
            raise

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
                error_msg = str(e)
                # 过滤一些常见的网络错误，不重试
                if any(keyword in error_msg.lower() for keyword in [
                    '网络接收错误', 'connection', 'timeout', 'socket',
                    'winerror', 'codec', 'utf-8'
                ]):
                    self.logger.warning(f"网络相关错误，跳过重试: {error_msg}")
                    raise e

                self.logger.warning(f"API调用失败 (尝试 {i+1}/{self.retry_times}): {error_msg}")
                if i < self.retry_times - 1:
                    time.sleep(self.request_interval * 2)
                else:
                    raise e

    def __del__(self):
        """析构函数，确保断开连接"""
        try:
            bs.logout()
        except:
            pass

    def get_stock_basic(self, symbols: Optional[List[str]] = None) -> List[StockBasic]:
        """获取股票基本信息"""
        try:
            # 获取沪深A股股票列表
            rs = self._api_call_with_retry(bs.query_stock_basic)
            if rs.error_code != '0':
                self.logger.error(f"获取股票基本信息失败: {rs.error_msg}")
                return []

            stocks = []
            while rs.next():
                row = rs.get_row_data()

                # 转换代码格式 (baostock返回的是.sh/.sz格式)
                code = row[0]  # 股票代码，如：sh.600000

                # 判断是否为ST股票
                name = row[2]  # 股票名称
                is_st = 'ST' in name or '*ST' in name

                stock = StockBasic(
                    symbol=code,
                    name=name,
                    industry=None,  # baostock不提供行业信息
                    market="沪市" if code.startswith('sh.') else "深市",
                    list_date=None,  # baostock不直接提供上市日期
                    is_st=is_st
                )

                # 如果指定了股票代码列表，只返回匹配的
                if symbols is None or code in symbols:
                    stocks.append(stock)

            self.logger.info(f"获取到 {len(stocks)} 只股票基本信息")
            return stocks

        except Exception as e:
            self.logger.error(f"获取股票基本信息失败: {e}")
            return []

    def get_daily_bars(self, symbols: List[str], start_date: str, end_date: str) -> List[DailyBar]:
        """获取日线数据"""
        try:
            bars = []

            for symbol in symbols:
                try:
                    # 查询日线数据
                    rs = self._api_call_with_retry(
                        bs.query_history_k_data_plus,
                        symbol,
                        "date,code,open,high,low,close,volume,amount,adjustflag,pctChg",
                        start_date=start_date,
                        end_date=end_date,
                        frequency="d",
                        adjustflag="3"  # 前复权
                    )

                    if rs.error_code != '0':
                        self.logger.warning(f"获取 {symbol} 日线数据失败: {rs.error_msg}")
                        continue

                    while rs.next():
                        row = rs.get_row_data()

                        # 计算涨停价格（简化为收盘价的10%涨幅）
                        close_price = float(row[5])
                        limit_up_price = round(close_price * 1.10, 2)

                        # 简化的涨停判断
                        is_limit_up = close_price >= limit_up_price * 0.995  # 允许小幅误差
                        is_limit_down = float(row[9]) <= -9.5  # 跌幅超过9.5%
                        is_one_word_limit = is_limit_up and float(row[2]) >= limit_up_price * 0.995

                        bar = DailyBar(
                            symbol=row[1],  # code
                            date=row[0],   # date
                            open=float(row[2]),
                            high=float(row[3]),
                            low=float(row[4]),
                            close=close_price,
                            volume=int(float(row[6])),
                            amount=float(row[7]),
                            pct_change=float(row[9]) if row[9] else None,
                            is_limit_up=is_limit_up,
                            is_limit_down=is_limit_down,
                            is_one_word_limit=is_one_word_limit
                        )
                        bars.append(bar)

                except Exception as e:
                    self.logger.warning(f"获取 {symbol} 日线数据时出错: {e}")
                    continue

            self.logger.info(f"获取到 {len(bars)} 条日线数据")
            return bars

        except Exception as e:
            self.logger.error(f"获取日线数据失败: {e}")
            return []

    def get_limit_up_data(self, date: str) -> List[LimitUpData]:
        """获取涨停板数据"""
        try:
            # Baostock没有直接的涨停数据接口，需要从日线数据中筛选
            # 这里简化实现，实际应该获取全市场数据来统计
            limit_up_stocks = []

            # 获取当日所有股票的日线数据（简化实现）
            # 实际使用时应该优化这个查询
            all_stocks = self.get_stock_basic()
            if not all_stocks:
                return []

            symbols = [stock.symbol for stock in all_stocks[:100]]  # 限制数量避免查询过慢
            bars = self.get_daily_bars(symbols, date, date)

            limit_up_count = sum(1 for bar in bars if bar.is_limit_up)

            # 计算平均封板率（简化为涨停股票占比）
            total_stocks = len(symbols)
            seal_rate = limit_up_count / total_stocks if total_stocks > 0 else 0.0

            # 为每个涨停股票创建数据
            for bar in bars:
                if bar.is_limit_up:
                    data = LimitUpData(
                        symbol=bar.symbol,
                        date=date,
                        limit_up_count=limit_up_count,
                        seal_rate=round(seal_rate, 2),
                        first_limit_time="09:30:00",  # Baostock不提供精确时间
                        last_seal_time="15:00:00"
                    )
                    limit_up_stocks.append(data)

            return limit_up_stocks

        except Exception as e:
            self.logger.error(f"获取涨停板数据失败: {e}")
            return []

    def get_news_data(self, symbols: List[str], start_date: str, end_date: str) -> List[NewsData]:
        """获取新闻公告数据"""
        # Baostock主要提供行情数据，新闻公告数据有限
        # 这里返回空列表，建议结合其他数据源使用
        self.logger.info("Baostock数据源暂不支持新闻公告数据获取")
        return []

    def get_sector_data(self, date: str) -> List[SectorData]:
        """获取板块数据"""
        # Baostock没有板块数据接口
        # 这里返回空列表，建议结合其他数据源使用
        self.logger.info("Baostock数据源暂不支持板块数据获取")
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
            avg_seal_rate = sum(data.seal_rate for data in limit_data) / len(limit_data)

            # 计算赚钱效应（简化为封板率的1.2倍）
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
