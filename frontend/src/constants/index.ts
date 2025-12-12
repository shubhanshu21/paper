// Application Constants
export const APP_CONFIG = {
  NAME: 'PaperTrading',
  VERSION: '1.0.0',
  DESCRIPTION: 'Professional Paper Trading Platform',
} as const;

// API Configuration
export const API_CONFIG = {
  BASE_URL: import.meta.env.VITE_API_URL || 'http://localhost:5000/api/v1',
  TIMEOUT: 10000,
  RETRY_ATTEMPTS: 3,
  RETRY_DELAY: 1000,
} as const;

// Toast Messages
export const TOAST_MESSAGES = {
  // Auth Messages
  AUTH: {
    LOGIN_SUCCESS: 'Login successful! Welcome back.',
    LOGIN_ERROR: 'Login failed. Please check your credentials.',
    SIGNUP_SUCCESS: 'Account created successfully! Welcome aboard.',
    SIGNUP_ERROR: 'Signup failed. Please try again.',
    LOGOUT_SUCCESS: 'Logged out successfully.',
    LOGOUT_ERROR: 'Logout failed. Please try again.',
    SESSION_EXPIRED: 'Your session has expired. Please login again.',
  },
  
  // Position Messages
  POSITIONS: {
    FETCH_SUCCESS: 'Positions loaded successfully.',
    FETCH_ERROR: 'Failed to load positions. Please try again.',
    NO_DATA: 'No positions found.',
  },
  
  // Order Messages
  ORDERS: {
    FETCH_SUCCESS: 'Orders loaded successfully.',
    FETCH_ERROR: 'Failed to load orders. Please try again.',
    NO_DATA: 'No orders found.',
    CREATE_SUCCESS: 'Order placed successfully!',
    CREATE_ERROR: 'Failed to place order. Please try again.',
  },
  
  // Watchlist Messages
  WATCHLIST: {
    FETCH_SUCCESS: 'Watchlist loaded successfully.',
    FETCH_ERROR: 'Failed to load watchlist. Please try again.',
    ADD_SUCCESS: 'Stock added to watchlist successfully!',
    ADD_ERROR: 'Failed to add stock to watchlist.',
    REMOVE_SUCCESS: 'Stock removed from watchlist successfully!',
    REMOVE_ERROR: 'Failed to remove stock from watchlist.',
    NO_DATA: 'Your watchlist is empty.',
  },
  
  // General Messages
  GENERAL: {
    NETWORK_ERROR: 'Network error. Please check your connection.',
    SERVER_ERROR: 'Server error. Please try again later.',
    UNAUTHORIZED: 'You are not authorized to perform this action.',
    FORBIDDEN: 'Access denied. Please check your permissions.',
    NOT_FOUND: 'Resource not found.',
    VALIDATION_ERROR: 'Please check your input and try again.',
    UNKNOWN_ERROR: 'An unexpected error occurred.',
    SUCCESS: 'Operation completed successfully!',
  },
} as const;

// Status Codes
export const STATUS_CODES = {
  OK: 200,
  CREATED: 201,
  NO_CONTENT: 204,
  BAD_REQUEST: 400,
  UNAUTHORIZED: 401,
  FORBIDDEN: 403,
  NOT_FOUND: 404,
  INTERNAL_SERVER_ERROR: 500,
  SERVICE_UNAVAILABLE: 503,
} as const;

// Local Storage Keys
export const STORAGE_KEYS = {
  ACCESS_TOKEN: 'access_token',
  USER: 'user',
  THEME: 'theme',
  SIDEBAR_STATE: 'sidebar_state',
  PREFERENCES: 'user_preferences',
} as const;

// Validation Patterns
export const VALIDATION = {
  EMAIL: /^[^\s@]+@[^\s@]+\.[^\s@]+$/,
  PASSWORD: /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d)(?=.*[@$!%*?&])[A-Za-z\d@$!%*?&]{8,}$/,
  SYMBOL: /^[A-Z]{1,5}$/,
  PHONE: /^[\+]?[1-9][\d]{0,15}$/,
} as const;

// Pagination
export const PAGINATION = {
  DEFAULT_PAGE_SIZE: 20,
  MAX_PAGE_SIZE: 100,
  DEFAULT_PAGE: 1,
} as const;

// Time Formats
export const TIME_FORMATS = {
  DATE: 'YYYY-MM-DD',
  DATETIME: 'YYYY-MM-DD HH:mm:ss',
  DISPLAY_DATE: 'MMM DD, YYYY',
  DISPLAY_DATETIME: 'MMM DD, YYYY HH:mm',
} as const;

// Currency
export const CURRENCY = {
  DEFAULT_CURRENCY: 'INR',
  LOCALE: 'en-IN',
  PRECISION: 2,
} as const;
