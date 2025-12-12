import { useEffect, useRef } from 'react';
import { io, Socket } from 'socket.io-client';

const SOCKET_URL = import.meta.env.VITE_WS_URL || 'http://localhost:5000';

/**
 * Base WebSocket hook - connects to server with JWT authentication
 */
export const useWebSocket = (token: string | null) => {
  const socketRef = useRef<Socket | null>(null);

  useEffect(() => {
    if (!token) return;

    console.log('🔌 Connecting to WebSocket...');
    const socket = io(SOCKET_URL, {
      auth: { token },
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionDelay: 1000,
      reconnectionAttempts: 5,
    });

    socket.on('connect', () => {
      console.log('✅ WebSocket connected');
    });

    socket.on('disconnect', () => {
      console.log('❌ WebSocket disconnected');
    });

    socket.on('connect_error', (error) => {
      console.error('🔥 WebSocket connection error:', error);
    });

    socketRef.current = socket;

    return () => {
      console.log('🔌 Disconnecting WebSocket...');
      socket.disconnect();
    };
  }, [token]);

  return socketRef.current;
};

/**
 * Positions WebSocket - subscribes to position and portfolio updates
 */
export const usePositionsWebSocket = (
  token: string | null,
  onPositionUpdate?: (data: any) => void,
  onPortfolioPnLUpdate?: (data: any) => void,
  onPositionClosed?: (data: any) => void,
  onExpiryReminder?: (data: any) => void,
  onExpirySettlement?: (data: any) => void,
  onSquareOffWarning?: (data: any) => void
) => {
  const socket = useWebSocket(token);

  useEffect(() => {
    if (!socket) return;

    // Subscribe to position updates
    socket.emit('subscribe_positions');
    socket.emit('subscribe_portfolio');

    console.log('📊 Subscribed to positions and portfolio updates');

    // Core P&L updates
    if (onPositionUpdate) {
      socket.on('position_update', onPositionUpdate);
    }

    if (onPortfolioPnLUpdate) {
      socket.on('portfolio_pnl_update', onPortfolioPnLUpdate);
    }

    // Position closed (Auto square-off / Manual exit)
    if (onPositionClosed) {
      socket.on('position_closed', (data) => {
        console.log('🔔 Position closed:', data.symbol);
        onPositionClosed(data);
      });
    }

    // Option expiry reminder (Morning notification)
    if (onExpiryReminder) {
      socket.on('option_expiry_reminder', (data) => {
        console.log('⏰ Expiry reminder:', data.contract_symbol);
        onExpiryReminder(data);
      });
    }

    // Option expiry settlement (EOD settlement)
    if (onExpirySettlement) {
      socket.on('option_expiry_settlement', (data) => {
        console.log('💰 Expiry settlement:', data.contract_symbol, data.amount);
        onExpirySettlement(data);
      });
    }

    // Intraday square-off warning (3 PM warning)
    if (onSquareOffWarning) {
      socket.on('intraday_square_off_warning', (data) => {
        console.log('⚠️ Square-off warning:', data.open_positions, 'positions');
        onSquareOffWarning(data);
      });
    }

    // Price alerts
    socket.on('price_alert', (data) => {
      console.log('🔔 Price alert triggered:', data.symbol, data.current_price);
    });

    return () => {
      socket.off('position_update');
      socket.off('portfolio_pnl_update');
      socket.off('position_closed');
      socket.off('option_expiry_reminder');
      socket.off('option_expiry_settlement');
      socket.off('intraday_square_off_warning');
      socket.off('price_alert');
    };
  }, [socket, onPositionUpdate, onPortfolioPnLUpdate, onPositionClosed,
    onExpiryReminder, onExpirySettlement, onSquareOffWarning]);

  return socket;
};

/**
 * Orders WebSocket - subscribes to order updates
 */
export const useOrdersWebSocket = (
  token: string | null,
  onOrderUpdate?: (data: any) => void,
  onOrderExecuted?: (data: any) => void
) => {
  const socket = useWebSocket(token);

  useEffect(() => {
    if (!socket) return;

    console.log('📋 Subscribed to order updates');

    if (onOrderUpdate) {
      socket.on('order_update', onOrderUpdate);
    }

    if (onOrderExecuted) {
      socket.on('order_executed', onOrderExecuted);
    }

    return () => {
      socket.off('order_update');
      socket.off('order_executed');
    };
  }, [socket, onOrderUpdate, onOrderExecuted]);

  return socket;
};
