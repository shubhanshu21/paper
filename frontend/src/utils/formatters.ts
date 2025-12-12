// Utility functions for formatting numbers and currency

/**
 * Format index values (not currency)
 */
export const formatIndex = (value: number | string | null | undefined): string => {
  if (value === null || value === undefined || value === '') {
    return '0.00';
  }

  const num = typeof value === 'string' ? parseFloat(value) : value;

  if (isNaN(num)) {
    return '0.00';
  }

  return num.toLocaleString('en-IN', { maximumFractionDigits: 2 });
};

/**
 * Format number as Indian currency (₹)
 */
export const formatCurrency = (value: number | string | null | undefined): string => {
  if (value === null || value === undefined || value === '') {
    return '₹0.00';
  }

  const num = typeof value === 'string' ? parseFloat(value) : value;

  if (isNaN(num)) {
    return '₹0.00';
  }

  // Format with Indian number system (lakhs, crores)
  const absNum = Math.abs(num);

  if (absNum >= 10000000) {
    // Crores
    return `₹${(num / 10000000).toFixed(2)}Cr`;
  } else if (absNum >= 100000) {
    // Lakhs
    return `₹${(num / 100000).toFixed(2)}L`;
  } else if (absNum >= 1000) {
    // Thousands
    return `₹${(num / 1000).toFixed(2)}K`;
  } else {
    // Regular currency
    return `₹${num.toFixed(2)}`;
  }
};

/**
 * Format number as percentage
 */
export const formatPercent = (value: number | string | null | undefined): string => {
  if (value === null || value === undefined || value === '') {
    return '0.00%';
  }

  const num = typeof value === 'string' ? parseFloat(value) : value;

  if (isNaN(num)) {
    return '0.00%';
  }

  return `${num.toFixed(2)}%`;
};

/**
 * Format large numbers with commas
 */
export const formatNumber = (value: number | string | null | undefined): string => {
  if (value === null || value === undefined || value === '') {
    return '0';
  }

  const num = typeof value === 'string' ? parseFloat(value) : value;

  if (isNaN(num)) {
    return '0';
  }

  return num.toLocaleString('en-IN');
};

/**
 * Format volume numbers (in lakhs, crores)
 */
export const formatVolume = (value: number | string | null | undefined): string => {
  if (value === null || value === undefined || value === '') {
    return '0';
  }

  const num = typeof value === 'string' ? parseFloat(value) : value;

  if (isNaN(num)) {
    return '0';
  }

  const absNum = Math.abs(num);

  if (absNum >= 10000000) {
    // Crores
    return `${(num / 10000000).toFixed(2)}Cr`;
  } else if (absNum >= 100000) {
    // Lakhs
    return `${(num / 100000).toFixed(2)}L`;
  } else if (absNum >= 1000) {
    // Thousands
    return `${(num / 1000).toFixed(2)}K`;
  } else {
    return num.toString();
  }
};

/**
 * Format time relative to now
 */
export const formatTimeAgo = (date: string | Date): string => {
  const now = new Date();
  const past = new Date(date);
  const diffInSeconds = Math.floor((now.getTime() - past.getTime()) / 1000);

  if (diffInSeconds < 60) {
    return 'Just now';
  } else if (diffInSeconds < 3600) {
    const minutes = Math.floor(diffInSeconds / 60);
    return `${minutes} minute${minutes > 1 ? 's' : ''} ago`;
  } else if (diffInSeconds < 86400) {
    const hours = Math.floor(diffInSeconds / 3600);
    return `${hours} hour${hours > 1 ? 's' : ''} ago`;
  } else {
    const days = Math.floor(diffInSeconds / 86400);
    return `${days} day${days > 1 ? 's' : ''} ago`;
  }
};

/**
 * Format date to readable string
 */
/**
 * Helper to ensure date is treated as UTC if ISO string lacks timezone, then converted to IST
 */
const toIST = (date: string | Date): Date => {
  if (typeof date === 'string' && !date.endsWith('Z') && !date.includes('+')) {
    // Assume UTC if no timezone exists
    return new Date(date + 'Z');
  }
  return new Date(date);
};

const IST_OPTIONS: Intl.DateTimeFormatOptions = {
  timeZone: 'Asia/Kolkata',
};

/**
 * Format date to readable string in IST
 */
export const formatDate = (date: string | Date): string => {
  const d = toIST(date);
  return d.toLocaleDateString('en-IN', {
    ...IST_OPTIONS,
    day: 'numeric',
    month: 'short',
    year: 'numeric'
  });
};

/**
 * Format time to readable string in IST
 */
export const formatTime = (date: string | Date): string => {
  const d = toIST(date);
  return d.toLocaleTimeString('en-IN', {
    ...IST_OPTIONS,
    hour: '2-digit',
    minute: '2-digit',
    hour12: true
  });
};

/**
 * Format date and time together in IST
 */
export const formatDateTime = (date: string | Date): string => {
  const d = toIST(date);
  return d.toLocaleString('en-IN', {
    ...IST_OPTIONS,
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true
  });
};

