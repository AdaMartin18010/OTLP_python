"""
Span构建器 - 简化Span创建的工具类

这个模块提供了一个流畅的API来构建和配置Span,使得创建复杂的追踪更加简单。

Author: OTLP Python实现团队
Date: 2025-10-10
Python Version: 3.11+
"""

from typing import Optional, Dict, Any, List, Union
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from opentelemetry import trace
from opentelemetry.trace import SpanKind, StatusCode, Status
from opentelemetry.semconv.trace import SpanAttributes


class SpanType(str, Enum):
    """常见的Span类型"""
    
    HTTP_CLIENT = "http.client"
    HTTP_SERVER = "http.server"
    DATABASE = "database"
    CACHE = "cache"
    MESSAGING_PRODUCER = "messaging.producer"
    MESSAGING_CONSUMER = "messaging.consumer"
    RPC_CLIENT = "rpc.client"
    RPC_SERVER = "rpc.server"
    INTERNAL = "internal"


@dataclass
class SpanConfig:
    """Span配置"""
    
    name: str
    kind: SpanKind = SpanKind.INTERNAL
    attributes: Dict[str, Any] = field(default_factory=dict)
    events: List[Dict[str, Any]] = field(default_factory=list)
    links: List[Any] = field(default_factory=list)
    start_time: Optional[int] = None
    end_time: Optional[int] = None


