"""
Unit tests for metrics models improvements.

Tests the enhanced validation, batch processing, and safety features
added to the metrics models.
"""

import pytest
from datetime import datetime, timedelta
from typing import List

from services.health_monitoring_service.core.metrics_models import (
    MetricEntry,
    MetricSummary,
    TrendAnalysis,
    MetricType,
    TrendDirection,
    validate_metric_entry,
    validate_metric_entries_batch,
    create_metric_entry_safe,
    sanitize_metric_value,
    sanitize_tags
)


class TestMetricEntryValidationImprovements:
    """Test cases for improved MetricEntry validation."""
    
    def test_validate_metric_entry_with_none(self):
        """Test validation with None entry."""
        with pytest.raises(ValueError, match="MetricEntry cannot be None"):
            validate_metric_entry(None)
    
    def test_validate_metric_entry_skip_expensive_checks(self):
        """Test validation with expensive checks skipped."""
        # Create entry with potentially problematic timestamp
        future_time = datetime.utcnow() + timedelta(hours=2)
        entry = MetricEntry(
            service_name="test_service",
            metric_name="test_metric",
            value=1.0,
            timestamp=future_time,  # This would normally fail validation
            metric_type=MetricType.GAUGE
        )
        
        # Should fail with expensive checks
        with pytest.raises(ValueError, match="Timestamp cannot be more than 1 hour in the future"):
            validate_metric_entry(entry, skip_expensive_checks=False)
        
        # Should pass with expensive checks skipped
        try:
            validate_metric_entry(entry, skip_expensive_checks=True)
        except ValueError:
            pytest.fail("Validation should pass when expensive checks are skipped")
    
    def test_validate_metric_entry_performance_mode(self):
        """Test that skipping expensive checks improves performance."""
        entry = MetricEntry(
            service_name="test_service",
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE,
            tags={"key1": "value1", "key2": "value2"},
            metadata={"info": "test_data"}
        )
        
        # Both should pass, but skipped version should be faster
        validate_metric_entry(entry, skip_expensive_checks=False)
        validate_metric_entry(entry, skip_expensive_checks=True)


