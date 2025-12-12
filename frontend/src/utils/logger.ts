// Logger Configuration
export enum LogLevel {
  DEBUG = 0,
  INFO = 1,
  WARN = 2,
  ERROR = 3,
  FATAL = 4,
}

export interface LogEntry {
  timestamp: string;
  level: LogLevel;
  message: string;
  context?: string;
  data?: any;
  userId?: string;
  sessionId?: string;
}

export interface LoggerConfig {
  level: LogLevel;
  enableConsole: boolean;
  enableStorage: boolean;
  maxStorageEntries: number;
  storageKey: string;
}

// Logger Class
export class Logger {
  private static instance: Logger;
  private config: LoggerConfig;
  private sessionId: string;

  private constructor() {
    this.config = {
      level: LogLevel.INFO,
      enableConsole: true,
      enableStorage: true,
      maxStorageEntries: 1000,
      storageKey: 'app_logs',
    };
    this.sessionId = this.generateSessionId();
    this.initializeLogger();
  }

  public static getInstance(): Logger {
    if (!Logger.instance) {
      Logger.instance = new Logger();
    }
    return Logger.instance;
  }

  private generateSessionId(): string {
    return `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }

  private initializeLogger(): void {
    // Set up global error handlers
    if (typeof window !== 'undefined') {
      window.addEventListener('error', (event) => {
        this.error('Global Error', event.error, 'Global');
      });

      window.addEventListener('unhandledrejection', (event) => {
        this.error('Unhandled Promise Rejection', event.reason, 'Global');
      });
    }
  }

  public configure(config: Partial<LoggerConfig>): void {
    this.config = { ...this.config, ...config };
  }

  private shouldLog(level: LogLevel): boolean {
    return level >= this.config.level;
  }

  private createLogEntry(level: LogLevel, message: string, context?: string, data?: any): LogEntry {
    return {
      timestamp: new Date().toISOString(),
      level,
      message,
      context,
      data,
      userId: this.getUserId(),
      sessionId: this.sessionId,
    };
  }

  private log(entry: LogEntry): void {
    if (!this.shouldLog(entry.level)) {
      return;
    }

    // Console logging
    if (this.config.enableConsole) {
      this.logToConsole(entry);
    }

    // Storage logging
    if (this.config.enableStorage) {
      this.logToStorage(entry);
    }
  }

  private logToConsole(entry: LogEntry): void {
    const { timestamp, level, message, context, data } = entry;
    const contextStr = context ? `[${context}]` : '';
    const messageStr = `${timestamp} ${contextStr} ${message}`;

    switch (level) {
      case LogLevel.DEBUG:
        console.debug(messageStr, data);
        break;
      case LogLevel.INFO:
        console.info(messageStr, data);
        break;
      case LogLevel.WARN:
        console.warn(messageStr, data);
        break;
      case LogLevel.ERROR:
      case LogLevel.FATAL:
        console.error(messageStr, data);
        break;
    }
  }

  private logToStorage(entry: LogEntry): void {
    try {
      const logs = this.getStoredLogs();
      logs.push(entry);

      // Limit storage entries
      if (logs.length > this.config.maxStorageEntries) {
        logs.splice(0, logs.length - this.config.maxStorageEntries);
      }

      localStorage.setItem(this.config.storageKey, JSON.stringify(logs));
    } catch (error) {
      console.error('Failed to store log entry:', error);
    }
  }

  private getStoredLogs(): LogEntry[] {
    try {
      const stored = localStorage.getItem(this.config.storageKey);
      return stored ? JSON.parse(stored) : [];
    } catch (error) {
      console.error('Failed to retrieve stored logs:', error);
      return [];
    }
  }

  private getUserId(): string | undefined {
    try {
      const user = localStorage.getItem('user');
      if (user) {
        const userData = JSON.parse(user);
        return userData.id;
      }
    } catch (error) {
      // Silently fail
    }
    return undefined;
  }

  // Public logging methods
  public debug(message: string, data?: any, context?: string): void {
    const entry = this.createLogEntry(LogLevel.DEBUG, message, context, data);
    this.log(entry);
  }

  public info(message: string, data?: any, context?: string): void {
    const entry = this.createLogEntry(LogLevel.INFO, message, context, data);
    this.log(entry);
  }

  public warn(message: string, data?: any, context?: string): void {
    const entry = this.createLogEntry(LogLevel.WARN, message, context, data);
    this.log(entry);
  }

  public error(message: string, data?: any, context?: string): void {
    const entry = this.createLogEntry(LogLevel.ERROR, message, context, data);
    this.log(entry);
  }

  public fatal(message: string, data?: any, context?: string): void {
    const entry = this.createLogEntry(LogLevel.FATAL, message, context, data);
    this.log(entry);
  }

  // API logging
  public logApiRequest(method: string, url: string, data?: any): void {
    this.info(`API Request: ${method} ${url}`, data, 'API');
  }

  public logApiResponse(method: string, url: string, status: number, duration?: number, data?: any): void {
    const context = 'API';
    const message = `API Response: ${method} ${url} - ${status}`;
    const logData = { status, duration, data };
    
    if (status >= 400) {
      this.error(message, logData, context);
    } else {
      this.info(message, logData, context);
    }
  }

  // User action logging
  public logUserAction(action: string, data?: any): void {
    this.info(`User Action: ${action}`, data, 'User');
  }

  // Performance logging
  public logPerformance(metric: string, value: number, unit: string = 'ms'): void {
    this.info(`Performance: ${metric} = ${value}${unit}`, { metric, value, unit }, 'Performance');
  }

  // Utility methods
  public getLogs(level?: LogLevel, context?: string): LogEntry[] {
    const logs = this.getStoredLogs();
    
    return logs.filter(log => {
      if (level !== undefined && log.level < level) {
        return false;
      }
      if (context && log.context !== context) {
        return false;
      }
      return true;
    });
  }

  public clearLogs(): void {
    localStorage.removeItem(this.config.storageKey);
  }

  public exportLogs(): string {
    const logs = this.getStoredLogs();
    return JSON.stringify(logs, null, 2);
  }

  public getLogStats(): { total: number; byLevel: Record<string, number>; byContext: Record<string, number> } {
    const logs = this.getStoredLogs();
    const stats = {
      total: logs.length,
      byLevel: {} as Record<string, number>,
      byContext: {} as Record<string, number>,
    };

    logs.forEach(log => {
      const levelName = LogLevel[log.level];
      stats.byLevel[levelName] = (stats.byLevel[levelName] || 0) + 1;
      
      if (log.context) {
        stats.byContext[log.context] = (stats.byContext[log.context] || 0) + 1;
      }
    });

    return stats;
  }
}

// Export singleton instance
export const logger = Logger.getInstance();

// Export convenience methods
export const { debug, info, warn, error, fatal, logApiRequest, logApiResponse, logUserAction, logPerformance } = logger;

// React Hook for Logging
export const useLogger = (context?: string) => {
  return {
    debug: (message: string, data?: any) => logger.debug(message, data, context),
    info: (message: string, data?: any) => logger.info(message, data, context),
    warn: (message: string, data?: any) => logger.warn(message, data, context),
    error: (message: string, data?: any) => logger.error(message, data, context),
    fatal: (message: string, data?: any) => logger.fatal(message, data, context),
    logApiRequest: (method: string, url: string, data?: any) => logger.logApiRequest(method, url, data),
    logApiResponse: (method: string, url: string, status: number, duration?: number, data?: any) => 
      logger.logApiResponse(method, url, status, duration, data),
    logUserAction: (action: string, data?: any) => logger.logUserAction(action, data),
    logPerformance: (metric: string, value: number, unit?: string) => logger.logPerformance(metric, value, unit),
  };
};
