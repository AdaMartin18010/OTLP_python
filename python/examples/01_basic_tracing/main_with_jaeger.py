#!/usr/bin/env python3
"""
基础追踪示例 - 使用Jaeger后端

这个版本将追踪数据发送到Jaeger,而不是控制台。

使用前:
1. 启动Jaeger: docker-compose up -d
2. 运行此脚本: python main_with_jaeger.py
3. 访问Jaeger UI: http://localhost:16686

作者: Python OpenTelemetry示例团队
日期: 2025年10月10日
"""

import time
import random
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource, SERVICE_NAME


def init_telemetry():
    """
    初始化OpenTelemetry SDK - Jaeger版本
    
    关键区别:
    - 使用OTLPSpanExporter而不是ConsoleSpanExporter
    - 配置endpoint指向Jaeger的OTLP接收器
    """
    # 创建Resource
    resource = Resource.create({
        "service.name": "basic-tracing-jaeger",
        "service.version": "1.0.0",
        "deployment.environment": "development",
    })
    
    # 创建TracerProvider
    provider = TracerProvider(resource=resource)
    
    # 创建OTLP导出器
    otlp_exporter = OTLPSpanExporter(
        endpoint="http://localhost:4317",  # Jaeger OTLP gRPC端口
        insecure=True  # 开发环境,不使用TLS
    )
    
    # 添加SpanProcessor
    processor = BatchSpanProcessor(otlp_exporter)
    provider.add_span_processor(processor)
    
    # 设置全局TracerProvider
    trace.set_tracer_provider(provider)
    
    print("✅ OpenTelemetry SDK initialized (Jaeger backend)!")
    print("📊 Jaeger UI: http://localhost:16686")
    print()


def simulate_work(duration: float = 0.1):
    """模拟一些工作"""
    time.sleep(duration)


def do_work():
    """执行业务逻辑"""
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    with tracer.start_as_current_span("main_operation") as span:
        span.set_attribute("operation.type", "demonstration")
        span.set_attribute("operation.id", "12345")
        span.add_event("Processing started")
        
        print("🔄 Main operation started...")
        simulate_work(0.1)
        
        process_data()
        save_result()
        
        span.add_event("Processing completed")
        span.set_attribute("result.status", "success")
        span.set_attribute("result.items_processed", 42)
        
        print("✅ Main operation completed!")
        return "success"


def process_data():
    """处理数据"""
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    with tracer.start_as_current_span("process_data") as span:
        span.set_attribute("data.type", "user_events")
        span.set_attribute("data.size", 1024)
        
        print("  📊 Processing data...")
        simulate_work(0.05)
        
        for i in range(3):
            span.add_event(f"Processed batch {i + 1}")
            simulate_work(0.02)
        
        span.set_attribute("processed.batches", 3)
        print("  ✅ Data processed!")


def save_result():
    """保存结果"""
    tracer = trace.get_tracer(__name__, "1.0.0")
    
    with tracer.start_as_current_span("save_result") as span:
        span.set_attribute("storage.type", "database")
        span.set_attribute("storage.location", "postgresql://localhost")
        
        print("  💾 Saving result...")
        
        try:
            success_rate = 0.9
            if random.random() > success_rate:
                raise Exception("Database connection timeout")
            
            simulate_work(0.03)
            span.set_attribute("save.status", "success")
            span.set_status(trace.Status(trace.StatusCode.OK))
            print("  ✅ Result saved!")
            
        except Exception as e:
            span.record_exception(e)
            span.set_status(
                trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                )
            )
            print(f"  ❌ Save failed: {e}")


def main():
    """主函数"""
    print("=" * 60)
    print("🚀 OpenTelemetry Python - 基础追踪示例 (Jaeger版)")
    print("=" * 60)
    print()
    
    # 初始化
    init_telemetry()
    
    # 执行多次,生成更多追踪数据
    for i in range(3):
        print(f"📋 Execution #{i + 1}...")
        print("-" * 60)
        result = do_work()
        print("-" * 60)
        print(f"📊 Result: {result}")
        print()
        time.sleep(1)
    
    # 优雅关闭
    print("🔄 Shutting down TracerProvider...")
    trace.get_tracer_provider().shutdown()
    print("✅ Shutdown complete!")
    print()
    
    print("=" * 60)
    print("✨ 示例完成!")
    print("=" * 60)
    print()
    print("📊 查看追踪数据:")
    print("  1. 访问 http://localhost:16686")
    print("  2. 选择服务: basic-tracing-jaeger")
    print("  3. 点击 'Find Traces'")
    print("  4. 点击任意追踪查看详情")
    print()


if __name__ == "__main__":
    main()

