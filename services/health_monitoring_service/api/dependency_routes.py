"""
API routes for dependency management features.

Provides REST API endpoints for dependency visualization, configuration,
prediction, simulation, and adaptive learning.
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field

from core.enhanced_dependency_manager import EnhancedDependencyManager
from core.dependency_visualizer import DependencyVisualizer
from core.dependency_config_manager import DependencyConfigManager
from core.predictive_analysis_engine import PredictiveAnalysisEngine
from core.simulation_engine import SimulationEngine
from core.adaptive_learning_module import AdaptiveLearningModule
from core.dependency_manager import DependencyTypeEnum

logger = logging.getLogger(__name__)

# Create API router
router = APIRouter(prefix="/dependencies", tags=["dependencies"])

# Global references to services (will be set by main.py)
enhanced_dependency_manager = None
dependency_visualizer = None
dependency_config_manager = None
predictive_analysis_engine = None
simulation_engine = None
adaptive_learning_module = None


def get_enhanced_dependency_manager():
    """Dependency to get enhanced dependency manager."""
    if not enhanced_dependency_manager:
        raise HTTPException(status_code=503, detail="Enhanced dependency manager not available")
    return enhanced_dependency_manager


def get_dependency_visualizer():
    """Dependency to get dependency visualizer."""
    if not dependency_visualizer:
        raise HTTPException(status_code=503, detail="Dependency visualizer not available")
    return dependency_visualizer


def get_dependency_config_manager():
    """Dependency to get dependency config manager."""
    if not dependency_config_manager:
        raise HTTPException(status_code=503, detail="Dependency config manager not available")
    return dependency_config_manager


def get_predictive_analysis_engine():
    """Dependency to get predictive analysis engine."""
    if not predictive_analysis_engine:
        raise HTTPException(status_code=503, detail="Predictive analysis engine not available")
    return predictive_analysis_engine


def get_simulation_engine():
    """Dependency to get simulation engine."""
    if not simulation_engine:
        raise HTTPException(status_code=503, detail="Simulation engine not available")
    return simulation_engine


def get_adaptive_learning_module():
    """Dependency to get adaptive learning module."""
    if not adaptive_learning_module:
        raise HTTPException(status_code=503, detail="Adaptive learning module not available")
    return adaptive_learning_module


# Pydantic models for API requests/responses
class DependencyRelationRequest(BaseModel):
    dependent: str = Field(..., description="Service that depends on another")
    dependency: str = Field(..., description="Service being depended upon")
    dependency_type: str = Field(..., description="Type of dependency (hard, soft, optional)")
    criticality: float = Field(..., ge=0.0, le=1.0, description="Criticality level (0.0 to 1.0)")
    fallback_strategy: Optional[str] = Field(None, description="Fallback strategy when dependency fails")
    timeout_seconds: Optional[float] = Field(None, gt=0, description="Timeout for dependency calls")


class DependencyRelationResponse(BaseModel):
    dependent: str
    dependency: str
    dependency_type: str
    criticality: float
    fallback_strategy: Optional[str]
    timeout_seconds: Optional[float]
    observed_frequency: float
    confidence_level: float
    last_updated: Optional[str]
    failure_count: int
    avg_response_time: Optional[float]


class SimulationRequest(BaseModel):
    failed_services: List[str] = Field(..., description="List of services to simulate as failed")
    scenario_name: Optional[str] = Field(None, description="Name for the simulation scenario")


class SuggestionApprovalRequest(BaseModel):
    action: str = Field(..., description="Action to take (approve or reject)")


# Dependency Graph Endpoints
@router.get("/graph")
async def get_dependency_graph(
    manager = Depends(get_enhanced_dependency_manager)
):
    """Get the complete dependency graph data for visualization."""
    try:
        graph = await manager.get_dependency_graph()
        return graph.to_dict()
        
    except Exception as e:
        logger.error(f"Error getting dependency graph: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get dependency graph")


@router.get("/graph/mermaid")
async def get_dependency_graph_mermaid(
    visualizer = Depends(get_dependency_visualizer)
):
    """Get dependency graph as a Mermaid diagram."""
    try:
        mermaid = await visualizer.generate_mermaid_diagram()
        return {"mermaid": mermaid}
        
    except Exception as e:
        logger.error(f"Error generating Mermaid diagram: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate Mermaid diagram")


@router.get("/graph/d3")
async def get_dependency_graph_d3(
    visualizer = Depends(get_dependency_visualizer)
):
    """Get dependency graph as D3.js compatible JSON."""
    try:
        d3_data = await visualizer.generate_d3_json()
        return d3_data
        
    except Exception as e:
        logger.error(f"Error generating D3 JSON: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate D3 JSON")


@router.get("/graph/matrix")
async def get_dependency_matrix(
    visualizer = Depends(get_dependency_visualizer)
):
    """Get dependency matrix representation."""
    try:
        matrix = await visualizer.generate_dependency_matrix()
        return matrix
        
    except Exception as e:
        logger.error(f"Error generating dependency matrix: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate dependency matrix")


@router.get("/graph/stats")
async def get_dependency_stats(
    visualizer = Depends(get_dependency_visualizer)
):
    """Get statistics about the dependency graph."""
    try:
        stats = await visualizer.generate_dependency_stats()
        return stats
        
    except Exception as e:
        logger.error(f"Error generating dependency stats: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate dependency stats")


# Service-specific Dependency Endpoints
@router.get("/service/{service_name}")
async def get_service_dependencies(
    service_name: str,
    manager = Depends(get_enhanced_dependency_manager)
):
    """Get dependencies for a specific service."""
    try:
        # Get dependency health status
        dependency_status = await manager.get_dependency_health_status(service_name)
        
        # Get service dependencies and dependents
        dependencies = await manager.service_registry.get_dependencies(service_name)
        dependents = await manager.service_registry.get_dependents(service_name)
        
        return {
            "service": service_name,
            "dependencies": list(dependencies),
            "dependents": list(dependents),
            "dependency_status": dependency_status
        }
        
    except Exception as e:
        logger.error(f"Error getting dependencies for {service_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get service dependencies")


# Dependency Configuration Endpoints
@router.put("/relation")
async def update_dependency_relation(
    request: DependencyRelationRequest,
    config_manager = Depends(get_dependency_config_manager)
):
    """Update a dependency relationship."""
    try:
        # Validate dependency type
        try:
            dep_type = DependencyTypeEnum(request.dependency_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid dependency type: {request.dependency_type}")
        
        # Update the relation
        result = await config_manager.dependency_manager.update_dependency_relation(
            dependent=request.dependent,
            dependency=request.dependency,
            relation_type=dep_type,
            criticality=request.criticality,
            fallback_strategy=request.fallback_strategy,
            timeout_seconds=request.timeout_seconds
        )
        
        if not result:
            raise HTTPException(status_code=404, detail="Dependency relation not found")
        
        return {
            "message": "Dependency relation updated successfully",
            "dependent": request.dependent,
            "dependency": request.dependency
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error updating dependency relation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to update dependency relation")


@router.post("/relation")
async def add_dependency_relation(
    request: DependencyRelationRequest,
    config_manager = Depends(get_dependency_config_manager)
):
    """Add a new dependency relationship."""
    try:
        # Validate dependency type
        try:
            dep_type = DependencyTypeEnum(request.dependency_type)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid dependency type: {request.dependency_type}")
        
        # Add the relation
        result = await config_manager.add_dependency(
            dependent=request.dependent,
            dependency=request.dependency,
            dep_type=dep_type,
            criticality=request.criticality,
            fallback_strategy=request.fallback_strategy,
            timeout_seconds=request.timeout_seconds
        )
        
        if not result:
            raise HTTPException(status_code=400, detail="Failed to add dependency relation")
        
        return {
            "message": "Dependency relation added successfully",
            "dependent": request.dependent,
            "dependency": request.dependency
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error adding dependency relation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to add dependency relation")


@router.delete("/relation/{dependent}/{dependency}")
async def remove_dependency_relation(
    dependent: str,
    dependency: str,
    config_manager = Depends(get_dependency_config_manager)
):
    """Remove a dependency relationship."""
    try:
        result = await config_manager.remove_dependency(dependent, dependency)
        
        if not result:
            raise HTTPException(status_code=404, detail="Dependency relation not found")
        
        return {
            "message": "Dependency relation removed successfully",
            "dependent": dependent,
            "dependency": dependency
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error removing dependency relation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to remove dependency relation")


@router.get("/config/summary")
async def get_configuration_summary(
    config_manager = Depends(get_dependency_config_manager)
):
    """Get a summary of the current dependency configuration."""
    try:
        summary = await config_manager.get_configuration_summary()
        return summary
        
    except Exception as e:
        logger.error(f"Error getting configuration summary: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get configuration summary")


@router.get("/config/history")
async def get_configuration_history(
    config_manager = Depends(get_dependency_config_manager)
):
    """Get history of configuration changes."""
    try:
        history = await config_manager.get_configuration_history()
        return {"history": history}
        
    except Exception as e:
        logger.error(f"Error getting configuration history: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get configuration history")


# Prediction Endpoints
@router.get("/predictions")
async def get_failure_predictions(
    analysis_engine = Depends(get_predictive_analysis_engine)
):
    """Get current failure predictions."""
    try:
        predictions = await analysis_engine.get_all_predictions()
        return {
            "predictions": [prediction.to_dict() for prediction in predictions.values()],
            "count": len(predictions)
        }
        
    except Exception as e:
        logger.error(f"Error getting failure predictions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get failure predictions")


@router.get("/predictions/{service_name}")
async def get_service_prediction(
    service_name: str,
    analysis_engine = Depends(get_predictive_analysis_engine)
):
    """Get prediction for a specific service."""
    try:
        prediction = await analysis_engine.get_prediction(service_name)
        
        if not prediction:
            raise HTTPException(status_code=404, detail=f"No prediction found for service {service_name}")
        
        return prediction.to_dict()
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting prediction for {service_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get service prediction")


@router.get("/risk-assessment")
async def get_risk_assessment(
    analysis_engine = Depends(get_predictive_analysis_engine)
):
    """Get overall system risk assessment."""
    try:
        assessment = await analysis_engine.generate_risk_assessment()
        return assessment
        
    except Exception as e:
        logger.error(f"Error generating risk assessment: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate risk assessment")


@router.get("/recommendations")
async def get_recommended_actions(
    analysis_engine = Depends(get_predictive_analysis_engine)
):
    """Get recommended actions based on current risk assessment."""
    try:
        assessment = await analysis_engine.generate_risk_assessment()
        recommendations = await analysis_engine.get_recommended_actions(assessment)
        return {"recommendations": recommendations}
        
    except Exception as e:
        logger.error(f"Error getting recommendations: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get recommendations")


# Simulation Endpoints
@router.post("/simulate")
async def run_failure_simulation(
    request: SimulationRequest,
    sim_engine = Depends(get_simulation_engine)
):
    """Run a failure simulation."""
    try:
        # Create simulation model
        model = await sim_engine.create_simulation_model()
        
        # Run simulation
        result = await sim_engine.simulate_service_failure(
            simulation_model=model,
            failed_services=request.failed_services,
            scenario_name=request.scenario_name
        )
        
        return result.to_dict()
        
    except Exception as e:
        logger.error(f"Error running simulation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to run simulation")


@router.get("/simulations")
async def get_simulation_results(
    sim_engine = Depends(get_simulation_engine)
):
    """Get all simulation results."""
    try:
        results = await sim_engine.get_all_simulation_results()
        return {
            "simulations": [result.to_dict() for result in results.values()],
            "count": len(results)
        }
        
    except Exception as e:
        logger.error(f"Error getting simulation results: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get simulation results")


@router.get("/simulations/{scenario_name}")
async def get_simulation_result(
    scenario_name: str,
    sim_engine = Depends(get_simulation_engine)
):
    """Get a specific simulation result."""
    try:
        result = await sim_engine.get_simulation_result(scenario_name)
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Simulation {scenario_name} not found")
        
        return result.to_dict()
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting simulation result {scenario_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get simulation result")


@router.get("/simulations/{scenario_name}/report")
async def get_simulation_report(
    scenario_name: str,
    sim_engine = Depends(get_simulation_engine)
):
    """Get a detailed report for a simulation."""
    try:
        result = await sim_engine.get_simulation_result(scenario_name)
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Simulation {scenario_name} not found")
        
        report = await sim_engine.generate_simulation_report(result)
        return report
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error generating simulation report for {scenario_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to generate simulation report")


@router.delete("/simulations/{scenario_name}")
async def delete_simulation_result(
    scenario_name: str,
    sim_engine = Depends(get_simulation_engine)
):
    """Delete a simulation result."""
    try:
        result = await sim_engine.delete_simulation_result(scenario_name)
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Simulation {scenario_name} not found")
        
        return {"message": f"Simulation {scenario_name} deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting simulation {scenario_name}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to delete simulation")


# Adaptive Learning Endpoints
@router.get("/suggestions")
async def get_dependency_suggestions(
    status: Optional[str] = Query(None, description="Filter by status (pending, approved, rejected)"),
    learning_module = Depends(get_adaptive_learning_module)
):
    """Get dependency model improvement suggestions."""
    try:
        suggestions = await learning_module.get_dependency_suggestions(status)
        return {
            "suggestions": [suggestion.to_dict() for suggestion in suggestions],
            "count": len(suggestions)
        }
        
    except Exception as e:
        logger.error(f"Error getting dependency suggestions: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get dependency suggestions")


@router.get("/suggestions/{suggestion_id}")
async def get_dependency_suggestion(
    suggestion_id: str,
    learning_module = Depends(get_adaptive_learning_module)
):
    """Get a specific dependency suggestion."""
    try:
        suggestion = await learning_module.get_dependency_suggestion(suggestion_id)
        
        if not suggestion:
            raise HTTPException(status_code=404, detail=f"Suggestion {suggestion_id} not found")
        
        return suggestion.to_dict()
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting suggestion {suggestion_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get suggestion")


@router.post("/suggestions/{suggestion_id}/approve")
async def approve_dependency_suggestion(
    suggestion_id: str,
    learning_module = Depends(get_adaptive_learning_module)
):
    """Approve and apply a dependency suggestion."""
    try:
        result = await learning_module.approve_suggestion(suggestion_id)
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Suggestion {suggestion_id} not found or already processed")
        
        return {"message": f"Suggestion {suggestion_id} approved and applied successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error approving suggestion {suggestion_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to approve suggestion")


@router.post("/suggestions/{suggestion_id}/reject")
async def reject_dependency_suggestion(
    suggestion_id: str,
    learning_module = Depends(get_adaptive_learning_module)
):
    """Reject a dependency suggestion."""
    try:
        result = await learning_module.reject_suggestion(suggestion_id)
        
        if not result:
            raise HTTPException(status_code=404, detail=f"Suggestion {suggestion_id} not found or already processed")
        
        return {"message": f"Suggestion {suggestion_id} rejected successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error rejecting suggestion {suggestion_id}: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to reject suggestion")


@router.get("/learning/statistics")
async def get_learning_statistics(
    learning_module = Depends(get_adaptive_learning_module)
):
    """Get statistics about the adaptive learning process."""
    try:
        stats = await learning_module.get_learning_statistics()
        return stats
        
    except Exception as e:
        logger.error(f"Error getting learning statistics: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to get learning statistics")


# Set global service references (called from main.py)
def set_dependency_service_references(edm, dv, dcm, pae, se, alm):
    """Set global references to dependency service instances."""
    global enhanced_dependency_manager, dependency_visualizer, dependency_config_manager
    global predictive_analysis_engine, simulation_engine, adaptive_learning_module
    
    enhanced_dependency_manager = edm
    dependency_visualizer = dv
    dependency_config_manager = dcm
    predictive_analysis_engine = pae
    simulation_engine = se
    adaptive_learning_module = alm