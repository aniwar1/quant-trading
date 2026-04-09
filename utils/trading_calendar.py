"""
交易日历工具模块
处理A股交易日历，包括节假日、交易时间判断等
"""

from datetime import datetime, time, timedelta
from typing import List, Optional, Set
import pandas as pd
from pathlib import Path
import pickle


class TradingCalendar:
    """A股交易日历管理器"""

    def __init__(self, cache_path: str = "data/processed/trading_calendar.pkl"):
        """
        初始化交易日历

        Args:
            cache_path: 缓存文件路径
        """
        from utils.logger import get_logger
        self.logger = get_logger("trading_calendar")

        self.cache_path = Path(cache_path)
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self._trading_days: Optional[Set[str]] = None
        self._load_or_generate_calendar()

    def _load_or_generate_calendar(self):
        """加载或生成交易日历"""
        if self.cache_path.exists():
            try:
                with open(self.cache_path, 'rb') as f:
                    self._trading_days = pickle.load(f)
                return
            except Exception:
                pass

        # 生成基础交易日历（简化为工作日，实际应该从数据源获取）
        self._generate_basic_calendar()
        self._save_cache()

    def _generate_basic_calendar(self):
        """生成基础交易日历"""
        # 扩展到2026-2027年
        start_date = datetime(2020, 1, 1)
        end_date = datetime(2027, 12, 31)

        trading_days = set()
        current_date = start_date

        # 中国法定节假日（包含2026年）
        holidays = self._get_chinese_holidays()

        while current_date <= end_date:
            # 周一到周五，且不是节假日
            date_str = current_date.strftime('%Y-%m-%d')
            if current_date.weekday() < 5 and date_str not in holidays:
                trading_days.add(date_str)

            current_date += timedelta(days=1)

        self._trading_days = trading_days
        self.logger.info(f"生成了 {len(trading_days)} 个交易日历数据")

    def _get_chinese_holidays(self) -> Set[str]:
        """获取中国法定节假日"""
        # 简化的节假日列表（实际项目中应该更完整）
        holidays = {
            # 春节
            '2020-01-24', '2020-01-25', '2020-01-26', '2020-01-27', '2020-01-28', '2020-01-29', '2020-01-30',
            '2021-02-12', '2021-02-13', '2021-02-14', '2021-02-15', '2021-02-16', '2021-02-17',
            '2022-01-31', '2022-02-01', '2022-02-02', '2022-02-03', '2022-02-04', '2022-02-05', '2022-02-06',
            '2023-01-21', '2023-01-22', '2023-01-23', '2023-01-24', '2023-01-25', '2023-01-26', '2023-01-27',
            '2024-02-10', '2024-02-11', '2024-02-12', '2024-02-13', '2024-02-14', '2024-02-15', '2024-02-16',
            '2025-01-29', '2025-01-30', '2025-01-31', '2025-02-01', '2025-02-02', '2025-02-03', '2025-02-04',
            '2026-02-17', '2026-02-18', '2026-02-19', '2026-02-20', '2026-02-21', '2026-02-22', '2026-02-23',

            # 清明节
            '2020-04-06', '2021-04-05', '2022-04-05', '2023-04-05', '2024-04-04', '2025-04-04', '2026-04-04',

            # 劳动节
            '2020-05-01', '2020-05-02', '2020-05-03', '2021-05-01', '2021-05-02', '2021-05-03',
            '2022-05-01', '2022-05-02', '2022-05-03', '2023-05-01', '2023-05-02', '2023-05-03',
            '2024-04-28', '2024-04-29', '2024-04-30', '2024-05-01', '2024-05-02', '2024-05-03',
            '2025-05-01', '2025-05-02', '2025-05-03', '2026-05-01', '2026-05-02', '2026-05-03',

            # 端午节
            '2020-06-25', '2020-06-26', '2020-06-27', '2021-06-14', '2021-06-15', '2021-06-16',
            '2022-06-03', '2022-06-04', '2022-06-05', '2023-06-22', '2023-06-23', '2023-06-24',
            '2024-06-10', '2024-06-11', '2024-06-12', '2025-05-31', '2025-06-01', '2025-06-02',
            '2026-06-17', '2026-06-18', '2026-06-19',

            # 中秋节
            '2020-10-01', '2020-10-02', '2020-10-03', '2021-09-20', '2021-09-21', '2021-09-22',
            '2022-09-10', '2022-09-11', '2022-09-12', '2023-09-29', '2023-09-30', '2024-10-01',
            '2024-09-17', '2024-09-18', '2024-09-19', '2025-10-06', '2025-10-07', '2025-10-08',
            '2026-09-17', '2026-09-18', '2026-09-19',

            # 国庆节
            '2020-10-01', '2020-10-02', '2020-10-03', '2020-10-04', '2020-10-05', '2020-10-06', '2020-10-07', '2020-10-08',
            '2021-10-01', '2021-10-02', '2021-10-03', '2021-10-04', '2021-10-05', '2021-10-06', '2021-10-07',
            '2022-10-01', '2022-10-02', '2022-10-03', '2022-10-04', '2022-10-05', '2022-10-06', '2022-10-07',
            '2023-09-29', '2023-09-30', '2023-10-01', '2023-10-02', '2023-10-03', '2023-10-04', '2023-10-05', '2023-10-06',
            '2024-10-01', '2024-10-02', '2024-10-03', '2024-10-04', '2024-10-05', '2024-10-06', '2024-10-07',
            '2025-10-01', '2025-10-02', '2025-10-03', '2025-10-04', '2025-10-05', '2025-10-06', '2025-10-07',
            '2026-10-01', '2026-10-02', '2026-10-03', '2026-10-04', '2026-10-05', '2026-10-06', '2026-10-07',
        }
        return holidays

    def _save_cache(self):
        """保存缓存"""
        try:
            with open(self.cache_path, 'wb') as f:
                pickle.dump(self._trading_days, f)
        except Exception:
            pass

    def is_trading_day(self, date: str) -> bool:
        """
        判断是否为交易日

        Args:
            date: 日期字符串 (YYYY-MM-DD)

        Returns:
            bool: 是否为交易日
        """
        return date in self._trading_days

    def get_next_trading_day(self, date: str) -> Optional[str]:
        """
        获取下一个交易日

        Args:
            date: 起始日期字符串 (YYYY-MM-DD)

        Returns:
            Optional[str]: 下一个交易日，None表示未找到
        """
        current = datetime.strptime(date, '%Y-%m-%d')
        max_days = 30  # 最多向前查找30天

        for i in range(1, max_days + 1):
            next_date = current + timedelta(days=i)
            next_date_str = next_date.strftime('%Y-%m-%d')
            if self.is_trading_day(next_date_str):
                return next_date_str

        # 如果没找到，尝试查找更远的日期（扩展搜索范围）
        for i in range(31, 90):  # 查找未来60天
            next_date = current + timedelta(days=i)
            next_date_str = next_date.strftime('%Y-%m-%d')
            if next_date.weekday() < 5:  # 至少是工作日
                return next_date_str

        return None

    def get_previous_trading_day(self, date: str) -> Optional[str]:
        """
        获取上一个交易日

        Args:
            date: 起始日期字符串 (YYYY-MM-DD)

        Returns:
            Optional[str]: 上一个交易日，None表示未找到
        """
        current = datetime.strptime(date, '%Y-%m-%d')
        max_days = 30  # 最多向后查找30天

        for i in range(1, max_days + 1):
            prev_date = current - timedelta(days=i)
            prev_date_str = prev_date.strftime('%Y-%m-%d')
            if self.is_trading_day(prev_date_str):
                return prev_date_str

        return None

    def get_trading_days_in_range(self, start_date: str, end_date: str) -> List[str]:
        """
        获取日期范围内的所有交易日

        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)

        Returns:
            List[str]: 交易日列表
        """
        start = datetime.strptime(start_date, '%Y-%m-%d')
        end = datetime.strptime(end_date, '%Y-%m-%d')

        trading_days = []
        current = start

        while current <= end:
            date_str = current.strftime('%Y-%m-%d')
            if self.is_trading_day(date_str):
                trading_days.append(date_str)
            current += timedelta(days=1)

        return trading_days

    def is_trading_time(self, dt: datetime) -> bool:
        """
        判断是否为交易时间

        Args:
            dt: 日期时间

        Returns:
            bool: 是否为交易时间
        """
        # A股交易时间：9:30-11:30, 13:00-15:00
        morning_start = time(9, 30)
        morning_end = time(11, 30)
        afternoon_start = time(13, 0)
        afternoon_end = time(15, 0)

        current_time = dt.time()

        return (
            (morning_start <= current_time <= morning_end) or
            (afternoon_start <= current_time <= afternoon_end)
        ) and self.is_trading_day(dt.strftime('%Y-%m-%d'))

    def get_market_open_time(self, date: str) -> datetime:
        """
        获取市场开盘时间

        Args:
            date: 日期字符串 (YYYY-MM-DD)

        Returns:
            datetime: 开盘时间
        """
        return datetime.strptime(f"{date} 09:30:00", '%Y-%m-%d %H:%M:%S')

    def get_market_close_time(self, date: str) -> datetime:
        """
        获取市场收盘时间

        Args:
            date: 日期字符串 (YYYY-MM-DD)

        Returns:
            datetime: 收盘时间
        """
        return datetime.strptime(f"{date} 15:00:00", '%Y-%m-%d %H:%M:%S')


