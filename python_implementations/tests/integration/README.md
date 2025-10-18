# Integration Tests

This directory contains integration tests for the OTLP Python implementation.

## Test Categories

### 1. gRPC End-to-End Tests (`test_grpc_e2e.py`)

Tests complete gRPC transport flow including:

- Basic gRPC export
- Protobuf encoding/decoding
- Batch export
- Retry mechanisms
- Connection handling
- Performance testing
- Error handling

**Run**: `pytest tests/integration/test_grpc_e2e.py -v -m integration`

### 2. HTTP End-to-End Tests (`test_http_e2e.py`)

Tests HTTP transport (Protobuf and JSON):

- HTTP/Protobuf export
- HTTP/JSON export  
- Compression (gzip)
- Authentication (API Key, Bearer, Basic, OAuth2)
- Retry logic with exponential backoff
- Performance optimization
- Secure transport (HTTPS/TLS)

**Run**: `pytest tests/integration/test_http_e2e.py -v -m integration`

### 3. Microservices Integration Tests (`test_microservices.py`)

Tests cross-service scenarios:

- Distributed tracing
- Context propagation
- Service mesh integration
- Multi-service transactions

**Run**: `pytest tests/integration/test_microservices.py -v -m integration`

## Prerequisites

### Running Integration Tests Locally

Some tests require external services:

```bash
# Start OTLP Collector + Jaeger
docker-compose up -d

# Services:
# - OTLP Collector: localhost:4317 (gRPC), localhost:4318 (HTTP)
# - Jaeger UI: localhost:16686
# - Redis: localhost:6379
```

### Docker Compose Configuration

See `docker-compose.yml` in the project root or examples directory.

## Running Tests

### Run All Integration Tests

```bash
pytest tests/integration/ -v -m integration
```

### Run Specific Test File

```bash
pytest tests/integration/test_grpc_e2e.py -v
```

### Run with Coverage

```bash
pytest tests/integration/ --cov=. --cov-report=html -m integration
```

### Skip Tests Requiring External Services

```bash
pytest tests/integration/ -v -m "integration and not slow"
```

## Test Markers

- `@pytest.mark.integration` - Integration test
- `@pytest.mark.e2e` - End-to-end test
- `@pytest.mark.slow` - Slow running test
- `@pytest.mark.skip` - Skipped test (requires external service)

## CI/CD

Integration tests run in GitHub Actions CI with:

- Jaeger service container
- Redis service container
- Multiple Python versions (3.11, 3.12, 3.13)
- Multiple OS (Ubuntu, macOS, Windows)

See `.github/workflows/ci.yml` for configuration.

## Test Coverage Goal

Integration tests target:

- End-to-end scenarios: 80%+
- Protocol implementation: 90%+
- Error handling: 80%+
- Performance characteristics: 70%+

## Writing Integration Tests

### Template

```python
import pytest

@pytest.mark.integration
class TestMyIntegration:
    \"\"\"Test my integration scenario.\"\"\"
    
    def test_scenario_1(self):
        \"\"\"Test specific scenario.\"\"\"
        # Arrange
        # Act
        # Assert
        pass
    
    @pytest.mark.skip(reason="Requires external service")
    def test_with_external_service(self):
        \"\"\"Test requiring external service.\"\"\"
        pass
```

### Best Practices

1. **Use markers**: Tag tests appropriately
2. **Mock when possible**: Reduce external dependencies
3. **Clean up**: Always clean up resources
4. **Test real scenarios**: Test actual use cases
5. **Performance aware**: Include performance assertions

## Troubleshooting

### Tests Failing Due to Services

```bash
# Check if services are running
docker-compose ps

# View logs
docker-compose logs jaeger
docker-compose logs redis
```

### Timeout Issues

Increase timeout in test or pytest configuration:

```python
@pytest.mark.timeout(30)  # 30 second timeout
def test_long_running():
    pass
```

## Additional Resources

- [pytest Documentation](https://docs.pytest.org/)
- [OpenTelemetry Python Testing](https://opentelemetry-python.readthedocs.io/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)

---

**Last Updated**: 2025-10-18
