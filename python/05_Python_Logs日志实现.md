# Python Logs 日志实现完整指南

> **目标**: 掌握Logs实现、与Traces关联、Python logging集成  
> **难度**: ⭐⭐ 中级  
> **最后更新**: 2025年10月10日

## 核心概念

### Logs数据流与Trace关联图

**日志采集、关联追踪、导出的完整流程**:

```mermaid
flowchart TB
    subgraph "应用层"
        App[Python应用]
        PythonLogging[Python logging模块]
    end
    
    subgraph "OpenTelemetry Logs"
        LoggingHandler[LoggingHandler<br/>拦截日志]
        LoggerProvider[LoggerProvider<br/>日志提供者]
        TraceContext[Trace Context<br/>自动关联]
        LogRecord[LogRecord<br/>日志记录]
    end
    
    subgraph "处理与导出"
        LogProcessor[LogRecordProcessor<br/>批处理器]
        OTLPExporter[OTLP Exporter]
    end
    
    subgraph "后端"
        Backend[(Loki / ELK<br/>日志后端)]
        TraceBackend[(Jaeger<br/>追踪后端)]
    end
    
    App -->|记录日志| PythonLogging
    PythonLogging -->|触发| LoggingHandler
    LoggingHandler -->|创建| LogRecord
    LogRecord -->|提取| TraceContext
    TraceContext -->|trace_id<br/>span_id| LogRecord
    LogRecord --> LoggerProvider
    LoggerProvider --> LogProcessor
    LogProcessor -->|批量导出| OTLPExporter
    OTLPExporter -->|推送| Backend
    TraceContext -.->|关联查询| TraceBackend
    
    style App fill:#e1f5ff
    style LoggingHandler fill:#ffe1e1
    style TraceContext fill:#fff4e1
    style Backend fill:#e1ffe1
    
    classDef highlight fill:#ffecb3,stroke:#ff6f00,stroke-width:2px
    class TraceContext highlight
```

**关键特性**:

- ✅ **自动关联**: 日志自动获取当前Trace的trace_id和span_id
- ✅ **双向查询**: 从日志跳转到Trace,或从Trace查看日志
- ✅ **零侵入**: 使用标准Python logging,无需修改现有代码

### Logs vs Traces

```python
"""
Logs vs Traces区别:

Logs (日志):
- 离散事件记录
- 高基数 (可包含详细信息)
- 结构化/非结构化
- 独立或关联Trace

Traces (追踪):
- 分布式请求路径
- 低基数名称 + 属性
- 结构化span树
- 必须关联

关联:
- Logs通过trace_id/span_id关联Trace
- 实现: Logs → Trace跳转
- 优势: 从日志快速定位分布式调用链
"""
```

## LoggerProvider配置

### 基本初始化

```python
from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
import logging

# 创建LoggerProvider
logger_provider = LoggerProvider(resource=resource)
set_logger_provider(logger_provider)

# 添加Processor
exporter = OTLPLogExporter(endpoint="localhost:4317")
processor = BatchLogRecordProcessor(
    exporter,
    max_queue_size=2048,
    schedule_delay_millis=5000,
    max_export_batch_size=512
)
logger_provider.add_log_record_processor(processor)

# 集成Python logging
handler = LoggingHandler(
    level=logging.INFO,
    logger_provider=logger_provider
)

# 配置root logger
root_logger = logging.getLogger()
root_logger.addHandler(handler)
root_logger.setLevel(logging.INFO)
```

## Python logging集成

### 自动Trace关联

```python
from opentelemetry import trace
import logging

tracer = trace.get_tracer(__name__)

# 日志自动关联Trace
with tracer.start_as_current_span("process_request") as span:
    # 日志自动包含 trace_id 和 span_id
    logging.info("Processing request", extra={
        "user.id": "user-123",
        "request.path": "/api/users"
    })
    
    try:
        result = do_something()
        logging.info("Request processed successfully")
    except Exception as e:
        # 错误日志关联到Span
        logging.error("Request failed", exc_info=True, extra={
            "error.type": type(e).__name__,
            "error.message": str(e)
        })
        span.record_exception(e)
        raise

# 输出示例:
"""
{
    "timestamp": "2025-10-10T10:00:00.000Z",
    "severity": "INFO",
    "body": "Processing request",
    "trace_id": "5B8EFFF798038103D269B633813FC60C",
    "span_id": "EEE19B7EC3C1B174",
    "resource": {
        "service.name": "my-service"
    },
    "attributes": {
        "user.id": "user-123",
        "request.path": "/api/users"
    }
}
"""
```

