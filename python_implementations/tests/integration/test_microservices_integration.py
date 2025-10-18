"""Integration tests for microservices scenarios.

Tests distributed tracing across multiple services with realistic workflows.
"""

import pytest
import time
from unittest.mock import Mock, MagicMock, patch
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from opentelemetry import trace, context, propagate
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import InMemorySpanExporter, SimpleSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.baggage.propagation import W3CBaggagePropagator
from opentelemetry.propagators.composite import CompositePropagator


@pytest.fixture
def microservice_setup():
    """Setup for microservice testing."""
    # Create a shared exporter for all services
    exporter = InMemorySpanExporter()
    
    # Create providers for different services
    services = {}
    for service_name in ["frontend", "api", "auth", "database", "cache"]:
        resource = Resource.create({
            "service.name": service_name,
            "service.version": "1.0.0"
        })
        provider = TracerProvider(resource=resource)
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        services[service_name] = {
            "provider": provider,
            "tracer": provider.get_tracer(service_name)
        }
    
    # Setup propagator
    propagate.set_global_textmap(
        CompositePropagator([
            TraceContextTextMapPropagator(),
            W3CBaggagePropagator()
        ])
    )
    
    yield {
        "exporter": exporter,
        "services": services
    }
    
    # Cleanup
    for service in services.values():
        service["provider"].shutdown()


@pytest.mark.integration
class TestDistributedTracing:
    """Test distributed tracing across services."""
    
    def test_simple_distributed_trace(self, microservice_setup):
        """Test basic distributed trace across two services."""
        exporter = microservice_setup["exporter"]
        frontend_tracer = microservice_setup["services"]["frontend"]["tracer"]
        api_tracer = microservice_setup["services"]["api"]["tracer"]
        
        # Simulate frontend calling API
        with frontend_tracer.start_as_current_span("frontend-request") as frontend_span:
            # Extract context for propagation
            carrier = {}
            propagate.inject(carrier)
            
            # Simulate API receiving request
            ctx = propagate.extract(carrier)
            with trace.use_span(trace.get_current_span(ctx), end_on_exit=False):
                with api_tracer.start_as_current_span("api-handler") as api_span:
                    api_span.set_attribute("http.method", "GET")
                    api_span.set_attribute("http.status_code", 200)
        
        # Force flush
        for service in microservice_setup["services"].values():
            service["provider"].force_flush()
        
        # Verify spans
        spans = exporter.get_finished_spans()
        assert len(spans) == 2
        
        # Verify trace continuity
        frontend_spans = [s for s in spans if "frontend" in s.resource.attributes["service.name"]]
        api_spans = [s for s in spans if "api" in s.resource.attributes["service.name"]]
        
        assert len(frontend_spans) == 1
        assert len(api_spans) == 1
    
    def test_multi_service_trace_chain(self, microservice_setup):
        """Test trace propagation through multiple services."""
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        # Frontend → API → Auth → Database
        with services["frontend"]["tracer"].start_as_current_span("user-login") as span1:
            carrier1 = {}
            propagate.inject(carrier1)
            
            ctx1 = propagate.extract(carrier1)
            with trace.use_span(trace.get_current_span(ctx1), end_on_exit=False):
                with services["api"]["tracer"].start_as_current_span("validate-credentials") as span2:
                    carrier2 = {}
                    propagate.inject(carrier2)
                    
                    ctx2 = propagate.extract(carrier2)
                    with trace.use_span(trace.get_current_span(ctx2), end_on_exit=False):
                        with services["auth"]["tracer"].start_as_current_span("check-auth") as span3:
                            carrier3 = {}
                            propagate.inject(carrier3)
                            
                            ctx3 = propagate.extract(carrier3)
                            with trace.use_span(trace.get_current_span(ctx3), end_on_exit=False):
                                with services["database"]["tracer"].start_as_current_span("query-user"):
                                    pass
        
        # Flush all
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify
        spans = exporter.get_finished_spans()
        assert len(spans) == 4
        
        # All spans should share the same trace_id
        trace_ids = [s.get_span_context().trace_id for s in spans]
        assert len(set(trace_ids)) == 1, "All spans should have same trace_id"
    
    def test_parallel_service_calls(self, microservice_setup):
        """Test parallel calls to multiple services."""
        import threading
        
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        def call_cache():
            with services["cache"]["tracer"].start_as_current_span("cache-get"):
                time.sleep(0.01)
        
        def call_database():
            with services["database"]["tracer"].start_as_current_span("db-query"):
                time.sleep(0.02)
        
        # Parent span
        with services["api"]["tracer"].start_as_current_span("aggregate-data") as parent:
            # Parallel calls
            t1 = threading.Thread(target=call_cache)
            t2 = threading.Thread(target=call_database)
            
            t1.start()
            t2.start()
            
            t1.join()
            t2.join()
        
        # Flush
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify
        spans = exporter.get_finished_spans()
        assert len(spans) >= 3  # Parent + 2 children
    
    def test_trace_with_errors(self, microservice_setup):
        """Test error propagation in distributed traces."""
        from opentelemetry.trace import Status, StatusCode
        
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        with services["frontend"]["tracer"].start_as_current_span("request") as span1:
            carrier = {}
            propagate.inject(carrier)
            
            ctx = propagate.extract(carrier)
            with trace.use_span(trace.get_current_span(ctx), end_on_exit=False):
                with services["api"]["tracer"].start_as_current_span("process") as span2:
                    # Simulate error
                    try:
                        raise ValueError("Service unavailable")
                    except Exception as e:
                        span2.set_status(Status(StatusCode.ERROR, str(e)))
                        span2.record_exception(e)
        
        # Flush
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify error recorded
        spans = exporter.get_finished_spans()
        error_spans = [s for s in spans if s.status.status_code == StatusCode.ERROR]
        assert len(error_spans) > 0


