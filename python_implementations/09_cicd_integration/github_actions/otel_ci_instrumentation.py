"""
GitHub Actions CI/CD OpenTelemetry Instrumentation

这个模块提供CI/CD流水线的可观测性:
- 构建过程追踪
- 测试执行监控
- 部署流程追踪
- CI/CD性能指标
- 失败原因分析

Author: OTLP Python实现团队
Date: 2025-10-10
Python Version: 3.11+
"""

import os
import time
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.semconv.trace import SpanAttributes


logger = logging.getLogger(__name__)


class CIStage(str, Enum):
    """CI/CD阶段"""
    CHECKOUT = "checkout"
    BUILD = "build"
    TEST = "test"
    LINT = "lint"
    SECURITY_SCAN = "security_scan"
    DEPLOY = "deploy"
    ROLLBACK = "rollback"


@dataclass
class CIContext:
    """CI/CD上下文信息"""
    
    # CI平台信息
    ci_platform: str = "github-actions"  # github-actions, gitlab-ci, jenkins
    ci_pipeline_id: Optional[str] = None
    ci_pipeline_url: Optional[str] = None
    ci_job_id: Optional[str] = None
    ci_job_name: Optional[str] = None
    
    # Git信息
    git_repository: Optional[str] = None
    git_branch: Optional[str] = None
    git_commit_sha: Optional[str] = None
    git_commit_message: Optional[str] = None
    git_author: Optional[str] = None
    
    # 构建信息
    build_number: Optional[str] = None
    build_status: Optional[str] = None
    
    # 环境信息
    environment: str = "ci"
    runner_os: Optional[str] = None
    runner_arch: Optional[str] = None
    
    @classmethod
    def from_github_actions(cls) -> 'CIContext':
        """从GitHub Actions环境变量创建上下文"""
        return cls(
            ci_platform="github-actions",
            ci_pipeline_id=os.getenv("GITHUB_RUN_ID"),
            ci_pipeline_url=f"{os.getenv('GITHUB_SERVER_URL')}/{os.getenv('GITHUB_REPOSITORY')}/actions/runs/{os.getenv('GITHUB_RUN_ID')}",
            ci_job_id=os.getenv("GITHUB_JOB"),
            ci_job_name=os.getenv("GITHUB_WORKFLOW"),
            git_repository=os.getenv("GITHUB_REPOSITORY"),
            git_branch=os.getenv("GITHUB_REF_NAME"),
            git_commit_sha=os.getenv("GITHUB_SHA"),
            git_commit_message=os.getenv("GITHUB_EVENT_HEAD_COMMIT_MESSAGE"),
            git_author=os.getenv("GITHUB_ACTOR"),
            build_number=os.getenv("GITHUB_RUN_NUMBER"),
            environment="ci",
            runner_os=os.getenv("RUNNER_OS"),
            runner_arch=os.getenv("RUNNER_ARCH"),
        )
    
    @classmethod
    def from_gitlab_ci(cls) -> 'CIContext':
        """从GitLab CI环境变量创建上下文"""
        return cls(
            ci_platform="gitlab-ci",
            ci_pipeline_id=os.getenv("CI_PIPELINE_ID"),
            ci_pipeline_url=os.getenv("CI_PIPELINE_URL"),
            ci_job_id=os.getenv("CI_JOB_ID"),
            ci_job_name=os.getenv("CI_JOB_NAME"),
            git_repository=os.getenv("CI_PROJECT_PATH"),
            git_branch=os.getenv("CI_COMMIT_BRANCH"),
            git_commit_sha=os.getenv("CI_COMMIT_SHA"),
            git_commit_message=os.getenv("CI_COMMIT_MESSAGE"),
            git_author=os.getenv("GITLAB_USER_NAME"),
            build_number=os.getenv("CI_PIPELINE_IID"),
            environment="ci",
            runner_os=os.getenv("CI_RUNNER_TAGS"),
        )
    
    @classmethod
    def detect(cls) -> 'CIContext':
        """自动检测CI环境"""
        if os.getenv("GITHUB_ACTIONS"):
            return cls.from_github_actions()
        elif os.getenv("GITLAB_CI"):
            return cls.from_gitlab_ci()
        else:
            return cls()


