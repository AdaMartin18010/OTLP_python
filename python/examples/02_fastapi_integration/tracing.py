"""
OpenTelemetry追踪配置
"""
import os
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION, SERVICE_NAMESPACE
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor


def init_tracing(app, engine):
    """
    初始化OpenTelemetry追踪
    
    Args:
        app: FastAPI应用实例
        engine: SQLAlchemy引擎实例
    """
    print("🚀 Initializing OpenTelemetry...")
    
    # 1. 配置Resource (服务标识)
    resource = Resource.create({
        SERVICE_NAME: os.getenv("OTEL_SERVICE_NAME", "fastapi-otlp-demo"),
        SERVICE_VERSION: os.getenv("OTEL_SERVICE_VERSION", "1.0.0"),
        SERVICE_NAMESPACE: os.getenv("OTEL_SERVICE_NAMESPACE", "production"),
        "deployment.environment": os.getenv("ENVIRONMENT", "development"),
    })
    
    # 2. 配置TracerProvider
    provider = TracerProvider(resource=resource)
    
    # 3. 配置OTLP Exporter
    otlp_exporter = OTLPSpanExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317"),
        insecure=True  # 生产环境应使用TLS
    )
    
    # 4. 添加BatchSpanProcessor (批量导出,性能更好)
    span_processor = BatchSpanProcessor(otlp_exporter)
    provider.add_span_processor(span_processor)
    
    # 5. 设置全局TracerProvider
    trace.set_tracer_provider(provider)
    
    # 6. 自动插桩 - FastAPI
    FastAPIInstrumentor.instrument_app(app)
    print("  ✅ FastAPI instrumented")
    
    # 7. 自动插桩 - SQLAlchemy
    SQLAlchemyInstrumentor().instrument(
        engine=engine,
        enable_commenter=True  # 在SQL注释中添加trace信息
    )
    print("  ✅ SQLAlchemy instrumented")
    
    # 8. 自动插桩 - Redis
    RedisInstrumentor().instrument()
    print("  ✅ Redis instrumented")
    
    # 9. 自动插桩 - httpx
    HTTPXClientInstrumentor().instrument()
    print("  ✅ httpx instrumented")
    
    print("✅ OpenTelemetry initialization complete!")
    print(f"📊 Traces will be sent to: {os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT', 'http://localhost:4317')}")
    
    return trace.get_tracer(__name__)

