"""
Simple test to debug the MetricsBuffer hanging issue.
"""

import pytest
from datetime import datetime
from services.health_monitoring_service.core.metrics_buffer import (
    MetricsBuffer,
    BufferConfig
)
from services.health_monitoring_service.core.metrics_models import (
    MetricEntry,
    MetricType
)


def create_test_entry(service_name: str = "test_service", 
                     metric_name: str = "test_metric", 
                     value: float = 1.0) -> MetricEntry:
    """Helper method to create test metric entries."""
    return MetricEntry(
        service_name=service_name,
        metric_name=metric_name,
        value=value,
        timestamp=datetime.utcnow(),
        metric_type=MetricType.GAUGE
    )


def test_simple_buffer_creation():
    """Test basic buffer creation."""
    buffer = MetricsBuffer()
    assert buffer is not None
    assert len(buffer._buffer) == 0


def test_simple_add_entry():
    """Test adding a single entry."""
    buffer = MetricsBuffer()
    entry = create_test_entry()
    
    buffer.add_entry(entry)
    
    assert len(buffer._buffer) == 1
    assert buffer.stats.total_entries_added == 1


def test_simple_overflow():
    """Test simple overflow scenario."""
    config = BufferConfig(max_size=2, drop_oldest_on_overflow=True)
    buffer = MetricsBuffer(config=config)
    
    # Add first entry
    buffer.add_entry(create_test_entry("service_1"))
    assert len(buffer._buffer) == 1
    
    # Add second entry
    buffer.add_entry(create_test_entry("service_2"))
    assert len(buffer._buffer) == 2
    
    # Add third entry - should trigger")assed!ts p tessimpleprint("All   
  flow()_overt_simple tesry()
   entimple_add_
    test_screation()le_buffer_st_simp":
    te_main__"_ame__ == 


if __nmese_naservicce_3" in t "serviasserames
    e_nt in servicvice_1" not "ser asser  ntries]
 ry in ent_name for entry.service [es =e_nameservic()
    ies_entrbuffer.get  entries = pped
  dest was dro the ol# Check that  
    
  enue to maxlstill be 2 dhould r) == 2  # Sffer._buffelen(bu   assert 
 ))e_3"try("servicate_test_en(crentryr.add_e   buffelow
  overf