# Python Metrics 指标实现完整指南

> **目标**: 掌握Metrics完整实现、聚合、导出  
> **难度**: ⭐⭐ 中级  
> **最后更新**: 2025年10月10日

## 核心概念

### Metrics数据流程图

**从采集到导出的完整流程**:

```mermaid
flowchart TB
    App[应用程序]
    
    subgraph "Metric采集"
        Counter[Counter<br/>只增计数器]
        UpDown[UpDownCounter<br/>可增减计数器]
        Histogram[Histogram<br/>分布统计]
        Gauge[ObservableGauge<br/>异步观测]
    end
    
    subgraph "SDK处理"
        Meter[Meter<br/>指标管理器]
        Aggregator[Aggregator<br/>聚合器]
        MetricReader[MetricReader<br/>读取器]
    end
    
    subgraph "导出"
        Exporter[Exporter<br/>导出器]
        Backend[(Prometheus<br/>Grafana<br/>等后端)]
    end
    
    App -->|记录数据| Counter
    App -->|记录数据| UpDown
    App -->|记录数据| Histogram
    App -->|回调函数| Gauge
    
    Counter --> Meter
    UpDown --> Meter
    Histogram --> Meter
    Gauge --> Meter
    
    Meter -->|聚合| Aggregator
    Aggregator -->|周期读取| MetricReader
    MetricReader -->|导出| Exporter
    Exporter -->|推送/拉取| Backend
    
    style App fill:#e1f5ff
    style Meter fill:#ffe1e1
    style Aggregator fill:#e1ffe1
    style Exporter fill:#fff4e1
```

### Metric类型

```python
"""
OpenTelemetry Metrics类型:

1. Counter: 单调递增计数器
   - 示例: HTTP请求总数, 错误总数
   - 特点: 只能增加, reset时归零

2. UpDownCounter: 可增可减计数器
   - 示例: 活跃连接数, 队列长度
   - 特点: 可增可减

3. Histogram: 值分布统计
   - 示例: 请求延迟, 响应大小
   - 特点: 记录分布 (桶/百分位)

4. Gauge: 瞬时值
   - 示例: CPU使用率, 内存使用量
   - 特点: 当前值快照

5. ObservableGauge: 异步观测值
   - 示例: 队列长度, 连接池大小
   - 特点: 回调函数采集

6. ObservableCounter: 异步计数器
   - 示例: 系统指标 (累积CPU时间)
   - 特点: 异步采集单调值
"""
```

## Meter配置

### 初始化

```python
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    PeriodicExportingMetricReader,
    ConsoleMetricExporter
)
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
    OTLPMetricExporter
)

# 创建Reader
exporter = OTLPMetricExporter(endpoint="localhost:4317")
reader = PeriodicExportingMetricReader(
    exporter=exporter,
    export_interval_millis=60000  # 60秒导出
)

# 创建MeterProvider
provider = MeterProvider(
    resource=resource,
    metric_readers=[reader]
)
metrics.set_meter_provider(provider)

# 获取Meter
meter = metrics.get_meter(__name__, "1.0.0")
```

## Counter使用

### 基本Counter

```python
# 创建Counter
request_counter = meter.create_counter(
    name="http.server.requests",
    description="Total HTTP requests",
    unit="1"  # 单位
)

# 记录
request_counter.add(1, {
    "http.method": "GET",
    "http.status_code": 200,
    "service.name": "api"
})

# 完整示例
from flask import Flask, request

app = Flask(__name__)

@app.route("/api/<path:endpoint>")
def handle_request(endpoint):
    # 增加计数
    request_counter.add(1, {
        "http.method": request.method,
        "http.route": f"/api/{endpoint}",
        "http.scheme": request.scheme
    })
    
    result = process_request(endpoint)
    
    # 记录响应状态
    request_counter.add(1, {
        "http.method": request.method,
        "http.status_code": 200,
        "http.route": f"/api/{endpoint}"
    })
    
    return result
```

### Counter最佳实践

```python
# ✅ 推荐: 低基数标签
request_counter.add(1, {
    "http.method": "GET",       # 枚举值
    "http.status_code": 200,    # 有限值
    "service.name": "api"       # 几个值
})

# ❌ 避免: 高基数标签
request_counter.add(1, {
    "user.id": "user-123456",   # 百万级基数 → 指标爆炸!
    "request.id": "req-abc"     # 无限增长
})

# 基数控制规则
"""
Counter标签基数建议:
- 每个标签: <100个唯一值
- 组合基数: <10,000个时间序列
- 总内存: <100MB

计算示例:
- http.method: 7个值 (GET, POST, PUT, DELETE, PATCH, HEAD, OPTIONS)
- http.status_code: ~60个值 (100-599)
- service.name: 10个服务
- 组合基数: 7 * 60 * 10 = 4,200个时间序列 ✅

如果添加 user.id (1,000,000个):
- 组合基数: 7 * 60 * 10 * 1,000,000 = 4.2B时间序列 ❌
"""
```

