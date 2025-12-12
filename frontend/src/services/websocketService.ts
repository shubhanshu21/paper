// WebSocket service for live market data
export class MarketWebSocketService {
  private ws: WebSocket | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;
  private subscriptions: Set<string> = new Set();
  private callbacks: Map<string, (data: any) => void> = new Map();

  constructor(private url: string) { }

  connect(): Promise<void> {
    return new Promise((resolve, reject) => {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        resolve();
        return;
      }

      try {
        this.ws = new WebSocket(this.url);

        this.ws.onopen = () => {
          console.log('WebSocket connected');
          this.reconnectAttempts = 0;
          // Resubscribe to existing subscriptions
          if (this.subscriptions.size > 0) {
            this.subscribe(Array.from(this.subscriptions));
          }
          resolve();
        };

        this.ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            this.handleMessage(data);
          } catch (error) {
            console.error('Error parsing WebSocket message:', error);
          }
        };

        this.ws.onclose = () => {
          console.log('WebSocket disconnected');
          this.handleReconnect();
        };

        this.ws.onerror = (error) => {
          console.error('WebSocket error:', error);
          // Only reject if we're currently trying to connect
          if (this.ws?.readyState === WebSocket.CONNECTING) {
            reject(error);
          }
        };
      } catch (error) {
        reject(error);
      }
    });
  }

  private handleReconnect() {
    if (this.reconnectAttempts < this.maxReconnectAttempts) {
      this.reconnectAttempts++;
      console.log(`Attempting to reconnect (${this.reconnectAttempts}/${this.maxReconnectAttempts})`);

      setTimeout(() => {
        this.connect().catch(error => {
          console.error('Reconnection failed:', error);
        });
      }, this.reconnectDelay * this.reconnectAttempts);
    } else {
      console.error('Max reconnection attempts reached');
    }
  }

  private handleMessage(data: any) {
    const { symbol, payload } = data;

    // Call the appropriate callback for this symbol
    const callback = this.callbacks.get(symbol);
    if (callback) {
      callback(payload);
    }

    // Call global callback for all messages
    const globalCallback = this.callbacks.get('*');
    if (globalCallback) {
      globalCallback(data);
    }
  }

  subscribe(symbols: string[], callback?: (data: any) => void) {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      console.warn('WebSocket not connected, cannot subscribe');
      return;
    }

    // Add symbols to subscriptions
    symbols.forEach(symbol => this.subscriptions.add(symbol));

    // Register callback if provided
    if (callback) {
      symbols.forEach(symbol => {
        this.callbacks.set(symbol, callback);
      });
    }

    // Send subscription message
    const message = {
      type: 'subscribe',
      symbols: symbols
    };

    this.ws.send(JSON.stringify(message));
    console.log('Subscribed to symbols:', symbols);
  }

  unsubscribe(symbols: string[]) {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) {
      console.warn('WebSocket not connected, cannot unsubscribe');
      return;
    }

    // Remove symbols from subscriptions
    symbols.forEach(symbol => {
      this.subscriptions.delete(symbol);
      this.callbacks.delete(symbol);
    });

    // Send unsubscription message
    const message = {
      type: 'unsubscribe',
      symbols: symbols
    };

    this.ws.send(JSON.stringify(message));
    console.log('Unsubscribed from symbols:', symbols);
  }

  disconnect() {
    if (this.ws) {
      this.ws.close();
      this.ws = null;
    }
    this.subscriptions.clear();
    this.callbacks.clear();
  }

  isConnected(): boolean {
    return this.ws !== null && this.ws.readyState === WebSocket.OPEN;
  }
}

// Singleton instance
let marketWebSocketService: MarketWebSocketService | null = null;

export const getMarketWebSocketService = (): MarketWebSocketService => {
  if (!marketWebSocketService) {
    // Use WebSocket URL from environment or default
    const wsUrl = import.meta.env.VITE_WS_URL || 'ws://localhost:5000/ws';
    marketWebSocketService = new MarketWebSocketService(wsUrl);
  }
  return marketWebSocketService;
};

// Mock WebSocket service for development
export class MockMarketWebSocketService {
  private callbacks: Map<string, (data: any) => void> = new Map();
  private intervals: Map<string, number> = new Map();

  subscribe(symbols: string[], callback?: (data: any) => void) {
    console.log('Mock WebSocket: Subscribed to symbols:', symbols);

    if (callback) {
      symbols.forEach(symbol => {
        this.callbacks.set(symbol, callback);

        // Simulate live data updates
        const interval = window.setInterval(() => {
          const mockData = this.generateMockData(symbol);
          callback(mockData);
        }, 3000); // Update every 3 seconds

        this.intervals.set(symbol, interval);
      });
    }
  }

  unsubscribe(symbols: string[]) {
    symbols.forEach(symbol => {
      const interval = this.intervals.get(symbol);
      if (interval) {
        clearInterval(interval);
        this.intervals.delete(symbol);
      }
      this.callbacks.delete(symbol);
    });
    console.log('Mock WebSocket: Unsubscribed from symbols:', symbols);
  }

  private generateMockData(symbol: string) {
    const basePrice = Math.random() * 1000 + 1000;
    const change = (Math.random() - 0.5) * 20;
    const changePercent = (change / basePrice) * 100;

    return {
      type: 'price_update',
      symbol,
      payload: {
        symbol,
        price: parseFloat((basePrice + change).toFixed(2)),
        change: parseFloat(change.toFixed(2)),
        changePercent: parseFloat(changePercent.toFixed(2)),
        volume: Math.floor(Math.random() * 1000000) + 100000,
        timestamp: new Date().toISOString(),
      }
    };
  }

  disconnect() {
    this.intervals.forEach(interval => clearInterval(interval));
    this.intervals.clear();
    this.callbacks.clear();
  }

  isConnected(): boolean {
    return true;
  }
}

// Export mock service for development
export const getMockMarketWebSocketService = (): MockMarketWebSocketService => {
  return new MockMarketWebSocketService();
};
