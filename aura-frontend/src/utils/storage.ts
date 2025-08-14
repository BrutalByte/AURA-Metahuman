import { STORAGE_KEYS } from '@/types';

// Storage utility functions with error handling and type safety
export class StorageManager {
  private static isStorageAvailable(storage: Storage): boolean {
    try {
      const test = '__storage_test__';
      storage.setItem(test, test);
      storage.removeItem(test);
      return true;
    } catch {
      return false;
    }
  }

  // LocalStorage methods
  static setLocalItem<T>(key: string, value: T): boolean {
    if (!this.isStorageAvailable(localStorage)) {
      console.warn('localStorage is not available');
      return false;
    }

    try {
      const serializedValue = JSON.stringify(value);
      localStorage.setItem(key, serializedValue);
      return true;
    } catch (error) {
      console.error('Failed to save to localStorage:', error);
      return false;
    }
  }

  static getLocalItem<T>(key: string, defaultValue?: T): T | null {
    if (!this.isStorageAvailable(localStorage)) {
      return defaultValue || null;
    }

    try {
      const item = localStorage.getItem(key);
      if (item === null) {
        return defaultValue || null;
      }
      return JSON.parse(item) as T;
    } catch (error) {
      console.error('Failed to read from localStorage:', error);
      return defaultValue || null;
    }
  }

  static removeLocalItem(key: string): boolean {
    if (!this.isStorageAvailable(localStorage)) {
      return false;
    }

    try {
      localStorage.removeItem(key);
      return true;
    } catch (error) {
      console.error('Failed to remove from localStorage:', error);
      return false;
    }
  }

  static clearLocalStorage(): boolean {
    if (!this.isStorageAvailable(localStorage)) {
      return false;
    }

    try {
      localStorage.clear();
      return true;
    } catch (error) {
      console.error('Failed to clear localStorage:', error);
      return false;
    }
  }

  // SessionStorage methods
  static setSessionItem<T>(key: string, value: T): boolean {
    if (!this.isStorageAvailable(sessionStorage)) {
      console.warn('sessionStorage is not available');
      return false;
    }

    try {
      const serializedValue = JSON.stringify(value);
      sessionStorage.setItem(key, serializedValue);
      return true;
    } catch (error) {
      console.error('Failed to save to sessionStorage:', error);
      return false;
    }
  }

  static getSessionItem<T>(key: string, defaultValue?: T): T | null {
    if (!this.isStorageAvailable(sessionStorage)) {
      return defaultValue || null;
    }

    try {
      const item = sessionStorage.getItem(key);
      if (item === null) {
        return defaultValue || null;
      }
      return JSON.parse(item) as T;
    } catch (error) {
      console.error('Failed to read from sessionStorage:', error);
      return defaultValue || null;
    }
  }

  static removeSessionItem(key: string): boolean {
    if (!this.isStorageAvailable(sessionStorage)) {
      return false;
    }

    try {
      sessionStorage.removeItem(key);
      return true;
    } catch (error) {
      console.error('Failed to remove from sessionStorage:', error);
      return false;
    }
  }

  static clearSessionStorage(): boolean {
    if (!this.isStorageAvailable(sessionStorage)) {
      return false;
    }

    try {
      sessionStorage.clear();
      return true;
    } catch (error) {
      console.error('Failed to clear sessionStorage:', error);
      return false;
    }
  }

  // Utility methods for AURA-specific storage
  static saveSettings(settings: any): boolean {
    return this.setLocalItem(STORAGE_KEYS.SETTINGS, settings);
  }

  static loadSettings<T>(defaultSettings: T): T {
    return this.getLocalItem(STORAGE_KEYS.SETTINGS, defaultSettings) || defaultSettings;
  }

  static saveConversation(conversation: any): boolean {
    return this.setSessionItem(STORAGE_KEYS.CONVERSATION, conversation);
  }

  static loadConversation<T>(defaultConversation: T): T {
    return this.getSessionItem(STORAGE_KEYS.CONVERSATION, defaultConversation) || defaultConversation;
  }

  static saveConversations(conversations: any): boolean {
    return this.setSessionItem(STORAGE_KEYS.CONVERSATIONS, conversations);
  }

  static loadConversations<T>(defaultConversations: T): T {
    return this.getSessionItem(STORAGE_KEYS.CONVERSATIONS, defaultConversations) || defaultConversations;
  }

  static saveUIState(uiState: any): boolean {
    return this.setLocalItem(STORAGE_KEYS.UI_STATE, uiState);
  }

  static loadUIState<T>(defaultUIState: T): T {
    return this.getLocalItem(STORAGE_KEYS.UI_STATE, defaultUIState) || defaultUIState;
  }

  // Storage cleanup utilities
  static cleanupExpiredData(retentionDays: number): void {
    const cutoffDate = new Date();
    cutoffDate.setDate(cutoffDate.getDate() - retentionDays);

    // Clean up old conversations from sessionStorage
    try {
      const conversations = this.getSessionItem('aura_conversations', []) as any[];
      if (Array.isArray(conversations)) {
        const filteredConversations = conversations.filter((conv: any) => {
          const lastActivity = new Date(conv.lastActivity);
          return lastActivity > cutoffDate;
        });
        
        if (filteredConversations.length !== conversations.length) {
          this.setSessionItem('aura_conversations', filteredConversations);
          console.log(`Cleaned up ${conversations.length - filteredConversations.length} old conversations`);
        }
      }
    } catch (error) {
      console.error('Failed to cleanup expired conversations:', error);
    }
  }

  // Storage size monitoring
  static getStorageSize(storage: Storage): number {
    if (!this.isStorageAvailable(storage)) {
      return 0;
    }

    let total = 0;
    for (const key in storage) {
      if (storage.hasOwnProperty(key)) {
        total += storage[key].length + key.length;
      }
    }
    return total;
  }

  static getLocalStorageSize(): number {
    return this.getStorageSize(localStorage);
  }

  static getSessionStorageSize(): number {
    return this.getStorageSize(sessionStorage);
  }

  // Storage quota checking
  static checkStorageQuota(): { localStorage: number; sessionStorage: number } {
    const testData = 'x'.repeat(1024); // 1KB test data
    let localStorageQuota = 0;
    let sessionStorageQuota = 0;

    // Test localStorage quota
    try {
      let i = 0;
      while (true) {
        localStorage.setItem(`quota_test_${i}`, testData);
        i++;
        localStorageQuota += testData.length;
      }
    } catch {
      // Clean up test data
      let i = 0;
      while (localStorage.getItem(`quota_test_${i}`) !== null) {
        localStorage.removeItem(`quota_test_${i}`);
        i++;
      }
    }

    // Test sessionStorage quota
    try {
      let i = 0;
      while (true) {
        sessionStorage.setItem(`quota_test_${i}`, testData);
        i++;
        sessionStorageQuota += testData.length;
      }
    } catch {
      // Clean up test data
      let i = 0;
      while (sessionStorage.getItem(`quota_test_${i}`) !== null) {
        sessionStorage.removeItem(`quota_test_${i}`);
        i++;
      }
    }

    return {
      localStorage: localStorageQuota,
      sessionStorage: sessionStorageQuota,
    };
  }
}