@pytest.mark.integration
class TestContextPropagation:
    """Test context propagation mechanisms."""
    
    def test_w3c_traceparent_propagation(self, microservice_setup):
        """Test W3C Trace Context propagation."""
        services = microservice_setup["services"]
        
        with services["frontend"]["tracer"].start_as_current_span("root") as span:
            # Inject context
            carrier = {}
            propagate.inject(carrier)
            
            # Verify traceparent format
            assert "traceparent" in carrier
            traceparent = carrier["traceparent"]
            
            # Format: 00-{trace_id}-{span_id}-{flags}
            parts = traceparent.split("-")
            assert len(parts) == 4
            assert parts[0] == "00"  # version
            assert len(parts[1]) == 32  # trace_id
            assert len(parts[2]) == 16  # span_id
    
    def test_baggage_propagation(self, microservice_setup):
        """Test baggage propagation across services."""
        from opentelemetry import baggage
        
        services = microservice_setup["services"]
        
        # Set baggage in frontend
        ctx = baggage.set_baggage("user.id", "12345")
        ctx = baggage.set_baggage("session.id", "abcdef", ctx)
        
        with services["frontend"]["tracer"].start_as_current_span("request", context=ctx):
            # Propagate to API
            carrier = {}
            propagate.inject(carrier, context=ctx)
            
            # Extract in API
            extracted_ctx = propagate.extract(carrier)
            
            # Verify baggage
            user_id = baggage.get_baggage("user.id", context=extracted_ctx)
            session_id = baggage.get_baggage("session.id", context=extracted_ctx)
            
            assert user_id == "12345"
            assert session_id == "abcdef"
    
    def test_context_isolation(self, microservice_setup):
        """Test that contexts are properly isolated."""
        tracer = microservice_setup["services"]["api"]["tracer"]
        
        # Create two independent traces
        with tracer.start_as_current_span("trace1") as span1:
            trace1_id = span1.get_span_context().trace_id
            
        with tracer.start_as_current_span("trace2") as span2:
            trace2_id = span2.get_span_context().trace_id
        
        # Should have different trace IDs
        assert trace1_id != trace2_id
    
    def test_context_across_threads(self, microservice_setup):
        """Test context propagation across threads."""
        import threading
        
        tracer = microservice_setup["services"]["api"]["tracer"]
        exporter = microservice_setup["exporter"]
        
        trace_ids = []
        
        def worker():
            # Each thread should get its own trace
            with tracer.start_as_current_span("worker") as span:
                trace_ids.append(span.get_span_context().trace_id)
        
        threads = []
        for _ in range(3):
            t = threading.Thread(target=worker)
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()
        
        # Each thread should have its own trace_id
        assert len(set(trace_ids)) == 3


