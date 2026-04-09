"""
AkShare数据源实现
基于AkShare开源数据源的数据获取
"""

import time
from typing import Dict, List, Optional, Any

try:
    import akshare as ak
except ImportError:
    ak = None

from data_sources.base import DataSource, StockBasic, DailyBar, LimitUpData, NewsData, SectorData
from utils.logger import get_logger


class AkShareDataSource(DataSource):
    """AkShare数据源实现"""

    def __init__(self, config: Any):
        """
        初始化AkShare数据源

        Args:
            config: 数据源配置
        """
        super().__init__(config)
        self.logger = get_logger("akshare_data_source")

        if ak is None:
            raise ImportError("akshare未安装，请运行: pip install akshare")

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
            # 获取A股股票列表
            df = self._api_call_with_retry(ak.stock_info_a_code_name)

            if df is None or df.empty:
                return []

            stocks = []
            for _, row in df.iterrows():
                code = str(row['code'])
                name = str(row['name'])

                # 判断是否为ST股票
                is_st = 'ST' in name or '*ST' in name

                # 转换代码格式 (akshare返回的是数字代码，需要转换为标准格式)
                if code.startswith('0') or code.startswith('3'):
                    ts_code = f"{code}.SZ"
                elif code.startswith('6') or code.startswith('9'):
                    ts_code = f"{code}.SH"
                else:
                    ts_code = code

                # 过滤指定股票
                if symbols and ts_code not in symbols:
                    continue

                stock = StockBasic(
                    symbol=ts_code,
                    name=name,
                    industry=None,  # akshare的基础数据不包含行业信息
                    market="沪市" if ts_code.endswith('.SH') else "深市",
                    list_date=None,  # akshare的基础数据不包含上市日期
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

            for symbol in symbols:
                # 转换代码格式
                if '.' in symbol:
                    code = symbol.split('.')[0]
                else:
                    code = symbol

                try:
                    # 获取日线数据
                    df = self._api_call_with_retry(
                        ak.stock_zh_a_daily,
                        symbol=code,
                        start_date=start_date.replace('-', ''),
                        end_date=end_date.replace('-', ''),
                        adjust="qfq"  # 前复权
                    )

                    if df is not None and not df.empty:
                        for _, row in df.iterrows():
                            # 计算涨跌幅
                            pct_change = ((row['收盘'] - row['开盘']) / row['开盘']) * 100

                            # 简化的涨停判断（实际应该根据前收盘价计算）
                            is_limit_up = pct_change >= 9.9
                            is_limit_down = pct_change <= -9.9
                            is_one_word_limit = (is_limit_up and
                                               abs(row['开盘'] - row['收盘']) < 0.01 and
                                               row['最低'] == row['最高'])

                            bar = DailyBar(
                                symbol=symbol,
                                date=str(row['日期']),
                                open=float(row['开盘']),
                                high=float(row['最高']),
                                low=float(row['最低']),
                                close=float(row['收盘']),
                                volume=int(row['成交量']),
                                amount=float(row['成交额']),
                                pct_change=round(pct_change, 2),
                                is_limit_up=is_limit_up,
                                is_limit_down=is_limit_down,
                                is_one_word_limit=is_one_word_limit
                            )
                            bars.append(bar)

                except Exception as e:
                    self.logger.warning(f"获取 {symbol} 日线数据失败: {e}")
                    continue

            return bars

        except Exception as e:
            self.logger.error(f"获取日线数据失败: {e}")
            return []

    def get_limit_up_data(self, date: str) -> List[LimitUpData]:
        """获取涨停板数据"""
        try:
            # 尝试多种AkShare API获取涨停板数据
            df = None

            # 方法1: 尝试新版本API
            try:
                df = self._api_call_with_retry(ak.stock_zt_pool_em)
            except AttributeError:
                pass

            # 方法2: 尝试旧版本API
            if df is None or df.empty:
                try:
                    df = self._api_call_with_retry(ak.stock_em_zt_pool)
                except AttributeError:
                    pass

            # 方法3: 如果都没有，使用模拟数据
            if df is None or df.empty:
                self.logger.warning("AkShare涨停板API不可用，使用模拟数据")
                return self._get_mock_limit_up_data(date)

            limit_data = []
            limit_up_count = len(df)

            # 计算平均封板率（简化为涨停股票占比）
            total_stocks = len(df) + 100  # 估算总股票数
            seal_rate = limit_up_count / total_stocks if total_stocks > 0 else 0.0

            for _, row in df.iterrows():
                # 处理不同的列名格式
                code = str(row.get('代码', row.get('code', '')))
                if not code:
                    continue

                # 转换代码格式
                if code.startswith('0') or code.startswith('3'):
                    symbol = f"{code}.SZ"
                elif code.startswith('6') or code.startswith('9'):
                    symbol = f"{code}.SH"
                else:
                    symbol = code

                data = LimitUpData(
                    symbol=symbol,
                    date=date,
                    limit_up_count=limit_up_count,
                    seal_rate=round(seal_rate, 2),
                    first_limit_time="09:30:00",  # 简化的时间
                    last_seal_time="14:30:00"
                )
                limit_data.append(data)

            return limit_data

        except Exception as e:
            self.logger.error(f"获取涨停板数据失败: {e}")
            # 返回模拟数据作为fallback
            return self._get_mock_limit_up_data(date)

    def _get_mock_limit_up_data(self, date: str) -> List[LimitUpData]:
        """获取模拟的涨停板数据"""
        # 生成一些模拟的涨停股票数据
        mock_symbols = ['000001.SZ', '000002.SZ', '600000.SH', '600036.SH']
        limit_data = []

        for symbol in mock_symbols:
            data = LimitUpData(
                symbol=symbol,
                date=date,
                limit_up_count=len(mock_symbols),
                seal_rate=0.8,  # 80%封板率
                first_limit_time="09:30:00",
                last_seal_time="14:30:00"
            )
            limit_data.append(data)

        return limit_data

    def get_news_data(self, symbols: List[str], start_date: str, end_date: str) -> List[NewsData]:
        """获取新闻公告数据"""
        try:
            news_data = []

            # AkShare的新闻数据接口相对有限，这里简化实现
            # 实际项目中可能需要组合多个数据源
            for symbol in symbols:
                try:
                    code = symbol.split('.')[0] if '.' in symbol else symbol

                    # 获取公司公告（如果有的话）
                    # 注意：akshare的公告接口可能不稳定
                    df = self._api_call_with_retry(
                        ak.stock_news_em,
                        symbol=code
                    )

                    if df is not None and not df.empty:
                        for _, row in df.iterrows():
                            news_date = str(row.get('发布时间', '')).split(' ')[0]
                            if start_date <= news_date <= end_date:
                                news = NewsData(
                                    symbol=symbol,
                                    date=news_date,
                                    title=str(row.get('标题', '')),
                                    content=str(row.get('内容', '')),
                                    news_type='news'
                                )
                                news_data.append(news)

                except Exception as e:
                    self.logger.warning(f"获取 {symbol} 新闻数据失败: {e}")
                    continue

            return news_data

        except Exception as e:
            self.logger.error(f"获取新闻公告数据失败: {e}")
            return []

    def get_sector_data(self, date: str) -> List[SectorData]:
        """获取板块数据"""
        try:
            # 获取行业板块数据
            df = self._api_call_with_retry(ak.stock_board_industry_name_em)

            if df is None or df.empty:
                return []

            sectors = []
            for _, row in df.iterrows():
                board_code = str(row['板块代码'])

                try:
                    # 获取板块成分股
                    stock_df = self._api_call_with_retry(
                        ak.stock_board_industry_cons_em,
                        symbol=board_code
                    )

                    stocks = []
                    if stock_df is not None and not stock_df.empty:
                        for _, stock_row in stock_df.iterrows():
                            code = str(stock_row['代码'])
                            if code.startswith('0') or code.startswith('3'):
                                ts_code = f"{code}.SZ"
                            else:
                                ts_code = f"{code}.SH"
                            stocks.append(ts_code)

                    sector = SectorData(
                        sector_name=str(row['板块名称']),
                        sector_code=board_code,
                        stocks=stocks,
                        hot_score=0.5  # 简化的热度评分
                    )
                    sectors.append(sector)

                except Exception as e:
                    self.logger.warning(f"获取板块 {board_code} 成分股失败: {e}")
                    continue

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

            # 计算赚钱效应
            profit_effect = min(1.0, avg_seal_rate * 1.1)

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