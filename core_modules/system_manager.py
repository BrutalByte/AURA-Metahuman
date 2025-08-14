"""
AURA System Manager
Central coordination of error handling, service monitoring, and graceful degradation
"""

import asyncio
import logging
import signal
import sys
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path

from .error_handler import get_error_handler, ErrorSeverity, ErrorCategory
from .service_monitor import get_enhanced_service_monitor as get_service_monitor, ServiceStatus
from .graceful_degradation import get_degradation_manager, CapabilityLevel

import yaml # Added for config loading
from pathlib import Path

class ConfigurationManager:
    """Manages system configuration, with support for dynamic updates."""

    def __init__(self, config_dir: str = "config"):
        self.config_dir = Path(config_dir)
        self.configs: Dict[str, Any] = {}
        self.logger = logging.getLogger("config_manager")
        self._load_all_configs()

    def _load_all_configs(self):
        """Loads all YAML configuration files from the config directory."""
        self.configs = {}
        for config_file in self.config_dir.glob("*.yaml"):
            try:
                with open(config_file, 'r') as f:
                    config_name = config_file.stem # Get filename without extension
                    self.configs[config_name] = yaml.safe_load(f)
                    self.logger.info(f"Loaded configuration: {config_name}.yaml")
            except Exception as e:
                self.logger.error(f"Failed to load config {config_file.name}: {e}")
                get_error_handler().handle_error(
                    e,
                    severity=ErrorSeverity.CRITICAL,
                    category=ErrorCategory.CONFIGURATION,
                    service="configuration_manager",
                    message=f"Failed to load config file: {config_file.name}"
                )

    def get_config(self, config_name: str) -> Optional[Dict[str, Any]]:
        """Retrieves a specific configuration by name."""
        return self.configs.get(config_name)

    def reload_config(self, config_name: Optional[str] = None):
        """Simulates dynamic reloading of configuration.
        If config_name is None, reloads all configs.
        """
        if config_name:
            config_file = self.config_dir / f"{config_name}.yaml"
            try:
                with open(config_file, 'r') as f:
                    self.configs[config_name] = yaml.safe_load(f)
                    self.logger.info(f"Dynamically reloaded configuration: {config_name}.yaml")
            except Exception as e:
                self.logger.error(f"Failed to reload config {config_file.name}: {e}")
                get_error_handler().handle_error(
                    e,
                    severity=ErrorSeverity.HIGH,
                    category=ErrorCategory.CONFIGURATION,
                    service="configuration_manager",
                    message=f"Failed to dynamically reload config file: {config_file.name}"
                )
        else:
            self._load_all_configs()
            self.logger.info("Dynamically reloaded all configurations.")

