#!/usr/bin/env python3
"""
Database Migration: Create Enhanced Dependency Schema
Version: 001
Description: Creates the enhanced dependency management schema in Neo4j
"""

import asyncio
import logging
from typing import Dict, Any
from neo4j import AsyncGraphDatabase
import os
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DependencyMigration001:
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str):
        self.driver = AsyncGraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
        self.migration_version = "001"
        self.migration_name = "create_enhanced_dependency_schema"
    
    async def up(self):
        """Apply the migration."""
        logger.info(f"Applying migration {self.migration_version}: {self.migration_name}")
        
        async with self.driver.session() as session:
            # Create constraints and indexes
            await self._create_constraints(session)
            await self._create_indexes(session)
            
            # Create enhanced node types
            await self._create_enhanced_nodes(session)
            
            # Create enhanced relationship types
            await self._create_enhanced_relationships(session)
            
            # Create system nodes
            await self._create_system_nodes(session)
            
            # Record migration
            await self._record_migration(session)
        
        logger.info(f"Migration {self.migration_version} applied successfully")
    
    async def down(self):
        """Rollback the migration."""
        logger.info(f"Rolling back migration {self.migration_version}: {self.migration_name}")
        
        async with self.driver.session() as session:
            # Remove enhanced properties and relationships
            await self._remove_enhanced_schema(session)
            
            # Remove migration record
            await self._remove_migration_record(session)
        
        logger.info(f"Migration {self.migration_version} rolled back successfully")
    
    async def _create_constraints(self, session):
        """Create database constraints."""
        constraints = [
            # Service node constraints
            "CREATE CONSTRAINT service_id_unique IF NOT EXISTS FOR (s:Service) REQUIRE s.id IS UNIQUE",
            "CREATE CONSTRAINT service_name_unique IF NOT EXISTS FOR (s:Service) REQUIRE s.name IS UNIQUE",
            
            # Dependency relationship constraints
            "CREATE CONSTRAINT dependency_id_unique IF NOT EXISTS FOR ()-[d:DEPENDS_ON]-() REQUIRE d.id IS UNIQUE",
            
            # Prediction node constraints
            "CREATE CONSTRAINT prediction_id_unique IF NOT EXISTS FOR (p:Prediction) REQUIRE p.id IS UNIQUE",
            
            # Simulation node constraints
            "CREATE CONSTRAINT simulation_id_unique IF NOT EXISTS FOR (s:Simulation) REQUIRE s.id IS UNIQUE",
            
            # Suggestion node constraints
            "CREATE CONSTRAINT suggestion_id_unique IF NOT EXISTS FOR (s:Suggestion) REQUIRE s.id IS UNIQUE",
            
            # Migration tracking constraints
            "CREATE CONSTRAINT migration_version_unique IF NOT EXISTS FOR (m:Migration) REQUIRE m.version IS UNIQUE"
        ]
        
        for constraint in constraints:
            try:
                await session.run(constraint)
                logger.info(f"Created constraint: {constraint}")
            except Exception as e:
                logger.warning(f"Constraint may already exist: {e}")
    
    async def _create_indexes(self, session):
        """Create database indexes for performance."""
        indexes = [
            # Service indexes
            "CREATE INDEX service_type_index IF NOT EXISTS FOR (s:Service) ON (s.type)",
            "CREATE INDEX service_status_index IF NOT EXISTS FOR (s:Service) ON (s.status)",
            "CREATE INDEX service_criticality_index IF NOT EXISTS FOR (s:Service) ON (s.criticality)",
            "CREATE INDEX service_last_updated_index IF NOT EXISTS FOR (s:Service) ON (s.last_updated)",
            
            # Dependency relationship indexes
            "CREATE INDEX dependency_type_index IF NOT EXISTS FOR ()-[d:DEPENDS_ON]-() ON (d.dependency_type)",
            "CREATE INDEX dependency_criticality_index IF NOT EXISTS FOR ()-[d:DEPENDS_ON]-() ON (d.criticality)",
            "CREATE INDEX dependency_last_updated_index IF NOT EXISTS FOR ()-[d:DEPENDS_ON]-() ON (d.last_updated)",
            
            # Prediction indexes
            "CREATE INDEX prediction_service_index IF NOT EXISTS FOR (p:Prediction) ON (p.service_name)",
            "CREATE INDEX prediction_probability_index IF NOT EXISTS FOR (p:Prediction) ON (p.probability)",
            "CREATE INDEX prediction_timestamp_index IF NOT EXISTS FOR (p:Prediction) ON (p.prediction_time)",
            
            # Simulation indexes
            "CREATE INDEX simulation_status_index IF NOT EXISTS FOR (s:Simulation) ON (s.status)",
            "CREATE INDEX simulation_created_index IF NOT EXISTS FOR (s:Simulation) ON (s.created_at)",
            
            # Suggestion indexes
            "CREATE INDEX suggestion_status_index IF NOT EXISTS FOR (s:Suggestion) ON (s.status)",
            "CREATE INDEX suggestion_confidence_index IF NOT EXISTS FOR (s:Suggestion) ON (s.confidence)",
            "CREATE INDEX suggestion_created_index IF NOT EXISTS FOR (s:Suggestion) ON (s.created_at)"
        ]
        
        for index in indexes:
            try:
                await session.run(index)
                logger.info(f"Created index: {index}")
            except Exception as e:
                logger.warning(f"Index may already exist: {e}")
    
    async def _create_enhanced_nodes(self, session):
        """Create enhanced node types and properties."""
        
        # Update existing Service nodes with enhanced properties
        update_services_query = """
        MATCH (s:Service)
        SET s.criticality = COALESCE(s.criticality, 0.5),
            s.uptime = COALESCE(s.uptime, 99.9),
            s.last_restart = COALESCE(s.last_restart, datetime()),
            s.version = COALESCE(s.version, "unknown"),
            s.metadata = COALESCE(s.metadata, {}),
            s.enhanced_schema_version = "001",
            s.last_updated = datetime()
        """
        await session.run(update_services_query)
        logger.info("Updated existing Service nodes with enhanced properties")
        
        # Create Prediction nodes structure
        create_prediction_schema = """
        // Create sample prediction node structure (will be populated by prediction engine)
        MERGE (p:PredictionSchema {
            id: "prediction_schema_v1",
            version: "001",
            properties: [
                "id", "service_name", "probability", "confidence", 
                "time_frame", "potential_impact", "affected_services",
                "evidence", "recommended_actions", "prediction_time",
                "model_version"
            ],
            created_at: datetime()
        })
        """
        await session.run(create_prediction_schema)
        logger.info("Created Prediction schema structure")
        
        # Create Simulation nodes structure
        create_simulation_schema = """
        MERGE (s:SimulationSchema {
            id: "simulation_schema_v1",
            version: "001",
            properties: [
                "id", "scenario_name", "description", "status",
                "failed_services", "affected_services", "cascade_path",
                "recovery_timeline", "metrics", "created_at", "completed_at"
            ],
            created_at: datetime()
        })
        """
        await session.run(create_simulation_schema)
        logger.info("Created Simulation schema structure")
        
        # Create Suggestion nodes structure
        create_suggestion_schema = """
        MERGE (s:SuggestionSchema {
            id: "suggestion_schema_v1",
            version: "001",
            properties: [
                "id", "dependent", "dependency", "current_type", "suggested_type",
                "current_criticality", "suggested_criticality", "confidence",
                "evidence", "action", "reasoning", "potential_impact",
                "status", "created_at", "expires_at"
            ],
            created_at: datetime()
        })
        """
        await session.run(create_suggestion_schema)
        logger.info("Created Suggestion schema structure")
    
    async def _create_enhanced_relationships(self, session):
        """Create enhanced relationship types and properties."""
        
        # Update existing DEPENDS_ON relationships with enhanced properties
        update_dependencies_query = """
        MATCH (a:Service)-[d:DEPENDS_ON]->(b:Service)
        SET d.id = COALESCE(d.id, randomUUID()),
            d.criticality = COALESCE(d.criticality, 0.5),
            d.fallback_strategy = COALESCE(d.fallback_strategy, "none"),
            d.timeout_seconds = COALESCE(d.timeout_seconds, 30.0),
            d.retry_count = COALESCE(d.retry_count, 3),
            d.health_check_interval = COALESCE(d.health_check_interval, 60),
            d.observed_frequency = COALESCE(d.observed_frequency, 0.0),
            d.confidence_level = COALESCE(d.confidence_level, 1.0),
            d.suggested_changes = COALESCE(d.suggested_changes, []),
            d.enhanced_schema_version = "001",
            d.last_updated = datetime()
        """
        await session.run(update_dependencies_query)
        logger.info("Updated existing DEPENDS_ON relationships with enhanced properties")
        
        # Create relationship type definitions
        create_relationship_types = """
        // Create relationship type definitions
        MERGE (rt:RelationshipType {
            name: "DEPENDS_ON",
            version: "001",
            properties: [
                "id", "dependency_type", "criticality", "fallback_strategy",
                "timeout_seconds", "retry_count", "health_check_interval",
                "observed_frequency", "confidence_level", "suggested_changes",
                "last_updated"
            ],
            dependency_types: ["HARD", "SOFT", "OPTIONAL"],
            fallback_strategies: ["circuit_breaker", "retry", "failover", "none"],
            created_at: datetime()
        })
        
        MERGE (rt2:RelationshipType {
            name: "PREDICTS_FAILURE",
            version: "001",
            description: "Links services to their failure predictions",
            created_at: datetime()
        })
        
        MERGE (rt3:RelationshipType {
            name: "SIMULATES",
            version: "001",
            description: "Links simulations to affected services",
            created_at: datetime()
        })
        
        MERGE (rt4:RelationshipType {
            name: "SUGGESTS_CHANGE",
            version: "001",
            description: "Links suggestions to dependency relationships",
            created_at: datetime()
        })
        """
        await session.run(create_relationship_types)
        logger.info("Created relationship type definitions")
    
    async def _create_system_nodes(self, session):
        """Create system and metadata nodes."""
        
        create_system_nodes = """
        // Create system configuration node
        MERGE (sc:SystemConfig {
            id: "dependency_manager_config",
            version: "001",
            features: {
                visualization: true,
                prediction: true,
                simulation: true,
                adaptive_learning: true,
                configuration_api: true
            },
            created_at: datetime(),
            last_updated: datetime()
        })
        
        // Create metrics tracking node
        MERGE (mt:MetricsTracker {
            id: "dependency_metrics",
            version: "001",
            total_services: 0,
            total_dependencies: 0,
            total_predictions: 0,
            total_simulations: 0,
            total_suggestions: 0,
            created_at: datetime(),
            last_updated: datetime()
        })
        
        // Create health status node
        MERGE (hs:HealthStatus {
            id: "system_health",
            version: "001",
            status: "healthy",
            components: {
                dependency_manager: "healthy",
                prediction_engine: "healthy",
                simulation_engine: "healthy",
                adaptive_learning: "healthy"
            },
            last_check: datetime()
        })
        """
        await session.run(create_system_nodes)
        logger.info("Created system and metadata nodes")
    
    async def _record_migration(self, session):
        """Record this migration in the database."""
        record_query = """
        CREATE (m:Migration {
            version: $version,
            name: $name,
            applied_at: datetime(),
            description: "Creates enhanced dependency management schema with support for predictions, simulations, and adaptive learning"
        })
        """
        await session.run(record_query, version=self.migration_version, name=self.migration_name)
        logger.info(f"Recorded migration {self.migration_version}")
    
    async def _remove_enhanced_schema(self, session):
        """Remove enhanced schema elements (for rollback)."""
        
        # Remove enhanced properties from services
        remove_service_properties = """
        MATCH (s:Service)
        REMOVE s.criticality, s.uptime, s.last_restart, s.version, 
               s.metadata, s.enhanced_schema_version, s.last_updated
        """
        await session.run(remove_service_properties)
        
        # Remove enhanced properties from relationships
        remove_relationship_properties = """
        MATCH ()-[d:DEPENDS_ON]->()
        REMOVE d.id, d.criticality, d.fallback_strategy, d.timeout_seconds,
               d.retry_count, d.health_check_interval, d.observed_frequency,
               d.confidence_level, d.suggested_changes, d.enhanced_schema_version,
               d.last_updated
        """
        await session.run(remove_relationship_properties)
        
        # Remove schema nodes
        remove_schema_nodes = """
        MATCH (n)
        WHERE n:PredictionSchema OR n:SimulationSchema OR n:SuggestionSchema 
           OR n:RelationshipType OR n:SystemConfig OR n:MetricsTracker 
           OR n:HealthStatus
        DELETE n
        """
        await session.run(remove_schema_nodes)
        
        logger.info("Removed enhanced schema elements")
    
    async def _remove_migration_record(self, session):
        """Remove migration record (for rollback)."""
        remove_query = """
        MATCH (m:Migration {version: $version})
        DELETE m
        """
        await session.run(remove_query, version=self.migration_version)
        logger.info(f"Removed migration record {self.migration_version}")
    
    async def close(self):
        """Close database connection."""
        await self.driver.close()

async def main():
    """Main migration execution function."""
    # Get database connection details from environment
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_password = os.getenv("NEO4J_PASSWORD", "password")
    
    if not neo4j_password or neo4j_password == "password":
        logger.error("Please set NEO4J_PASSWORD environment variable")
        return
    
    migration = DependencyMigration001(neo4j_uri, neo4j_user, neo4j_password)
    
    try:
        # Check command line arguments
        import sys
        if len(sys.argv) > 1 and sys.argv[1] == "down":
            await migration.down()
        else:
            await migration.up()
    except Exception as e:
        logger.error(f"Migration failed: {e}")
        raise
    finally:
        await migration.close()

if __name__ == "__main__":
    asyncio.run(main())