class SpanBuilder:
    """
    Span构建器
    
    提供流畅的API来创建和配置Span。
    
    Example:
        >>> builder = SpanBuilder("my-operation")
        >>> builder.with_kind(SpanKind.CLIENT)
        >>> builder.with_attribute("user.id", "123")
        >>> builder.with_http_client("GET", "https://api.example.com")
        >>> span = builder.start()
    """
    
    def __init__(self, name: str, tracer: Optional[trace.Tracer] = None):
        """
        初始化Span构建器
        
        Args:
            name: Span名称
            tracer: OpenTelemetry tracer (如果为None,将使用全局tracer)
        """
        self._name = name
        self._tracer = tracer or trace.get_tracer(__name__)
        self._kind = SpanKind.INTERNAL
        self._attributes: Dict[str, Any] = {}
        self._events: List[tuple] = []
        self._links: List[Any] = []
        self._status: Optional[Status] = None
        self._parent_span = None
    
    def with_kind(self, kind: SpanKind) -> "SpanBuilder":
        """设置Span类型"""
        self._kind = kind
        return self
    
    def with_attribute(self, key: str, value: Any) -> "SpanBuilder":
        """添加单个属性"""
        self._attributes[key] = value
        return self
    
    def with_attributes(self, attributes: Dict[str, Any]) -> "SpanBuilder":
        """批量添加属性"""
        self._attributes.update(attributes)
        return self
    
    def with_event(
        self, 
        name: str, 
        attributes: Optional[Dict[str, Any]] = None,
        timestamp: Optional[int] = None
    ) -> "SpanBuilder":
        """添加事件"""
        self._events.append((name, attributes or {}, timestamp))
        return self
    
    def with_status(self, status: Status) -> "SpanBuilder":
        """设置状态"""
        self._status = status
        return self
    
    def with_error_status(self, message: str) -> "SpanBuilder":
        """设置错误状态"""
        self._status = Status(StatusCode.ERROR, message)
        return self
    
    def with_ok_status(self) -> "SpanBuilder":
        """设置成功状态"""
        self._status = Status(StatusCode.OK)
        return self
    
    def with_parent(self, parent_span) -> "SpanBuilder":
        """设置父Span"""
        self._parent_span = parent_span
        return self
    
    # === HTTP相关的便捷方法 ===
    
    def with_http_client(
        self,
        method: str,
        url: str,
        status_code: Optional[int] = None,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置HTTP客户端Span
        
        Args:
            method: HTTP方法 (GET, POST等)
            url: 完整URL
            status_code: HTTP状态码
            **kwargs: 其他属性 (user_agent, request_size等)
        """
        self._kind = SpanKind.CLIENT
        self._attributes[SpanAttributes.HTTP_METHOD] = method
        self._attributes[SpanAttributes.HTTP_URL] = url
        
        if status_code:
            self._attributes[SpanAttributes.HTTP_STATUS_CODE] = status_code
            
        # 从kwargs中提取其他属性
        if "user_agent" in kwargs:
            self._attributes[SpanAttributes.HTTP_USER_AGENT] = kwargs["user_agent"]
        if "request_size" in kwargs:
            self._attributes["http.request_content_length"] = kwargs["request_size"]
        if "response_size" in kwargs:
            self._attributes["http.response_content_length"] = kwargs["response_size"]
            
        return self
    
    def with_http_server(
        self,
        method: str,
        target: str,
        route: Optional[str] = None,
        status_code: Optional[int] = None,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置HTTP服务器Span
        
        Args:
            method: HTTP方法
            target: 请求路径
            route: 路由模板 (例如: /users/{id})
            status_code: HTTP状态码
            **kwargs: 其他属性
        """
        self._kind = SpanKind.SERVER
        self._attributes[SpanAttributes.HTTP_METHOD] = method
        self._attributes[SpanAttributes.HTTP_TARGET] = target
        
        if route:
            self._attributes[SpanAttributes.HTTP_ROUTE] = route
        if status_code:
            self._attributes[SpanAttributes.HTTP_STATUS_CODE] = status_code
            
        return self
    
    # === 数据库相关的便捷方法 ===
    
    def with_database(
        self,
        system: str,
        name: str,
        statement: str,
        operation: Optional[str] = None,
        table: Optional[str] = None,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置数据库Span
        
        Args:
            system: 数据库系统 (postgresql, mysql等)
            name: 数据库名称
            statement: SQL语句
            operation: 操作类型 (SELECT, INSERT等)
            table: 表名
            **kwargs: 其他属性
        """
        self._kind = SpanKind.CLIENT
        self._attributes[SpanAttributes.DB_SYSTEM] = system
        self._attributes[SpanAttributes.DB_NAME] = name
        self._attributes[SpanAttributes.DB_STATEMENT] = statement
        
        if operation:
            self._attributes[SpanAttributes.DB_OPERATION] = operation
        if table:
            self._attributes[SpanAttributes.DB_SQL_TABLE] = table
            
        # 从kwargs中提取其他属性
        if "rows_affected" in kwargs:
            self._attributes["db.rows_affected"] = kwargs["rows_affected"]
        if "rows_returned" in kwargs:
            self._attributes["db.rows_returned"] = kwargs["rows_returned"]
            
        return self
    
    # === 消息队列相关的便捷方法 ===
    
    def with_messaging_producer(
        self,
        system: str,
        destination: str,
        message_id: Optional[str] = None,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置消息生产者Span
        
        Args:
            system: 消息系统 (kafka, rabbitmq等)
            destination: 目标 (topic, queue等)
            message_id: 消息ID
            **kwargs: 其他属性
        """
        self._kind = SpanKind.PRODUCER
        self._attributes[SpanAttributes.MESSAGING_SYSTEM] = system
        self._attributes[SpanAttributes.MESSAGING_DESTINATION] = destination
        self._attributes[SpanAttributes.MESSAGING_OPERATION] = "publish"
        
        if message_id:
            self._attributes[SpanAttributes.MESSAGING_MESSAGE_ID] = message_id
            
        return self
    
    def with_messaging_consumer(
        self,
        system: str,
        destination: str,
        message_id: Optional[str] = None,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置消息消费者Span
        
        Args:
            system: 消息系统
            destination: 源 (topic, queue等)
            message_id: 消息ID
            **kwargs: 其他属性
        """
        self._kind = SpanKind.CONSUMER
        self._attributes[SpanAttributes.MESSAGING_SYSTEM] = system
        self._attributes[SpanAttributes.MESSAGING_DESTINATION] = destination
        self._attributes[SpanAttributes.MESSAGING_OPERATION] = "receive"
        
        if message_id:
            self._attributes[SpanAttributes.MESSAGING_MESSAGE_ID] = message_id
            
        return self
    
    # === RPC相关的便捷方法 ===
    
    def with_rpc_client(
        self,
        system: str,
        service: str,
        method: str,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置RPC客户端Span
        
        Args:
            system: RPC系统 (grpc等)
            service: 服务名
            method: 方法名
            **kwargs: 其他属性
        """
        self._kind = SpanKind.CLIENT
        self._attributes[SpanAttributes.RPC_SYSTEM] = system
        self._attributes[SpanAttributes.RPC_SERVICE] = service
        self._attributes[SpanAttributes.RPC_METHOD] = method
        
        return self
    
    def with_rpc_server(
        self,
        system: str,
        service: str,
        method: str,
        **kwargs
    ) -> "SpanBuilder":
        """
        配置RPC服务器Span
        
        Args:
            system: RPC系统
            service: 服务名
            method: 方法名
            **kwargs: 其他属性
        """
        self._kind = SpanKind.SERVER
        self._attributes[SpanAttributes.RPC_SYSTEM] = system
        self._attributes[SpanAttributes.RPC_SERVICE] = service
        self._attributes[SpanAttributes.RPC_METHOD] = method
        
        return self
    
    def start(self):
        """
        开始Span
        
        Returns:
            Span上下文管理器
        """
        # 创建Span
        span = self._tracer.start_as_current_span(
            self._name,
            kind=self._kind,
            attributes=self._attributes,
        )
        
        # 设置状态
        if self._status:
            span.__enter__()
            span.set_status(self._status)
        
        return span
    
    def build_config(self) -> SpanConfig:
        """
        构建Span配置对象
        
        Returns:
            SpanConfig对象
        """
        return SpanConfig(
            name=self._name,
            kind=self._kind,
            attributes=self._attributes.copy(),
            events=self._events.copy(),
            links=self._links.copy(),
        )


# === 便捷函数 ===

def create_http_client_span(
    tracer: trace.Tracer,
    method: str,
    url: str,
    **kwargs
):
    """
    创建HTTP客户端Span的便捷函数
    
    Example:
        >>> with create_http_client_span(tracer, "GET", "https://api.example.com") as span:
        ...     # 你的HTTP请求代码
        ...     span.set_attribute(SpanAttributes.HTTP_STATUS_CODE, 200)
    """
    return SpanBuilder(f"HTTP {method}", tracer).with_http_client(method, url, **kwargs).start()


def create_database_span(
    tracer: trace.Tracer,
    system: str,
    name: str,
    statement: str,
    **kwargs
):
    """创建数据库Span的便捷函数"""
    operation = kwargs.get("operation", "query")
    span_name = f"DB {operation}"
    return SpanBuilder(span_name, tracer).with_database(system, name, statement, **kwargs).start()


def create_messaging_producer_span(
    tracer: trace.Tracer,
    system: str,
    destination: str,
    **kwargs
):
    """创建消息生产者Span的便捷函数"""
    span_name = f"{system} send to {destination}"
    return SpanBuilder(span_name, tracer).with_messaging_producer(system, destination, **kwargs).start()


def create_messaging_consumer_span(
    tracer: trace.Tracer,
    system: str,
    destination: str,
    **kwargs
):
    """创建消息消费者Span的便捷函数"""
    span_name = f"{system} receive from {destination}"
    return SpanBuilder(span_name, tracer).with_messaging_consumer(system, destination, **kwargs).start()


# === 示例用法 ===

if __name__ == "__main__":
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
    
    # 设置tracer
    provider = TracerProvider()
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer(__name__)
    
    # 示例1: HTTP客户端Span
    print("=== HTTP Client Span ===")
    with SpanBuilder("fetch-user", tracer) \
        .with_http_client("GET", "https://api.example.com/users/123", status_code=200) \
        .with_attribute("user.id", "123") \
        .start() as span:
        print("Fetching user...")
        span.add_event("user_fetched", {"user.name": "John"})
    
    # 示例2: 数据库Span
    print("\n=== Database Span ===")
    with SpanBuilder("query-users", tracer) \
        .with_database(
            system="postgresql",
            name="mydb",
            statement="SELECT * FROM users WHERE id = $1",
            operation="SELECT",
            table="users"
        ) \
        .start() as span:
        print("Querying database...")
        span.set_attribute("db.rows_returned", 1)
    
    # 示例3: 消息队列Span
    print("\n=== Messaging Producer Span ===")
    with SpanBuilder("publish-order", tracer) \
        .with_messaging_producer(
            system="kafka",
            destination="orders",
            message_id="msg-123"
        ) \
        .start() as span:
        print("Publishing message...")
        span.add_event("message_sent")
    
    # 确保导出
    provider.force_flush()
    print("\n✅ All spans created successfully!")

