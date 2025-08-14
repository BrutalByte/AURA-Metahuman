import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse, AxiosError } from 'axios';
import { ApiResponse } from '@/types';

// Create axios instances for different services
const createApiClient = (baseURL: string, timeout = 30000): AxiosInstance => {
  const client = axios.create({
    baseURL,
    timeout,
    headers: {
      'Content-Type': 'application/json',
      'X-Requested-With': 'XMLHttpRequest',
    },
  });

  // Request interceptor for adding auth and logging
  client.interceptors.request.use(
    (config) => {
      // Add timestamp to requests for debugging
      if (process.env.NODE_ENV === 'development') {
        console.log(`[API Request] ${config.method?.toUpperCase()} ${config.url}`, {
          data: config.data,
          params: config.params,
        });
      }
      
      // Add CSRF token if available
      const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute('content');
      if (csrfToken) {
        config.headers['X-CSRF-Token'] = csrfToken;
      }
      
      return config;
    },
    (error) => {
      console.error('[API Request Error]', error);
      return Promise.reject(error);
    }
  );

  // Response interceptor for error handling and logging
  client.interceptors.response.use(
    (response: AxiosResponse) => {
      if (process.env.NODE_ENV === 'development') {
        console.log(`[API Response] ${response.config.method?.toUpperCase()} ${response.config.url}`, {
          status: response.status,
          data: response.data,
        });
      }
      return response;
    },
    (error: AxiosError) => {
      console.error('[API Response Error]', {
        url: error.config?.url,
        method: error.config?.method,
        status: error.response?.status,
        message: error.message,
        data: error.response?.data,
      });

      // Handle specific error cases
      if (error.response?.status === 401) {
        // Handle unauthorized access
        console.warn('Unauthorized access detected');
      } else if (error.response?.status && error.response.status >= 500) {
        // Handle server errors
        console.error('Server error detected');
      }

      return Promise.reject(error);
    }
  );

  return client;
};

// Default API endpoints (can be overridden by settings)
const DEFAULT_ENDPOINTS = {
  chat: 'http://localhost:8080',
  search: 'http://localhost:8091',
  memory: 'http://localhost:8001',
  knowledge: 'http://localhost:8092',
  health: 'http://localhost:8097',
  neo4j: 'http://localhost:7474',
};

// API client instances
export const apiClients = {
  chat: createApiClient(DEFAULT_ENDPOINTS.chat),
  search: createApiClient(DEFAULT_ENDPOINTS.search),
  memory: createApiClient(DEFAULT_ENDPOINTS.memory),
  knowledge: createApiClient(DEFAULT_ENDPOINTS.knowledge),
  health: createApiClient(DEFAULT_ENDPOINTS.health),
  neo4j: createApiClient(DEFAULT_ENDPOINTS.neo4j),
};

// Update API client endpoints (called when settings change)
export const updateApiEndpoints = (endpoints: Record<string, string>) => {
  Object.entries(endpoints).forEach(([service, endpoint]) => {
    if (apiClients[service as keyof typeof apiClients]) {
      apiClients[service as keyof typeof apiClients].defaults.baseURL = endpoint;
    }
  });
};

// Generic API request wrapper with error handling
export const apiRequest = async <T = any>(
  client: AxiosInstance,
  config: AxiosRequestConfig
): Promise<ApiResponse<T>> => {
  try {
    const response = await client.request<T>(config);
    return {
      success: true,
      data: response.data,
      timestamp: new Date(),
    };
  } catch (error) {
    const axiosError = error as AxiosError;
    return {
      success: false,
      error: (axiosError.response?.data as any)?.message || axiosError.message || 'Unknown error occurred',
      timestamp: new Date(),
    };
  }
};

// Specific API methods
export const chatApi = {
  sendMessage: async (message: string, conversationId?: string, files?: File[]) => {
    const formData = new FormData();
    formData.append('message', message);
    if (conversationId) {
      formData.append('conversationId', conversationId);
    }
    if (files) {
      files.forEach((file, index) => {
        formData.append(`file_${index}`, file);
      });
    }

    return apiRequest(apiClients.chat, {
      method: 'POST',
      url: '/chat',
      data: formData,
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
  },

  getConversations: async () => {
    return apiRequest(apiClients.chat, {
      method: 'GET',
      url: '/conversations',
    });
  },

  getConversation: async (conversationId: string) => {
    return apiRequest(apiClients.chat, {
      method: 'GET',
      url: `/conversations/${conversationId}`,
    });
  },
};

export const searchApi = {
  webSearch: async (query: string) => {
    return apiRequest(apiClients.search, {
      method: 'POST',
      url: '/search',
      data: { query },
    });
  },
};

export const healthApi = {
  getSystemHealth: async () => {
    return apiRequest(apiClients.health, {
      method: 'GET',
      url: '/health',
    });
  },

  getSystemMetrics: async () => {
    return apiRequest(apiClients.health, {
      method: 'GET',
      url: '/metrics',
    });
  },

  getServiceStatus: async (serviceName: string) => {
    return apiRequest(apiClients.health, {
      method: 'GET',
      url: `/health/${serviceName}`,
    });
  },
};

export const knowledgeApi = {
  getGraphData: async () => {
    return apiRequest(apiClients.knowledge, {
      method: 'GET',
      url: '/graph',
    });
  },

  searchNodes: async (query: string) => {
    return apiRequest(apiClients.knowledge, {
      method: 'POST',
      url: '/search',
      data: { query },
    });
  },

  getNodeDetails: async (nodeId: string) => {
    return apiRequest(apiClients.knowledge, {
      method: 'GET',
      url: `/nodes/${nodeId}`,
    });
  },
};

// Neo4j specific API (requires authentication)
export const neo4jApi = {
  executeCypher: async (query: string, parameters?: Record<string, any>) => {
    return apiRequest(apiClients.neo4j, {
      method: 'POST',
      url: '/db/data/cypher',
      data: { query, parameters },
      auth: {
        username: 'neo4j',
        password: 'aura_secure_password_2025', // This should come from settings
      },
    });
  },
};