class CITelemetry:
    """
    CI/CD遥测管理器
    
    提供CI/CD流水线的完整可观测性。
    
    Example:
        >>> ci_telemetry = CITelemetry()
        >>> ci_telemetry.initialize()
        >>> 
        >>> with ci_telemetry.stage_span(CIStage.BUILD) as span:
        ...     # Your build logic
        ...     span.set_attribute("build.artifacts", 5)
    """
    
    def __init__(
        self,
        context: Optional[CIContext] = None,
        otlp_endpoint: str = "localhost:4317",
        service_name: str = "ci-pipeline",
    ):
        """
        初始化CI遥测
        
        Args:
            context: CI上下文(如果为None,自动检测)
            otlp_endpoint: OTLP Collector端点
            service_name: 服务名称
        """
        self.context = context or CIContext.detect()
        self.otlp_endpoint = otlp_endpoint
        self.service_name = service_name
        
        self._tracer: Optional[trace.Tracer] = None
        self._meter: Optional[metrics.Meter] = None
        self._pipeline_start_time: Optional[float] = None
        
        # Metrics
        self._stage_duration: Optional[metrics.Histogram] = None
        self._stage_counter: Optional[metrics.Counter] = None
        self._test_counter: Optional[metrics.Counter] = None
        
        logger.info(f"CITelemetry created for {self.context.ci_platform}")
    
    def _create_resource(self) -> Resource:
        """创建Resource"""
        attributes = {
            ResourceAttributes.SERVICE_NAME: self.service_name,
            ResourceAttributes.SERVICE_VERSION: self.context.build_number or "unknown",
            ResourceAttributes.DEPLOYMENT_ENVIRONMENT: self.context.environment,
            
            # CI/CD attributes
            "ci.platform": self.context.ci_platform,
            "ci.pipeline.id": self.context.ci_pipeline_id,
            "ci.pipeline.url": self.context.ci_pipeline_url,
            "ci.job.id": self.context.ci_job_id,
            "ci.job.name": self.context.ci_job_name,
            
            # Git attributes
            "vcs.repository": self.context.git_repository,
            "vcs.branch": self.context.git_branch,
            "vcs.commit.sha": self.context.git_commit_sha,
            "vcs.commit.message": self.context.git_commit_message,
            "vcs.commit.author": self.context.git_author,
            
            # Runner attributes
            "host.os": self.context.runner_os,
            "host.arch": self.context.runner_arch,
        }
        
        # 移除None值
        attributes = {k: v for k, v in attributes.items() if v is not None}
        
        return Resource.create(attributes)
    
    def initialize(self):
        """初始化遥测"""
        logger.info("Initializing CI/CD telemetry...")
        
        resource = self._create_resource()
        
        # 设置TracerProvider
        try:
            from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
            span_exporter = OTLPSpanExporter(endpoint=self.otlp_endpoint, insecure=True)
        except ImportError:
            logger.warning("OTLP exporter not available, using console")
            span_exporter = ConsoleSpanExporter()
        
        tracer_provider = TracerProvider(resource=resource)
        tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
        trace.set_tracer_provider(tracer_provider)
        
        self._tracer = trace.get_tracer(__name__)
        
        # 设置MeterProvider
        try:
            from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
            metric_exporter = OTLPMetricExporter(endpoint=self.otlp_endpoint, insecure=True)
        except ImportError:
            metric_exporter = ConsoleMetricExporter()
        
        metric_reader = PeriodicExportingMetricReader(metric_exporter, export_interval_millis=30000)
        meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
        metrics.set_meter_provider(meter_provider)
        
        self._meter = metrics.get_meter(__name__)
        
        # 创建metrics
        self._stage_duration = self._meter.create_histogram(
            "ci.stage.duration",
            description="CI stage duration in seconds",
            unit="s"
        )
        
        self._stage_counter = self._meter.create_counter(
            "ci.stage.count",
            description="CI stage execution count",
            unit="1"
        )
        
        self._test_counter = self._meter.create_counter(
            "ci.test.count",
            description="Test execution count",
            unit="1"
        )
        
        self._build_size_histogram = self._meter.create_histogram(
            "ci.build.size",
            description="Build artifact size",
            unit="bytes"
        )
        
        logger.info("✅ CI/CD telemetry initialized")
    
    def start_pipeline(self, pipeline_name: str = "main") -> trace.Span:
        """
        开始流水线追踪
        
        Args:
            pipeline_name: 流水线名称
        
        Returns:
            Pipeline根Span
        """
        if not self._tracer:
            raise RuntimeError("CITelemetry not initialized")
        
        self._pipeline_start_time = time.time()
        
        span = self._tracer.start_span(
            f"pipeline.{pipeline_name}",
            kind=trace.SpanKind.INTERNAL
        )
        
        # 添加pipeline属性
        span.set_attribute("ci.pipeline.name", pipeline_name)
        span.set_attribute("ci.pipeline.start_time", datetime.now().isoformat())
        
        return span
    
    def stage_span(self, stage: CIStage, parent_span: Optional[trace.Span] = None):
        """
        创建stage span的上下文管理器
        
        Args:
            stage: CI阶段
            parent_span: 父Span
        
        Example:
            >>> with ci_telemetry.stage_span(CIStage.BUILD) as span:
            ...     # Build logic
            ...     span.set_attribute("build.success", True)
        """
        if not self._tracer:
            raise RuntimeError("CITelemetry not initialized")
        
        return CIStageSpan(
            tracer=self._tracer,
            stage=stage,
            stage_duration_histogram=self._stage_duration,
            stage_counter=self._stage_counter,
            parent_span=parent_span
        )
    
    def record_test_results(
        self,
        total: int,
        passed: int,
        failed: int,
        skipped: int = 0,
        duration_seconds: float = 0.0,
        test_suite: str = "default"
    ):
        """
        记录测试结果
        
        Args:
            total: 总测试数
            passed: 通过数
            failed: 失败数
            skipped: 跳过数
            duration_seconds: 执行时间(秒)
            test_suite: 测试套件名称
        """
        if not self._test_counter:
            return
        
        attrs = {"test.suite": test_suite, "test.status": "passed"}
        self._test_counter.add(passed, attrs)
        
        attrs["test.status"] = "failed"
        self._test_counter.add(failed, attrs)
        
        attrs["test.status"] = "skipped"
        self._test_counter.add(skipped, attrs)
        
        logger.info(
            f"Test results: {passed}/{total} passed, {failed} failed, "
            f"{skipped} skipped in {duration_seconds:.2f}s"
        )
    
    def record_build_artifact(self, artifact_name: str, size_bytes: int):
        """
        记录构建产物
        
        Args:
            artifact_name: 产物名称
            size_bytes: 大小(字节)
        """
        if not self._build_size_histogram:
            return
        
        self._build_size_histogram.record(
            size_bytes,
            {"artifact.name": artifact_name}
        )
        
        logger.info(f"Build artifact: {artifact_name}, size: {size_bytes / 1024 / 1024:.2f} MB")
    
    def shutdown(self):
        """关闭遥测"""
        tracer_provider = trace.get_tracer_provider()
        if hasattr(tracer_provider, 'shutdown'):
            tracer_provider.shutdown()
        
        meter_provider = metrics.get_meter_provider()
        if hasattr(meter_provider, 'shutdown'):
            meter_provider.shutdown()
        
        logger.info("CI/CD telemetry shut down")


