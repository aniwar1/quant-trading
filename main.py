"""
A股短线连板策略量化系统主入口
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from core.context import context
from data_sources.data_source_manager import data_source_manager
from data_sources.mock_source import MockDataSource
from data_sources.tushare_source import TushareDataSource
from data_sources.akshare_source import AkShareDataSource
from data_sources.baostock_source import BaostockDataSource
from strategies.limit_up_breakout import LimitUpBreakoutStrategy
from backtest.backtester import Backtester
from backtest.metrics import BacktestMetrics
from utils.logger import get_logger


def setup_data_source(data_source_type: str):
    """
    设置数据源

    Args:
        data_source_type: 数据源类型 ('mock', 'tushare', 'akshare', 'baostock', 'auto')
    """
    logger = get_logger("main")

    try:
        if data_source_type == 'auto':
            # 自动选择最佳数据源
            data_source_manager._select_best_data_source()
            data_source = data_source_manager.get_current_source()
            if data_source:
                logger.info(f"自动选择数据源: {data_source_manager.current_source}")
            else:
                logger.warning("无可用数据源，使用Mock数据源")
                data_source = MockDataSource()
        elif data_source_type in ['mock', 'tushare', 'akshare', 'baostock']:
            # 直接创建指定数据源，跳过管理器的复杂逻辑
            if data_source_type == 'mock':
                data_source = MockDataSource()
                logger.info("使用Mock数据源（测试用）")
            elif data_source_type == 'tushare':
                data_source = TushareDataSource(context.data_config)
                logger.info("使用Tushare数据源（需要Token）")
            elif data_source_type == 'akshare':
                data_source = AkShareDataSource(context.data_config)
                logger.info("使用AkShare数据源（开源免费）")
            elif data_source_type == 'baostock':
                data_source = BaostockDataSource(context.data_config)
                logger.info("使用Baostock数据源（完全免费）")

            # 测试数据源连接
            try:
                test_stocks = data_source.get_stock_basic()[:1]
                if test_stocks:
                    logger.info(f"数据源 {data_source_type} 连接测试成功")
                else:
                    logger.warning(f"数据源 {data_source_type} 返回空数据")
            except Exception as e:
                logger.warning(f"数据源 {data_source_type} 连接测试失败: {e}")
                if data_source_type != 'mock':
                    logger.info("建议使用Mock数据源进行测试")
        else:
            available_sources = ['auto', 'mock', 'tushare', 'akshare', 'baostock']
            raise ValueError(f"不支持的数据源类型: {data_source_type}。可用选项: {available_sources}")

        if data_source:
            context.set_data_source(data_source)
            return data_source
        else:
            raise RuntimeError("无法初始化数据源")

    except Exception as e:
        logger.error(f"设置数据源失败: {e}")
        # 回退到Mock数据源
        logger.info("回退到Mock数据源")
        data_source = MockDataSource()
        context.set_data_source(data_source)
        return data_source


def run_backtest(args):
    """
    运行回测

    Args:
        args: 命令行参数
    """
    logger = get_logger("main")

    try:
        logger.info("开始初始化回测环境...")

        # 智能时间检测
        if args.auto_time or (args.start_date is None and args.end_date is None):
            from utils.trading_calendar import get_current_trading_status, get_auto_date_range

            status = get_current_trading_status()
            logger.info(f"当前交易状态: {status['status']}")
            logger.info(f"当前时间: {status['current_time']}")
            logger.info(f"是否交易日: {status['is_trading_day']}")

            if args.start_date is None or args.end_date is None:
                auto_start, auto_end = get_auto_date_range()
                if args.start_date is None:
                    args.start_date = auto_start
                if args.end_date is None:
                    args.end_date = auto_end

                logger.info(f"自动确定回测日期范围: {args.start_date} -> {args.end_date}")

                if status['status'] == 'pre_market':
                    logger.info("⚡ 当前为集合竞价时间，将获取实时集合竞价数据")
                elif status['status'] == 'after_market':
                    logger.info("📊 当前为收盘后，将回测最近交易日数据")
                else:
                    logger.info("🔄 使用自动确定的日期范围")
        else:
            logger.info(f"使用指定日期范围: {args.start_date} -> {args.end_date}")

        # 设置数据源
        data_source = setup_data_source(args.data_source)

        # 检查是否需要实时数据
        from utils.trading_calendar import get_current_trading_status
        from core.live_data_handler import LiveDataHandler

        trading_status = get_current_trading_status()

        if trading_status['status'] == 'pre_market':
            logger.info("⚡ 检测到集合竞价时间，初始化实时数据处理器...")
            live_handler = LiveDataHandler(data_source)

            # 获取集合竞价数据
            call_auction_data = live_handler.get_call_auction_data(trading_status['next_trading_day'])
            if call_auction_data:
                logger.info(f"✅ 成功获取 {len(call_auction_data)} 只股票的集合竞价数据")
                # 这里可以进一步处理集合竞价数据，比如更新策略参数
            else:
                logger.warning("⚠️ 未获取到集合竞价数据，将使用历史数据进行回测")

        # 创建策略
        strategy = LimitUpBreakoutStrategy(data_source)
        logger.info("策略初始化完成")

        # 创建回测引擎
        backtester = Backtester(
            strategy=strategy,
            data_source=data_source,
            start_date=args.start_date,
            end_date=args.end_date
        )
        logger.info("回测引擎初始化完成")

        # 运行回测
        logger.info("开始运行回测...")
        start_time = datetime.now()

        metrics = backtester.run_backtest()

        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()

        # 输出结果
        print("\n" + "="*60)
        print("回测完成！")
        print(f"回测时间: {args.start_date} -> {args.end_date}")
        print(f"运行耗时: {duration:.2f}秒")
        print("="*60)

        # 格式化输出绩效指标
        metrics_report = BacktestMetrics.format_metrics(metrics)
        print(metrics_report)

        # 保存交易记录
        if args.output:
            save_results(metrics, args.output)
            logger.info(f"结果已保存到: {args.output}")

    except Exception as e:
        logger.error(f"回测执行失败: {e}")
        sys.exit(1)


def save_results(metrics: dict, output_path: str):
    """
    保存回测结果

    Args:
        metrics: 绩效指标
        output_path: 输出路径
    """
    import json

    try:
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        # 转换numpy类型为Python原生类型
        def convert_numpy_types(obj):
            if isinstance(obj, dict):
                return {k: convert_numpy_types(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_numpy_types(item) for item in obj]
            elif hasattr(obj, 'item'):  # numpy类型
                return obj.item()
            else:
                return obj

        metrics_json = convert_numpy_types(metrics)

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(metrics_json, f, indent=2, ensure_ascii=False)

    except Exception as e:
        print(f"保存结果失败: {e}")


def show_config(args):
    """显示配置信息"""
    print("策略配置:")
    print(f"  市场情绪阈值: {context.strategy_config.market_sentiment_threshold}")
    print(f"  连板天数: {context.strategy_config.consecutive_days}")
    print(f"  初始资金: {context.strategy_config.initial_capital}")
    print(f"  交易费用: {context.strategy_config.transaction_fee}")
    print()

    print("数据源配置:")
    if context.data_config:
        print(f"  API Token: {'已配置' if context.data_config.api_token else '未配置'}")
        print(f"  缓存路径: {context.data_config.cache_path}")
    else:
        print("  数据源配置未加载")


def show_market_status(args):
    """显示当前市场状态"""
    from utils.trading_calendar import get_current_trading_status
    from core.live_data_handler import LiveDataHandler

    try:
        # 获取市场状态
        status = get_current_trading_status()

        print("=" * 50)
        print("📊 当前市场状态")
        print("=" * 50)

        print(f"当前时间: {status['current_time']}")
        print(f"是否交易日: {'是' if status['is_trading_day'] else '否'}")

        if not status['is_trading_day']:
            print(f"下一个交易日: {status.get('next_trading_day', '未知')}")
            print("状态: 非交易日")
            return

        # 交易日状态
        status_desc = {
            'before_pre_market': '🌅 早盘前',
            'pre_market': '⚡ 集合竞价时间 (9:15-9:30)',
            'market_open': '📈 交易时间 (9:30-15:00)',
            'after_market': '📉 收盘后',
            'non_trading_day': '🏖️ 非交易日（周末或节假日）'
        }

        current_status = status['status']
        print(f"状态: {status_desc.get(current_status, current_status)}")

        # 给出更详细的解释和建议
        if current_status == 'non_trading_day':
            print("💡 今日是非交易日，A股市场休市")
            next_day = status.get('next_trading_day')
            if next_day:
                print(f"📅 下一个交易日: {next_day}")
            print("   建议: 回测历史数据或等待下一个交易日")
        elif current_status == 'pre_market':
            print("💡 当前为集合竞价时间，可以获取实时集合竞价数据")
            print("   运行: python main.py run_backtest")
        elif current_status == 'after_market':
            last_day = status.get('last_trading_day')
            if last_day:
                print(f"💡 市场已收盘，建议回测今日数据 ({last_day})")
            else:
                print("💡 市场已收盘，建议回测历史数据")
            print("   运行: python main.py run_backtest")
        elif current_status == 'market_open':
            print("💡 市场已开盘，建议回测历史数据")
            print("   运行: python main.py run_backtest --start-date 2024-01-01 --end-date 2024-12-31")
        else:
            print("💡 建议使用自动回测功能")
            print("   运行: python main.py run_backtest")

        print(f"上一个交易日: {status.get('last_trading_day', '未知')}")
        print(f"下一个交易日: {status.get('next_trading_day', '未知')}")

        print("=" * 50)

        # 如果是集合竞价时间，尝试获取实时数据状态
        if current_status == 'pre_market':
            try:
                data_source = setup_data_source('auto')
                live_handler = LiveDataHandler(data_source)
                market_snapshot = live_handler.get_market_snapshot()

                if market_snapshot.get('status') == 'pre_market':
                    print("🔴 实时数据: 可以获取集合竞价信息")
                else:
                    print("🟡 实时数据: 暂无集合竞价数据")

            except Exception as e:
                print(f"🟠 实时数据检查失败: {e}")

    except Exception as e:
        print(f"获取市场状态失败: {e}")


def create_parser():
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        description='A股短线连板策略量化系统',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  python main.py run_backtest --start-date 2023-01-01 --end-date 2023-12-31
  python main.py run_backtest --data-source mock --output results.json
  python main.py show_config
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # 回测命令
    backtest_parser = subparsers.add_parser('run_backtest', help='运行回测')
    backtest_parser.add_argument(
        '--data-source', choices=['auto', 'mock', 'tushare', 'akshare', 'baostock'],
        default='auto', help='数据源类型 (默认: auto自动选择)'
    )
    backtest_parser.add_argument(
        '--start-date', default=None,
        help='回测开始日期 (默认: 自动检测当前时间)'
    )
    backtest_parser.add_argument(
        '--end-date', default=None,
        help='回测结束日期 (默认: 自动检测当前时间)'
    )
    backtest_parser.add_argument(
        '--auto-time', action='store_true',
        help='启用智能时间检测 (默认: 启用)'
    )
    backtest_parser.add_argument(
        '--output', help='结果输出文件路径'
    )

    # 配置显示命令
    config_parser = subparsers.add_parser('show_config', help='显示配置信息')

    # 市场状态命令
    status_parser = subparsers.add_parser('market_status', help='显示当前市场状态')

    return parser


def main():
    """主函数"""
    parser = create_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # 初始化上下文
    context.set_backtest_mode(True)

    if args.command == 'run_backtest':
        run_backtest(args)
    elif args.command == 'show_config':
        show_config(args)
    elif args.command == 'market_status':
        show_market_status(args)
    else:
        parser.print_help()


if __name__ == '__main__':
    main()