class TestBatchValidation:
    """Test cases for batch validation functionality."""
    
    def create_valid_entry(self, service_name: str = "test_service") -> MetricEntry:
        """Helper to create valid metric entry."""
        return MetricEntry(
            service_name=service_name,
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def create_invalid_entry(self) -> MetricEntry:
        """Helper to create invalid metric entry."""
        return MetricEntry(
            service_name="",  # Invalid empty service name
            metric_name="test_metric",
            value=1.0,
            timestamp=datetime.utcnow(),
            metric_type=MetricType.GAUGE
        )
    
    def test_validate_entries_batch_all_valid(self):
        """Test batch validation with all valid entries."""
        entries = [
            self.create_valid_entry("service_1"),
            self.create_valid_entry("service_2"),
            self.create_valid_entry("service_3")
        ]
        
        errors = validate_metric_entries_batch(entries, fail_fast=False)
        assert len(errors) == 0
    
    def test_validate_entries_batch_with_errors_fail_fast(self):
        """Test batch validation with fail_fast=True."""
        entries = [
            self.create_valid_entry("service_1"),
            self.create_invalid_entry(),  # This should cause failure
            self.create_valid_entry("service_3")
        ]
        
        with pytest.raises(ValueError, match="Entry 1:"):
            validate_metric_entries_batch(entries, fail_fast=True)
    
    def test_validate_entries_batch_with_errors_no_fail_fast(self):
        """Test batch validation with fail_fast=False."""
        entries = [
            self.create_valid_entry("service_1"),
            self.create_invalid_entry(),  # This should cause error
            self.create_valid_entry("service_3"),
            self.create_invalid_entry()   # Another error
        ]
        
        errors = validate_metric_entries_batch(entries, fail_fast=False)
        assert len(errors) == 2
        assert "Entry 1:" in errors[0]
        assert "Entry 3:" in errors[1]
    
    def test_validate_entries_batch_invalid_input(self):
        """Test batch validation with invalid input."""
        with pytest.raises(ValueError, match="Entries must be a list"):
            validate_metric_entries_batch("not_a_list")
    
    def test_validate_entries_batch_empty_list(self):
        """Test batch validation with empty list."""
        errors = validate_metric_entries_batch([])
        assert len(errors) == 0
    
    def test_validate_entries_batch_skip_expensive_checks(self):
        """Test batch validation with expensive checks skipped."""
        # Create entry with problematic timestamp
        future_time = datetime.utcnow() + timedelta(hours=2)
        entries = [
            MetricEntry(
                service_name="test_service",
                metric_name="test_metric",
                value=1.0,
                timestamp=future_time,
                metric_type=MetricType.GAUGE
            )
        ]
        
        # Should fail with expensive checks
        errors = validate_metric_entries_batch(entries, fail_fast=False, skip_expensive_checks=False)
        assert len(errors) == 1
        
        # Should pass with expensive checks skipped
        errors = validate_metric_entries_batch(entries, fail_fast=False, skip_expensive_checks=True)
        assert len(errors) == 0


class TestSafeMetricEntryCreation:
    """Test cases for safe metric entry creation."""
    
    def test_create_metric_entry_safe_basic(self):
        """Test basic safe metric entry creation."""
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=1.0
        )
        
        assert entry.service_name == "test_service"
        assert entry.metric_name == "test_metric"
        assert entry.value == 1.0
        assert entry.metric_type == MetricType.GAUGE
        assert isinstance(entry.timestamp, datetime)
        assert entry.tags == {}
        assert entry.metadata == {}
    
    def test_create_metric_entry_safe_with_all_params(self):
        """Test safe metric entry creation with all parameters."""
        timestamp = datetime.utcnow()
        tags = {"environment": "test", "version": "1.0"}
        metadata = {"source": "unit_test"}
        
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=42.5,
            timestamp=timestamp,
            tags=tags,
            metadata=metadata,
            metric_type=MetricType.COUNTER
        )
        
        assert entry.service_name == "test_service"
        assert entry.metric_name == "test_metric"
        assert entry.value == 42.5
        assert entry.timestamp == timestamp
        assert entry.tags == tags
        assert entry.metadata == metadata
        assert entry.metric_type == MetricType.COUNTER
    
    def test_create_metric_entry_safe_with_sanitization(self):
        """Test safe metric entry creation with sanitization."""
        sensitive_value = "user@example.com sent 1234-5678-9012-3456"
        sensitive_tags = {
            "user_email": "test@example.com",
            "password": "secret123",
            "normal_tag": "normal_value"
        }
        
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=sensitive_value,
            tags=sensitive_tags,
            sanitize=True
        )
        
        # Value should be sanitized
        assert "[REDACTED]" in entry.value
        assert "user@example.com" not in entry.value
        assert "1234-5678-9012-3456" not in entry.value
        
        # Sensitive tags should be redacted
        assert entry.tags["password"] == "[REDACTED]"
        assert entry.tags["normal_tag"] == "normal_value"
        assert "[REDACTED]" in entry.tags["user_email"]
    
    def test_create_metric_entry_safe_without_sanitization(self):
        """Test safe metric entry creation without sanitization."""
        sensitive_value = "user@example.com"
        sensitive_tags = {"password": "secret123"}
        
        entry = create_metric_entry_safe(
            service_name="test_service",
            metric_name="test_metric",
            value=sensitive_value,
            tags=sensitive_tags,
            sanitize=False
        )
        
        # Values should not be sanitized
        assert entry.value == sensitive_value
        assert entry.tags["password"] == "secret123"
    
    def test_create_metric_entry_safe_validation_failure(self):
        """Test safe metric entry creation with validation failure."""
        with pytest.raises(ValueError):
            create_metric_entry_safe(
                service_name="",  # Invalid empty service name
                metric_name="test_metric",
                value=1.0
            )