class CIStageSpan:
    """CI阶段Span上下文管理器"""
    
    def __init__(
        self,
        tracer: trace.Tracer,
        stage: CIStage,
        stage_duration_histogram: metrics.Histogram,
        stage_counter: metrics.Counter,
        parent_span: Optional[trace.Span] = None
    ):
        self.tracer = tracer
        self.stage = stage
        self.stage_duration_histogram = stage_duration_histogram
        self.stage_counter = stage_counter
        self.parent_span = parent_span
        self.span: Optional[trace.Span] = None
        self.start_time: Optional[float] = None
    
    def __enter__(self) -> trace.Span:
        """进入上下文"""
        self.start_time = time.time()
        
        context = trace.set_span_in_context(self.parent_span) if self.parent_span else None
        
        self.span = self.tracer.start_span(
            f"ci.stage.{self.stage.value}",
            context=context,
            kind=trace.SpanKind.INTERNAL
        )
        
        self.span.set_attribute("ci.stage.name", self.stage.value)
        self.span.set_attribute("ci.stage.start_time", datetime.now().isoformat())
        
        # 记录stage开始
        self.stage_counter.add(1, {
            "stage": self.stage.value,
            "status": "started"
        })
        
        return self.span
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """退出上下文"""
        if not self.span or not self.start_time:
            return
        
        duration = time.time() - self.start_time
        
        # 设置状态
        if exc_type:
            self.span.set_status(trace.Status(
                trace.StatusCode.ERROR,
                description=str(exc_val)
            ))
            self.span.record_exception(exc_val)
            status = "failed"
        else:
            self.span.set_status(trace.Status(trace.StatusCode.OK))
            status = "success"
        
        # 记录duration
        self.span.set_attribute("ci.stage.duration", duration)
        self.span.set_attribute("ci.stage.status", status)
        
        # 记录metrics
        self.stage_duration_histogram.record(duration, {
            "stage": self.stage.value,
            "status": status
        })
        
        self.stage_counter.add(1, {
            "stage": self.stage.value,
            "status": status
        })
        
        # 结束span
        self.span.end()


