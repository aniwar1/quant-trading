"""
事件驱动系统
定义各类交易事件，用于回测引擎的事件驱动机制
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Dict, Optional
from enum import Enum


class EventType(Enum):
    """事件类型枚举"""
    MARKET_OPEN = "market_open"           # 市场开盘
    MARKET_CLOSE = "market_close"         # 市场收盘
    BAR = "bar"                          # K线数据更新
    ORDER = "order"                      # 订单事件
    FILL = "fill"                        # 成交事件
    SIGNAL = "signal"                    # 交易信号
    TIMER = "timer"                      # 定时器事件
    CUSTOM = "custom"                    # 自定义事件


@dataclass
class Event:
    """基础事件类"""
    event_type: EventType
    timestamp: datetime
    data: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if self.data is None:
            self.data = {}


@dataclass
class MarketOpenEvent(Event):
    """市场开盘事件"""
    def __init__(self, timestamp: datetime, date: str):
        super().__init__(
            event_type=EventType.MARKET_OPEN,
            timestamp=timestamp,
            data={"date": date}
        )


@dataclass
class MarketCloseEvent(Event):
    """市场收盘事件"""
    def __init__(self, timestamp: datetime, date: str):
        super().__init__(
            event_type=EventType.MARKET_CLOSE,
            timestamp=timestamp,
            data={"date": date}
        )


@dataclass
class BarEvent(Event):
    """K线数据事件"""
    def __init__(self, timestamp: datetime, symbol: str, bar_data: Dict[str, Any]):
        super().__init__(
            event_type=EventType.BAR,
            timestamp=timestamp,
            data={
                "symbol": symbol,
                "bar_data": bar_data
            }
        )


@dataclass
class OrderEvent(Event):
    """订单事件"""
    def __init__(self, timestamp: datetime, order_id: str, symbol: str,
                 order_type: str, quantity: int, price: Optional[float] = None):
        super().__init__(
            event_type=EventType.ORDER,
            timestamp=timestamp,
            data={
                "order_id": order_id,
                "symbol": symbol,
                "order_type": order_type,
                "quantity": quantity,
                "price": price
            }
        )


@dataclass
class FillEvent(Event):
    """成交事件"""
    def __init__(self, timestamp: datetime, order_id: str, symbol: str,
                 quantity: int, price: float, commission: float = 0.0):
        super().__init__(
            event_type=EventType.FILL,
            timestamp=timestamp,
            data={
                "order_id": order_id,
                "symbol": symbol,
                "quantity": quantity,
                "price": price,
                "commission": commission
            }
        )


@dataclass
class SignalEvent(Event):
    """交易信号事件"""
    def __init__(self, timestamp: datetime, symbol: str, signal_type: str,
                 strength: float = 1.0, data: Optional[Dict[str, Any]] = None):
        event_data = {
            "symbol": symbol,
            "signal_type": signal_type,
            "strength": strength
        }
        if data:
            event_data.update(data)

        super().__init__(
            event_type=EventType.SIGNAL,
            timestamp=timestamp,
            data=event_data
        )


@dataclass
class TimerEvent(Event):
    """定时器事件"""
    def __init__(self, timestamp: datetime, timer_id: str, interval: int):
        super().__init__(
            event_type=EventType.TIMER,
            timestamp=timestamp,
            data={
                "timer_id": timer_id,
                "interval": interval
            }
        )


class EventHandler(ABC):
    """事件处理器抽象基类"""

    @abstractmethod
    def handle_event(self, event: Event) -> None:
        """
        处理事件

        Args:
            event: 待处理的事件
        """
        pass

    def can_handle(self, event: Event) -> bool:
        """
        判断是否能处理该事件

        Args:
            event: 事件对象

        Returns:
            bool: 是否能处理
        """
        return True


class EventQueue:
    """事件队列"""

    def __init__(self):
        self._queue = []
        self._handlers: Dict[EventType, list] = {}

    def put(self, event: Event) -> None:
        """
        添加事件到队列

        Args:
            event: 事件对象
        """
        self._queue.append(event)
        # 按时间戳排序
        self._queue.sort(key=lambda x: x.timestamp)

    def get(self) -> Optional[Event]:
        """
        从队列获取最早的事件

        Returns:
            Optional[Event]: 最早的事件，如果队列为空则返回None
        """
        if self._queue:
            return self._queue.pop(0)
        return None

    def is_empty(self) -> bool:
        """
        检查队列是否为空

        Returns:
            bool: 队列是否为空
        """
        return len(self._queue) == 0

    def size(self) -> int:
        """
        获取队列大小

        Returns:
            int: 队列中的事件数量
        """
        return len(self._queue)

    def clear(self) -> None:
        """清空队列"""
        self._queue.clear()

    def register_handler(self, event_type: EventType, handler: EventHandler) -> None:
        """
        注册事件处理器

        Args:
            event_type: 事件类型
            handler: 事件处理器
        """
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    def unregister_handler(self, event_type: EventType, handler: EventHandler) -> None:
        """
        注销事件处理器

        Args:
            event_type: 事件类型
            handler: 事件处理器
        """
        if event_type in self._handlers:
            self._handlers[event_type].remove(handler)

    def dispatch_event(self, event: Event) -> None:
        """
        分发事件给对应的处理器

        Args:
            event: 事件对象
        """
        if event.event_type in self._handlers:
            for handler in self._handlers[event.event_type]:
                if handler.can_handle(event):
                    try:
                        handler.handle_event(event)
                    except Exception as e:
                        # 记录错误但不中断处理
                        print(f"Error handling event {event.event_type}: {e}")


class EventEngine:
    """事件引擎"""

    def __init__(self):
        self.event_queue = EventQueue()
        self.running = False

    def start(self) -> None:
        """启动事件引擎"""
        self.running = True
        print("Event engine started")

    def stop(self) -> None:
        """停止事件引擎"""
        self.running = False
        self.event_queue.clear()
        print("Event engine stopped")

    def put_event(self, event: Event) -> None:
        """
        添加事件

        Args:
            event: 事件对象
        """
        self.event_queue.put(event)

    def register_handler(self, event_type: EventType, handler: EventHandler) -> None:
        """
        注册事件处理器

        Args:
            event_type: 事件类型
            handler: 事件处理器
        """
        self.event_queue.register_handler(event_type, handler)

    def unregister_handler(self, event_type: EventType, handler: EventHandler) -> None:
        """
        注销事件处理器

        Args:
            event_type: 事件类型
            handler: 事件处理器
        """
        self.event_queue.unregister_handler(event_type, handler)

    def run_once(self) -> None:
        """运行一次事件循环"""
        event = self.event_queue.get()
        if event:
            self.event_queue.dispatch_event(event)

    def run(self) -> None:
        """运行事件循环"""
        while self.running and not self.event_queue.is_empty():
            self.run_once()