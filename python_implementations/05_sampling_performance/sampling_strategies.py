"""
采样策略 (Sampling Strategies)

采样是生产环境中控制遥测数据量的关键技术。
本模块提供多种采样策略的实现和示例。

采样类型:
- Head-based Sampling: 在Span开始时决定是否采样
- Tail-based Sampling: 在Trace完成后决定是否采样(需要Collector支持)

Head-based采样策略:
- AlwaysOn: 总是采样 (100%)
- AlwaysOff: 从不采样 (0%)
- Probability: 概率采样 (例如: 10%)
- ParentBased: 基于父Span的采样决策
- RateLimiting: 限速采样 (例如: 最多100 traces/秒)

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import random
import time
from typing import Optional, Sequence
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider, ReadableSpan
from opentelemetry.sdk.trace.sampling import (
    Sampler,
    SamplingResult,
    Decision,
    ALWAYS_ON,
    ALWAYS_OFF,
    TraceIdRatioBased,
    ParentBased,
)
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.trace import Link, SpanKind
from opentelemetry.util.types import Attributes
import logging

logger = logging.getLogger(__name__)


class RateLimitingSampler(Sampler):
    """
    限速采样器
    
    限制每秒采样的Span数量。
    适用于高流量环境,避免过载。
    
    Example:
        # 每秒最多采样100个traces
        sampler = RateLimitingSampler(max_traces_per_second=100)
    """
    
    def __init__(self, max_traces_per_second: float):
        """
        Args:
            max_traces_per_second: 每秒最多采样的trace数量
        """
        self.max_traces_per_second = max_traces_per_second
        self._last_time = time.time()
        self._balance = 0.0  # 令牌桶余额
    
    def should_sample(
        self,
        parent_context: Optional["trace.SpanContext"],
        trace_id: int,
        name: str,
        kind: SpanKind = None,
        attributes: Attributes = None,
        links: Sequence[Link] = None,
        trace_state: Optional["trace.TraceState"] = None,
    ) -> SamplingResult:
        """采样决策"""
        # 更新令牌桶
        current_time = time.time()
        elapsed = current_time - self._last_time
        self._balance += elapsed * self.max_traces_per_second
        self._balance = min(self._balance, self.max_traces_per_second)  # 不超过最大值
        self._last_time = current_time
        
        # 检查是否有足够的令牌
        if self._balance >= 1.0:
            self._balance -= 1.0
            return SamplingResult(
                decision=Decision.RECORD_AND_SAMPLE,
                attributes=attributes,
            )
        else:
            return SamplingResult(
                decision=Decision.DROP,
            )
    
    def get_description(self) -> str:
        return f"RateLimitingSampler({self.max_traces_per_second} traces/s)"


class AttributeBasedSampler(Sampler):
    """
    基于属性的采样器
    
    根据Span属性决定是否采样。
    适用于按业务规则采样。
    
    Example:
        # 只采样重要的用户
        sampler = AttributeBasedSampler(
            attribute_key="user.tier",
            sample_values=["premium", "enterprise"]
        )
    """
    
    def __init__(
        self,
        attribute_key: str,
        sample_values: Sequence[str],
        fallback_sampler: Optional[Sampler] = None
    ):
        """
        Args:
            attribute_key: 要检查的属性键
            sample_values: 应该采样的属性值列表
            fallback_sampler: 当属性不存在时使用的采样器
        """
        self.attribute_key = attribute_key
        self.sample_values = set(sample_values)
        self.fallback_sampler = fallback_sampler or TraceIdRatioBased(0.1)
    
    def should_sample(
        self,
        parent_context: Optional["trace.SpanContext"],
        trace_id: int,
        name: str,
        kind: SpanKind = None,
        attributes: Attributes = None,
        links: Sequence[Link] = None,
        trace_state: Optional["trace.TraceState"] = None,
    ) -> SamplingResult:
        """采样决策"""
        # 检查属性
        if attributes and self.attribute_key in attributes:
            value = attributes[self.attribute_key]
            if value in self.sample_values:
                return SamplingResult(
                    decision=Decision.RECORD_AND_SAMPLE,
                    attributes=attributes,
                )
            else:
                return SamplingResult(
                    decision=Decision.DROP,
                )
        
        # 使用fallback采样器
        return self.fallback_sampler.should_sample(
            parent_context, trace_id, name, kind, attributes, links, trace_state
        )
    
    def get_description(self) -> str:
        return f"AttributeBasedSampler({self.attribute_key} in {self.sample_values})"


class ErrorSampler(Sampler):
    """
    错误采样器
    
    总是采样包含错误的Span,其他Span使用fallback采样器。
    适用于确保错误trace被采样。
    
    Example:
        # 总是采样错误,其他10%采样
        sampler = ErrorSampler(fallback_ratio=0.1)
    """
    
    def __init__(self, fallback_ratio: float = 0.1):
        """
        Args:
            fallback_ratio: 非错误Span的采样比率
        """
        self.fallback_sampler = TraceIdRatioBased(fallback_ratio)
    
    def should_sample(
        self,
        parent_context: Optional["trace.SpanContext"],
        trace_id: int,
        name: str,
        kind: SpanKind = None,
        attributes: Attributes = None,
        links: Sequence[Link] = None,
        trace_state: Optional["trace.TraceState"] = None,
    ) -> SamplingResult:
        """采样决策"""
        # 检查是否有错误标志
        if attributes:
            # 检查error属性
            if attributes.get("error") == True:
                return SamplingResult(
                    decision=Decision.RECORD_AND_SAMPLE,
                    attributes=attributes,
                )
            
            # 检查http.status_code
            status_code = attributes.get("http.status_code")
            if status_code and int(status_code) >= 500:
                return SamplingResult(
                    decision=Decision.RECORD_AND_SAMPLE,
                    attributes=attributes,
                )
        
        # 使用fallback采样器
        return self.fallback_sampler.should_sample(
            parent_context, trace_id, name, kind, attributes, links, trace_state
        )
    
    def get_description(self) -> str:
        return "ErrorSampler(always sample errors)"


class CompositeSampler(Sampler):
    """
    组合采样器
    
    按顺序执行多个采样器,只要有一个决定采样就采样。
    适用于复杂的采样规则。
    
    Example:
        sampler = CompositeSampler([
            ErrorSampler(),
            AttributeBasedSampler("user.tier", ["premium"]),
            TraceIdRatioBased(0.01)  # 其他1%采样
        ])
    """
    
    def __init__(self, samplers: Sequence[Sampler]):
        """
        Args:
            samplers: 采样器列表,按顺序执行
        """
        self.samplers = samplers
    
    def should_sample(
        self,
        parent_context: Optional["trace.SpanContext"],
        trace_id: int,
        name: str,
        kind: SpanKind = None,
        attributes: Attributes = None,
        links: Sequence[Link] = None,
        trace_state: Optional["trace.TraceState"] = None,
    ) -> SamplingResult:
        """采样决策"""
        for sampler in self.samplers:
            result = sampler.should_sample(
                parent_context, trace_id, name, kind, attributes, links, trace_state
            )
            if result.decision == Decision.RECORD_AND_SAMPLE:
                return result
        
        # 所有采样器都拒绝
        return SamplingResult(decision=Decision.DROP)
    
    def get_description(self) -> str:
        descriptions = [s.get_description() for s in self.samplers]
        return f"CompositeSampler({', '.join(descriptions)})"


# === 示例函数 ===

def demo_always_on():
    """演示AlwaysOn采样器 - 总是采样"""
    print("\n=== AlwaysOn Sampler (100%) ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "always-on-demo"})
    provider = TracerProvider(resource=resource, sampler=ALWAYS_ON)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 创建10个Span
    for i in range(10):
        with tracer.start_as_current_span(f"operation-{i}") as span:
            span.set_attribute("index", i)
            logger.info(f"Span {i}: sampled={span.is_recording()}")
    
    provider.force_flush()
    print("Expected: 10 out of 10 spans sampled")


def demo_always_off():
    """演示AlwaysOff采样器 - 从不采样"""
    print("\n=== AlwaysOff Sampler (0%) ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "always-off-demo"})
    provider = TracerProvider(resource=resource, sampler=ALWAYS_OFF)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 创建10个Span
    for i in range(10):
        with tracer.start_as_current_span(f"operation-{i}") as span:
            span.set_attribute("index", i)
            logger.info(f"Span {i}: sampled={span.is_recording()}")
    
    provider.force_flush()
    print("Expected: 0 out of 10 spans sampled")


def demo_probability():
    """演示概率采样器 - 10%采样"""
    print("\n=== Probability Sampler (10%) ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "probability-demo"})
    sampler = TraceIdRatioBased(0.1)  # 10%采样
    provider = TracerProvider(resource=resource, sampler=sampler)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 创建100个Span
    sampled_count = 0
    for i in range(100):
        with tracer.start_as_current_span(f"operation-{i}") as span:
            span.set_attribute("index", i)
            if span.is_recording():
                sampled_count += 1
    
    provider.force_flush()
    print(f"Sampled: {sampled_count} out of 100 spans (~10%)")


def demo_parent_based():
    """演示ParentBased采样器"""
    print("\n=== ParentBased Sampler ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "parent-based-demo"})
    # ParentBased: 跟随父Span的采样决策,否则使用10%采样
    sampler = ParentBased(root=TraceIdRatioBased(0.1))
    provider = TracerProvider(resource=resource, sampler=sampler)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 创建父子Span
    for i in range(10):
        with tracer.start_as_current_span(f"parent-{i}") as parent:
            parent_sampled = parent.is_recording()
            logger.info(f"Parent {i}: sampled={parent_sampled}")
            
            # 子Span应该跟随父Span的采样决策
            with tracer.start_as_current_span(f"child-{i}") as child:
                child_sampled = child.is_recording()
                logger.info(f"  Child {i}: sampled={child_sampled}")
                assert parent_sampled == child_sampled, "Child should follow parent!"
    
    provider.force_flush()
    print("Expected: Child spans always follow parent sampling decision")


def demo_rate_limiting():
    """演示限速采样器"""
    print("\n=== RateLimiting Sampler (10 traces/s) ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "rate-limit-demo"})
    sampler = RateLimitingSampler(max_traces_per_second=10)
    provider = TracerProvider(resource=resource, sampler=sampler)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 快速创建20个Span
    sampled_count = 0
    start_time = time.time()
    for i in range(20):
        with tracer.start_as_current_span(f"operation-{i}") as span:
            if span.is_recording():
                sampled_count += 1
        time.sleep(0.01)  # 10ms间隔
    
    elapsed = time.time() - start_time
    provider.force_flush()
    print(f"Sampled: {sampled_count} out of 20 spans in {elapsed:.2f}s")
    print(f"Rate: {sampled_count/elapsed:.1f} traces/s (limited to 10)")


def demo_attribute_based():
    """演示基于属性的采样器"""
    print("\n=== AttributeBased Sampler (premium users) ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "attribute-demo"})
    sampler = AttributeBasedSampler(
        attribute_key="user.tier",
        sample_values=["premium", "enterprise"],
        fallback_sampler=ALWAYS_OFF
    )
    provider = TracerProvider(resource=resource, sampler=sampler)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 测试不同tier的用户
    tiers = ["free", "premium", "basic", "enterprise", "free"]
    sampled_count = 0
    
    for i, tier in enumerate(tiers):
        with tracer.start_as_current_span(
            f"operation-{i}",
            attributes={"user.tier": tier}
        ) as span:
            if span.is_recording():
                sampled_count += 1
                logger.info(f"Span {i} (tier={tier}): SAMPLED")
            else:
                logger.info(f"Span {i} (tier={tier}): dropped")
    
    provider.force_flush()
    print(f"Sampled: {sampled_count} out of {len(tiers)} spans")
    print("Expected: Only premium and enterprise users sampled")


def demo_error_sampler():
    """演示错误采样器"""
    print("\n=== Error Sampler (always sample errors) ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "error-sampler-demo"})
    sampler = ErrorSampler(fallback_ratio=0.1)
    provider = TracerProvider(resource=resource, sampler=sampler)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 模拟正常和错误请求
    scenarios = [
        ("success", {"http.status_code": 200}),
        ("error", {"http.status_code": 500, "error": True}),
        ("success", {"http.status_code": 200}),
        ("error", {"http.status_code": 503}),
        ("success", {"http.status_code": 201}),
    ]
    
    sampled_count = 0
    error_count = 0
    
    for i, (status, attrs) in enumerate(scenarios):
        with tracer.start_as_current_span(f"request-{i}", attributes=attrs) as span:
            if span.is_recording():
                sampled_count += 1
                if status == "error":
                    error_count += 1
                logger.info(f"Request {i} ({status}): SAMPLED")
            else:
                logger.info(f"Request {i} ({status}): dropped")
    
    provider.force_flush()
    print(f"Sampled: {sampled_count} spans (including {error_count} errors)")
    print("Expected: All errors sampled, plus ~10% of successes")


def demo_composite():
    """演示组合采样器"""
    print("\n=== Composite Sampler ===")
    
    resource = Resource.create({ResourceAttributes.SERVICE_NAME: "composite-demo"})
    sampler = CompositeSampler([
        ErrorSampler(fallback_ratio=0),  # 总是采样错误
        AttributeBasedSampler("user.tier", ["premium"], fallback_sampler=ALWAYS_OFF),  # 采样premium用户
        TraceIdRatioBased(0.05)  # 其他5%采样
    ])
    provider = TracerProvider(resource=resource, sampler=sampler)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    tracer = trace.get_tracer(__name__)
    
    # 模拟各种请求
    scenarios = [
        ("normal-free", {}),
        ("error-free", {"http.status_code": 500}),
        ("normal-premium", {"user.tier": "premium"}),
        ("error-premium", {"user.tier": "premium", "http.status_code": 500}),
        ("normal-free", {}),
        ("normal-free", {}),
    ]
    
    for i, (desc, attrs) in enumerate(scenarios):
        with tracer.start_as_current_span(f"request-{i}", attributes=attrs) as span:
            logger.info(f"Request {i} ({desc}): {'SAMPLED' if span.is_recording() else 'dropped'}")
    
    provider.force_flush()
    print("Expected: All errors sampled, all premium sampled, ~5% others")


def main():
    """主函数"""
    logging.basicConfig(level=logging.INFO)
    
    print("=" * 80)
    print("采样策略示例")
    print("=" * 80)
    
    # 1. AlwaysOn
    print("\n1. AlwaysOn Sampler")
    print("-" * 80)
    demo_always_on()
    
    # 2. AlwaysOff
    print("\n2. AlwaysOff Sampler")
    print("-" * 80)
    demo_always_off()
    
    # 3. Probability
    print("\n3. Probability Sampler")
    print("-" * 80)
    demo_probability()
    
    # 4. ParentBased
    print("\n4. ParentBased Sampler")
    print("-" * 80)
    demo_parent_based()
    
    # 5. RateLimiting
    print("\n5. RateLimiting Sampler")
    print("-" * 80)
    demo_rate_limiting()
    
    # 6. AttributeBased
    print("\n6. AttributeBased Sampler")
    print("-" * 80)
    demo_attribute_based()
    
    # 7. Error Sampler
    print("\n7. Error Sampler")
    print("-" * 80)
    demo_error_sampler()
    
    # 8. Composite Sampler
    print("\n8. Composite Sampler")
    print("-" * 80)
    demo_composite()
    
    print("\n" + "=" * 80)
    print("✅ All sampling strategy examples completed!")
    print("=" * 80)
    print("\n采样策略选择指南:")
    print("┌────────────────────┬──────────────────────────────────┐")
    print("│ 场景               │ 推荐策略                         │")
    print("├────────────────────┼──────────────────────────────────┤")
    print("│ 开发环境           │ AlwaysOn (100%)                  │")
    print("│ 低流量生产环境     │ Probability (10-50%)             │")
    print("│ 中流量生产环境     │ Probability (1-10%)              │")
    print("│ 高流量生产环境     │ RateLimiting + Error             │")
    print("│ 多层级服务         │ ParentBased                      │")
    print("│ 需要差异化采样     │ AttributeBased + Composite       │")
    print("│ 确保错误可见       │ Error + Probability              │")
    print("└────────────────────┴──────────────────────────────────┘")


if __name__ == "__main__":
    main()