### 结构化日志

```python
import logging
import json

# 方法1: extra参数
logging.info("User login", extra={
    "user.id": "user-123",
    "user.email": "user@example.com",
    "auth.method": "oauth",
    "session.id": "session-abc"
})

# 方法2: 自定义Logger
class StructuredLogger:
    """结构化日志封装"""
    
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
    
    def info(self, message: str, **kwargs):
        """结构化INFO日志"""
        self.logger.info(message, extra=kwargs)
    
    def error(self, message: str, error: Exception = None, **kwargs):
        """结构化ERROR日志"""
        if error:
            kwargs.update({
                "error.type": type(error).__name__,
                "error.message": str(error)
            })
        self.logger.error(message, exc_info=error is not None, extra=kwargs)

# 使用
logger = StructuredLogger(__name__)

logger.info("Order created", 
    order_id="order-123",
    user_id="user-456",
    amount=99.99,
    currency="USD"
)

try:
    process_payment()
except ValueError as e:
    logger.error("Payment failed", error=e,
        order_id="order-123",
        payment_method="credit_card"
    )
```

## LogRecord属性

### 标准属性

```python
"""
LogRecord标准属性:

时间:
- timestamp: 纳秒时间戳
- observed_timestamp: 观测时间

标识:
- trace_id: 关联的trace_id
- span_id: 关联的span_id
- trace_flags: 追踪标志

内容:
- body: 日志消息体
- severity_number: 严重级别 (1-24)
- severity_text: 严重级别文本

元数据:
- attributes: 键值对属性
- resource: Resource属性
- instrumentation_scope: 插桩库信息
"""

# Python logging级别映射
"""
TRACE    = 1     (自定义)
DEBUG    = 5
INFO     = 9
WARN     = 13
ERROR    = 17
FATAL    = 21

Python logging:
DEBUG    → 5
INFO     → 9
WARNING  → 13
ERROR    → 17
CRITICAL → 21
"""
```

## 高级用法

### 日志采样

```python
import random

class SamplingLogHandler(LoggingHandler):
    """采样日志处理器"""
    
    def __init__(self, sample_rate: float = 0.1, **kwargs):
        super().__init__(**kwargs)
        self.sample_rate = sample_rate
    
    def emit(self, record):
        """采样决策"""
        # ERROR及以上始终记录
        if record.levelno >= logging.ERROR:
            return super().emit(record)
        
        # INFO/DEBUG采样
        if random.random() < self.sample_rate:
            return super().emit(record)

# 使用
sampling_handler = SamplingLogHandler(
    sample_rate=0.1,  # 10% INFO/DEBUG
    logger_provider=logger_provider
)
logging.getLogger().addHandler(sampling_handler)
```

### 日志过滤

```python
class AttributeFilter(logging.Filter):
    """基于属性的日志过滤"""
    
    def __init__(self, required_attrs: list):
        super().__init__()
        self.required_attrs = required_attrs
    
    def filter(self, record):
        """过滤逻辑"""
        # 检查必需属性
        for attr in self.required_attrs:
            if not hasattr(record, attr):
                return False
        return True

# 只记录包含user.id的日志
user_filter = AttributeFilter(["user.id"])
handler.addFilter(user_filter)
```

## 实战模式

### 请求日志中间件

```python
from flask import Flask, request, g
import time
import uuid

app = Flask(__name__)

@app.before_request
def before_request():
    """请求前"""
    g.request_id = str(uuid.uuid4())
    g.start_time = time.time()
    
    logging.info("Request started", extra={
        "request.id": g.request_id,
        "http.method": request.method,
        "http.path": request.path,
        "http.remote_addr": request.remote_addr,
        "http.user_agent": request.headers.get("User-Agent")
    })

@app.after_request
def after_request(response):
    """请求后"""
    duration_ms = (time.time() - g.start_time) * 1000
    
    logging.info("Request completed", extra={
        "request.id": g.request_id,
        "http.method": request.method,
        "http.path": request.path,
        "http.status_code": response.status_code,
        "http.response_content_length": response.content_length,
        "duration_ms": duration_ms
    })
    
    return response

@app.errorhandler(Exception)
def handle_exception(e):
    """异常处理"""
    logging.error("Request failed", exc_info=True, extra={
        "request.id": g.request_id,
        "http.method": request.method,
        "http.path": request.path,
        "error.type": type(e).__name__,
        "error.message": str(e)
    })
    return {"error": str(e)}, 500
```

