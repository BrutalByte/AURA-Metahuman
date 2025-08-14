import { ServiceInfo, ServiceApiResponse } from '../types';

// Sanitize HTML to prevent XSS
export const sanitizeHtml = (str: string): string => {
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
};

// Validate service status
export const isValidServiceStatus = (status: string): status is ServiceInfo['status'] => {
  const validStatuses = ['healthy', 'degraded', 'unhealthy', 'unknown', 'stopped'];
  return validStatuses.includes(status);
};

// Validate numeric values
export const validateNumeric = (value: unknown, min = 0, max = Number.MAX_SAFE_INTEGER): number | undefined => {
  if (typeof value !== 'number' || isNaN(value)) {
    return undefined;
  }
  return Math.max(min, Math.min(max, value));
};

// Validate service name
export const validateServiceName = (name: string): boolean => {
  return typeof name === 'string' && 
         name.length > 0 && 
         name.length <= 100 && 
         /^[a-zA-Z0-9_-]+$/.test(name);
};

// Validate API response structure
export const validateServiceApiResponse = (data: unknown): data is ServiceApiResponse => {
  if (!data || typeof data !== 'object') {
    return false;
  }

  const response = data as Record<string, unknown>;
  
  if (!response.services || typeof response.services !== 'object') {
    return false;
  }

  // Validate each service entry
  const services = response.services as Record<string, unknown>;
  for (const [serviceName, serviceData] of Object.entries(services)) {
    if (!validateServiceName(serviceName)) {
      return false;
    }
    
    if (!serviceData || typeof serviceData !== 'object') {
      return false;
    }
    
    const service = serviceData as Record<string, unknown>;
    if (typeof service.status !== 'string' || !isValidServiceStatus(service.status)) {
      return false;
    }
  }

  return true;
};

// Sanitize service data
export const sanitizeServiceData = (data: ServiceApiResponse): ServiceApiResponse => {
  const sanitizedServices: Record<string, any> = {};

  for (const [serviceName, serviceData] of Object.entries(data.services)) {
    if (!validateServiceName(serviceName)) {
      continue; // Skip invalid service names
    }

    sanitizedServices[serviceName] = {
      status: isValidServiceStatus(serviceData.status) ? serviceData.status : 'unknown',
      last_check: typeof serviceData.last_check === 'string' ? serviceData.last_check : new Date().toISOString(),
      response_time: validateNumeric(serviceData.response_time, 0, 60000), // Max 60 seconds
      error_count: validateNumeric(serviceData.error_count, 0, 999999),
      uptime: validateNumeric(serviceData.uptime, 0),
      memory_usage: validateNumeric(serviceData.memory_usage, 0),
      cpu_usage: validateNumeric(serviceData.cpu_usage, 0, 100),
      restart_count: validateNumeric(serviceData.restart_count, 0, 999999),
      version: typeof serviceData.version === 'string' ? serviceData.version.slice(0, 20) : undefined,
      port: validateNumeric(serviceData.port, 1, 65535),
    };
  }

  return { services: sanitizedServices };
};

// Sanitize log lines
export const sanitizeLogLines = (logs: unknown[]): string[] => {
  if (!Array.isArray(logs)) {
    return [];
  }

  return logs
    .filter((log): log is string => typeof log === 'string')
    .map(log => sanitizeHtml(log.slice(0, 1000))) // Limit log line length
    .slice(0, 1000); // Limit number of log lines
};