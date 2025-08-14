import grpc
import asyncio
import structlog
from concurrent import futures
from datetime import datetime

from google.protobuf.timestamp_pb2 import Timestamp

# Import generated gRPC modules
import protos.docker_pb2 as docker_pb2
import protos.docker_pb2_grpc as docker_pb2_grpc

from core.service_manager import ServiceManager
from models.container import (
    ContainerInfo, 
    ContainerListRequest, 
    ContainerOperationRequest,
    ContainerStatus,
    AuraServiceType,
    PortMapping,
    NetworkInfo,
    VolumeMount,
)

logger = structlog.get_logger(__name__)

class DockerServiceServicer(docker_pb2_grpc.DockerServiceServicer):
    """Implements the gRPC methods for DockerService."""

    def __init__(self, service_manager: ServiceManager):
        self.service_manager = service_manager

    async def ListContainers(self, request: docker_pb2.ListContainersRequest, context) -> docker_pb2.ListContainersResponse:
        logger.info("gRPC: ListContainers request received", all=request.all, limit=request.limit)
        try:
            filters = dict(request.filters) # Convert protobuf map to dict
            list_request = ContainerListRequest(all=request.all, limit=request.limit, filters=filters)
            containers_info = await self.service_manager.list_containers(list_request)

            grpc_containers = []
            for c_info in containers_info:
                grpc_containers.append(self._convert_container_info_to_grpc(c_info))

            return docker_pb2.ListContainersResponse(
                containers=grpc_containers,
                total_count=len(containers_info),
                aura_services_count=len([c for c in containers_info if c.is_aura_service]),
                running_count=len([c for c in containers_info if c.status == ContainerStatus.RUNNING.value])
            )
        except Exception as e:
            logger.error("gRPC: ListContainers failed", error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to list containers: {e}")
            return docker_pb2.ListContainersResponse()

    async def GetContainer(self, request: docker_pb2.GetContainerRequest, context) -> docker_pb2.Container:
        logger.info("gRPC: GetContainer request received", container_id=request.container_id)
        try:
            container_info = await self.service_manager.get_container(request.container_id)
            if not container_info:
                context.set_code(grpc.StatusCode.NOT_FOUND)
                context.set_details(f"Container {request.container_id} not found")
                return docker_pb2.Container()
            return self._convert_container_info_to_grpc(container_info)
        except Exception as e:
            logger.error("gRPC: GetContainer failed", container_id=request.container_id, error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to get container: {e}")
            return docker_pb2.Container()

    async def StartContainer(self, request: docker_pb2.ContainerOperationRequest, context) -> docker_pb2.ContainerOperationResponse:
        logger.info("gRPC: StartContainer request received", container_id=request.container_id)
        try:
            op_request = ContainerOperationRequest(container_id=request.container_id, force=request.force, timeout=request.timeout)
            success = await self.service_manager.start_container(op_request)
            return docker_pb2.ContainerOperationResponse(
                success=success,
                message="Container started" if success else "Failed to start container",
                container_id=request.container_id,
                operation="start"
            )
        except Exception as e:
            logger.error("gRPC: StartContainer failed", container_id=request.container_id, error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to start container: {e}")
            return docker_pb2.ContainerOperationResponse(success=False)

    async def StopContainer(self, request: docker_pb2.ContainerOperationRequest, context) -> docker_pb2.ContainerOperationResponse:
        logger.info("gRPC: StopContainer request received", container_id=request.container_id)
        try:
            op_request = ContainerOperationRequest(container_id=request.container_id, force=request.force, timeout=request.timeout)
            success = await self.service_manager.stop_container(op_request)
            return docker_pb2.ContainerOperationResponse(
                success=success,
                message="Container stopped" if success else "Failed to stop container",
                container_id=request.container_id,
                operation="stop"
            )
        except Exception as e:
            logger.error("gRPC: StopContainer failed", container_id=request.container_id, error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to stop container: {e}")
            return docker_pb2.ContainerOperationResponse(success=False)

    async def RestartContainer(self, request: docker_pb2.ContainerOperationRequest, context) -> docker_pb2.ContainerOperationResponse:
        logger.info("gRPC: RestartContainer request received", container_id=request.container_id)
        try:
            op_request = ContainerOperationRequest(container_id=request.container_id, force=request.force, timeout=request.timeout)
            success = await self.service_manager.restart_container(op_request)
            return docker_pb2.ContainerOperationResponse(
                success=success,
                message="Container restarted" if success else "Failed to restart container",
                container_id=request.container_id,
                operation="restart"
            )
        except Exception as e:
            logger.error("gRPC: RestartContainer failed", container_id=request.container_id, error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to restart container: {e}")
            return docker_pb2.ContainerOperationResponse(success=False)

    async def GetContainerLogs(self, request: docker_pb2.GetContainerLogsRequest, context) -> docker_pb2.GetContainerLogsResponse:
        logger.info("gRPC: GetContainerLogs request received", container_id=request.container_id)
        try:
            logs = await self.service_manager.get_container_logs(request.container_id, request.tail)
            return docker_pb2.GetContainerLogsResponse(
                container_id=request.container_id,
                logs=logs
            )
        except Exception as e:
            logger.error("gRPC: GetContainerLogs failed", container_id=request.container_id, error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to get container logs: {e}")
            return docker_pb2.GetContainerLogsResponse()

    async def GetContainerStats(self, request: docker_pb2.GetContainerStatsRequest, context) -> docker_pb2.GetContainerStatsResponse:
        logger.info("gRPC: GetContainerStats request received", container_id=request.container_id)
        try:
            stats = await self.service_manager.get_container_stats(request.container_id)
            # Convert dict[str, Any] to map<string, string> for protobuf
            grpc_stats = {k: str(v) for k, v in stats.items()} # Simple conversion
            return docker_pb2.GetContainerStatsResponse(
                container_id=request.container_id,
                stats=grpc_stats
            )
        except Exception as e:
            logger.error("gRPC: GetContainerStats failed", container_id=request.container_id, error=str(e), exc_info=True)
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(f"Failed to get container stats: {e}")
            return docker_pb2.GetContainerStatsResponse()

    def _convert_container_info_to_grpc(self, c_info: ContainerInfo) -> docker_pb2.Container:
        """Converts a ContainerInfo dataclass to a gRPC Container message."""
        created_at_ts = Timestamp()
        created_at_ts.FromDatetime(c_info.created_at) # Convert datetime to protobuf Timestamp

        started_at_ts = None
        if c_info.started_at:
            started_at_ts = Timestamp()
            started_at_ts.FromDatetime(c_info.started_at)

        finished_at_ts = None
        if c_info.finished_at:
            finished_at_ts = Timestamp()
            finished_at_ts.FromDatetime(c_info.finished_at)

        return docker_pb2.Container(
            id=c_info.id,
            name=c_info.name,
            image=c_info.image,
            image_id=c_info.image_id,
            status=docker_pb2.ContainerStatus.Value(c_info.status.upper()), # Convert string to enum value
            state=c_info.state,
            ports=[docker_pb2.PortMapping(**p.dict()) for p in c_info.ports],
            networks=[docker_pb2.NetworkInfo(**n.dict()) for n in c_info.networks],
            volumes=[docker_pb2.VolumeMount(**v.dict()) for v in c_info.volumes],
            labels=c_info.labels,
            environment=c_info.environment,
            created_at=created_at_ts,
            started_at=started_at_ts,
            finished_at=finished_at_ts,
            is_aura_service=c_info.is_aura_service,
            service_type=c_info.service_type.value if c_info.service_type else None,
            command=c_info.command,
            args=c_info.args,
            working_dir=c_info.working_dir,
            user=c_info.user
        )

async def serve(service_manager: ServiceManager, port: int):
    server = grpc.aio.server(futures.ThreadPoolExecutor(max_workers=10))
    docker_pb2_grpc.add_DockerServiceServicer_to_server(
        DockerServiceServicer(service_manager), server
    )
    server.add_insecure_port(f'[::]:{port}')
    logger.info("gRPC server starting", port=port)
    await server.start()
    await server.wait_for_termination()
