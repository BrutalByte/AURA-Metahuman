export interface ServiceInfo {
  name: string;
  status: 'healthy' | 'degraded' | 'unhealthy' | 'unknown' | 'stopped';
  lastCheck: string;
  responseTime?: number;
  errorCount?: number;
  uptime?: number;
  memoryUsage?: number;
  cpuUsage?: number;
  restartCount?: number;
  version?: string;
  port?: number;
  logs?: string[];
}

export interface ServiceAction {
  id: string;
  name: string;
  icon: string;
  description: string;
  dangerous?: boolean;
}

export interface ServiceManagerProps {
  refreshInterval?: number;
}

export interface ServiceStats {
  healthy: number;
  degraded: number;
  unhealthy: number;
  stopped: number;
}

export type ServiceStatus = ServiceInfo['status'];

export interface ServiceApiResponse {
  services: Record<string, {
    status: string;
    last_check: string;
    response_time?: number;
    error_count?: number;
    uptime?: number;
    memory_usage?: number;
    cpu_usage?: number;
    restart_count?: number;
    version?: string;
    port?: number;
  }>;
}

export interface LogsApiResponse {
  logs: string[];
}