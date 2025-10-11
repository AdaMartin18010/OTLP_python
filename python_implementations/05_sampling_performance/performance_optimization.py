"""
性能优化 (Performance Optimization)

OpenTelemetry的性能优化技巧和最佳实践。

关键优化点:
- 批处理 (Batching)
- 异步导出 (Async Export)
- 资源池 (Resource Pooling)
- 属性限制 (Attribute Limits)
- 采样 (Sampling)

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import time
import asyncio
from typing import Dict, Any
from concurrent.futures import ThreadPoolExecutor
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    ConsoleSpanExporter,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    PeriodicExportingMetricReader,
    ConsoleMetricExporter,
)
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
import logging

logger = logging.getLogger(__name__)


# === 批处理优化 ===

def demo_batch_vs_simple():
    """
    演示BatchProcessor vs SimpleProcessor的性能差异
    
    BatchProcessor: 批量导出,性能更好
    SimpleProcessor: 立即导出,延迟更低但吞吐量差
    """
    print("\n=== BatchProcessor vs SimpleProcessor ===")
    
    # 测试SimpleProcessor
    print("\n1. SimpleProcessor (immediate export)")
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "simple-processor"})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer(__name__)
    
    start_time = time.time()
    for i in range(100):
        with tracer.start_as_current_span(f"simple-span-{i}"):
            pass
    simple_duration = time.time() - start_time
    provider.shutdown()
    
    print(f"SimpleProcessor: 100 spans in {simple_duration:.3f}s")
    
    # 测试BatchProcessor
    print("\n2. BatchProcessor (batch export)")
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "batch-processor"})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(
        ConsoleSpanExporter(),
        max_export_batch_size=50,  # 每批50个
        schedule_delay_millis=1000,  # 每1秒导出
    ))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer(__name__)
    
    start_time = time.time()
    for i in range(100):
        with tracer.start_as_current_span(f"batch-span-{i}"):
            pass
    batch_duration = time.time() - start_time
    provider.force_flush()
    provider.shutdown()
    
    print(f"BatchProcessor: 100 spans in {batch_duration:.3f}s")
    print(f"Speedup: {simple_duration/batch_duration:.1f}x faster")


def demo_batch_size_tuning():
    """
    演示不同batch size的性能影响
    
    batch_size越大,吞吐量越高,但内存使用也越大
    """
    print("\n=== Batch Size Tuning ===")
    
    batch_sizes = [10, 50, 100, 500]
    
    for batch_size in batch_sizes:
        resource = Resource.create({ResourceAttributes.SERVICE_NAME: f"batch-{batch_size}"})
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(BatchSpanProcessor(
            ConsoleSpanExporter(),
            max_export_batch_size=batch_size,
            schedule_delay_millis=5000,
        ))
        trace.set_tracer_provider(provider)
        tracer = trace.get_tracer(__name__)
        
        start_time = time.time()
        for i in range(1000):
            with tracer.start_as_current_span(f"span-{i}"):
                pass
        duration = time.time() - start_time
        
        provider.force_flush()
        provider.shutdown()
        
        throughput = 1000 / duration
        print(f"Batch size {batch_size:>3}: {duration:.3f}s ({throughput:.0f} spans/s)")


# === 异步处理 ===

async def async_operation(tracer: trace.Tracer, index: int):
    """异步操作示例"""
    with tracer.start_as_current_span(f"async-operation-{index}") as span:
        span.set_attribute("index", index)
        await asyncio.sleep(0.01)  # 模拟异步IO


async def demo_async_tracing():
    """
    演示异步环境中的tracing
    
    OpenTelemetry自动处理异步上下文传播
    """
    print("\n=== Async Tracing ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "async-demo"})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer(__name__)
    
    # 并发执行异步操作
    start_time = time.time()
    tasks = [async_operation(tracer, i) for i in range(100)]
    await asyncio.gather(*tasks)
    duration = time.time() - start_time
    
    provider.force_flush()
    provider.shutdown()
    
    print(f"Async: 100 operations in {duration:.3f}s")


# === 属性优化 ===

def demo_attribute_limits():
    """
    演示属性数量和大小的限制
    
    过多或过大的属性会影响性能
    """
    print("\n=== Attribute Limits ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "attr-limits"})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer(__name__)
    
    # 测试1: 少量属性
    print("\n1. Few attributes (5)")
    start_time = time.time()
    for i in range(1000):
        with tracer.start_as_current_span(f"span-{i}") as span:
            for j in range(5):
                span.set_attribute(f"attr_{j}", f"value_{j}")
    few_duration = time.time() - start_time
    print(f"Few attributes: {few_duration:.3f}s")
    
    # 测试2: 大量属性
    print("\n2. Many attributes (50)")
    start_time = time.time()
    for i in range(1000):
        with tracer.start_as_current_span(f"span-{i}") as span:
            for j in range(50):
                span.set_attribute(f"attr_{j}", f"value_{j}")
    many_duration = time.time() - start_time
    print(f"Many attributes: {many_duration:.3f}s")
    print(f"Overhead: {(many_duration / few_duration - 1) * 100:.1f}%")
    
    provider.force_flush()
    provider.shutdown()


def demo_attribute_value_optimization():
    """
    演示属性值大小的影响
    """
    print("\n=== Attribute Value Size ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "attr-value-size"})
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    tracer = trace.get_tracer(__name__)
    
    # 小值
    print("\n1. Small values (10 chars)")
    start_time = time.time()
    for i in range(1000):
        with tracer.start_as_current_span(f"span-{i}") as span:
            span.set_attribute("data", "a" * 10)
    small_duration = time.time() - start_time
    print(f"Small values: {small_duration:.3f}s")
    
    # 大值
    print("\n2. Large values (1000 chars)")
    start_time = time.time()
    for i in range(1000):
        with tracer.start_as_current_span(f"span-{i}") as span:
            span.set_attribute("data", "a" * 1000)
    large_duration = time.time() - start_time
    print(f"Large values: {large_duration:.3f}s")
    print(f"Overhead: {(large_duration / small_duration - 1) * 100:.1f}%")
    
    provider.force_flush()
    provider.shutdown()


# === Metrics性能优化 ===

def demo_metrics_performance():
    """
    演示Metrics的性能优化
    
    关键点:
    - 使用合适的导出间隔
    - 避免高基数属性
    - 使用Histogram代替多个Counter
    """
    print("\n=== Metrics Performance ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "metrics-perf"})
    
    # 测试1: 短导出间隔 (10秒)
    print("\n1. Short export interval (10s)")
    reader = PeriodicExportingMetricReader(
        ConsoleMetricExporter(),
        export_interval_millis=10000
    )
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    meter = provider.get_meter(__name__)
    
    counter = meter.create_counter("requests.total")
    
    start_time = time.time()
    for i in range(10000):
        counter.add(1, {"endpoint": f"/api/endpoint-{i % 10}"})  # 10种不同endpoint
    duration = time.time() - start_time
    
    provider.force_flush()
    provider.shutdown()
    print(f"Short interval: {duration:.3f}s")
    
    # 测试2: 长导出间隔 (60秒)
    print("\n2. Long export interval (60s)")
    reader = PeriodicExportingMetricReader(
        ConsoleMetricExporter(),
        export_interval_millis=60000
    )
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    meter = provider.get_meter(__name__)
    
    counter = meter.create_counter("requests.total")
    
    start_time = time.time()
    for i in range(10000):
        counter.add(1, {"endpoint": f"/api/endpoint-{i % 10}"})
    duration2 = time.time() - start_time
    
    provider.force_flush()
    provider.shutdown()
    print(f"Long interval: {duration2:.3f}s")
    print(f"Speedup: {duration/duration2:.1f}x faster")


def demo_high_cardinality_problem():
    """
    演示高基数属性问题
    
    高基数属性(如user_id)会导致大量时间序列,影响性能
    """
    print("\n=== High Cardinality Problem ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "cardinality"})
    
    # 低基数 (10种值)
    print("\n1. Low cardinality (10 unique values)")
    reader = PeriodicExportingMetricReader(
        ConsoleMetricExporter(),
        export_interval_millis=60000
    )
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    meter = provider.get_meter(__name__)
    
    counter = meter.create_counter("requests.low_card")
    
    start_time = time.time()
    for i in range(10000):
        counter.add(1, {"endpoint": f"/api/{i % 10}"})  # 只有10种不同值
    low_card_duration = time.time() - start_time
    
    provider.force_flush()
    provider.shutdown()
    print(f"Low cardinality: {low_card_duration:.3f}s")
    
    # 高基数 (1000种值)
    print("\n2. High cardinality (1000 unique values)")
    reader = PeriodicExportingMetricReader(
        ConsoleMetricExporter(),
        export_interval_millis=60000
    )
    provider = MeterProvider(resource=resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    meter = provider.get_meter(__name__)
    
    counter = meter.create_counter("requests.high_card")
    
    start_time = time.time()
    for i in range(10000):
        counter.add(1, {"user_id": f"user-{i % 1000}"})  # 1000种不同值
    high_card_duration = time.time() - start_time
    
    provider.force_flush()
    provider.shutdown()
    print(f"High cardinality: {high_card_duration:.3f}s")
    print(f"Overhead: {(high_card_duration / low_card_duration - 1) * 100:.1f}%")


# === 最佳实践总结 ===

def print_best_practices():
    """打印性能优化最佳实践"""
    print("\n" + "=" * 80)
    print("性能优化最佳实践")
    print("=" * 80)
    
    print("\n1. 批处理 (Batching)")
    print("   ✅ 使用BatchSpanProcessor而非SimpleSpanProcessor")
    print("   ✅ 根据流量调整batch_size: 低流量128, 中流量512, 高流量1024")
    print("   ✅ 调整schedule_delay: 低延迟5s, 平衡10s, 高吞吐30s")
    
    print("\n2. 采样 (Sampling)")
    print("   ✅ 开发环境: AlwaysOn (100%)")
    print("   ✅ 生产环境: 根据流量选择采样率")
    print("      - 低流量: 10-50%")
    print("      - 中流量: 1-10%")
    print("      - 高流量: 0.1-1% 或使用RateLimiting")
    print("   ✅ 使用ErrorSampler确保错误总是被采样")
    
    print("\n3. 属性优化 (Attributes)")
    print("   ✅ 限制属性数量 (<20个)")
    print("   ✅ 限制属性值大小 (<1KB)")
    print("   ✅ 避免在属性中放敏感数据")
    print("   ✅ 使用标准语义约定")
    
    print("\n4. Metrics优化")
    print("   ✅ 避免高基数属性(如user_id, session_id)")
    print("   ✅ 使用合理的导出间隔(30-60秒)")
    print("   ✅ 使用Histogram而非多个Counter")
    print("   ✅ 对高频Metrics使用聚合")
    
    print("\n5. 资源使用")
    print("   ✅ 启用资源自动检测")
    print("   ✅ 复用Tracer和Meter实例")
    print("   ✅ 应用启动时初始化SDK一次")
    print("   ✅ 应用关闭时清理资源")
    
    print("\n6. 网络优化")
    print("   ✅ 使用OTLP gRPC(更高效)")
    print("   ✅ 启用压缩(gzip)")
    print("   ✅ 使用本地Collector而非直连后端")
    print("   ✅ 配置合理的超时和重试")
    
    print("\n7. 开发 vs 生产")
    print("   ┌─────────────┬──────────────┬──────────────┐")
    print("   │   配置      │    开发环境  │   生产环境   │")
    print("   ├─────────────┼──────────────┼──────────────┤")
    print("   │ 采样率      │    100%      │   1-10%      │")
    print("   │ 导出器      │   Console    │   OTLP       │")
    print("   │ Batch size  │    128       │   512-1024   │")
    print("   │ 导出间隔    │    5s        │   10-30s     │")
    print("   └─────────────┴──────────────┴──────────────┘")


def main():
    """主函数"""
    logging.basicConfig(level=logging.WARNING)  # 减少日志输出
    
    print("=" * 80)
    print("性能优化示例")
    print("=" * 80)
    
    # 1. 批处理 vs 简单处理
    print("\n1. Batch vs Simple Processor")
    print("-" * 80)
    demo_batch_vs_simple()
    
    # 2. 批大小调优
    print("\n2. Batch Size Tuning")
    print("-" * 80)
    demo_batch_size_tuning()
    
    # 3. 异步tracing
    print("\n3. Async Tracing")
    print("-" * 80)
    asyncio.run(demo_async_tracing())
    
    # 4. 属性限制
    print("\n4. Attribute Limits")
    print("-" * 80)
    demo_attribute_limits()
    
    # 5. 属性值大小
    print("\n5. Attribute Value Size")
    print("-" * 80)
    demo_attribute_value_optimization()
    
    # 6. Metrics性能
    print("\n6. Metrics Performance")
    print("-" * 80)
    demo_metrics_performance()
    
    # 7. 高基数问题
    print("\n7. High Cardinality Problem")
    print("-" * 80)
    demo_high_cardinality_problem()
    
    # 8. 最佳实践
    print_best_practices()
    
    print("\n" + "=" * 80)
    print("✅ All performance optimization examples completed!")
    print("=" * 80)


if __name__ == "__main__":
    main()

