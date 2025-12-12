import { showErrorToast, showSuccessToast, showInfoToast, showWarningToast } from './toastManager';
import { STATUS_CODES, TOAST_MESSAGES } from '../constants';
import type { AxiosError } from 'axios';

// Error Types
export interface ApiError {
  message: string;
  status?: number;
  code?: string;
  details?: any;
}

export interface ValidationError {
  field: string;
  message: string;
  value?: any;
}

// Error Handler Class
export class ErrorHandler {
  static handle(error: unknown, context?: string): void {
    console.error(`Error in ${context}:`, error);
    
    if (this.isAxiosError(error)) {
      this.handleApiError(error);
    } else if (error instanceof Error) {
      this.handleGenericError(error);
    } else {
      this.handleUnknownError(error);
    }
  }

  static handleApiError(error: AxiosError): void {
    const response = error.response;
    const status = response?.status;
    const data = response?.data as any;

    switch (status) {
      case STATUS_CODES.BAD_REQUEST:
        this.showValidationError(data);
        break;
        
      case STATUS_CODES.UNAUTHORIZED:
        showErrorToast(TOAST_MESSAGES.AUTH.SESSION_EXPIRED);
        this.redirectToLogin();
        break;
        
      case STATUS_CODES.FORBIDDEN:
        showErrorToast(TOAST_MESSAGES.GENERAL.FORBIDDEN);
        break;
        
      case STATUS_CODES.NOT_FOUND:
        showErrorToast(TOAST_MESSAGES.GENERAL.NOT_FOUND);
        break;
        
      case STATUS_CODES.INTERNAL_SERVER_ERROR:
        showErrorToast(TOAST_MESSAGES.GENERAL.SERVER_ERROR);
        break;
        
      case STATUS_CODES.SERVICE_UNAVAILABLE:
        showErrorToast(TOAST_MESSAGES.GENERAL.SERVER_ERROR);
        break;
        
      default:
        showErrorToast(data?.message || TOAST_MESSAGES.GENERAL.UNKNOWN_ERROR);
    }
  }

  static handleGenericError(error: Error): void {
    showErrorToast(error.message || TOAST_MESSAGES.GENERAL.UNKNOWN_ERROR);
  }

  static handleUnknownError(_error?: unknown): void {
    showErrorToast(TOAST_MESSAGES.GENERAL.UNKNOWN_ERROR);
  }

  static showValidationError(data: any): void {
    if (data?.errors && Array.isArray(data.errors)) {
      data.errors.forEach((err: ValidationError) => {
        showErrorToast(`${err.field}: ${err.message}`);
      });
    } else if (data?.message) {
      showErrorToast(data.message);
    } else {
      showErrorToast(TOAST_MESSAGES.GENERAL.VALIDATION_ERROR);
    }
  }

  static redirectToLogin(): void {
    // Clear auth data
    localStorage.removeItem('access_token');
    localStorage.removeItem('user');
    
    // Redirect to login page
    window.location.href = '/login';
  }

  static isAxiosError(error: unknown): error is AxiosError {
    return error !== null && typeof error === 'object' && 'isAxiosError' in error;
  }

  // Success Handlers
  static showSuccess(message: string): void {
    showSuccessToast(message);
  }

  static showInfo(message: string): void {
    showInfoToast(message);
  }

  static showWarning(message: string): void {
    showWarningToast(message);
  }

  // Context-specific handlers
  static handleAuthError(error: unknown): void {
    this.handle(error, 'Authentication');
  }

  static handlePositionError(error: unknown): void {
    this.handle(error, 'Positions');
  }

  static handleOrderError(error: unknown): void {
    this.handle(error, 'Orders');
  }

  static handleWatchlistError(error: unknown): void {
    this.handle(error, 'Watchlist');
  }

  // Network-specific handlers
  static handleNetworkError(error: unknown): void {
    if (error instanceof Error) {
      if (error.message.includes('Network Error')) {
        showErrorToast(TOAST_MESSAGES.GENERAL.NETWORK_ERROR);
      } else {
        this.handleGenericError(error);
      }
    } else {
      this.handleUnknownError(error);
    }
  }
}

// Custom Error Classes
export class ValidationError extends Error {
  public field: string;
  public value?: any;

  constructor(field: string, message: string, value?: any) {
    super(message);
    this.name = 'ValidationError';
    this.field = field;
    this.value = value;
  }
}

export class NetworkError extends Error {
  constructor(message: string = TOAST_MESSAGES.GENERAL.NETWORK_ERROR) {
    super(message);
    this.name = 'NetworkError';
  }
}

export class AuthenticationError extends Error {
  constructor(message: string = TOAST_MESSAGES.AUTH.SESSION_EXPIRED) {
    super(message);
    this.name = 'AuthenticationError';
  }
}

// Utility Functions
export const createErrorHandler = (context: string) => {
  return (error: unknown) => ErrorHandler.handle(error, context);
};

export const createAsyncErrorHandler = (context: string) => {
  return (error: unknown) => {
    ErrorHandler.handle(error, context);
    throw error; // Re-throw for async error boundaries
  };
};

// React Hook for Error Handling
export const useErrorHandler = () => {
  const handleError = (error: unknown, context?: string) => {
    ErrorHandler.handle(error, context);
  };

  const handleSuccess = (message: string) => {
    ErrorHandler.showSuccess(message);
  };

  const handleInfo = (message: string) => {
    ErrorHandler.showInfo(message);
  };

  const handleWarning = (message: string) => {
    ErrorHandler.showWarning(message);
  };

  return {
    handleError,
    handleSuccess,
    handleInfo,
    handleWarning,
  };
};
