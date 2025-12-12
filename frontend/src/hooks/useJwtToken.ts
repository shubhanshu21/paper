import { useState, useEffect, useCallback } from 'react';

interface JwtPayload {
  exp: number;
  iat: number;
  email: string;
}

interface UseJwtTokenResult {
  token: string | null;
  isTokenExpired: boolean;
  timeUntilExpiry: number | null;
  logout: () => void;
  refreshToken: () => void;
}

/**
 * World-class JWT token management hook
 * Handles token expiration checking and automatic logout
 */
export const useJwtToken = (): UseJwtTokenResult => {
  const [token, setToken] = useState<string | null>(null);
  const [isTokenExpired, setIsTokenExpired] = useState(false);
  const [timeUntilExpiry, setTimeUntilExpiry] = useState<number | null>(null);

  // Parse JWT token without external library
  const parseJwt = useCallback((token: string): JwtPayload | null => {
    try {
      const base64Url = token.split('.')[1];
      const base64 = base64Url.replace(/-/g, '+').replace(/_/g, '/');
      const jsonPayload = decodeURIComponent(
        atob(base64)
          .split('')
          .map(c => '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2))
          .join('')
      );
      return JSON.parse(jsonPayload);
    } catch (error) {
      console.error('Error parsing JWT token:', error);
      return null;
    }
  }, []);

  // Check if token is expired
  const checkTokenExpiration = useCallback((token: string): boolean => {
    const payload = parseJwt(token);
    if (!payload) return true;

    const currentTime = Math.floor(Date.now() / 1000);
    const isExpired = payload.exp < currentTime;

    // Update time until expiry
    const timeLeft = payload.exp - currentTime;
    setTimeUntilExpiry(timeLeft > 0 ? timeLeft : null);

    return isExpired;
  }, [parseJwt]);

  // Logout function
  const logout = useCallback(() => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('user');
    sessionStorage.removeItem('access_token');
    sessionStorage.removeItem('user');

    setToken(null);
    setIsTokenExpired(true);
    setTimeUntilExpiry(null);

    // Redirect to login if not already there, instead of reload
    if (!window.location.pathname.includes('/login')) {
      window.location.href = '/login';
    }
  }, []);

  // Refresh token (placeholder for future implementation)
  const refreshToken = useCallback(async () => {
    try {
      const response = await fetch('/api/v1/auth/refresh', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        }
      });

      if (response.ok) {
        const data = await response.json();
        const newToken = data.access_token;
        localStorage.setItem('access_token', newToken);
        setToken(newToken);
        setIsTokenExpired(false);
      } else {
        // Refresh failed, logout user
        logout();
      }
    } catch (error) {
      console.error('Token refresh failed:', error);
      logout();
    }
  }, [token, logout]);

  // Initialize token from localStorage
  useEffect(() => {
    const storedToken = localStorage.getItem('access_token');
    if (storedToken) {
      setToken(storedToken);
      const expired = checkTokenExpiration(storedToken);
      setIsTokenExpired(expired);

      // Auto logout if token is expired
      if (expired) {
        logout();
      }
    }
  }, [checkTokenExpiration, logout]);

  // Set up periodic token expiration check
  useEffect(() => {
    if (!token || isTokenExpired) return;

    const checkInterval = setInterval(() => {
      const expired = checkTokenExpiration(token);
      if (expired) {
        setIsTokenExpired(true);
        logout();
      }
    }, 30000); // Check every 30 seconds

    return () => clearInterval(checkInterval);
  }, [token, isTokenExpired, checkTokenExpiration, logout]);

  // Set up warning before token expires
  useEffect(() => {
    if (!token || isTokenExpired || !timeUntilExpiry) return;

    // Show warning 5 minutes before expiry
    const warningTime = 5 * 60; // 5 minutes in seconds
    const timeUntilWarning = timeUntilExpiry - warningTime;

    if (timeUntilWarning > 0 && timeUntilWarning < 300) { // Within 5 minutes
      const warningTimeout = setTimeout(() => {
        // Show session expiry warning
        if (window.confirm('Your session will expire in 5 minutes. Would you like to extend your session?')) {
          refreshToken();
        }
      }, timeUntilWarning * 1000);

      return () => clearTimeout(warningTimeout);
    }
  }, [token, isTokenExpired, timeUntilExpiry, refreshToken]);

  return {
    token,
    isTokenExpired,
    timeUntilExpiry,
    logout,
    refreshToken
  };
};
