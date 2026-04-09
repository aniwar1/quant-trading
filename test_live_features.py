"""
测试实时功能
验证智能时间检测和实时数据处理
"""

import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from utils.trading_calendar import get_current_trading_status, get_auto_date_range
from core.live_data_handler import LiveDataHandler
from data_sources.mock_source import MockDataSource


def test_time_detection():
    """测试时间检测功能"""
    print("🕐 测试智能时间检测功能")
    print("=" * 50)

    # 获取当前交易状态
    status = get_current_trading_status()

    print(f"当前时间: {status['current_time']}")
    print(f"是否交易日: {status['is_trading_day']}")
    print(f"市场状态: {status['status']}")

    if status['is_trading_day']:
        print(f"上一个交易日: {status.get('last_trading_day', '未知')}")
        print(f"下一个交易日: {status.get('next_trading_day', '未知')}")

    # 获取自动日期范围
    start_date, end_date = get_auto_date_range()
    print(f"自动确定的回测日期: {start_date} -> {end_date}")

    # 给出建议
    if status['status'] == 'pre_market':
        print("💡 建议: 当前为集合竞价时间，可以获取实时数据")
    elif status['status'] == 'after_market':
        print("💡 建议: 当前为收盘后，适合回测今日数据")
    else:
        print("💡 建议: 使用自动确定的日期范围进行回测")

    print("=" * 50)
    print()


def test_live_data_handler():
    """测试实时数据处理器"""
    print("📊 测试实时数据处理器")
    print("=" * 50)

    try:
        # 创建Mock数据源和实时数据处理器
        data_source = MockDataSource()
        live_handler = LiveDataHandler(data_source)

        # 测试市场快照
        snapshot = live_handler.get_market_snapshot()
        print(f"市场快照: {snapshot}")

        # 测试集合竞价数据获取（模拟）
        print("正在获取集合竞价数据...")
        call_data = live_handler.get_call_auction_data("2024-01-01")
        print(f"获取到 {len(call_data)} 只股票的集合竞价数据")

        if call_data:
            # 显示前3只股票的数据
            for i, (symbol, data) in enumerate(list(call_data.items())[:3]):
                print(f"  {symbol}: 集合竞价价 {data.get('auction_price', 'N/A')}")

        print("✅ 实时数据处理器测试完成")

    except Exception as e:
        print(f"❌ 实时数据处理器测试失败: {e}")

    print("=" * 50)
    print()


def main():
    """主测试函数"""
    print("🚀 实时功能测试")
    print("=" * 60)

    test_time_detection()
    test_live_data_handler()

    print("✅ 所有测试完成！")
    print("=" * 60)

    print("\n💡 使用建议:")
    print("1. 运行 'python main.py market_status' 查看当前市场状态")
    print("2. 运行 'python main.py run_backtest' 体验智能时间检测")
    print("3. 在集合竞价时间 (9:15-9:30) 会自动获取实时数据")
    print("4. 在收盘后会自动回测最近交易日数据")


if __name__ == '__main__':
    main()
