#!/usr/bin/env python3
"""
测试交易日历功能
"""

import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from utils.trading_calendar import trading_calendar, get_current_trading_status
from datetime import datetime

def test_trading_days():
    """测试交易日判断"""
    print("🗓️ 测试交易日历功能")
    print("=" * 50)

    # 测试一些关键日期
    test_dates = [
        "2026-01-04",  # 星期六 - 非交易日
        "2026-01-06",  # 星期一 - 交易日
        "2026-01-07",  # 星期二 - 交易日
        "2026-02-17",  # 春节 - 非交易日
        "2026-02-18",  # 春节 - 非交易日
        "2026-02-24",  # 春节后第一个交易日
    ]

    for date in test_dates:
        is_trading = trading_calendar.is_trading_day(date)
        weekday = datetime.strptime(date, '%Y-%m-%d').strftime('%A')
        status = "✅ 交易日" if is_trading else "❌ 非交易日"
        print("30")

    print()

def test_current_status():
    """测试当前状态"""
    print("📊 测试当前市场状态")
    print("=" * 50)

    status = get_current_trading_status()

    print(f"当前时间: {status['current_time']}")
    print(f"是否交易日: {status['is_trading_day']}")
    print(f"市场状态: {status['status']}")

    if status['is_trading_day']:
        print(f"上一个交易日: {status.get('last_trading_day', 'N/A')}")
        print(f"下一个交易日: {status.get('next_trading_day', 'N/A')}")
    else:
        print(f"下一个交易日: {status.get('next_trading_day', 'N/A')}")

    print("=" * 50)

def main():
    """主测试函数"""
    test_trading_days()
    test_current_status()

if __name__ == '__main__':
    main()