## Histogram使用

### 基本Histogram

```python
# 创建Histogram
request_duration = meter.create_histogram(
    name="http.server.duration",
    description="HTTP request duration",
    unit="ms"
)

# 记录
import time

start = time.time()
process_request()
duration_ms = (time.time() - start) * 1000

request_duration.record(duration_ms, {
    "http.method": "GET",
    "http.route": "/api/users"
})
```

### 自定义桶边界

```python
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.view import View
from opentelemetry.sdk.metrics.aggregation import (
    ExplicitBucketHistogramAggregation
)

# 定义View
duration_view = View(
    instrument_name="http.server.duration",
    aggregation=ExplicitBucketHistogramAggregation(
        boundaries=[
            10, 25, 50, 75, 100,      # 快速请求
            200, 500,                  # 正常请求
            1000, 2000, 5000,          # 慢请求
            10000, 30000               # 超慢请求
        ]
    )
)

provider = MeterProvider(
    metric_readers=[reader],
    views=[duration_view]
)
```

### Histogram装饰器

```python
from functools import wraps
import time

def measure_duration(histogram, **attributes):
    """测量函数执行时间"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                result = func(*args, **kwargs)
                duration_ms = (time.perf_counter() - start) * 1000
                histogram.record(duration_ms, attributes)
                return result
            except Exception as e:
                duration_ms = (time.perf_counter() - start) * 1000
                histogram.record(duration_ms, {
                    **attributes,
                    "error": True
                })
                raise
        return wrapper
    return decorator

# 使用
operation_duration = meter.create_histogram(
    "operation.duration",
    unit="ms"
)

@measure_duration(operation_duration, operation="process_user")
def process_user(user_id: int):
    # 自动测量执行时间
    time.sleep(0.1)
    return f"Processed {user_id}"
```

## UpDownCounter使用

```python
# 活跃连接数
active_connections = meter.create_up_down_counter(
    name="http.server.active_connections",
    description="Number of active HTTP connections",
    unit="1"
)

# 连接建立
def on_connection_open():
    active_connections.add(1, {"server": "main"})

# 连接关闭
def on_connection_close():
    active_connections.add(-1, {"server": "main"})

# 上下文管理器
from contextlib import contextmanager

@contextmanager
def connection_tracking():
    active_connections.add(1)
    try:
        yield
    finally:
        active_connections.add(-1)

# 使用
with connection_tracking():
    handle_request()
```

## Observable Metrics

### ObservableGauge

```python
import psutil

# CPU使用率
def get_cpu_usage():
    """回调函数"""
    return [(psutil.cpu_percent(), {})]

cpu_gauge = meter.create_observable_gauge(
    name="system.cpu.usage",
    callbacks=[get_cpu_usage],
    description="CPU usage percentage",
    unit="%"
)

# 内存使用
def get_memory_usage():
    mem = psutil.virtual_memory()
    return [
        (mem.used, {"type": "used"}),
        (mem.available, {"type": "available"}),
        (mem.free, {"type": "free"})
    ]

memory_gauge = meter.create_observable_gauge(
    name="system.memory.usage",
    callbacks=[get_memory_usage],
    unit="bytes"
)
```

### ObservableCounter

```python
# 累积CPU时间
def get_cpu_time():
    cpu_times = psutil.cpu_times()
    return [
        (cpu_times.user, {"state": "user"}),
        (cpu_times.system, {"state": "system"}),
        (cpu_times.idle, {"state": "idle"})
    ]

cpu_time_counter = meter.create_observable_counter(
    name="system.cpu.time",
    callbacks=[get_cpu_time],
    unit="s"
)
```

## Views高级用法

### 属性过滤

```python
from opentelemetry.sdk.metrics.view import View

# 只保留特定属性
filtered_view = View(
    instrument_name="http.server.requests",
    attribute_keys=["http.method", "http.status_code"],
    # 忽略其他所有属性 (降低基数)
)

provider = MeterProvider(
    metric_readers=[reader],
    views=[filtered_view]
)
```

### 聚合策略

```python
from opentelemetry.sdk.metrics.aggregation import (
    LastValueAggregation,
    SumAggregation,
    HistogramAggregation
)

# LastValue聚合 (用于Gauge)
last_value_view = View(
    instrument_name="system.cpu.usage",
    aggregation=LastValueAggregation()
)

# Sum聚合
sum_view = View(
    instrument_name="http.server.requests",
    aggregation=SumAggregation()
)

# Drop聚合 (忽略某些指标)
from opentelemetry.sdk.metrics.aggregation import DropAggregation

drop_view = View(
    instrument_name="debug.*",  # 忽略debug开头的指标
    aggregation=DropAggregation()
)
```

## 实战模式

### HTTP服务器指标

