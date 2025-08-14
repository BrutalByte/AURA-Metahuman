"""
Integration tests for dependency management API endpoints.

Tests the REST API endpoints for dependency configuration, visualization,
prediction, simulation, and adaptive learning.
"""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from fastapi.testclient import TestClient
from fastapi import FastAPI
import json

from api.dependency_routes import router, set_dependency_service_references
from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from core.enhanced_dependency_models import (
    EnhancedDependencyRelation,
    DependencySuggestion,
    SimulationResult
)
from core.dependency_manager import DependencyTypeEnum, ImpactLevelEnum
from core.interfaces import ServiceStatusEnum


class TestDependencyAPI:
    """Test cases for dependency management API endpoints."""
    
    @pytest.fixture
    def mock_services(self):
        """Create mock services for testing."""
        # Mock enhanced dependency manager
        edm = AsyncMock(spec=EnhancedDependencyManager)
        edm.get_dependency_graph.return_value = Mock(
            to_dict=Mock(return_value={
                "nodes": [{"id": "service1"}, {"id": "service2"}],
                "edges": [{"source": "service1", "target": "service2"}]
            })
        )
        edm.get_dependency_health_status.return_value = {
            "service1": {"status": "healthy", "dependencies": ["service2"]}
        }
        edm.update_dependency_relation.return_value = True
        edm.service_registry = AsyncMock()
        edm.service_registry.get_dependencies.return_value = {"service2"}
        edm.service_registry.get_dependents.return_value = set()
        
        # Mock dependency visualizer
        dv = AsyncMock(spec=DependencyVisualizer)
        dv.generate_mermaid_diagram.return_value = "graph TD\n  A --> B"
        dv.generate_d3_json.return_value = {
            "nodes": [{"id": "service1"}, {"id": "service2"}],
            "links": [{"source": "service1", "target": "service2"}]
        }
        dv.generate_dependency_matrix.return_value = {
            "services": ["service1", "service2"],
            "matrix": [[0, 1], [0, 0]]
        }
        dv.generate_dependency_stats.return_value = {
            "total_services": 2,
            "total_dependencies": 1,
            "avg_dependencies_per_service": 0.5
        }
        
        # Mock dependency config manager
        dcm = AsyncMock(spec=DependencyConfigManager)
        dcm.dependency_manager = edm
        dcm.add_dependency.return_value = True
        dcm.remove_dependency.return_value = True
        dcm.get_configuration_summary.return_value = {
            "total_relations": 1,
            "by_type": {"hard": 1, "soft": 0, "optional": 0}
        }
        dcm.get_configuration_history.return_value = [
            {"timestamp": "2025-01-19T10:00:00Z", "action": "add", "service": "service1"}
        ]
        
        # Mock predictive analysis engine
        pae = AsyncMock()
        pae.get_all_predictions.return_value = {
            "service1": Mock(
                to_dict=Mock(return_value={
                    "service_name": "service1",
                    "failure_probability": 0.1,
                    "confidence": 0.8
                })
            )
        }
        pae.get_prediction.return_value = Mock(
            to_dict=Mock(return_value={
                "service_name": "service1",
                "failure_probability": 0.1,
                "confidence": 0.8
            })
        )
        pae.generate_risk_assessment.return_value = {
            "overall_risk": "low",
            "critical_services": [],
            "recommendations": []
        }
        pae.get_recommended_actions.return_value = [
            {"action": "monitor", "service": "service1", "priority": "low"}
        ]
        
        # Mock simulation engine
        se = AsyncMock()
        se.create_simulation_model.return_value = {"id": "model1", "services": ["service1", "service2"]}
        se.simulate_service_failure.return_value = Mock(
            to_dict=Mock(return_value={
                "scenario_name": "test_scenario",
                "failed_services": ["service1"],
                "affected_services": {"service2": "degraded"},
                "metrics": {"impact_score": 2.5}
            })
        )
        se.get_all_simulation_results.return_value = {
            "scenario1": Mock(
                to_dict=Mock(return_value={
                    "scenario_name": "scenario1",
                    "failed_services": ["service1"],
                    "metrics": {"impact_score": 2.5}
                })
            )
        }
        se.get_simulation_result.return_value = Mock(
            to_dict=Mock(return_value={
                "scenario_name": "scenario1",
                "failed_services": ["service1"],
                "metrics": {"impact_score": 2.5}
            })
        )
        se.generate_simulation_report.return_value = {
            "scenario_name": "scenario1",
            "summary": {"total_failed": 1, "total_affected": 1},
            "recommendations": []
        }
        se.delete_simulation_result.return_value = True
        
        # Mock adaptive learning module
        alm = AsyncMock()
        alm.get_dependency_suggestions.return_value = [
            Mock(
                to_dict=Mock(return_value={
                    "suggestion_id": "suggestion1",
                    "dependent": "service1",
                    "dependency": "service3",
                    "action": "add",
                    "confidence": 0.8,
                    "status": "pending"
                })
            )
        ]
        alm.get_dependency_suggestion.return_value = Mock(
            to_dict=Mock(return_value={
                "suggestion_id": "suggestion1",
                "dependent": "service1",
                "dependency": "service3",
                "action": "add",
                "confidence": 0.8,
                "status": "pending"
            })
        )
        alm.approve_suggestion.return_value = True
        alm.reject_suggestion.return_value = True
        alm.get_learning_statistics.return_value = {
            "pattern_counts": {"total": 5, "high_frequency": 2},
            "suggestion_counts": {"total": 3, "by_status": {"pending": 1, "approved": 1, "rejected": 1}},
            "avg_confidence": 0.75
        }
        
        return edm, dv, dcm, pae, se, alm
    
    @pytest.fixture
    def test_app(self, mock_services):
        """Create test FastAPI app with dependency routes."""
        app = FastAPI()
        app.include_router(router, prefix="/api/v1")
        
        # Set service references
        set_dependency_service_references(*mock_services)
        
        return app
    
    @pytest.fixture
    def client(self, test_app):
        """Create test client."""
        return TestClient(test_app)
    
    def test_get_dependency_graph(self, client):
        """Test getting dependency graph."""
        response = client.get("/api/v1/dependencies/graph")
        
        assert response.status_code == 200
        data = response.json()
        assert "nodes" in data
        assert "edges" in data
        assert len(data["nodes"]) == 2
        assert len(data["edges"]) == 1
    
    def test_get_dependency_graph_mermaid(self, client):
        """Test getting Mermaid diagram."""
        response = client.get("/api/v1/dependencies/graph/mermaid")
        
        assert response.status_code == 200
        data = response.json()
        assert "mermaid" in data
        assert "graph TD" in data["mermaid"]
    
    def test_get_dependency_graph_d3(self, client):
        """Test getting D3 JSON."""
        response = client.get("/api/v1/dependencies/graph/d3")
        
        assert response.status_code == 200
        data = response.json()
        assert "nodes" in data
        assert "links" in data
    
    def test_get_dependency_matrix(self, client):
        """Test getting dependency matrix."""
        response = client.get("/api/v1/dependencies/graph/matrix")
        
        assert response.status_code == 200
        data = response.json()
        assert "services" in data
        assert "matrix" in data
    
    def test_get_dependency_stats(self, client):
        """Test getting dependency statistics."""
        response = client.get("/api/v1/dependencies/graph/stats")
        
        assert response.status_code == 200
        data = response.json()
        assert "total_services" in data
        assert "total_dependencies" in data
        assert "avg_dependencies_per_service" in data
    
    def test_get_service_dependencies(self, client):
        """Test getting dependencies for a specific service."""
        response = client.get("/api/v1/dependencies/service/service1")
        
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "service1"
        assert "dependencies" in data
        assert "dependents" in data
        assert "dependency_status" in data
    
    def test_update_dependency_relation(self, client):
        """Test updating a dependency relation."""
        request_data = {
            "dependent": "service1",
            "dependency": "service2",
            "dependency_type": "hard",
            "criticality": 0.8,
            "fallback_strategy": "retry",
            "timeout_seconds": 30.0
        }
        
        response = client.put("/api/v1/dependencies/relation", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["dependent"] == "service1"
        assert data["dependency"] == "service2"
    
    def test_update_dependency_relation_invalid_type(self, client):
        """Test updating dependency relation with invalid type."""
        request_data = {
            "dependent": "service1",
            "dependency": "service2",
            "dependency_type": "invalid_type",
            "criticality": 0.8
        }
        
        response = client.put("/api/v1/dependencies/relation", json=request_data)
        
        assert response.status_code == 400
        assert "Invalid dependency type" in response.json()["detail"]
    
    def test_add_dependency_relation(self, client):
        """Test adding a new dependency relation."""
        request_data = {
            "dependent": "service1",
            "dependency": "service3",
            "dependency_type": "soft",
            "criticality": 0.6,
            "fallback_strategy": "cache",
            "timeout_seconds": 15.0
        }
        
        response = client.post("/api/v1/dependencies/relation", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["dependent"] == "service1"
        assert data["dependency"] == "service3"
    
    def test_remove_dependency_relation(self, client):
        """Test removing a dependency relation."""
        response = client.delete("/api/v1/dependencies/relation/service1/service2")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert data["dependent"] == "service1"
        assert data["dependency"] == "service2"
    
    def test_get_configuration_summary(self, client):
        """Test getting configuration summary."""
        response = client.get("/api/v1/dependencies/config/summary")
        
        assert response.status_code == 200
        data = response.json()
        assert "total_relations" in data
        assert "by_type" in data
    
    def test_get_configuration_history(self, client):
        """Test getting configuration history."""
        response = client.get("/api/v1/dependencies/config/history")
        
        assert response.status_code == 200
        data = response.json()
        assert "history" in data
        assert len(data["history"]) > 0
    
    def test_get_failure_predictions(self, client):
        """Test getting failure predictions."""
        response = client.get("/api/v1/dependencies/predictions")
        
        assert response.status_code == 200
        data = response.json()
        assert "predictions" in data
        assert "count" in data
        assert len(data["predictions"]) > 0
    
    def test_get_service_prediction(self, client):
        """Test getting prediction for a specific service."""
        response = client.get("/api/v1/dependencies/predictions/service1")
        
        assert response.status_code == 200
        data = response.json()
        assert data["service_name"] == "service1"
        assert "failure_probability" in data
        assert "confidence" in data
    
    def test_get_risk_assessment(self, client):
        """Test getting risk assessment."""
        response = client.get("/api/v1/dependencies/risk-assessment")
        
        assert response.status_code == 200
        data = response.json()
        assert "overall_risk" in data
        assert "critical_services" in data
        assert "recommendations" in data
    
    def test_get_recommended_actions(self, client):
        """Test getting recommended actions."""
        response = client.get("/api/v1/dependencies/recommendations")
        
        assert response.status_code == 200
        data = response.json()
        assert "recommendations" in data
        assert len(data["recommendations"]) > 0
    
    def test_run_failure_simulation(self, client):
        """Test running a failure simulation."""
        request_data = {
            "failed_services": ["service1"],
            "scenario_name": "test_scenario"
        }
        
        response = client.post("/api/v1/dependencies/simulate", json=request_data)
        
        assert response.status_code == 200
        data = response.json()
        assert data["scenario_name"] == "test_scenario"
        assert "failed_services" in data
        assert "affected_services" in data
        assert "metrics" in data
    
    def test_get_simulation_results(self, client):
        """Test getting all simulation results."""
        response = client.get("/api/v1/dependencies/simulations")
        
        assert response.status_code == 200
        data = response.json()
        assert "simulations" in data
        assert "count" in data
        assert len(data["simulations"]) > 0
    
    def test_get_simulation_result(self, client):
        """Test getting a specific simulation result."""
        response = client.get("/api/v1/dependencies/simulations/scenario1")
        
        assert response.status_code == 200
        data = response.json()
        assert data["scenario_name"] == "scenario1"
        assert "failed_services" in data
        assert "metrics" in data
    
    def test_get_simulation_report(self, client):
        """Test getting a simulation report."""
        response = client.get("/api/v1/dependencies/simulations/scenario1/report")
        
        assert response.status_code == 200
        data = response.json()
        assert data["scenario_name"] == "scenario1"
        assert "summary" in data
        assert "recommendations" in data
    
    def test_delete_simulation_result(self, client):
        """Test deleting a simulation result."""
        response = client.delete("/api/v1/dependencies/simulations/scenario1")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
    
    def test_get_dependency_suggestions(self, client):
        """Test getting dependency suggestions."""
        response = client.get("/api/v1/dependencies/suggestions")
        
        assert response.status_code == 200
        data = response.json()
        assert "suggestions" in data
        assert "count" in data
        assert len(data["suggestions"]) > 0
    
    def test_get_dependency_suggestions_filtered(self, client):
        """Test getting filtered dependency suggestions."""
        response = client.get("/api/v1/dependencies/suggestions?status=pending")
        
        assert response.status_code == 200
        data = response.json()
        assert "suggestions" in data
        assert "count" in data
    
    def test_get_dependency_suggestion(self, client):
        """Test getting a specific dependency suggestion."""
        response = client.get("/api/v1/dependencies/suggestions/suggestion1")
        
        assert response.status_code == 200
        data = response.json()
        assert data["suggestion_id"] == "suggestion1"
        assert "dependent" in data
        assert "dependency" in data
        assert "action" in data
        assert "confidence" in data
        assert "status" in data
    
    def test_approve_dependency_suggestion(self, client):
        """Test approving a dependency suggestion."""
        response = client.post("/api/v1/dependencies/suggestions/suggestion1/approve")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "approved" in data["message"]
    
    def test_reject_dependency_suggestion(self, client):
        """Test rejecting a dependency suggestion."""
        response = client.post("/api/v1/dependencies/suggestions/suggestion1/reject")
        
        assert response.status_code == 200
        data = response.json()
        assert "message" in data
        assert "rejected" in data["message"]
    
    def test_get_learning_statistics(self, client):
        """Test getting learning statistics."""
        response = client.get("/api/v1/dependencies/learning/statistics")
        
        assert response.status_code == 200
        data = response.json()
        assert "pattern_counts" in data
        assert "suggestion_counts" in data
        assert "avg_confidence" in data
    
    def test_service_not_available_error(self, client):
        """Test error handling when services are not available."""
        # Clear service references to simulate unavailable services
        set_dependency_service_references(None, None, None, None, None, None)
        
        response = client.get("/api/v1/dependencies/graph")
        
        assert response.status_code == 503
        assert "not available" in response.json()["detail"]
    
    def test_invalid_request_data(self, client, mock_services):
        """Test handling of invalid request data."""
        # Reset service references
        set_dependency_service_references(*mock_services)
        
        # Test with missing required fields
        request_data = {
            "dependent": "service1",
            # Missing dependency, dependency_type, and criticality
        }
        
        response = client.put("/api/v1/dependencies/relation", json=request_data)
        
        assert response.status_code == 422  # Validation error
    
    def test_not_found_errors(self, client, mock_services):
        """Test handling of not found errors."""
        # Reset service references
        set_dependency_service_references(*mock_services)
        
        # Mock services to return None/False for not found cases
        mock_services[4].get_simulation_result.return_value = None  # simulation engine
        mock_services[5].get_dependency_suggestion.return_value = None  # learning module
        
        # Test simulation not found
        response = client.get("/api/v1/dependencies/simulations/nonexistent")
        assert response.status_code == 404
        
        # Test suggestion not found
        response = client.get("/api/v1/dependencies/suggestions/nonexistent")
        assert response.status_code == 404


if __name__ == "__main__":
    pytest.main([__file__])