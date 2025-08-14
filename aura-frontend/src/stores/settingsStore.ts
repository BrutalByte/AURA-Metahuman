import { create } from 'zustand';
import { persist, createJSONStorage } from 'zustand/middleware';
import { UserSettings, DEFAULT_SETTINGS, STORAGE_KEYS } from '@/types';

interface SettingsActions {
  // Appearance settings
  setTheme: (theme: UserSettings['appearance']['theme']) => void;
  setFontSize: (fontSize: UserSettings['appearance']['fontSize']) => void;
  setCompactMode: (compact: boolean) => void;
  setAnimations: (enabled: boolean) => void;
  
  // Chat settings
  setAutoScroll: (enabled: boolean) => void;
  setShowTimestamps: (show: boolean) => void;
  setResponseFormat: (format: UserSettings['chat']['responseFormat']) => void;
  setEnableSearch: (enabled: boolean) => void;
  setEnableVoice: (enabled: boolean) => void;
  
  // System settings
  setApiEndpoint: (service: string, endpoint: string) => void;
  setApiEndpoints: (endpoints: Record<string, string>) => void;
  setTimeout: (timeoutMs: number) => void;
  setDebugMode: (enabled: boolean) => void;
  setMaxRetries: (retries: number) => void;
  
  // Privacy settings
  setRetainHistory: (retain: boolean) => void;
  setRetentionDays: (days: number) => void;
  setShareAnalytics: (share: boolean) => void;
  
  // Bulk operations
  updateSettings: (updates: Partial<UserSettings>) => void;
  resetSettings: () => void;
  exportSettings: () => string;
  importSettings: (settingsJson: string) => boolean;
}

type SettingsStore = UserSettings & SettingsActions;

export const useSettingsStore = create<SettingsStore>()(
  persist(
    (set, get) => ({
      // Initial state
      ...DEFAULT_SETTINGS,
      
      // Appearance settings
      setTheme: (theme) => {
        set((state) => ({
          appearance: { ...state.appearance, theme },
        }));
      },
      
      setFontSize: (fontSize) => {
        set((state) => ({
          appearance: { ...state.appearance, fontSize },
        }));
      },
      
      setCompactMode: (compactMode) => {
        set((state) => ({
          appearance: { ...state.appearance, compactMode },
        }));
      },
      
      setAnimations: (animations) => {
        set((state) => ({
          appearance: { ...state.appearance, animations },
        }));
      },
      
      // Chat settings
      setAutoScroll: (autoScroll) => {
        set((state) => ({
          chat: { ...state.chat, autoScroll },
        }));
      },
      
      setShowTimestamps: (showTimestamps) => {
        set((state) => ({
          chat: { ...state.chat, showTimestamps },
        }));
      },
      
      setResponseFormat: (responseFormat) => {
        set((state) => ({
          chat: { ...state.chat, responseFormat },
        }));
      },
      
      setEnableSearch: (enableSearch) => {
        set((state) => ({
          chat: { ...state.chat, enableSearch },
        }));
      },
      
      setEnableVoice: (enableVoice) => {
        set((state) => ({
          chat: { ...state.chat, enableVoice },
        }));
      },
      
      // System settings
      setApiEndpoint: (service, endpoint) => {
        set((state) => ({
          system: {
            ...state.system,
            apiEndpoints: {
              ...state.system.apiEndpoints,
              [service]: endpoint,
            },
          },
        }));
      },
      
      setApiEndpoints: (apiEndpoints) => {
        set((state) => ({
          system: { ...state.system, apiEndpoints },
        }));
      },
      
      setTimeout: (timeoutMs) => {
        set((state) => ({
          system: { ...state.system, timeoutMs },
        }));
      },
      
      setDebugMode: (debugMode) => {
        set((state) => ({
          system: { ...state.system, debugMode },
        }));
      },
      
      setMaxRetries: (maxRetries) => {
        set((state) => ({
          system: { ...state.system, maxRetries },
        }));
      },
      
      // Privacy settings
      setRetainHistory: (retainHistory) => {
        set((state) => ({
          privacy: { ...state.privacy, retainHistory },
        }));
      },
      
      setRetentionDays: (retentionDays) => {
        set((state) => ({
          privacy: { ...state.privacy, retentionDays },
        }));
      },
      
      setShareAnalytics: (shareAnalytics) => {
        set((state) => ({
          privacy: { ...state.privacy, shareAnalytics },
        }));
      },
      
      // Bulk operations
      updateSettings: (updates) => {
        set((state) => ({
          ...state,
          ...updates,
          appearance: { ...state.appearance, ...updates.appearance },
          chat: { ...state.chat, ...updates.chat },
          system: { ...state.system, ...updates.system },
          privacy: { ...state.privacy, ...updates.privacy },
        }));
      },
      
      resetSettings: () => {
        set(DEFAULT_SETTINGS);
      },
      
      exportSettings: () => {
        const currentSettings = get();
        // eslint-disable-next-line @typescript-eslint/no-unused-vars
        const { exportSettings: _, importSettings: __, ...settings } = currentSettings;
        return JSON.stringify(settings, null, 2);
      },
      
      importSettings: (settingsJson: string) => {
        try {
          const importedSettings = JSON.parse(settingsJson) as UserSettings;
          
          // Validate the imported settings structure
          if (
            importedSettings.appearance &&
            importedSettings.chat &&
            importedSettings.system &&
            importedSettings.privacy
          ) {
            set(importedSettings);
            return true;
          }
          return false;
        } catch (error) {
          console.error('Failed to import settings:', error);
          return false;
        }
      },
    }),
    {
      name: STORAGE_KEYS.SETTINGS,
      storage: createJSONStorage(() => localStorage),
    }
  )
);