### 审计日志

```python
class AuditLogger:
    """审计日志"""
    
    def __init__(self):
        self.logger = logging.getLogger("audit")
    
    def log_user_action(self, user_id: str, action: str, resource: str, 
                       result: str, **details):
        """记录用户操作"""
        self.logger.info("User action", extra={
            "audit.user_id": user_id,
            "audit.action": action,
            "audit.resource": resource,
            "audit.result": result,
            "audit.timestamp": time.time(),
            **{f"audit.{k}": v for k, v in details.items()}
        })

# 使用
audit = AuditLogger()

def delete_user(user_id: str, deleted_by: str):
    try:
        # 删除用户
        perform_deletion(user_id)
        
        audit.log_user_action(
            user_id=deleted_by,
            action="user.delete",
            resource=f"user:{user_id}",
            result="success"
        )
    except Exception as e:
        audit.log_user_action(
            user_id=deleted_by,
            action="user.delete",
            resource=f"user:{user_id}",
            result="failure",
            error=str(e)
        )
        raise
```

## 最佳实践

### 日志级别使用

```python
"""
日志级别使用建议:

DEBUG: 详细诊断信息
- 函数参数、返回值
- 详细的状态变化
- 仅开发/诊断环境

INFO: 重要业务事件
- 用户登录/登出
- 订单创建/完成
- 服务启动/关闭

WARNING: 潜在问题
- 废弃API使用
- 配置缺失
- 重试操作

ERROR: 错误但可恢复
- API调用失败
- 数据验证失败
- 用户输入错误

CRITICAL: 严重错误
- 系统崩溃
- 数据丢失
- 服务不可用
"""

# 示例
logging.debug("Processing user", extra={"user.id": user_id})  # 调试
logging.info("User logged in", extra={"user.id": user_id})    # 业务事件
logging.warning("Deprecated API used", extra={"api": "v1"})   # 警告
logging.error("Payment failed", exc_info=True)                # 错误
logging.critical("Database connection lost")                   # 严重
```

### 敏感信息处理

```python
import re

class SensitiveDataFilter(logging.Filter):
    """敏感数据脱敏"""
    
    PATTERNS = {
        "credit_card": re.compile(r'\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b'),
        "ssn": re.compile(r'\b\d{3}-\d{2}-\d{4}\b'),
        "email": re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'),
        "api_key": re.compile(r'(api[_-]?key|token)["\']?\s*[:=]\s*["\']?([A-Za-z0-9_-]+)', re.I)
    }
    
    def filter(self, record):
        """脱敏处理"""
        if isinstance(record.msg, str):
            for name, pattern in self.PATTERNS.items():
                record.msg = pattern.sub(f'[REDACTED_{name.upper()}]', record.msg)
        return True

# 使用
handler.addFilter(SensitiveDataFilter())

# 测试
logging.info("User credit card: 4532-1234-5678-9010")
# 输出: User credit card: [REDACTED_CREDIT_CARD]
```

### 性能优化

```python
"""
Logs性能优化:

1. 异步导出
   - BatchLogRecordProcessor
   - 非阻塞主线程

2. 采样
   - 高频日志采样
   - ERROR始终记录

3. 结构化日志
   - 避免字符串拼接
   - 使用extra参数

4. 避免过度日志
   - 循环内避免日志
   - 合并相似日志

5. 日志级别
   - 生产环境: INFO+
   - 开发环境: DEBUG+
"""

# ✅ 推荐: 结构化
logging.info("User action", extra={
    "user.id": user_id,
    "action": "login"
})

# ❌ 避免: 字符串拼接
logging.info(f"User {user_id} performed action {action}")

# ✅ 推荐: 批量操作汇总
processed_count = 0
for item in items:
    process(item)
    processed_count += 1
logging.info("Batch processed", extra={
    "count": processed_count
})

# ❌ 避免: 循环内日志
for item in items:
    logging.info(f"Processing {item}")  # 性能问题!
    process(item)
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
- **下一步**: [06_Python_框架集成指南](./06_Python_框架集成指南.md)