@pytest.mark.integration
class TestECommerceScenario:
    """Test realistic e-commerce workflow."""
    
    def test_order_creation_workflow(self, microservice_setup):
        """Test complete order creation flow."""
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        # User places order on frontend
        with services["frontend"]["tracer"].start_as_current_span(
            "create-order",
            attributes={
                "user.id": "user123",
                "order.items": 3,
                "order.total": 99.99
            }
        ) as order_span:
            # Propagate to API
            carrier = {}
            propagate.inject(carrier)
            
            # API validates order
            ctx = propagate.extract(carrier)
            with trace.use_span(trace.get_current_span(ctx), end_on_exit=False):
                with services["api"]["tracer"].start_as_current_span(
                    "validate-order",
                    attributes={"validation.result": "success"}
                ) as validate_span:
                    # Check auth
                    carrier2 = {}
                    propagate.inject(carrier2)
                    
                    ctx2 = propagate.extract(carrier2)
                    with trace.use_span(trace.get_current_span(ctx2), end_on_exit=False):
                        with services["auth"]["tracer"].start_as_current_span(
                            "verify-user",
                            attributes={"user.authenticated": True}
                        ):
                            pass
                    
                    # Save to database
                    carrier3 = {}
                    propagate.inject(carrier3)
                    
                    ctx3 = propagate.extract(carrier3)
                    with trace.use_span(trace.get_current_span(ctx3), end_on_exit=False):
                        with services["database"]["tracer"].start_as_current_span(
                            "insert-order",
                            attributes={
                                "db.system": "postgresql",
                                "db.statement": "INSERT INTO orders..."
                            }
                        ):
                            pass
        
        # Flush
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify complete trace
        spans = exporter.get_finished_spans()
        assert len(spans) == 4  # frontend + api + auth + database
        
        # Verify span names
        span_names = sorted([s.name for s in spans])
        expected_names = sorted(["create-order", "validate-order", "verify-user", "insert-order"])
        assert span_names == expected_names
        
        # All same trace
        trace_ids = set([s.get_span_context().trace_id for s in spans])
        assert len(trace_ids) == 1
    
    def test_search_with_cache(self, microservice_setup):
        """Test search flow with cache hit/miss."""
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        # Search request
        with services["api"]["tracer"].start_as_current_span("search-products") as search_span:
            # Check cache first
            with services["cache"]["tracer"].start_as_current_span(
                "cache-get",
                attributes={"cache.hit": False}
            ):
                pass
            
            # Cache miss, query database
            with services["database"]["tracer"].start_as_current_span(
                "search-db",
                attributes={
                    "db.system": "elasticsearch",
                    "search.query": "laptop"
                }
            ):
                pass
            
            # Update cache
            with services["cache"]["tracer"].start_as_current_span(
                "cache-set",
                attributes={"cache.ttl": 300}
            ):
                pass
        
        # Flush
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify
        spans = exporter.get_finished_spans()
        assert len(spans) == 4  # search + cache-get + db + cache-set


