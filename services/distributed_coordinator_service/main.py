
# F:\AURA - Copy\AURA\services\distributed_coordinator_service\main.py

import asyncio
import os
import signal
import yaml # Added for config loading

from core_modules.distributed_coordinator import (
    AuraNode,
    NodeRegistry,
    NodeDiscovery,
    NodeTypeEnum,
    ResourceCapacity,
    DistributedCoordinator,
)
from core_modules.health_monitor import MetricsCollector # Added for metrics

async def main():
    """Main entry point for the Distributed Coordinator Service."""
    print("Starting Distributed Coordinator Service...")

    # Load configuration
    config_path = os.path.join(os.path.dirname(__file__), '..', '..', 'config', 'health_monitoring_config.yaml')
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    # 1. Create the local node representation
    local_node = AuraNode(
        node_type=NodeTypeEnum.PRIMARY, # Or determine dynamically
        address=os.getenv("AURA_NODE_ADDRESS", "127.0.0.1"),
        capabilities=["llm", "speech", "memory"], # Should be dynamic
        resource_capacity=ResourceCapacity(cpu_cores=4, memory_gb=16.0)
    )

    # 2. Initialize the Node Registry
    registry = NodeRegistry()

    # 3. Start Node Discovery
    discovery = NodeDiscovery(registry, local_node)
    await discovery.start()

    # 4. Start Distributed Coordinator
    coordinator = DistributedCoordinator(registry, local_node)
    await coordinator.start()

    # 5. Start Metrics Collector
    metrics_collector = MetricsCollector(config, registry)
    await metrics_collector.start()

    print("Distributed Coordinator Service is running.")

    # Keep the service running until a shutdown signal is received
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, stop_event.set)
    loop.add_signal_handler(signal.SIGINT, stop_event.set)

    await stop_event.wait()

    # Clean up
    print("Shutting down Distributed Coordinator Service...")
    await metrics_collector.stop()
    await coordinator.stop()
    await discovery.stop()

if __name__ == "__main__":
    asyncio.run(main())