# 全局交易日历实例
trading_calendar = TradingCalendar()


def is_trading_day(date: str) -> bool:
    """判断是否为交易日"""
    return trading_calendar.is_trading_day(date)


def get_next_trading_day(date: str) -> Optional[str]:
    """获取下一个交易日"""
    return trading_calendar.get_next_trading_day(date)


def get_previous_trading_day(date: str) -> Optional[str]:
    """获取上一个交易日"""
    return trading_calendar.get_previous_trading_day(date)


def is_trading_time(dt: datetime) -> bool:
    """判断是否为交易时间"""
    return trading_calendar.is_trading_time(dt)


def get_current_trading_status():
    """
    获取当前交易状态

    Returns:
        dict: 包含状态信息
            - status: 'pre_market' | 'market_open' | 'market_close' | 'after_hours'
            - is_trading_day: bool
            - next_trading_day: str or None
            - last_trading_day: str or None
            - current_time: str
    """
    now = datetime.now()
    current_time = now.time()
    today_str = now.strftime('%Y-%m-%d')

    # 检查是否为交易日
    is_trading_day = trading_calendar.is_trading_day(today_str)

    # 判断当前状态
    if not is_trading_day:
        # 非交易日
        next_day = get_next_trading_day(today_str)
        return {
            'status': 'non_trading_day',
            'is_trading_day': False,
            'next_trading_day': next_day,
            'last_trading_day': get_previous_trading_day(today_str),
            'current_time': now.strftime('%H:%M:%S')
        }

    # 交易日的不同时段
    pre_market_start = time(9, 15)  # 集合竞价开始
    market_open = time(9, 30)      # 开盘
    market_close = time(15, 0)     # 收盘

    if current_time < pre_market_start:
        # 早盘前
        return {
            'status': 'before_pre_market',
            'is_trading_day': True,
            'next_trading_day': today_str,
            'last_trading_day': get_previous_trading_day(today_str),
            'current_time': now.strftime('%H:%M:%S')
        }
    elif pre_market_start <= current_time < market_open:
        # 集合竞价时间（9:15-9:30）
        return {
            'status': 'pre_market',
            'is_trading_day': True,
            'next_trading_day': today_str,
            'last_trading_day': get_previous_trading_day(today_str),
            'current_time': now.strftime('%H:%M:%S')
        }
    elif market_open <= current_time < market_close:
        # 交易时间
        return {
            'status': 'market_open',
            'is_trading_day': True,
            'next_trading_day': get_next_trading_day(today_str),
            'last_trading_day': today_str,
            'current_time': now.strftime('%H:%M:%S')
        }
    else:
        # 收盘后
        return {
            'status': 'after_market',
            'is_trading_day': True,
            'next_trading_day': get_next_trading_day(today_str),
            'last_trading_day': today_str,
            'current_time': now.strftime('%H:%M:%S')
        }


def should_use_live_data():
    """
    判断是否应该使用实时数据

    Returns:
        bool: True表示应该获取实时集合竞价数据
    """
    status = get_current_trading_status()
    return status['status'] == 'pre_market'


def get_auto_date_range():
    """
    根据当前时间自动确定回测日期范围

    Returns:
        tuple: (start_date, end_date)
    """
    status = get_current_trading_status()

    if status['status'] == 'pre_market':
        # 集合竞价时间，返回今日作为结束日期，前一日作为开始日期
        return status['last_trading_day'], status['next_trading_day']
    elif status['status'] == 'after_market':
        # 收盘后，回测最近一个交易日
        last_day = status['last_trading_day']
        return last_day, last_day
    else:
        # 其他情况，回测最近5个交易日
        end_date = status.get('last_trading_day') or status.get('next_trading_day')
        if end_date:
            start_date = end_date
            # 向前推5个交易日
            for _ in range(4):
                prev = get_previous_trading_day(start_date)
                if prev:
                    start_date = prev
                else:
                    break
            return start_date, end_date

    # 默认情况
    today = datetime.now().strftime('%Y-%m-%d')
    return today, today