class SystemManager:
    """Central system management and coordination"""
    
    def __init__(self):
        self.error_handler = get_error_handler()
        self.service_monitor = get_service_monitor()
        self.degradation_manager = get_degradation_manager()
        self.config_manager = ConfigurationManager(config_dir="F:/AURA - Copy/AURA/config") # Initialize ConfigurationManager
        
        self.logger = logging.getLogger("system_manager")
        self.running = False
        self.startup_complete = False
        
        # System state
        self.system_info = {
            "startup_time": None,
            "last_health_check": None,
            "total_uptime": 0,
            "restart_count": 0
        }
        
        # Setup signal handlers
        self._setup_signal_handlers()
        
        # Register callbacks
        self._setup_callbacks()
    
    def _setup_signal_handlers(self):
        """Setup graceful shutdown signal handlers"""
        if sys.platform != "win32":
            signal.signal(signal.SIGTERM, self._signal_handler)
            signal.signal(signal.SIGINT, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals"""
        self.logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        asyncio.create_task(self.shutdown())
    
    def _setup_callbacks(self):
        """Setup callbacks for system components"""
        
        # Error handler callbacks
        self.error_handler.add_error_callback(self._on_error)
        
        # Service monitor callbacks
        self.service_monitor.add_health_callback(self._on_service_health_change)
        
        # Degradation manager callbacks
        self.degradation_manager.add_degradation_callback(self._on_system_degradation)
    
    def _on_error(self, error):
        """Handle system errors"""
        if error.context.severity in [ErrorSeverity.HIGH, ErrorSeverity.CRITICAL]:
            self.logger.critical(f"Critical error detected: {error.message}")
            
            # Check if system should be restarted
            if error.context.category == ErrorCategory.SYSTEM:
                asyncio.create_task(self._consider_system_restart(error))
    
    def _on_service_health_change(self, service_name: str, health):
        """Handle service health changes"""
        if health.status == ServiceStatus.UNHEALTHY:
            self.logger.warning(f"Service {service_name} became unhealthy: {health.last_error}")
        elif health.status == ServiceStatus.HEALTHY:
            self.logger.info(f"Service {service_name} is healthy")
    
    def _on_system_degradation(self, degraded_features, old_level, new_level):
        """Handle system capability degradation"""
        self.logger.warning(f"System degraded from {old_level.value} to {new_level.value}")
        
        if new_level == CapabilityLevel.MINIMAL:
            self.logger.critical("System operating at minimal capacity")
            # Could trigger alerts or notifications here
    
    async def _consider_system_restart(self, error):
        """Consider if system should be restarted due to critical error"""
        # This is a placeholder for restart logic
        # In a real implementation, you might:
        # 1. Check if error is recoverable
        # 2. Attempt recovery
        # 3. If recovery fails, initiate controlled restart
        self.logger.info("Considering system restart due to critical error")
    
    async def startup(self):
        """Initialize and start all system components"""
        self.logger.info("Starting AURA system...")
        self.system_info["startup_time"] = datetime.now()
        
        try:
            # Start service monitoring
            await self.service_monitor.start_monitoring(interval=30)
            
            # Initial health check
            await self.service_monitor.check_all_services()
            
            # Evaluate initial system capabilities
            await self.degradation_manager._evaluate_system_capabilities()
            
            # Mark startup as complete
            self.startup_complete = True
            self.running = True
            
            self.logger.info("AURA system startup complete")
            
            # Log initial system status
            await self._log_system_status()
            
        except Exception as e:
            self.error_handler.handle_error(
                exception=e,
                severity=ErrorSeverity.CRITICAL,
                category=ErrorCategory.SYSTEM,
                service="system_manager"
            )
            raise
    
    async def shutdown(self):
        """Gracefully shutdown all system components"""
        self.logger.info("Shutting down AURA system...")
        self.running = False
        
        try:
            # Stop service monitoring
            await self.service_monitor.stop_monitoring()
            
            # Export final reports
            await self._export_shutdown_reports()
            
            self.logger.info("AURA system shutdown complete")
            
        except Exception as e:
            self.logger.error(f"Error during shutdown: {e}")
    
    async def _log_system_status(self):
        """Log current system status"""
        
        # Service health
        service_health = self.service_monitor.get_all_status()
        healthy_services = [name for name, health in service_health.items() 
                          if health.status == ServiceStatus.HEALTHY]
        
        # System capability
        system_level = self.degradation_manager.get_system_capability_level()
        available_features = self.degradation_manager.get_available_features()
        
        # Error statistics
        error_stats = self.error_handler.get_error_stats()
        
        self.logger.info(f"System Status Summary:")
        self.logger.info(f"  Healthy Services: {len(healthy_services)}/{len(service_health)}")
        self.logger.info(f"  System Capability: {system_level.value}")
        self.logger.info(f"  Available Features: {len(available_features)}")
        self.logger.info(f"  Total Errors: {error_stats['total_errors']}")
    
    async def _export_shutdown_reports(self):
        """Export reports during shutdown"""
        
        try:
            # Create reports directory
            reports_dir = Path("reports")
            reports_dir.mkdir(exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Export health report
            health_report = self.service_monitor.export_health_report()
            with open(reports_dir / f"health_report_{timestamp}.json", 'w') as f:
                import json
                json.dump(health_report, f, indent=2)
            
            # Export capability report
            capability_report = self.degradation_manager.export_capability_report()
            with open(reports_dir / f"capability_report_{timestamp}.json", 'w') as f:
                import json
                json.dump(capability_report, f, indent=2)
            
            # Export error history
            self.error_handler.export_errors(
                str(reports_dir / f"error_history_{timestamp}.json")
            )
            
            self.logger.info(f"Exported shutdown reports to {reports_dir}")
            
        except Exception as e:
            self.logger.error(f"Failed to export shutdown reports: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        
        service_health = self.service_monitor.get_all_status()
        system_level = self.degradation_manager.get_system_capability_level()
        error_stats = self.error_handler.get_error_stats()
        
        return {
            "running": self.running,
            "startup_complete": self.startup_complete,
            "startup_time": self.system_info["startup_time"].isoformat() if self.system_info["startup_time"] else None,
            "system_capability": system_level.value,
            "services": {
                name: {
                    "status": health.status.value,
                    "response_time": health.response_time,
                    "error_count": health.error_count,
                    "last_error": health.last_error
                }
                for name, health in service_health.items()
            },
            "features": self.degradation_manager.get_all_feature_status(),
            "error_statistics": error_stats,
            "user_notifications": self.degradation_manager.get_user_notifications()
        }
    
    def is_healthy(self) -> bool:
        """Check if system is healthy"""
        return (
            self.running and 
            self.startup_complete and
            self.service_monitor.is_system_healthy() and
            self.degradation_manager.get_system_capability_level() != CapabilityLevel.OFFLINE
        )
    
    async def health_check(self) -> Dict[str, Any]:
        """Perform comprehensive health check"""
        
        # Update service health
        await self.service_monitor.check_all_services()
        
        # Update system capabilities
        await self.degradation_manager._evaluate_system_capabilities()
        
        # Update timestamp
        self.system_info["last_health_check"] = datetime.now()
        
        return self.get_system_status()
    
    async def run_maintenance(self):
        """Run system maintenance tasks"""
        self.logger.info("Running system maintenance...")
        
        try:
            # Clear old error history (keep last 1000 errors)
            if len(self.error_handler.error_history) > 1000:
                self.error_handler.error_history = self.error_handler.error_history[-1000:]
            
            # Log current status
            await self._log_system_status()
            
            self.logger.info("System maintenance complete")
            
        except Exception as e:
            self.error_handler.handle_error(
                exception=e,
                severity=ErrorSeverity.MEDIUM,
                category=ErrorCategory.SYSTEM,
                service="system_manager"
            )

# Global system manager instance
_global_system_manager: Optional[SystemManager] = None

async def get_recovery_recommendations(failure_context: Dict[str, Any]) -> List[str]:
    """Placeholder for querying a knowledge base for recovery recommendations."""
    logging.info(f"Getting recovery recommendations for: {failure_context} (placeholder)...")
    # In a real system, this would involve:
    # 1. Interacting with the knowledge_service (e.g., Neo4j) to query for known solutions
    #    or best practices related to the failure_context.
    # 2. Potentially using an LLM to generate human-readable recommendations based on the knowledge base.

    recommendations = [
        "Consult the AURA troubleshooting guide for similar issues.",
        "Check the service logs for detailed error messages.",
        "Ensure all dependent services are running and healthy."
    ]

    if failure_context.get("service") == "llm_service" and failure_context.get("error_type") == "ModelLoadError":
        recommendations.append("Verify LLM model files and try reloading the model.")

    return recommendations

def get_system_manager() -> SystemManager:
    """Get global system manager instance"""
    global _global_system_manager
    if _global_system_manager is None:
        _global_system_manager = SystemManager()
    return _global_system_manager

# Convenience functions
async def startup_system():
    """Start the AURA system"""
    return await get_system_manager().startup()

async def shutdown_system():
    """Shutdown the AURA system"""
    return await get_system_manager().shutdown()

def get_system_status() -> Dict[str, Any]:
    """Get current system status"""
    return get_system_manager().get_system_status()

def is_system_healthy() -> bool:
    """Check if system is healthy"""
    return get_system_manager().is_healthy()

async def system_health_check() -> Dict[str, Any]:
    """Perform system health check"""
    return await get_system_manager().health_check()

# Main entry point for system management
async def main():
    """Main system management entry point"""
    system_manager = get_system_manager()
    
    try:
        await system_manager.startup()
        
        # Keep system running
        while system_manager.running:
            await asyncio.sleep(60)  # Check every minute
            
            # Run periodic maintenance
            await system_manager.run_maintenance()
            
    except KeyboardInterrupt:
        logging.info("Received keyboard interrupt")
    except Exception as e:
        logging.error(f"System error: {e}")
    finally:
        await system_manager.shutdown()

if __name__ == "__main__":
    # Setup basic logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Run system manager
    asyncio.run(main())