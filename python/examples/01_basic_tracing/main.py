#!/usr/bin/env python3
"""
基础追踪示例 - OpenTelemetry Python

这个示例演示了:
1. 如何初始化OpenTelemetry SDK
2. 如何创建和使用Tracer
3. 如何创建Span并添加属性
4. 如何记录事件和异常
5. 如何导出追踪数据

作者: Python OpenTelemetry示例团队
日期: 2025年10月10日
"""

import time
import random
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
)
from opentelemetry.sdk.resources import Resource


def init_telemetry():
    """
    初始化OpenTelemetry SDK
    
    步骤:
    1. 创建Resource (服务标识)
    2. 创建TracerProvider
    3. 添加SpanProcessor和Exporter
    4. 设置全局TracerProvider
    """
    # 1. 创建Resource
    resource = Resource.create({
        "service.name": "basic-tracing-example",
        "service.version": "1.0.0",
        "deployment.environment": "development",
    })
    
    # 2. 创建TracerProvider
    provider = TracerProvider(resource=resource)
    
    # 3. 添加SpanProcessor
    # 使用ConsoleSpanExporter输出到控制台
    processor = BatchSpanProcessor(ConsoleSpanExporter())
    provider.add_span_processor(processor)
    
    # 4. 设置全局TracerProvider
    trace.set_tracer_provider(provider)
    
    print("✅ OpenTelemetry SDK initialized successfully!")
    print()


def simulate_work(duration: float = 0.1):
    """模拟一些工作"""
    time.sleep(duration)


def do_work():
    """
    执行一些业务逻辑
    
    这个函数演示:
    - 如何创建Span
    - 如何添加属性
    - 如何添加事件
    - 如何设置状态
    """
    # 获取Tracer
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    # 创建主Span
    with tracer.start_as_current_span("main_operation") as span:
        # 设置Span属性
        span.set_attribute("operation.type", "demonstration")
        span.set_attribute("operation.id", "12345")
        
        # 添加事件: 开始处理
        span.add_event("Processing started")
        
        print("🔄 Main operation started...")
        simulate_work(0.1)
        
        # 调用子操作1
        process_data()
        
        # 调用子操作2
        save_result()
        
        # 添加事件: 完成处理
        span.add_event("Processing completed")
        
        # 设置结果属性
        span.set_attribute("result.status", "success")
        span.set_attribute("result.items_processed", 42)
        
        print("✅ Main operation completed!")
        
        return "success"


def process_data():
    """
    处理数据
    
    演示:
    - 创建子Span
    - 父子关系自动建立
    """
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    with tracer.start_as_current_span("process_data") as span:
        span.set_attribute("data.type", "user_events")
        span.set_attribute("data.size", 1024)
        
        print("  📊 Processing data...")
        simulate_work(0.05)
        
        # 模拟数据处理
        for i in range(3):
            span.add_event(f"Processed batch {i + 1}")
            simulate_work(0.02)
        
        span.set_attribute("processed.batches", 3)
        print("  ✅ Data processed!")


def save_result():
    """
    保存结果
    
    演示:
    - 错误处理
    - 记录异常
    """
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    with tracer.start_as_current_span("save_result") as span:
        span.set_attribute("storage.type", "database")
        span.set_attribute("storage.location", "postgresql://localhost")
        
        print("  💾 Saving result...")
        
        try:
            # 模拟可能失败的操作
            success_rate = 0.9
            if random.random() > success_rate:
                raise Exception("Database connection timeout")
            
            simulate_work(0.03)
            
            span.set_attribute("save.status", "success")
            span.set_status(trace.Status(trace.StatusCode.OK))
            print("  ✅ Result saved!")
            
        except Exception as e:
            # 记录异常
            span.record_exception(e)
            span.set_status(
                trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                )
            )
            print(f"  ❌ Save failed: {e}")
            print("  🔄 Will retry in production...")


def demonstrate_span_kinds():
    """
    演示不同的SpanKind
    
    SpanKind说明:
    - INTERNAL: 内部操作 (默认)
    - SERVER: HTTP服务端
    - CLIENT: HTTP客户端
    - PRODUCER: 消息生产者
    - CONSUMER: 消息消费者
    """
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    print("\n🎯 Demonstrating SpanKinds...")
    
    # INTERNAL (默认)
    with tracer.start_as_current_span(
        "internal_operation",
        kind=trace.SpanKind.INTERNAL
    ) as span:
        span.set_attribute("span.kind", "INTERNAL")
        print("  📍 INTERNAL span created")
        simulate_work(0.01)
    
    # CLIENT
    with tracer.start_as_current_span(
        "http_request",
        kind=trace.SpanKind.CLIENT
    ) as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.url", "https://api.example.com")
        print("  📡 CLIENT span created")
        simulate_work(0.02)
    
    # SERVER (模拟)
    with tracer.start_as_current_span(
        "handle_request",
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("http.method", "POST")
        span.set_attribute("http.route", "/api/users")
        print("  🖥️  SERVER span created")
        simulate_work(0.02)
    
    print("✅ SpanKind demonstration completed!")


def main():
    """主函数"""
    print("=" * 60)
    print("🚀 OpenTelemetry Python - 基础追踪示例")
    print("=" * 60)
    print()
    
    # 初始化OpenTelemetry
    init_telemetry()
    
    # 执行主要业务逻辑
    print("📋 Executing main workflow...")
    print("-" * 60)
    result = do_work()
    print("-" * 60)
    print(f"📊 Result: {result}")
    print()
    
    # 演示不同的SpanKind
    demonstrate_span_kinds()
    print()
    
    # 优雅关闭
    print("🔄 Shutting down TracerProvider...")
    trace.get_tracer_provider().shutdown()
    print("✅ Shutdown complete!")
    print()
    
    print("=" * 60)
    print("✨ 示例完成! 查看上方的追踪输出")
    print("=" * 60)
    print()
    print("💡 提示:")
    print("  - 查看输出中的 trace_id 和 span_id")
    print("  - 注意父子Span的关系 (parent_id)")
    print("  - 观察Span的属性和事件")
    print("  - 检查错误处理的输出")
    print()


if __name__ == "__main__":
    main()