// Format numbers with commas and abbreviations
export const formatNumberAbbreviated = (num: number, abbreviate: boolean = true): string => {
  if (num === 0) return '0';

  if (abbreviate && num >= 10000000) { // 1 crore
    return `${(num / 10000000).toFixed(2)}Cr`;
  } else if (abbreviate && num >= 100000) { // 1 lakh
    return `${(num / 100000).toFixed(2)}L`;
  } else if (abbreviate && num >= 1000) { // 1k
    return `${(num / 1000).toFixed(1)}K`;
  }

  return new Intl.NumberFormat('en-IN').format(num);
};

// Format currency prices
export const formatPrice = (price: number, decimals: number = 2): string => {
  return `₹${price.toFixed(decimals)}`;
};

// Format percentages
export const formatPercentage = (pct: number, decimals: number = 2): string => {
  return `${pct.toFixed(decimals)}%`;
};

// Format dates
export const formatDateUS = (date: string | Date): string => {
  const d = new Date(date);
  return d.toLocaleDateString('en-US', {
    day: '2-digit',
    month: 'short',
    year: 'numeric'
  });
};

// Format time
export const formatTimeUS = (date: string | Date): string => {
  const d = new Date(date);
  return d.toLocaleTimeString('en-US', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false
  });
};

// Format date and time
export const formatDateTimeUS = (date: string | Date): string => {
  return `${formatDateUS(date)} ${formatTimeUS(date)}`;
};

// Format change indicators
export const formatChange = (change: number, decimals: number = 2): string => {
  const sign = change > 0 ? '+' : '';
  return `${sign}${change.toFixed(decimals)}`;
};

// Format change with percentage
export const formatChangeWithPercentage = (change: number, changePct: number): string => {
  const sign = change > 0 ? '+' : '';
  return `${sign}${change.toFixed(2)} (${sign}${changePct.toFixed(2)}%)`;
};

// Color functions for changes
export const getChangeColor = (value: number): string => {
  if (value > 0) return 'text-green-600';
  if (value < 0) return 'text-red-600';
  return 'text-gray-500';
};

export const getChangeBgColor = (value: number): string => {
  if (value > 0) return 'bg-green-50';
  if (value < 0) return 'bg-red-50';
  return 'bg-gray-50';
};

// Format large volumes
export const formatVolumeAbbreviated = (volume: number): string => {
  if (volume >= 10000000) return `${(volume / 10000000).toFixed(1)}Cr`;
  if (volume >= 100000) return `${(volume / 100000).toFixed(1)}L`;
  if (volume >= 1000) return `${(volume / 1000).toFixed(1)}K`;
  return volume.toString();
};

// Format Open Interest
export const formatOI = (oi: number): string => {
  return formatNumberAbbreviated(oi, true);
};

// Format implied volatility
export const formatIV = (iv: number): string => {
  return `${iv.toFixed(1)}%`;
};

// Format Greek values
export const formatGreek = (value: number, decimals: number = 3): string => {
  return value.toFixed(decimals);
};

// Format strike price
export const formatStrike = (strike: number): string => {
  return formatPrice(strike, 0);
};

// Format lot size
export const formatLotSize = (lotSize: number): string => {
  return lotSize.toString();
};

// Format expiry date
export const formatExpiry = (expiry: string): string => {
  const date = new Date(expiry);
  const today = new Date();
  const diffTime = date.getTime() - today.getTime();
  const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));

  const formatted = date.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric'
  });

  if (diffDays === 0) return `${formatted} (Today)`;
  if (diffDays === 1) return `${formatted} (Tomorrow)`;
  if (diffDays <= 7) return `${formatted} (${diffDays}d)`;
  if (diffDays <= 30) return `${formatted} (${Math.ceil(diffDays / 7)}w)`;

  return formatted;
};

// Format market status
export const formatMarketStatus = (isOpen: boolean): string => {
  return isOpen ? 'Market Open' : 'Market Closed';
};

// Format time to expiry
export const formatTimeToExpiry = (expiry: string): string => {
  const date = new Date(expiry);
  const today = new Date();
  const diffTime = date.getTime() - today.getTime();
  const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
  const diffHours = Math.ceil((diffTime % (1000 * 60 * 60 * 24)) / (1000 * 60 * 60));

  if (diffDays === 0) return `${diffHours}h`;
  if (diffDays === 1) return '1d';
  if (diffDays <= 7) return `${diffDays}d`;
  if (diffDays <= 30) return `${Math.ceil(diffDays / 7)}w`;
  return `${Math.ceil(diffDays / 30)}m`;
};

// Format PCR (Put-Call Ratio)
export const formatPCR = (pcr: number): string => {
  return pcr.toFixed(2);
};

// Format max pain
export const formatMaxPain = (maxPain: number): string => {
  return formatPrice(maxPain, 0);
};

// Format underlying price
export const formatUnderlyingPrice = (price: number, decimals: number = 2): string => {
  return formatPrice(price, decimals);
};
