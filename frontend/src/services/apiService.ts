import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse, AxiosError } from 'axios';
import { API_CONFIG, STATUS_CODES, STORAGE_KEYS } from '../constants';
import { ErrorHandler } from '../utils/errorHandler';

// Enhanced Request Configuration
interface RequestConfig extends AxiosRequestConfig {
  retry?: boolean;
  retryCount?: number;
  silent?: boolean;
}

// API Response Wrapper
export interface ApiResponse<T = any> {
  data: T;
  message?: string;
  status: number;
  success: boolean;
}

// Enhanced API Service Class
export class ApiService {
  private static instance: ApiService;
  private axiosInstance: AxiosInstance;

  private constructor() {
    this.axiosInstance = axios.create({
      baseURL: API_CONFIG.BASE_URL,
      timeout: API_CONFIG.TIMEOUT,
      headers: {
        'Content-Type': 'application/json',
        'Accept': 'application/json',
      },
    });

    this.setupInterceptors();
  }

  public static getInstance(): ApiService {
    if (!ApiService.instance) {
      ApiService.instance = new ApiService();
    }
    return ApiService.instance;
  }

  private setupInterceptors(): void {
    // Request Interceptor
    this.axiosInstance.interceptors.request.use(
      (config) => {
        // Add authentication token
        const token = localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN);
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }

        // Add request timestamp for debugging
        (config as any).metadata = { startTime: new Date() };

        console.log(`🚀 API Request: ${config.method?.toUpperCase()} ${config.url}`, {
          data: config.data,
          params: config.params,
        });

        return config;
      },
      (error) => {
        ErrorHandler.handle(error, 'Request Interceptor');
        return Promise.reject(error);
      }
    );

    // Response Interceptor
    this.axiosInstance.interceptors.response.use(
      (response: AxiosResponse) => {
        const endTime = new Date();
        const startTime = (response.config as any).metadata?.startTime;
        const duration = startTime ? endTime.getTime() - startTime.getTime() : 0;

        console.log(`✅ API Response: ${response.config.method?.toUpperCase()} ${response.config.url}`, {
          status: response.status,
          duration: `${duration}ms`,
          data: response.data,
        });

        return response;
      },
      async (error: AxiosError) => {
        const originalRequest = error.config as RequestConfig;

        // Handle network errors
        if (!error.response) {
          ErrorHandler.handleNetworkError(error);
          return Promise.reject(error);
        }

        // Handle retry logic
        if (originalRequest?.retry && this.shouldRetry(originalRequest)) {
          return this.retryRequest(originalRequest);
        }

        // Handle authentication errors
        if (error.response?.status === STATUS_CODES.UNAUTHORIZED) {
          return this.handleAuthError(error);
        }

        // Handle other errors
        if (!originalRequest?.silent) {
          ErrorHandler.handleApiError(error);
        }

        return Promise.reject(error);
      }
    );
  }

  private shouldRetry(config: RequestConfig): boolean {
    const retryCount = config.retryCount || 0;
    return retryCount < API_CONFIG.RETRY_ATTEMPTS;
  }

  private async retryRequest(config: RequestConfig): Promise<AxiosResponse> {
    const retryCount = (config.retryCount || 0) + 1;
    const delay = API_CONFIG.RETRY_DELAY * Math.pow(2, retryCount - 1); // Exponential backoff

    console.log(`🔄 Retrying request (${retryCount}/${API_CONFIG.RETRY_ATTEMPTS}): ${config.method?.toUpperCase()} ${config.url}`);

    await new Promise(resolve => setTimeout(resolve, delay));

    return this.axiosInstance({
      ...config,
      retryCount,
    } as AxiosRequestConfig);
  }

  private async handleAuthError(error: AxiosError): Promise<never> {
    // Clear authentication data
    localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
    localStorage.removeItem(STORAGE_KEYS.USER);

    // Show error message
    ErrorHandler.handleApiError(error);

    // Redirect to login
    setTimeout(() => {
      window.location.href = '/login';
    }, 1000);

    return Promise.reject(error);
  }

  // HTTP Methods
  public async get<T = any>(url: string, config?: RequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.axiosInstance.get<ApiResponse<T>>(url, config);
      return response.data;
    } catch (error) {
      throw error;
    }
  }

  public async post<T = any>(url: string, data?: any, config?: RequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.axiosInstance.post<ApiResponse<T>>(url, data, config);
      return response.data;
    } catch (error) {
      throw error;
    }
  }

  public async put<T = any>(url: string, data?: any, config?: RequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.axiosInstance.put<ApiResponse<T>>(url, data, config);
      return response.data;
    } catch (error) {
      throw error;
    }
  }

  public async patch<T = any>(url: string, data?: any, config?: RequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.axiosInstance.patch<ApiResponse<T>>(url, data, config);
      return response.data;
    } catch (error) {
      throw error;
    }
  }

  public async delete<T = any>(url: string, config?: RequestConfig): Promise<ApiResponse<T>> {
    try {
      const response = await this.axiosInstance.delete<ApiResponse<T>>(url, config);
      return response.data;
    } catch (error) {
      throw error;
    }
  }

  // Utility Methods
  public setAuthToken(token: string): void {
    localStorage.setItem(STORAGE_KEYS.ACCESS_TOKEN, token);
    this.axiosInstance.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  }

  public removeAuthToken(): void {
    localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
    delete this.axiosInstance.defaults.headers.common['Authorization'];
  }

  public setBaseURL(baseURL: string): void {
    this.axiosInstance.defaults.baseURL = baseURL;
  }

  public setTimeout(timeout: number): void {
    this.axiosInstance.defaults.timeout = timeout;
  }

  // Request cancellation
  public createCancelToken() {
    return axios.CancelToken.source();
  }

  public isCancel(error: any): boolean {
    return axios.isCancel(error);
  }
}

// Export singleton instance
export const apiService = ApiService.getInstance();

// Export convenience methods
export const { get, post, put, patch, delete: del } = apiService;

// Extend AxiosRequestConfig to include metadata
declare module 'axios' {
  interface AxiosRequestConfig {
    metadata?: {
      startTime?: Date;
    };
  }
}