# === 实用函数 ===

def instrument_pytest(ci_telemetry: CITelemetry):
    """
    为pytest添加instrumentation
    
    Example:
        >>> ci_telemetry = CITelemetry()
        >>> ci_telemetry.initialize()
        >>> instrument_pytest(ci_telemetry)
        >>> # 然后运行pytest
    """
    try:
        import pytest
    except ImportError:
        logger.warning("pytest not installed, skipping instrumentation")
        return
    
    class OTelPytestPlugin:
        """OpenTelemetry pytest plugin"""
        
        def __init__(self, ci_telemetry: CITelemetry):
            self.ci_telemetry = ci_telemetry
            self.test_spans: Dict[str, trace.Span] = {}
        
        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_protocol(self, item, nextitem):
            """Hook for each test"""
            tracer = trace.get_tracer(__name__)
            
            with tracer.start_as_current_span(f"test.{item.nodeid}") as span:
                span.set_attribute("test.name", item.name)
                span.set_attribute("test.file", str(item.fspath))
                
                outcome = yield
                
                if outcome.excinfo:
                    span.set_status(trace.Status(trace.StatusCode.ERROR))
                else:
                    span.set_status(trace.Status(trace.StatusCode.OK))
    
    # 注册plugin
    pytest.register_plugin(OTelPytestPlugin(ci_telemetry))
    logger.info("pytest instrumentation registered")


# === 示例用法 ===

if __name__ == "__main__":
    import sys
    import subprocess
    
    logging.basicConfig(level=logging.INFO)
    
    print("=" * 80)
    print("CI/CD OpenTelemetry Instrumentation示例")
    print("=" * 80)
    print()
    
    # 创建CI telemetry
    ci_telemetry = CITelemetry(
        service_name="demo-ci-pipeline",
        otlp_endpoint="localhost:4317"
    )
    ci_telemetry.initialize()
    
    # 开始pipeline
    with ci_telemetry.start_pipeline("main-pipeline") as pipeline_span:
        print("Pipeline started")
        
        # Stage 1: Checkout
        with ci_telemetry.stage_span(CIStage.CHECKOUT, pipeline_span) as span:
            print("  - Checkout code...")
            time.sleep(0.5)
            span.set_attribute("git.files_changed", 15)
        
        # Stage 2: Build
        with ci_telemetry.stage_span(CIStage.BUILD, pipeline_span) as span:
            print("  - Building...")
            time.sleep(1.0)
            span.set_attribute("build.artifacts_created", 3)
            
            # 记录构建产物
            ci_telemetry.record_build_artifact("app.whl", 5 * 1024 * 1024)  # 5MB
        
        # Stage 3: Test
        with ci_telemetry.stage_span(CIStage.TEST, pipeline_span) as span:
            print("  - Running tests...")
            time.sleep(0.8)
            
            # 模拟测试结果
            ci_telemetry.record_test_results(
                total=100,
                passed=95,
                failed=3,
                skipped=2,
                duration_seconds=0.8,
                test_suite="unit_tests"
            )
        
        # Stage 4: Lint
        with ci_telemetry.stage_span(CIStage.LINT, pipeline_span) as span:
            print("  - Linting...")
            time.sleep(0.3)
            span.set_attribute("lint.violations", 5)
        
        # Stage 5: Security Scan
        with ci_telemetry.stage_span(CIStage.SECURITY_SCAN, pipeline_span) as span:
            print("  - Security scanning...")
            time.sleep(0.6)
            span.set_attribute("security.vulnerabilities_found", 0)
        
        # Stage 6: Deploy
        with ci_telemetry.stage_span(CIStage.DEPLOY, pipeline_span) as span:
            print("  - Deploying...")
            time.sleep(0.5)
            span.set_attribute("deploy.environment", "staging")
            span.set_attribute("deploy.version", "1.2.3")
        
        pipeline_span.set_attribute("pipeline.status", "success")
        print("Pipeline completed successfully")
    
    # 清理
    ci_telemetry.shutdown()
    
    print()
    print("=" * 80)
    print("✅ CI/CD instrumentation示例完成!")
    print("=" * 80)
    print()
    print("集成到GitHub Actions:")
    print("""
# .github/workflows/ci.yml
name: CI with OpenTelemetry

on: [push]

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install opentelemetry-api opentelemetry-sdk
          pip install opentelemetry-exporter-otlp-proto-grpc
      
      - name: Run CI with OpenTelemetry
        env:
          OTEL_EXPORTER_OTLP_ENDPOINT: "your-collector:4317"
        run: python otel_ci_instrumentation.py
    """)