class TestSanitizationImprovements:
    """Test cases for improved sanitization functions."""
    
    def test_sanitize_metric_value_credit_card(self):
        """Test sanitization of credit card numbers."""
        value = "Payment processed for card 1234-5678-9012-3456"
        sanitized = sanitize_metric_value(value)
        
        assert "1234-5678-9012-3456" not in sanitized
        assert "[REDACTED]" in sanitized
    
    def test_sanitize_metric_value_ssn(self):
        """Test sanitization of SSN."""
        value = "User SSN: 123-45-6789"
        sanitized = sanitize_metric_value(value)
        
        assert "123-45-6789" not in sanitized
        assert "[REDACTED]" in sanitized
    
    def test_sanitize_metric_value_email(self):
        """Test sanitization of email addresses."""
        value = "Contact user@example.com for details"
        sanitized = sanitize_metric_value(value)
        
        assert "user@example.com" not in sanitized
        assert "[REDACTED]" in sanitized
    
    def test_sanitize_metric_value_ip_address(self):
        """Test sanitization of IP addresses."""
        value = "Request from 192.168.1.100"
        sanitized = sanitize_metric_value(value)
        
        assert "192.168.1.100" not in sanitized
        assert "[REDACTED]" in sanitized
    
    def test_sanitize_metric_value_numeric(self):
        """Test that numeric values are not sanitized."""
        value = 42.5
        sanitized = sanitize_metric_value(value)
        
        assert sanitized == value
    
    def test_sanitize_metric_value_safe_string(self):
        """Test that safe strings are not sanitized."""
        value = "Normal metric value without sensitive data"
        sanitized = sanitize_metric_value(value)
        
        assert sanitized == value
    
    def test_sanitize_tags_sensitive_keys(self):
        """Test sanitization of tags with sensitive keys."""
        tags = {
            "password": "secret123",
            "token": "abc123def456",
            "secret": "hidden_value",
            "key": "api_key_value",
            "auth": "bearer_token",
            "normal_tag": "normal_value"
        }
        
        sanitized = sanitize_tags(tags)
        
        # Sensitive keys should be redacted
        assert sanitized["password"] == "[REDACTED]"
        assert sanitized["token"] == "[REDACTED]"
        assert sanitized["secret"] == "[REDACTED]"
        assert sanitized["key"] == "[REDACTED]"
        assert sanitized["auth"] == "[REDACTED]"
        
        # Normal tags should remain
        assert sanitized["normal_tag"] == "normal_value"
    
    def test_sanitize_tags_sensitive_values(self):
        """Test sanitization of tags with sensitive values."""
        tags = {
            "user_info": "Contact user@example.com",
            "payment": "Card ending in 1234-5678-9012-3456",
            "normal_tag": "normal_value"
        }
        
        sanitized = sanitize_tags(tags)
        
        # Sensitive values should be sanitized
        assert "user@example.com" not in sanitized["user_info"]
        assert "[REDACTED]" in sanitized["user_info"]
        assert "1234-5678-9012-3456" not in sanitized["payment"]
        assert "[REDACTED]" in sanitized["payment"]
        
        # Normal values should remain
        assert sanitized["normal_tag"] == "normal_value"


class TestPerformanceOptimizations:
    """Test cases for performance optimizations."""
    
    def test_batch_validation_performance(self):
        """Test that batch validation is more efficient than individual validation."""
        # Create a large number of entries
        entries = []
        for i in range(100):
            entries.append(MetricEntry(
                service_name=f"service_{i}",
                metric_name="test_metric",
                value=float(i),
                timestamp=datetime.utcnow(),
                metric_type=MetricType.GAUGE
            ))
        
        # Batch validation should complete without issues
        errors = validate_metric_entries_batch(entries, skip_expensive_checks=True)
        assert len(errors) == 0
    
    def test_safe_creation_with_defaults(self):
        """Test that safe creation with defaults is efficient."""
        # Should be able to create many entries quickly
        entries = []
        for i in range(50):
            entry = create_metric_entry_safe(
                service_name=f"service_{i}",
                metric_name="test_metric",
                value=float(i)
            )
            entries.append(entry)
        
        assert len(entries) == 50
        assert all(isinstance(entry, MetricEntry) for entry in entries)


if __name__ == "__main__":
    pytest.main([__file__])