import React, { createContext, useContext, useState, useEffect } from 'react';
import { authAPI, accountAPI } from '../services/api';

interface User {
  id: string;
  email: string;
  username: string;
  full_name: string;
  phone_number?: string;
  current_balance: number;
  starting_balance: number;
  avatar_url?: string;
  pnl?: number;
  pnl_percent?: number;
}

interface AuthContextType {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string, fullName: string, username: string) => Promise<void>;
  logout: () => Promise<void>;
  updateUser: (userData: Partial<User>) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  // Check if user is already logged in
  useEffect(() => {
    const storedUser = localStorage.getItem('user');
    const token = localStorage.getItem('access_token');

    // Also check sessionStorage as backup
    const sessionUser = sessionStorage.getItem('user');
    const sessionToken = sessionStorage.getItem('access_token');

    // Use sessionStorage if localStorage is empty (helps with HMR issues)
    const userToUse = storedUser || sessionUser;
    const tokenToUse = token || sessionToken;

    // Strict check: Both must exist
    if (userToUse && tokenToUse) {
      try {
        const parsedUser = JSON.parse(userToUse!);
        setUser(parsedUser);

        // Sync back to localStorage if using sessionStorage
        if (!storedUser && sessionUser) {
          localStorage.setItem('user', sessionUser!);
          localStorage.setItem('access_token', sessionToken!);
        }

        // Refresh user data from API to ensure consistency
        accountAPI.getProfile()
          .then(response => {
            if (response.data) {
              const freshUser = { ...parsedUser, ...response.data };
              setUser(freshUser);
              localStorage.setItem('user', JSON.stringify(freshUser));
              sessionStorage.setItem('user', JSON.stringify(freshUser));
            }
          })
          .catch(err => {
            console.error('Failed to refresh user profile:', err);
            // If 401, token is invalid despite being in storage. Force logout.
            if (err.response && err.response.status === 401) {
              console.warn('Initial profile fetch failed with 401. Logging out.');
              logout();
            }
          });
      } catch (error) {
        console.error('Failed to parse stored user:', error);
        localStorage.removeItem('user');
        localStorage.removeItem('access_token');
        sessionStorage.removeItem('user');
        sessionStorage.removeItem('access_token');
      }
    }
    setIsLoading(false);
  }, []);

  const login = async (email: string, password: string) => {
    try {
      console.log('AuthContext: Attempting API login for:', email);
      const response = await authAPI.login(email, password);
      const { access_token, user: userData } = response.data;

      // Store in both localStorage and sessionStorage
      localStorage.setItem('access_token', access_token);
      localStorage.setItem('user', JSON.stringify(userData));
      sessionStorage.setItem('access_token', access_token);
      sessionStorage.setItem('user', JSON.stringify(userData));

      setUser(userData);
      console.log('AuthContext: Login successful');
    } catch (error: any) {
      console.error('AuthContext: Login error:', error);
      console.error('AuthContext: Error response:', error.response);
      console.error('AuthContext: Error data:', error.response?.data);
      throw new Error(error.response?.data?.message || 'Login failed');
    }
  };

  const signup = async (email: string, password: string, fullName: string, username: string) => {
    try {
      const response = await authAPI.signup({
        email,
        password,
        full_name: fullName,
        username,
      });
      const { access_token, user: userData } = response.data;

      localStorage.setItem('access_token', access_token);
      localStorage.setItem('user', JSON.stringify(userData));
      setUser(userData);
    } catch (error: any) {
      throw new Error(error.response?.data?.message || 'Signup failed');
    }
  };

  const logout = async () => {
    try {
      await authAPI.logout();
    } catch (error) {
      console.error('Logout API error:', error);
    } finally {
      // Always clear both localStorage and sessionStorage
      localStorage.removeItem('access_token');
      localStorage.removeItem('user');
      sessionStorage.removeItem('access_token');
      sessionStorage.removeItem('user');
      setUser(null);
    }
  };

  const updateUser = (userData: Partial<User>) => {
    if (user) {
      const updatedUser = { ...user, ...userData };
      setUser(updatedUser);
      // Update both localStorage and sessionStorage
      localStorage.setItem('user', JSON.stringify(updatedUser));
      sessionStorage.setItem('user', JSON.stringify(updatedUser));
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        signup,
        logout,
        updateUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return context;
};
