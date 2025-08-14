/**
 * TypeScript interfaces for health monitoring components
 * Based on the Python data models from the health monitoring service
 */

export enum ServiceStatusEnum {
  HEALTHY = "healthy",
  DEGRADED = "degraded",
  FAILED = "failed",
  RECOVERING = "recovering",
  UNKNOWN = "unknown"
}

export enum FailureTypeEnum {
  TRANSIENT = "transient",
  RESOURCE = "resource",
  CONFIGURATION = "configuration",
  INFRASTRUCTURE = "infrastructure",
  DISTRIBUTED = "distributed",
  PERFORMANCE_DEGRADATION = "performance_degradation",
  PREDICTED_FAILURE = "predicted_failure"
}

export enum NodeTypeEnum {
  PRIMARY = "primary",
  SECONDARY = "secondary",
  CLIENT = "client",
  EDGE = "edge"
}

export enum RecoveryStrategyEnum {
  RESTART = "restart",
  SCALE = "scale",
  MIGRATE = "migrate",
  FAILOVER = "failover",
  DEGRADE = "degrade"
}

export interface HealthStatus {
  service_name: string;
  status: ServiceStatusEnum;
  last_check: string; // ISO datetime string
  response_time: number;
  error_details?: string;
  metrics?: Record<string, any>;
  recovery_attempts?: number;
  distributed_nodes?: string[];
}

export interface FailureContext {
  service_name: string;
  failure_type: FailureTypeEnum;
  failure_count: number;
  last_success: string; // ISO datetime string
  error_details: string;
  resource_constraints?: Record<string, any>;
  available_nodes?: string[];
  dependency_impact?: string[];
}

export interface RecoveryProgress {
  strategy: RecoveryStrategyEnum;
  attempts: number;
  max_attempts: number;
  current_step: string;
  progress_percent: number;
  estimated_completion?: string; // ISO datetime string
  error_details?: string;
}

export interface AuraNode {
  node_id: string;
  node_type: NodeTypeEnum;
  address: string;
  capabilities: string[];
  resource_capacity: Record<string, any>;
  current_load: number;
  health_status: ServiceStatusEnum;
  last_heartbeat: string; // ISO datetime string
  services?: Record<string, any>;
}

export interface ServiceMetrics {
  [key: string]: number | string;
}

export interface HealthOverviewData {
  nodes: AuraNode[];
  services: HealthStatus[];
  system_status: ServiceStatusEnum;
  total_services: number;
  healthy_services: number;
  degraded_services: number;
  failed_services: number;
}