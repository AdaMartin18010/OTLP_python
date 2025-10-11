#!/usr/bin/env python3
"""
最简单的gRPC Trace导出示例

这个示例展示如何使用OpenTelemetry SDK通过gRPC导出Trace数据到OTLP Collector

运行前提:
1. 启动OTLP Collector (docker run -p 4317:4317 otel/opentelemetry-collector)
2. 安装依赖: pip install opentelemetry-api opentelemetry-sdk opentelemetry-exporter-otlp-proto-grpc

运行:
python 01_simple_trace.py
"""

import time
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource


def main() -> None:
    """主函数"""
    print("=== OTLP gRPC Trace导出示例 ===\n")
    
    # 1. 创建Resource (描述服务信息)
    resource = Resource.create({
        "service.name": "simple-grpc-example",
        "service.version": "1.0.0",
        "deployment.environment": "development",
    })
    
    # 2. 创建TracerProvider
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)
    
    # 3. 配置OTLP gRPC导出器
    otlp_exporter = OTLPSpanExporter(
        endpoint="localhost:4317",  # gRPC端点
        insecure=True,              # 不使用TLS
        timeout=30,                 # 30秒超时
        compression="gzip",         # 启用gzip压缩
    )
    
    # 4. 添加批处理器 (提升性能)
    batch_processor = BatchSpanProcessor(
        otlp_exporter,
        max_queue_size=2048,         # 最大队列大小
        max_export_batch_size=512,   # 每批最多512个span
        schedule_delay_millis=5000,  # 每5秒导出一次
    )
    provider.add_span_processor(batch_processor)
    
    # 可选: 同时输出到控制台 (用于调试)
    console_exporter = ConsoleSpanExporter()
    provider.add_span_processor(BatchSpanProcessor(console_exporter))
    
    # 5. 获取Tracer
    tracer = trace.get_tracer(__name__)
    
    # 6. 创建Span
    print("正在创建Trace...")
    
    with tracer.start_as_current_span("main-operation") as root_span:
        root_span.set_attribute("user.id", "12345")
        root_span.set_attribute("http.method", "GET")
        root_span.set_attribute("http.url", "https://api.example.com/users/12345")
        
        print("  └─ 主操作开始")
        time.sleep(0.1)  # 模拟处理时间
        
        # 创建子Span
        with tracer.start_as_current_span("database-query") as db_span:
            db_span.set_attribute("db.system", "postgresql")
            db_span.set_attribute("db.statement", "SELECT * FROM users WHERE id = $1")
            db_span.set_attribute("db.name", "production")
            
            print("     └─ 数据库查询")
            time.sleep(0.05)
            
            db_span.add_event("Query executed successfully")
        
        # 创建另一个子Span
        with tracer.start_as_current_span("cache-lookup") as cache_span:
            cache_span.set_attribute("cache.system", "redis")
            cache_span.set_attribute("cache.key", "user:12345")
            cache_span.set_attribute("cache.hit", True)
            
            print("     └─ 缓存查询 (命中)")
            time.sleep(0.02)
        
        root_span.add_event("Operation completed successfully")
        print("  └─ 主操作完成\n")
    
    # 7. 等待导出完成
    print("等待Span导出到Collector...")
    time.sleep(2)  # 等待批处理器导出
    
    # 8. 关闭
    provider.shutdown()
    
    print("✅ Trace已成功导出到 localhost:4317")
    print("\n提示:")
    print("  - 如果看到错误,请确保OTLP Collector正在运行")
    print("  - 运行Collector: docker run -p 4317:4317 otel/opentelemetry-collector")
    print("  - 或使用Jaeger all-in-one: docker run -p 4317:4317 -p 16686:16686 jaegertracing/all-in-one")
    print("  - 访问 http://localhost:16686 查看Jaeger UI")


if __name__ == "__main__":
    main()

