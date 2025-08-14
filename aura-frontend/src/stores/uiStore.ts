import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { 
  UIState, 
  Notification, 
  ServiceStatus, 
  SystemMetrics,
  DEFAULT_UI_STATE,
  STORAGE_KEYS 
} from '@/types';

interface UIActions {
  // Sidebar actions
  setSidebarOpen: (open: boolean) => void;
  toggleSidebar: () => void;
  
  // Navigation actions
  setCurrentPage: (page: UIState['currentPage']) => void;
  
  // Loading actions
  setLoading: (loading: boolean) => void;
  
  // Connection status actions
  setConnectionStatus: (status: UIState['connectionStatus']) => void;
  
  // Notification actions
  addNotification: (notification: Omit<Notification, 'id' | 'timestamp'>) => void;
  removeNotification: (id: string) => void;
  clearNotifications: () => void;
  
  // Service status actions
  updateServiceStatus: (status: ServiceStatus) => void;
  setServiceStatuses: (statuses: ServiceStatus[]) => void;
  
  // System metrics actions
  updateSystemMetrics: (metrics: SystemMetrics) => void;
  
  // Utility actions
  getNotificationById: (id: string) => Notification | undefined;
  getServiceByName: (name: string) => ServiceStatus | undefined;
}

interface UIStoreState extends UIState {
  services: ServiceStatus[];
  metrics: SystemMetrics | undefined;
}

type UIStore = UIStoreState & UIActions;

export const useUIStore = create<UIStore>()(
  persist(
    (set, get) => ({
      // Initial state
      ...DEFAULT_UI_STATE,
      services: [],
      metrics: undefined,
      
      // Sidebar actions
      setSidebarOpen: (sidebarOpen) => {
        set({ sidebarOpen });
      },
      
      toggleSidebar: () => {
        set((state) => ({ sidebarOpen: !state.sidebarOpen }));
      },
      
      // Navigation actions
      setCurrentPage: (currentPage) => {
        set({ currentPage });
      },
      
      // Loading actions
      setLoading: (isLoading) => {
        set({ isLoading });
      },
      
      // Connection status actions
      setConnectionStatus: (connectionStatus) => {
        set({ connectionStatus });
      },
      
      // Notification actions
      addNotification: (notificationData) => {
        const notification: Notification = {
          ...notificationData,
          id: `notif_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
          timestamp: new Date(),
        };
        
        set((state) => ({
          notifications: [...state.notifications, notification],
        }));
        
        // Auto-remove notification after duration (default 5 seconds)
        const duration = notification.duration || 5000;
        if (duration > 0) {
          setTimeout(() => {
            get().removeNotification(notification.id);
          }, duration);
        }
      },
      
      removeNotification: (id) => {
        set((state) => ({
          notifications: state.notifications.filter((notif) => notif.id !== id),
        }));
      },
      
      clearNotifications: () => {
        set({ notifications: [] });
      },
      
      // Service status actions
      updateServiceStatus: (status) => {
        set((state) => {
          const existingIndex = state.services.findIndex(
            (service) => service.name === status.name
          );
          
          if (existingIndex >= 0) {
            const updatedServices = [...state.services];
            updatedServices[existingIndex] = status;
            return { services: updatedServices };
          } else {
            return { services: [...state.services, status] };
          }
        });
      },
      
      setServiceStatuses: (services) => {
        set({ services });
      },
      
      // System metrics actions
      updateSystemMetrics: (metrics) => {
        set({ metrics });
      },
      
      // Utility actions
      getNotificationById: (id) => {
        return get().notifications.find((notif) => notif.id === id);
      },
      
      getServiceByName: (name) => {
        return get().services.find((service) => service.name === name);
      },
    }),
    {
      name: STORAGE_KEYS.UI_STATE,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        sidebarOpen: state.sidebarOpen,
        currentPage: state.currentPage,
      }),
    }
  )
);

// Notification helper functions
export const createSuccessNotification = (title: string, message: string, duration?: number): Omit<Notification, 'id' | 'timestamp'> => ({
  type: 'success',
  title,
  message,
  ...(duration !== undefined && { duration }),
});

export const createErrorNotification = (title: string, message: string, duration?: number): Omit<Notification, 'id' | 'timestamp'> => ({
  type: 'error',
  title,
  message,
  ...(duration !== undefined && { duration }),
});

export const createWarningNotification = (title: string, message: string, duration?: number): Omit<Notification, 'id' | 'timestamp'> => ({
  type: 'warning',
  title,
  message,
  ...(duration !== undefined && { duration }),
});

export const createInfoNotification = (title: string, message: string, duration?: number): Omit<Notification, 'id' | 'timestamp'> => ({
  type: 'info',
  title,
  message,
  ...(duration !== undefined && { duration }),
});