```python
class HTTPMetrics:
    """HTTP服务器指标集合"""
    
    def __init__(self, meter):
        # 请求计数
        self.request_counter = meter.create_counter(
            "http.server.requests",
            unit="1"
        )
        
        # 请求延迟
        self.request_duration = meter.create_histogram(
            "http.server.duration",
            unit="ms"
        )
        
        # 活跃请求数
        self.active_requests = meter.create_up_down_counter(
            "http.server.active_requests",
            unit="1"
        )
        
        # 响应大小
        self.response_size = meter.create_histogram(
            "http.server.response_size",
            unit="bytes"
        )
    
    def record_request(self, method: str, route: str, status_code: int, 
                       duration_ms: float, response_bytes: int):
        """记录请求指标"""
        attributes = {
            "http.method": method,
            "http.route": route,
            "http.status_code": status_code
        }
        
        self.request_counter.add(1, attributes)
        self.request_duration.record(duration_ms, attributes)
        self.response_size.record(response_bytes, attributes)

# 使用
metrics = HTTPMetrics(meter)

@app.route("/api/users")
def get_users():
    metrics.active_requests.add(1)
    start = time.time()
    
    try:
        result = fetch_users()
        response_data = jsonify(result)
        duration_ms = (time.time() - start) * 1000
        
        metrics.record_request(
            method="GET",
            route="/api/users",
            status_code=200,
            duration_ms=duration_ms,
            response_bytes=len(response_data.data)
        )
        
        return response_data
    finally:
        metrics.active_requests.add(-1)
```

### 数据库连接池指标

```python
class ConnectionPoolMetrics:
    """数据库连接池指标"""
    
    def __init__(self, meter):
        # 活跃连接
        self.active_connections = meter.create_up_down_counter(
            "db.client.connections.active",
            unit="1"
        )
        
        # 空闲连接
        def get_idle_connections():
            return [(pool.idle_count(), {"pool": "main"})]
        
        meter.create_observable_gauge(
            "db.client.connections.idle",
            callbacks=[get_idle_connections],
            unit="1"
        )
        
        # 连接超时
        self.connection_timeouts = meter.create_counter(
            "db.client.connections.timeouts",
            unit="1"
        )
        
        # 查询延迟
        self.query_duration = meter.create_histogram(
            "db.client.query.duration",
            unit="ms"
        )
```

## 最佳实践

### 命名规范

```python
"""
Metric命名规范:

格式: {domain}.{component}.{name}
单位: 在metric定义中指定

示例:
✅ http.server.requests (单位: 1)
✅ http.server.duration (单位: ms)
✅ db.client.connections.active (单位: 1)
✅ system.cpu.usage (单位: %)
✅ system.memory.usage (单位: bytes)

❌ HttpServerRequests (驼峰)
❌ http_server_requests_total (冗余_total)
❌ request_count (缺少命名空间)
❌ latency_ms (单位在名称中)
"""
```

### 单位规范

```python
"""
OpenTelemetry单位规范:

时间:
- s: 秒
- ms: 毫秒
- us: 微秒
- ns: 纳秒

大小:
- By: 字节 (bytes)
- KiBy: 千字节
- MiBy: 兆字节
- GiBy: 吉字节

比率:
- 1: 无单位计数
- %: 百分比 (0-100)
- {ratio}: 比率 (0.0-1.0)

其他:
- {requests}: 请求数
- {connections}: 连接数
- {errors}: 错误数
"""

# 示例
request_counter = meter.create_counter(
    "http.server.requests",
    unit="{requests}"  # 或 "1"
)

memory_gauge = meter.create_observable_gauge(
    "system.memory.usage",
    unit="By"  # 字节
)

cpu_gauge = meter.create_observable_gauge(
    "system.cpu.usage",
    unit="%"  # 百分比
)
```

### 性能优化

```python
"""
Metrics性能优化:

1. 控制基数
   - 每个标签 <100个唯一值
   - 避免高基数标签 (user_id, request_id)

2. 批量记录
   - 使用Views聚合
   - 定期导出 (60-300秒)

3. 采样
   - 高频指标考虑采样
   - Histogram自动采样

4. 内存管理
   - 限制时间序列数量
   - 定期清理过期指标

5. 异步采集
   - Observable metrics异步
   - 避免阻塞主线程
"""

# 示例: 批量处理
class BatchMetrics:
    def __init__(self, meter):
        self.counter = meter.create_counter("events")
        self.batch = {}
        self.lock = threading.Lock()
    
    def record(self, attributes):
        """批量记录"""
        key = tuple(sorted(attributes.items()))
        with self.lock:
            self.batch[key] = self.batch.get(key, 0) + 1
    
    def flush(self):
        """刷新到metrics"""
        with self.lock:
            for key, count in self.batch.items():
                self.counter.add(count, dict(key))
            self.batch.clear()
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
- **下一步**: [05_Python_Logs日志实现](./05_Python_Logs日志实现.md)
