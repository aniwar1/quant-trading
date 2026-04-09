"""
日志工具模块
提供统一的日志记录功能，支持控制台和文件输出
"""

import logging
import logging.handlers
from pathlib import Path
from typing import Optional


class Logger:
    """日志管理器"""

    def __init__(self, name: str = "quant_trading", level: str = "INFO"):
        """
        初始化日志管理器

        Args:
            name: 日志器名称
            level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        """
        self.name = name
        self.level = getattr(logging, level.upper(), logging.INFO)
        self.logger = None
        self._setup_logger()

    def _setup_logger(self):
        """设置日志器"""
        # 创建日志器
        self.logger = logging.getLogger(self.name)
        self.logger.setLevel(self.level)

        # 避免重复添加处理器
        if self.logger.handlers:
            return

        # 创建日志格式
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )

        # 控制台处理器
        console_handler = logging.StreamHandler()
        console_handler.setLevel(self.level)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

        # 文件处理器（按日期分割）
        log_dir = Path("logs")
        log_dir.mkdir(exist_ok=True)

        file_handler = logging.handlers.TimedRotatingFileHandler(
            filename=log_dir / "quant_trading.log",
            when="midnight",
            interval=1,
            backupCount=30,
            encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

    def get_logger(self) -> logging.Logger:
        """获取日志器实例"""
        return self.logger

    def debug(self, message: str, *args, **kwargs):
        """记录调试信息"""
        self.logger.debug(message, *args, **kwargs)

    def info(self, message: str, *args, **kwargs):
        """记录一般信息"""
        self.logger.info(message, *args, **kwargs)

    def warning(self, message: str, *args, **kwargs):
        """记录警告信息"""
        self.logger.warning(message, *args, **kwargs)

    def error(self, message: str, *args, **kwargs):
        """记录错误信息"""
        self.logger.error(message, *args, **kwargs)

    def critical(self, message: str, *args, **kwargs):
        """记录严重错误信息"""
        self.logger.critical(message, *args, **kwargs)

    def exception(self, message: str, *args, **kwargs):
        """记录异常信息"""
        self.logger.exception(message, *args, **kwargs)


# 全局日志实例
logger = Logger().get_logger()


def get_logger(name: str = "quant_trading") -> logging.Logger:
    """
    获取日志器

    Args:
        name: 日志器名称

    Returns:
        logging.Logger: 日志器实例
    """
    return logging.getLogger(name)


def setup_logger(name: str = "quant_trading", level: str = "INFO") -> logging.Logger:
    """
    设置并获取日志器

    Args:
        name: 日志器名称
        level: 日志级别

    Returns:
        logging.Logger: 日志器实例
    """
    logger_instance = Logger(name, level)
    return logger_instance.get_logger()