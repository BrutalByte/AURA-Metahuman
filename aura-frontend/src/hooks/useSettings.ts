import { useCallback, useEffect } from 'react';
import { useSettingsStore as useZustandSettingsStore } from '@/stores/settingsStore';
import { updateApiEndpoints } from '@/lib/apiClient';
import { UserSettings } from '@/types';

// Custom hook that wraps the settings store with additional functionality
export const useSettings = () => {
  const store = useZustandSettingsStore();

  // Apply theme changes to document
  useEffect(() => {
    const applyTheme = () => {
      const { theme } = store.appearance;
      const root = document.documentElement;
      
      if (theme === 'auto') {
        const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
        root.classList.toggle('dark', prefersDark);
      } else {
        root.classList.toggle('dark', theme === 'dark');
      }
    };

    applyTheme();

    // Listen for system theme changes when in auto mode
    if (store.appearance.theme === 'auto') {
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      mediaQuery.addEventListener('change', applyTheme);
      return () => mediaQuery.removeEventListener('change', applyTheme);
    }
    
    return undefined;
  }, [store.appearance.theme]);

  // Apply font size changes to document
  useEffect(() => {
    const root = document.documentElement;
    const { fontSize } = store.appearance;
    
    root.classList.remove('text-sm', 'text-base', 'text-lg');
    
    switch (fontSize) {
      case 'small':
        root.classList.add('text-sm');
        break;
      case 'medium':
        root.classList.add('text-base');
        break;
      case 'large':
        root.classList.add('text-lg');
        break;
    }
  }, [store.appearance.fontSize]);

  // Apply compact mode changes
  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('compact-mode', store.appearance.compactMode);
  }, [store.appearance.compactMode]);

  // Apply animation preferences
  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle('reduce-motion', !store.appearance.animations);
  }, [store.appearance.animations]);

  // Update API endpoints when system settings change
  useEffect(() => {
    updateApiEndpoints(store.system.apiEndpoints);
  }, [store.system.apiEndpoints]);

  // Enhanced settings update with validation
  const updateSettingsWithValidation = useCallback((updates: Partial<UserSettings>) => {
    // Validate timeout values
    if (updates.system?.timeoutMs !== undefined) {
      const timeout = updates.system.timeoutMs;
      if (timeout < 1000 || timeout > 300000) {
        console.warn('Timeout must be between 1 second and 5 minutes');
        return false;
      }
    }

    // Validate retry count
    if (updates.system?.maxRetries !== undefined) {
      const retries = updates.system.maxRetries;
      if (retries < 0 || retries > 10) {
        console.warn('Max retries must be between 0 and 10');
        return false;
      }
    }

    // Validate retention days
    if (updates.privacy?.retentionDays !== undefined) {
      const days = updates.privacy.retentionDays;
      if (days < 1 || days > 365) {
        console.warn('Retention days must be between 1 and 365');
        return false;
      }
    }

    store.updateSettings(updates);
    return true;
  }, [store]);

  // Get current theme (resolved from auto)
  const getCurrentTheme = useCallback(() => {
    const { theme } = store.appearance;
    if (theme === 'auto') {
      return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    return theme;
  }, [store.appearance.theme]);

  // Check if a feature is enabled
  const isFeatureEnabled = useCallback((feature: keyof UserSettings['chat']) => {
    return store.chat[feature] as boolean;
  }, [store.chat]);

  // Get API endpoint for a service
  const getApiEndpoint = useCallback((service: string) => {
    return store.system.apiEndpoints[service];
  }, [store.system.apiEndpoints]);

  // Validate settings before import
  const importSettingsWithValidation = useCallback((settingsJson: string) => {
    try {
      const settings = JSON.parse(settingsJson) as UserSettings;
      
      // Basic structure validation
      const requiredKeys = ['appearance', 'chat', 'system', 'privacy'];
      const hasAllKeys = requiredKeys.every(key => key in settings);
      
      if (!hasAllKeys) {
        console.error('Invalid settings structure');
        return false;
      }

      // Validate specific values
      if (settings.system.timeoutMs < 1000 || settings.system.timeoutMs > 300000) {
        console.error('Invalid timeout value');
        return false;
      }

      if (settings.system.maxRetries < 0 || settings.system.maxRetries > 10) {
        console.error('Invalid max retries value');
        return false;
      }

      if (settings.privacy.retentionDays < 1 || settings.privacy.retentionDays > 365) {
        console.error('Invalid retention days value');
        return false;
      }

      return store.importSettings(settingsJson);
    } catch (err) {
      console.error('Failed to parse settings JSON:', err);
      return false;
    }
  }, [store]);

  return {
    // State
    appearance: store.appearance,
    chat: store.chat,
    system: store.system,
    privacy: store.privacy,
    
    // Enhanced actions
    updateSettingsWithValidation,
    getCurrentTheme,
    isFeatureEnabled,
    getApiEndpoint,
    importSettingsWithValidation,
    
    // Original actions
    setTheme: store.setTheme,
    setFontSize: store.setFontSize,
    setCompactMode: store.setCompactMode,
    setAnimations: store.setAnimations,
    setAutoScroll: store.setAutoScroll,
    setShowTimestamps: store.setShowTimestamps,
    setResponseFormat: store.setResponseFormat,
    setEnableSearch: store.setEnableSearch,
    setEnableVoice: store.setEnableVoice,
    setApiEndpoint: store.setApiEndpoint,
    setApiEndpoints: store.setApiEndpoints,
    setTimeout: store.setTimeout,
    setDebugMode: store.setDebugMode,
    setMaxRetries: store.setMaxRetries,
    setRetainHistory: store.setRetainHistory,
    setRetentionDays: store.setRetentionDays,
    setShareAnalytics: store.setShareAnalytics,
    updateSettings: store.updateSettings,
    resetSettings: store.resetSettings,
    exportSettings: store.exportSettings,
    importSettings: store.importSettings,
  };
};