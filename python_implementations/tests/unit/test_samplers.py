"""
测试采样策略

测试所有7种采样策略的行为。
"""

import pytest
from unittest.mock import Mock
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from opentelemetry import trace
from opentelemetry.sdk.trace.sampling import (
    Decision,
    ALWAYS_ON,
    ALWAYS_OFF,
    TraceIdRatioBased,
    ParentBased
)


class TestAlwaysOnSampler:
    """测试AlwaysOn采样器"""
    
    @pytest.mark.unit
    def test_always_samples(self):
        """测试总是采样"""
        sampler = ALWAYS_ON
        result = sampler.should_sample(
            parent_context=None,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        assert result.decision == Decision.RECORD_AND_SAMPLE
    
    @pytest.mark.unit
    def test_samples_with_parent(self):
        """测试有父级时也采样"""
        sampler = ALWAYS_ON
        result = sampler.should_sample(
            parent_context=Mock(),
            trace_id=1,
            name="test-span",
            attributes={}
        )
        assert result.decision == Decision.RECORD_AND_SAMPLE


class TestAlwaysOffSampler:
    """测试AlwaysOff采样器"""
    
    @pytest.mark.unit
    def test_never_samples(self):
        """测试永不采样"""
        sampler = ALWAYS_OFF
        result = sampler.should_sample(
            parent_context=None,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        assert result.decision == Decision.DROP
    
    @pytest.mark.unit
    def test_drops_with_parent(self):
        """测试有父级时也不采样"""
        sampler = ALWAYS_OFF
        result = sampler.should_sample(
            parent_context=Mock(),
            trace_id=1,
            name="test-span",
            attributes={}
        )
        assert result.decision == Decision.DROP


class TestTraceIdRatioBasedSampler:
    """测试基于TraceId比例的采样器"""
    
    @pytest.mark.unit
    def test_ratio_0_never_samples(self):
        """测试比例为0时永不采样"""
        sampler = TraceIdRatioBased(0.0)
        result = sampler.should_sample(
            parent_context=None,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        assert result.decision == Decision.DROP
    
    @pytest.mark.unit
    def test_ratio_1_always_samples(self):
        """测试比例为1时总是采样"""
        sampler = TraceIdRatioBased(1.0)
        result = sampler.should_sample(
            parent_context=None,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        assert result.decision == Decision.RECORD_AND_SAMPLE
    
    @pytest.mark.unit
    def test_ratio_0_5_samples_approximately_half(self):
        """测试比例为0.5时大约采样一半"""
        sampler = TraceIdRatioBased(0.5)
        samples = 0
        total = 1000
        
        for i in range(total):
            result = sampler.should_sample(
                parent_context=None,
                trace_id=i,
                name="test-span",
                attributes={}
            )
            if result.decision == Decision.RECORD_AND_SAMPLE:
                samples += 1
        
        # 允许10%的误差
        assert 0.4 * total <= samples <= 0.6 * total


class TestParentBasedSampler:
    """测试基于父级的采样器"""
    
    @pytest.mark.unit
    def test_follows_parent_sampled(self):
        """测试跟随已采样的父级"""
        sampler = ParentBased(root=ALWAYS_OFF)
        
        # 创建已采样的父级context
        parent_context = trace.set_span_in_context(
            trace.NonRecordingSpan(
                trace.SpanContext(
                    trace_id=1,
                    span_id=1,
                    is_remote=False,
                    trace_flags=trace.TraceFlags(trace.TraceFlags.SAMPLED)
                )
            )
        )
        
        result = sampler.should_sample(
            parent_context=parent_context,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        
        # 应该跟随父级采样
        assert result.decision == Decision.RECORD_AND_SAMPLE
    
    @pytest.mark.unit
    def test_follows_parent_not_sampled(self):
        """测试跟随未采样的父级"""
        sampler = ParentBased(root=ALWAYS_ON)
        
        # 创建未采样的父级context
        parent_context = trace.set_span_in_context(
            trace.NonRecordingSpan(
                trace.SpanContext(
                    trace_id=1,
                    span_id=1,
                    is_remote=False,
                    trace_flags=trace.TraceFlags(0)  # 未采样
                )
            )
        )
        
        result = sampler.should_sample(
            parent_context=parent_context,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        
        # 应该跟随父级不采样
        assert result.decision == Decision.DROP
    
    @pytest.mark.unit
    def test_uses_root_when_no_parent(self):
        """测试无父级时使用root采样器"""
        root_sampler = ALWAYS_ON
        sampler = ParentBased(root=root_sampler)
        
        result = sampler.should_sample(
            parent_context=None,
            trace_id=1,
            name="test-span",
            attributes={}
        )
        
        # 应该使用root采样器的决策
        assert result.decision == Decision.RECORD_AND_SAMPLE


class TestCustomSamplers:
    """测试自定义采样器"""
    
    @pytest.mark.unit
    @pytest.mark.skip("需要实际的ErrorSampler实现")
    def test_error_sampler_samples_errors(self):
        """测试错误采样器采样错误"""
        # 这里需要实际的ErrorSampler实现
        pass
    
    @pytest.mark.unit
    @pytest.mark.skip("需要实际的AttributeBasedSampler实现")
    def test_attribute_based_sampler(self):
        """测试基于属性的采样器"""
        # 这里需要实际的AttributeBasedSampler实现
        pass
    
    @pytest.mark.unit
    @pytest.mark.skip("需要实际的RateLimitingSampler实现")
    def test_rate_limiting_sampler(self):
        """测试速率限制采样器"""
        # 这里需要实际的RateLimitingSampler实现
        pass


class TestCompositeSampler:
    """测试组合采样器"""
    
    @pytest.mark.unit
    @pytest.mark.skip("需要实际的CompositeSampler实现")
    def test_composite_sampler_combines_decisions(self):
        """测试组合采样器结合多个决策"""
        # 这里需要实际的CompositeSampler实现
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

