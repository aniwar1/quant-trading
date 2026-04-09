"""
数据源管理器
提供多数据源智能切换、负载均衡、故障转移等高级功能
"""

from typing import Dict, List, Optional, Any, Callable
from datetime import datetime, timedelta
import time
import threading
from dataclasses import dataclass

from data_sources.mock_source import MockDataSource
from data_sources.tushare_source import TushareDataSource
from data_sources.akshare_source import AkShareDataSource
from data_sources.baostock_source import BaostockDataSource
from core.context import context
from utils.logger import get_logger


@dataclass
class DataSourceInfo:
    """数据源信息"""
    name: str
    priority: int  # 优先级，数字越大优先级越高
    available: bool = True
    last_error: Optional[str] = None
    error_count: int = 0
    success_count: int = 0
    avg_response_time: float = 0.0


class DataSourceManager:
    """数据源管理器"""

    def __init__(self):
        self.logger = get_logger("data_source_manager")

        # 数据源配置
        self.data_sources = {}
        self.current_source = None

        # 监控配置
        self.health_check_interval = 300  # 5分钟检查一次
        self.max_error_count = 5  # 最大错误次数
        self.error_reset_time = 3600  # 1小时后重置错误计数

        # 初始化数据源
        self._init_data_sources()

        # 启动健康检查（非阻塞）
        # self._start_health_check()  # 暂时禁用自动健康检查，避免阻塞

    def _init_data_sources(self):
        """初始化所有数据源"""
        try:
            # 按优先级排序
            source_configs = [
                ("tushare", TushareDataSource, 100),    # 最高优先级
                ("baostock", BaostockDataSource, 90),  # 免费且稳定
                ("akshare", AkShareDataSource, 80),    # 开源数据源
                ("mock", MockDataSource, 10),          # 测试用
            ]

            for name, source_class, priority in source_configs:
                try:
                    # 对于需要网络连接的数据源，先标记为可用，延迟实际连接测试
                    if name in ["tushare", "baostock", "akshare"]:
                        # 网络数据源，标记为可用但不立即测试
                        self.data_sources[name] = DataSourceInfo(
                            name=name,
                            priority=priority,
                            available=True  # 先假设可用，实际使用时再测试
                        )
                        self.logger.info(f"数据源 {name} 已注册（延迟连接测试）")
                    else:
                        # Mock数据源，直接可用
                        self.data_sources[name] = DataSourceInfo(
                            name=name,
                            priority=priority,
                            available=True
                        )
                        self.logger.info(f"数据源 {name} 初始化成功")

                except Exception as e:
                    self.logger.warning(f"数据源 {name} 初始化失败: {e}")
                    self.data_sources[name] = DataSourceInfo(
                        name=name,
                        priority=priority,
                        available=False,
                        last_error=str(e)
                    )

            # 设置默认数据源（总是从Mock开始，确保至少有一个可用的）
            self.current_source = "mock"
            self.logger.info("数据源管理器初始化完成，默认使用Mock数据源")

        except Exception as e:
            self.logger.error(f"初始化数据源失败: {e}")
            # 确保至少有Mock数据源可用
            self.data_sources["mock"] = DataSourceInfo(
                name="mock",
                priority=10,
                available=True
            )
            self.current_source = "mock"

    def _create_default_config(self):
        """创建默认配置"""
        class DefaultConfig:
            def __init__(self):
                self.api_token = ""
                self.cache_path = "data/raw"
                self.db_path = "data/processed/trading.db"
                self.csv_cache = True
                self.timeout = 30
                self.retry = 3
                self.interval = 0.5

        return DefaultConfig()

    def _select_best_data_source(self):
        """选择最佳数据源"""
        available_sources = [
            (name, info) for name, info in self.data_sources.items()
            if info.available and info.error_count < self.max_error_count
        ]

        if not available_sources:
            self.logger.warning("没有可用的数据源，使用Mock数据源")
            self.current_source = "mock"
            return

        # 按优先级排序
        available_sources.sort(key=lambda x: x[1].priority, reverse=True)
        best_source = available_sources[0][0]

        if self.current_source != best_source:
            self.logger.info(f"切换数据源: {self.current_source} -> {best_source}")
            self.current_source = best_source

    def _start_health_check(self):
        """启动健康检查"""
        def health_check_loop():
            while True:
                try:
                    self._perform_health_check()
                    time.sleep(self.health_check_interval)
                except Exception as e:
                    self.logger.error(f"健康检查异常: {e}")
                    time.sleep(60)  # 出错后等待1分钟再试

        thread = threading.Thread(target=health_check_loop, daemon=True)
        thread.start()
        self.logger.info("数据源健康检查已启动")

    def _perform_health_check(self):
        """执行健康检查"""
        self.logger.debug("执行数据源健康检查")

        for name, info in self.data_sources.items():
            if name == "mock":  # Mock数据源总是可用的
                continue

            try:
                # 简单的健康检查：获取少量股票数据
                start_time = time.time()

                if name == "baostock":
                    source = BaostockDataSource(self._create_default_config())
                    stocks = source.get_stock_basic()[:5]  # 只获取前5只股票
                elif name == "tushare":
                    source = TushareDataSource(context.data_config)
                    stocks = source.get_stock_basic()[:5]
                elif name == "akshare":
                    source = AkShareDataSource(self._create_default_config())
                    stocks = source.get_stock_basic()[:5]

                response_time = time.time() - start_time

                if stocks:
                    info.available = True
                    info.success_count += 1
                    info.avg_response_time = (info.avg_response_time + response_time) / 2
                    info.last_error = None

                    # 重置错误计数（如果成功）
                    if info.error_count > 0:
                        info.error_count = max(0, info.error_count - 1)

                    self.logger.debug(f"数据源 {name} 健康检查通过 ({response_time:.2f}s)")
                else:
                    raise Exception("无数据返回")

            except Exception as e:
                info.available = False
                info.error_count += 1
                info.last_error = str(e)
                self.logger.warning(f"数据源 {name} 健康检查失败: {e}")

                # 如果错误次数过多，降低优先级
                if info.error_count >= self.max_error_count:
                    info.priority = max(1, info.priority // 2)

        # 重新选择最佳数据源
        self._select_best_data_source()

    def get_current_source(self):
        """获取当前数据源"""
        if not self.current_source:
            return None

        # 创建数据源实例
        try:
            if self.current_source == "mock":
                return MockDataSource()
            elif self.current_source == "tushare":
                source = TushareDataSource(context.data_config)
                # 立即测试连接
                self._test_data_source_connection(source, "tushare")
                return source
            elif self.current_source == "akshare":
                source = AkShareDataSource(self._create_default_config())
                # 立即测试连接
                self._test_data_source_connection(source, "akshare")
                return source
            elif self.current_source == "baostock":
                source = BaostockDataSource(self._create_default_config())
                # 立即测试连接
                self._test_data_source_connection(source, "baostock")
                return source
        except Exception as e:
            self.logger.error(f"创建或测试数据源 {self.current_source} 失败: {e}")
            # 标记数据源不可用
            if self.current_source in self.data_sources:
                info = self.data_sources[self.current_source]
                info.available = False
                info.error_count += 1
                info.last_error = str(e)

            # 尝试切换到备用数据源
            self._select_backup_source()
            if self.current_source != "mock":  # 避免无限递归
                return self.get_current_source()

        return None

    def _test_data_source_connection(self, source, source_name):
        """测试数据源连接"""
        try:
            # 简单的连接测试：获取少量股票数据
            stocks = source.get_stock_basic()[:1]  # 只获取1只股票测试
            if not stocks:
                raise Exception("无法获取股票基本信息")
            self.logger.debug(f"数据源 {source_name} 连接测试成功")
        except Exception as e:
            raise Exception(f"连接测试失败: {e}")

    def _select_backup_source(self):
        """选择备用数据源"""
        available_sources = [
            name for name, info in self.data_sources.items()
            if info.available and info.error_count < self.max_error_count and name != self.current_source
        ]

        if available_sources:
            # 选择优先级最高的可用数据源
            available_sources.sort(key=lambda x: self.data_sources[x].priority, reverse=True)
            self.current_source = available_sources[0]
            self.logger.info(f"切换到备用数据源: {self.current_source}")

    def force_switch_source(self, source_name: str):
        """
        强制切换数据源

        Args:
            source_name: 数据源名称
        """
        if source_name in self.data_sources:
            self.current_source = source_name
            self.logger.info(f"强制切换到数据源: {source_name}")
        else:
            raise ValueError(f"未知的数据源: {source_name}")

    def get_source_status(self) -> Dict[str, Any]:
        """
        获取数据源状态

        Returns:
            Dict[str, Any]: 数据源状态信息
        """
        status = {
            "current_source": self.current_source,
            "sources": {}
        }

        for name, info in self.data_sources.items():
            status["sources"][name] = {
                "available": info.available,
                "priority": info.priority,
                "error_count": info.error_count,
                "success_count": info.success_count,
                "avg_response_time": round(info.avg_response_time, 3),
                "last_error": info.last_error
            }

        return status

    def add_fallback_mechanism(self, operation: str, *args, **kwargs):
        """
        添加故障转移机制

        Args:
            operation: 操作名称
            *args: 位置参数
            **kwargs: 关键字参数

        Returns:
            操作结果
        """
        errors = []

        # 尝试所有可用数据源
        available_sources = [
            name for name, info in self.data_sources.items()
            if info.available and info.error_count < self.max_error_count
        ]

        # 按优先级排序
        available_sources.sort(key=lambda x: self.data_sources[x].priority, reverse=True)

        for source_name in available_sources:
            try:
                source = self.get_current_source()
                if not source:
                    continue

                # 临时切换数据源
                original_source = self.current_source
                self.current_source = source_name

                # 执行操作
                method = getattr(source, operation)
                result = method(*args, **kwargs)

                # 恢复原数据源
                self.current_source = original_source

                # 更新成功统计
                self.data_sources[source_name].success_count += 1

                return result

            except Exception as e:
                error_msg = f"数据源 {source_name} 执行 {operation} 失败: {e}"
                errors.append(error_msg)
                self.logger.warning(error_msg)

                # 更新错误统计
                self.data_sources[source_name].error_count += 1

        # 所有数据源都失败了
        final_error = f"所有数据源执行 {operation} 都失败了: {'; '.join(errors)}"
        self.logger.error(final_error)
        raise Exception(final_error)


# 全局数据源管理器实例
data_source_manager = DataSourceManager()