@pytest.mark.integration
class TestServiceMesh:
    """Test service mesh integration patterns."""
    
    def test_retry_logic(self, microservice_setup):
        """Test automatic retry on failure."""
        from opentelemetry.trace import Status, StatusCode
        
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        max_retries = 3
        
        with services["api"]["tracer"].start_as_current_span("call-with-retry") as parent:
            for attempt in range(max_retries):
                with services["api"]["tracer"].start_as_current_span(
                    f"attempt-{attempt + 1}",
                    attributes={"retry.attempt": attempt + 1}
                ) as attempt_span:
                    if attempt < max_retries - 1:
                        # Simulate failure
                        attempt_span.set_status(Status(StatusCode.ERROR, "Service unavailable"))
                    else:
                        # Success on last attempt
                        attempt_span.set_status(Status(StatusCode.OK))
        
        # Flush
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify retry attempts
        spans = exporter.get_finished_spans()
        retry_spans = [s for s in spans if "attempt" in s.name]
        assert len(retry_spans) == max_retries
    
    def test_circuit_breaker_pattern(self, microservice_setup):
        """Test circuit breaker pattern."""
        services = microservice_setup["services"]
        
        # Simulate circuit breaker states
        circuit_states = ["closed", "open", "half-open", "closed"]
        
        for state in circuit_states:
            with services["api"]["tracer"].start_as_current_span(
                "api-call",
                attributes={"circuit_breaker.state": state}
            ):
                if state == "open":
                    # Circuit open, fail fast
                    pass
                else:
                    # Attempt call
                    pass
    
    def test_rate_limiting(self, microservice_setup):
        """Test rate limiting enforcement."""
        services = microservice_setup["services"]
        
        rate_limit = 10
        requests_made = 0
        
        for i in range(15):
            with services["api"]["tracer"].start_as_current_span("request") as span:
                if requests_made < rate_limit:
                    span.set_attribute("rate_limit.allowed", True)
                    requests_made += 1
                else:
                    span.set_attribute("rate_limit.allowed", False)
                    span.set_attribute("http.status_code", 429)


@pytest.mark.integration
class TestAsyncCommunication:
    """Test asynchronous communication patterns."""
    
    def test_message_queue_publish_subscribe(self, microservice_setup):
        """Test message queue pub/sub pattern."""
        services = microservice_setup["services"]
        
        # Publisher
        with services["api"]["tracer"].start_as_current_span(
            "publish-event",
            attributes={
                "messaging.system": "rabbitmq",
                "messaging.destination": "order.created",
                "messaging.destination_kind": "topic"
            }
        ) as publish_span:
            # Extract context for message
            carrier = {}
            propagate.inject(carrier)
        
        # Subscriber
        ctx = propagate.extract(carrier)
        with trace.use_span(trace.get_current_span(ctx), end_on_exit=False):
            with services["database"]["tracer"].start_as_current_span(
                "process-event",
                attributes={
                    "messaging.operation": "process",
                    "messaging.message_id": "msg123"
                }
            ):
                pass
    
    def test_event_driven_workflow(self, microservice_setup):
        """Test event-driven architecture."""
        services = microservice_setup["services"]
        exporter = microservice_setup["exporter"]
        
        events = [
            ("order.created", "frontend"),
            ("payment.initiated", "api"),
            ("payment.completed", "api"),
            ("order.confirmed", "database")
        ]
        
        carriers = []
        
        for event_name, service_name in events:
            tracer = services[service_name]["tracer"]
            
            # Use previous context if available
            prev_ctx = propagate.extract(carriers[-1]) if carriers else None
            
            with trace.use_span(trace.get_current_span(prev_ctx) if prev_ctx else None, end_on_exit=False):
                with tracer.start_as_current_span(
                    event_name,
                    attributes={"event.type": event_name}
                ):
                    carrier = {}
                    propagate.inject(carrier)
                    carriers.append(carrier)
        
        # Flush
        for service in services.values():
            service["provider"].force_flush()
        
        # Verify event chain
        spans = exporter.get_finished_spans()
        assert len(spans) >= len(events)


@pytest.mark.integration
@pytest.mark.slow
class TestPerformanceScenarios:
    """Test performance under various conditions."""
    
    def test_high_throughput(self, microservice_setup):
        """Test high throughput scenario."""
        tracer = microservice_setup["services"]["api"]["tracer"]
        
        iterations = 100
        start = time.perf_counter()
        
        for i in range(iterations):
            with tracer.start_as_current_span(f"request-{i}"):
                pass
        
        duration = time.perf_counter() - start
        throughput = iterations / duration
        
        # Should handle >100 requests/second
        assert throughput > 100
    
    def test_deep_nesting(self, microservice_setup):
        """Test deeply nested spans."""
        tracer = microservice_setup["services"]["api"]["tracer"]
        
        def recursive_spans(depth, max_depth):
            if depth >= max_depth:
                return
            
            with tracer.start_as_current_span(f"level-{depth}"):
                recursive_spans(depth + 1, max_depth)
        
        # Create 10 levels deep
        with tracer.start_as_current_span("root"):
            recursive_spans(1, 10)
        
        # Should handle deep nesting without issues


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])

