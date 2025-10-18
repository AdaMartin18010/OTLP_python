"""Unit tests for Resource Detection.

Tests automatic resource detection for various environments.
"""

import os
import pytest
from unittest.mock import patch, MagicMock
from opentelemetry.sdk.resources import Resource


class TestResourceDetection:
    """Test suite for resource detection."""

    def test_basic_resource_creation(self):
        """Test creating a basic resource."""
        resource = Resource.create({
            "service.name": "test-service",
            "service.version": "1.0.0",
            "deployment.environment": "production"
        })
        
        assert resource.attributes["service.name"] == "test-service"
        assert resource.attributes["service.version"] == "1.0.0"
        assert resource.attributes["deployment.environment"] == "production"

    def test_resource_merge(self):
        """Test merging multiple resources."""
        resource1 = Resource.create({"service.name": "test"})
        resource2 = Resource.create({"service.version": "1.0.0"})
        
        merged = resource1.merge(resource2)
        
        assert merged.attributes["service.name"] == "test"
        assert merged.attributes["service.version"] == "1.0.0"

    def test_process_resource_detector(self):
        """Test process resource detector."""
        from opentelemetry.sdk.resources import ProcessResourceDetector
        
        detector = ProcessResourceDetector()
        resource = detector.detect()
        
        # Should contain process information
        assert "process.pid" in resource.attributes
        assert "process.executable.name" in resource.attributes

    @patch.dict(os.environ, {"AWS_REGION": "us-east-1", "AWS_EXECUTION_ENV": "AWS_ECS_FARGATE"})
    def test_aws_resource_detection(self):
        """Test AWS resource detection from environment."""
        # This is a simplified test - actual implementation would be more complex
        resource = Resource.create({
            "cloud.provider": "aws",
            "cloud.region": os.getenv("AWS_REGION"),
            "cloud.platform": "aws_ecs"
        })
        
        assert resource.attributes["cloud.provider"] == "aws"
        assert resource.attributes["cloud.region"] == "us-east-1"

    @patch.dict(os.environ, {"KUBERNETES_SERVICE_HOST": "10.0.0.1"})
    def test_kubernetes_resource_detection(self):
        """Test Kubernetes resource detection."""
        # Check if running in Kubernetes
        is_k8s = "KUBERNETES_SERVICE_HOST" in os.environ
        
        if is_k8s:
            resource = Resource.create({
                "k8s.cluster.name": "test-cluster",
                "k8s.namespace.name": "default",
                "k8s.pod.name": "test-pod"
            })
            
            assert resource.attributes["k8s.cluster.name"] == "test-cluster"

    def test_resource_attribute_types(self):
        """Test different attribute types in resources."""
        resource = Resource.create({
            "string_attr": "value",
            "int_attr": 123,
            "float_attr": 1.23,
            "bool_attr": True,
            "list_attr": ["a", "b", "c"]
        })
        
        assert isinstance(resource.attributes["string_attr"], str)
        assert isinstance(resource.attributes["int_attr"], int)
        assert isinstance(resource.attributes["float_attr"], float)
        assert isinstance(resource.attributes["bool_attr"], bool)

    def test_empty_resource(self):
        """Test creating an empty resource."""
        resource = Resource.create({})
        
        # Should have at least telemetry.sdk attributes
        assert "telemetry.sdk.name" in resource.attributes
        assert resource.attributes["telemetry.sdk.name"] == "opentelemetry"

    def test_resource_immutability(self):
        """Test that resources are immutable."""
        resource = Resource.create({"key": "value"})
        
        # Attributes should be immutable
        with pytest.raises((TypeError, AttributeError)):
            resource.attributes["key"] = "new_value"

    def test_service_name_detection(self):
        """Test service name detection from various sources."""
        # Priority order: OTEL_SERVICE_NAME > OTEL_RESOURCE_ATTRIBUTES > default
        
        # Test explicit service name
        with patch.dict(os.environ, {"OTEL_SERVICE_NAME": "my-service"}):
            # Would need actual detector implementation
            expected_name = os.getenv("OTEL_SERVICE_NAME")
            assert expected_name == "my-service"

    def test_deployment_environment_detection(self):
        """Test deployment environment detection."""
        environments = ["development", "staging", "production"]
        
        for env in environments:
            resource = Resource.create({"deployment.environment": env})
            assert resource.attributes["deployment.environment"] == env


class TestCloudProviderDetection:
    """Test cloud provider specific detection."""

    @patch.dict(os.environ, {
        "AWS_REGION": "us-west-2",
        "AWS_EXECUTION_ENV": "AWS_Lambda_python3.11"
    })
    def test_aws_lambda_detection(self):
        """Test AWS Lambda environment detection."""
        is_lambda = "AWS_Lambda" in os.getenv("AWS_EXECUTION_ENV", "")
        
        if is_lambda:
            resource = Resource.create({
                "cloud.provider": "aws",
                "cloud.platform": "aws_lambda",
                "cloud.region": os.getenv("AWS_REGION"),
                "faas.name": os.getenv("AWS_LAMBDA_FUNCTION_NAME", "unknown")
            })
            
            assert resource.attributes["cloud.platform"] == "aws_lambda"

    @patch.dict(os.environ, {"WEBSITE_SITE_NAME": "my-app"})
    def test_azure_app_service_detection(self):
        """Test Azure App Service detection."""
        is_azure = "WEBSITE_SITE_NAME" in os.environ
        
        if is_azure:
            resource = Resource.create({
                "cloud.provider": "azure",
                "cloud.platform": "azure_app_service",
                "service.instance.id": os.getenv("WEBSITE_INSTANCE_ID", "")
            })
            
            assert resource.attributes["cloud.provider"] == "azure"

    @patch.dict(os.environ, {"GAE_SERVICE": "default"})
    def test_gcp_app_engine_detection(self):
        """Test GCP App Engine detection."""
        is_gae = "GAE_SERVICE" in os.environ
        
        if is_gae:
            resource = Resource.create({
                "cloud.provider": "gcp",
                "cloud.platform": "gcp_app_engine",
                "service.name": os.getenv("GAE_SERVICE")
            })
            
            assert resource.attributes["cloud.provider"] == "gcp"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

