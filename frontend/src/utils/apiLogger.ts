// Simple API call logger to track duplicate calls
const apiCallLog = new Map<string, { count: number; lastCall: number }>();

export const logApiCall = (endpoint: string) => {
  const now = Date.now();
  const existing = apiCallLog.get(endpoint);
  
  if (existing) {
    existing.count++;
    existing.lastCall = now;
    console.warn(`🔄 API Call #${existing.count} for ${endpoint} (time since last: ${now - existing.lastCall}ms)`);
  } else {
    apiCallLog.set(endpoint, { count: 1, lastCall: now });
    console.log(`📡 First API call for ${endpoint}`);
  }
  
  // Clean up old entries (older than 10 seconds)
  for (const [key, value] of apiCallLog.entries()) {
    if (now - value.lastCall > 10000) {
      apiCallLog.delete(key);
    }
  }
};

export const getApiCallStats = () => {
  const stats: Record<string, number> = {};
  for (const [endpoint, data] of apiCallLog.entries()) {
    stats[endpoint] = data.count;
  }
  return stats;
};
