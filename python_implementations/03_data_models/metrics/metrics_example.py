"""
Metrics数据模型示例

展示OpenTelemetry中所有类型的Metrics及其使用场景。

Metrics类型:
- Counter: 只增不减的计数器 (例如: 请求总数)
- UpDownCounter: 可增可减的计数器 (例如: 当前连接数)
- Histogram: 值的分布 (例如: 请求延迟)
- Gauge: 当前值的快照 (例如: CPU使用率)
- ObservableGauge: 异步获取的Gauge
- ObservableCounter: 异步获取的Counter
- ObservableUpDownCounter: 异步获取的UpDownCounter

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import time
import random
from typing import Iterable
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    PeriodicExportingMetricReader,
    ConsoleMetricExporter
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def setup_metrics(service_name: str) -> MeterProvider:
    """设置Metrics"""
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: service_name,
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
    })
    
    # 创建Console导出器用于演示
    exporter = ConsoleMetricExporter()
    
    # 创建MetricReader (每10秒导出一次)
    reader = PeriodicExportingMetricReader(exporter, export_interval_millis=10000)
    
    # 创建MeterProvider
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    
    return provider


def counter_example():
    """
    Counter示例 - 只增不减的计数器
    
    使用场景:
    - HTTP请求总数
    - 处理的消息总数
    - 错误总数
    - 完成的任务数
    """
    logger.info("\n=== Counter Example ===")
    
    meter = metrics.get_meter("counter-demo")
    
    # 创建Counter
    request_counter = meter.create_counter(
        name="http.requests.total",
        description="Total number of HTTP requests",
        unit="1"
    )
    
    error_counter = meter.create_counter(
        name="http.errors.total",
        description="Total number of HTTP errors",
        unit="1"
    )
    
    # 模拟请求
    logger.info("Simulating HTTP requests...")
    for i in range(10):
        # 成功请求
        request_counter.add(1, {
            "method": "GET",
            "endpoint": "/api/users",
            "status": "200"
        })
        
        # 随机错误
        if random.random() < 0.2:  # 20%错误率
            error_counter.add(1, {
                "method": "GET",
                "endpoint": "/api/users",
                "status": "500"
            })
            logger.info(f"  Request {i+1}: ERROR")
        else:
            logger.info(f"  Request {i+1}: OK")
        
        time.sleep(0.1)
    
    logger.info("Counter metrics recorded")


def updowncounter_example():
    """
    UpDownCounter示例 - 可增可减的计数器
    
    使用场景:
    - 当前活跃连接数
    - 队列中的消息数
    - 正在处理的请求数
    - 可用的资源数
    """
    logger.info("\n=== UpDownCounter Example ===")
    
    meter = metrics.get_meter("updowncounter-demo")
    
    # 创建UpDownCounter
    active_connections = meter.create_up_down_counter(
        name="http.active_connections",
        description="Current number of active HTTP connections",
        unit="connections"
    )
    
    queue_size = meter.create_up_down_counter(
        name="queue.size",
        description="Current number of messages in queue",
        unit="messages"
    )
    
    # 模拟连接的建立和关闭
    logger.info("Simulating connection lifecycle...")
    
    # 建立5个连接
    for i in range(5):
        active_connections.add(1, {"server": "server-1"})
        logger.info(f"  Connection {i+1} opened (total: {i+1})")
        time.sleep(0.1)
    
    # 关闭2个连接
    for i in range(2):
        active_connections.add(-1, {"server": "server-1"})
        logger.info(f"  Connection closed (remaining: {5-i-1})")
        time.sleep(0.1)
    
    # 模拟队列大小变化
    logger.info("Simulating queue size changes...")
    queue_size.add(10, {"queue": "orders"})  # 10条消息入队
    logger.info("  10 messages enqueued")
    
    queue_size.add(-3, {"queue": "orders"})  # 3条消息出队
    logger.info("  3 messages dequeued")
    
    logger.info("UpDownCounter metrics recorded")


def histogram_example():
    """
    Histogram示例 - 值的分布
    
    使用场景:
    - HTTP请求延迟
    - 响应大小
    - 数据库查询时间
    - 处理时间
    """
    logger.info("\n=== Histogram Example ===")
    
    meter = metrics.get_meter("histogram-demo")
    
    # 创建Histogram
    request_duration = meter.create_histogram(
        name="http.request.duration",
        description="HTTP request duration",
        unit="ms"
    )
    
    response_size = meter.create_histogram(
        name="http.response.size",
        description="HTTP response size",
        unit="bytes"
    )
    
    # 模拟请求延迟
    logger.info("Simulating HTTP request latencies...")
    for i in range(20):
        # 模拟不同的延迟
        if i < 15:
            # 大部分请求快速 (10-50ms)
            duration = random.uniform(10, 50)
        elif i < 18:
            # 少数请求较慢 (50-200ms)
            duration = random.uniform(50, 200)
        else:
            # 极少数请求很慢 (200-500ms)
            duration = random.uniform(200, 500)
        
        request_duration.record(duration, {
            "method": "GET",
            "endpoint": "/api/users"
        })
        
        # 模拟响应大小
        size = random.randint(100, 10000)
        response_size.record(size, {
            "method": "GET",
            "endpoint": "/api/users"
        })
        
        logger.info(f"  Request {i+1}: {duration:.2f}ms, {size}bytes")
        time.sleep(0.05)
    
    logger.info("Histogram metrics recorded")


def observable_gauge_example():
    """
    ObservableGauge示例 - 异步观察的当前值
    
    使用场景:
    - CPU使用率
    - 内存使用量
    - 磁盘空间
    - 温度
    """
    logger.info("\n=== ObservableGauge Example ===")
    
    meter = metrics.get_meter("observable-gauge-demo")
    
    # 模拟系统指标
    cpu_usage = 0.0
    memory_usage = 0.0
    
    def get_cpu_usage(options) -> Iterable[metrics.Observation]:
        """CPU使用率回调"""
        nonlocal cpu_usage
        cpu_usage = random.uniform(10, 90)  # 模拟10-90%的CPU使用率
        return [
            metrics.Observation(cpu_usage, {"core": "0"}),
            metrics.Observation(random.uniform(10, 90), {"core": "1"}),
        ]
    
    def get_memory_usage(options) -> Iterable[metrics.Observation]:
        """内存使用量回调"""
        nonlocal memory_usage
        memory_usage = random.uniform(1000, 8000)  # 模拟1-8GB内存使用
        return [metrics.Observation(memory_usage, {"type": "physical"})]
    
    # 创建ObservableGauge
    cpu_gauge = meter.create_observable_gauge(
        name="system.cpu.usage",
        callbacks=[get_cpu_usage],
        description="CPU usage percentage",
        unit="%"
    )
    
    memory_gauge = meter.create_observable_gauge(
        name="system.memory.usage",
        callbacks=[get_memory_usage],
        description="Memory usage",
        unit="MB"
    )
    
    logger.info("ObservableGauge metrics configured")
    logger.info("(Metrics will be collected automatically by MetricReader)")


def observable_counter_example():
    """
    ObservableCounter示例 - 异步观察的累积值
    
    使用场景:
    - 进程启动时间
    - 总的磁盘读写字节数
    - 系统级别的计数器
    """
    logger.info("\n=== ObservableCounter Example ===")
    
    meter = metrics.get_meter("observable-counter-demo")
    
    # 模拟系统计数器
    bytes_read = [0]  # 使用列表以便在闭包中修改
    
    def get_disk_reads(options) -> Iterable[metrics.Observation]:
        """磁盘读取字节数回调"""
        bytes_read[0] += random.randint(1000, 10000)  # 持续增长
        return [metrics.Observation(bytes_read[0], {"disk": "sda"})]
    
    # 创建ObservableCounter
    disk_reads = meter.create_observable_counter(
        name="system.disk.read.bytes",
        callbacks=[get_disk_reads],
        description="Total bytes read from disk",
        unit="bytes"
    )
    
    logger.info("ObservableCounter metrics configured")


def complete_application_example():
    """
    完整应用示例 - 综合使用各种Metrics
    """
    logger.info("\n=== Complete Application Example ===")
    
    meter = metrics.get_meter("app-demo")
    
    # 1. Counters - 计数事件
    requests_total = meter.create_counter(
        "app.requests.total",
        description="Total requests",
        unit="1"
    )
    
    # 2. UpDownCounters - 跟踪当前状态
    active_users = meter.create_up_down_counter(
        "app.users.active",
        description="Currently active users",
        unit="users"
    )
    
    # 3. Histograms - 记录分布
    processing_time = meter.create_histogram(
        "app.processing.duration",
        description="Processing time",
        unit="ms"
    )
    
    # 4. ObservableGauges - 定期采样
    def get_cache_hit_ratio(options) -> Iterable[metrics.Observation]:
        ratio = random.uniform(0.7, 0.95)  # 70-95%缓存命中率
        return [metrics.Observation(ratio, {"cache": "redis"})]
    
    cache_hit_ratio = meter.create_observable_gauge(
        "app.cache.hit_ratio",
        callbacks=[get_cache_hit_ratio],
        description="Cache hit ratio",
        unit="1"
    )
    
    # 模拟应用运行
    logger.info("Simulating application metrics...")
    
    for i in range(10):
        # 请求处理
        requests_total.add(1, {"endpoint": "/api/data", "status": "success"})
        
        # 用户登录/登出
        if i % 3 == 0:
            active_users.add(1, {"region": "us-east-1"})
        elif i % 5 == 0:
            active_users.add(-1, {"region": "us-east-1"})
        
        # 处理时间
        duration = random.uniform(10, 100)
        processing_time.record(duration, {"operation": "data_fetch"})
        
        logger.info(f"  Cycle {i+1}: {duration:.2f}ms")
        time.sleep(0.2)
    
    logger.info("Application metrics recorded")


def main():
    """主函数"""
    print("=" * 80)
    print("Metrics数据模型示例")
    print("=" * 80)
    print()
    
    # 设置Metrics
    provider = setup_metrics("metrics-demo")
    
    try:
        # 1. Counter
        print("1. Counter - Monotonic increasing counter")
        print("-" * 80)
        counter_example()
        
        # 2. UpDownCounter
        print("\n2. UpDownCounter - Can increase and decrease")
        print("-" * 80)
        updowncounter_example()
        
        # 3. Histogram
        print("\n3. Histogram - Distribution of values")
        print("-" * 80)
        histogram_example()
        
        # 4. ObservableGauge
        print("\n4. ObservableGauge - Asynchronous current value")
        print("-" * 80)
        observable_gauge_example()
        
        # 5. ObservableCounter
        print("\n5. ObservableCounter - Asynchronous cumulative value")
        print("-" * 80)
        observable_counter_example()
        
        # 6. Complete application
        print("\n6. Complete Application - Using all metrics types")
        print("-" * 80)
        complete_application_example()
        
        # 等待metrics导出
        print("\n⏳ Waiting for metrics export (10 seconds)...")
        time.sleep(11)
        
        print("\n" + "=" * 80)
        print("✅ All Metrics examples completed!")
        print("=" * 80)
        print("\nMetrics类型总结:")
        print("┌────────────────────┬─────────────────────────────────────┐")
        print("│ 类型               │ 使用场景                            │")
        print("├────────────────────┼─────────────────────────────────────┤")
        print("│ Counter            │ 只增不减: 请求数、错误数            │")
        print("│ UpDownCounter      │ 可增可减: 连接数、队列大小          │")
        print("│ Histogram          │ 分布: 延迟、大小                    │")
        print("│ Gauge              │ 当前值: 温度、内存                  │")
        print("│ ObservableGauge    │ 异步当前值: CPU、磁盘               │")
        print("│ ObservableCounter  │ 异步累积值: 系统计数器              │")
        print("└────────────────────┴─────────────────────────────────────┘")
        
    except Exception as e:
        logger.error(f"An error occurred: {e}")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()

