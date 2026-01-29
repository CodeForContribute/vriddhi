import { type ClassValue, clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

/**
 * Merge class names with Tailwind CSS support
 */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/**
 * Format currency in INR
 */
export function formatCurrency(
  value: number | string | null | undefined,
  options: {
    showSign?: boolean;
    compact?: boolean;
    decimals?: number;
  } = {}
): string {
  if (value === null || value === undefined) return '—';

  const numValue = typeof value === 'string' ? parseFloat(value) : value;
  if (isNaN(numValue)) return '—';

  const { showSign = false, compact = false, decimals = 2 } = options;

  const formatter = new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    minimumFractionDigits: compact ? 0 : decimals,
    maximumFractionDigits: compact ? 0 : decimals,
    notation: compact ? 'compact' : 'standard',
  });

  let formatted = formatter.format(Math.abs(numValue));

  if (showSign && numValue !== 0) {
    formatted = (numValue > 0 ? '+' : '-') + formatted.replace('₹', '₹');
  } else if (numValue < 0) {
    formatted = '-' + formatted;
  }

  return formatted;
}

/**
 * Format percentage
 */
export function formatPercent(
  value: number | string | null | undefined,
  options: {
    showSign?: boolean;
    decimals?: number;
  } = {}
): string {
  if (value === null || value === undefined) return '—';

  const numValue = typeof value === 'string' ? parseFloat(value) : value;
  if (isNaN(numValue)) return '—';

  const { showSign = true, decimals = 2 } = options;

  const formatted = Math.abs(numValue).toFixed(decimals) + '%';

  if (showSign && numValue !== 0) {
    return (numValue > 0 ? '+' : '-') + formatted;
  } else if (numValue < 0) {
    return '-' + formatted;
  }

  return formatted;
}

/**
 * Format date
 */
export function formatDate(
  date: string | Date | null | undefined,
  options: {
    includeTime?: boolean;
    relative?: boolean;
    format?: 'short' | 'long' | 'full';
  } = {}
): string {
  if (!date) return '—';

  const dateObj = typeof date === 'string' ? new Date(date) : date;
  if (isNaN(dateObj.getTime())) return '—';

  const { includeTime = false, relative = false, format = 'long' } = options;

  if (relative) {
    const now = new Date();
    const diffMs = now.getTime() - dateObj.getTime();
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
    if (diffDays < 365) return `${Math.floor(diffDays / 30)} months ago`;
    return `${Math.floor(diffDays / 365)} years ago`;
  }

  const dateOptions: Intl.DateTimeFormatOptions = {
    day: 'numeric',
  };

  if (format === 'short') {
    dateOptions.month = 'short';
  } else if (format === 'full') {
    dateOptions.month = 'long';
    dateOptions.year = 'numeric';
    dateOptions.weekday = 'long';
  } else {
    dateOptions.month = 'short';
    dateOptions.year = 'numeric';
  }

  if (includeTime) {
    dateOptions.hour = '2-digit';
    dateOptions.minute = '2-digit';
  }

  return dateObj.toLocaleDateString('en-IN', dateOptions);
}

/**
 * Get color class based on value (positive = green, negative = red)
 */
export function getValueColor(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) {
    return 'text-gray-600';
  }
  return value > 0 ? 'text-green-600' : 'text-red-600';
}

/**
 * Get tax type label
 */
export function getTaxType(
  acquisitionDate: string | Date,
  sellDate?: string | Date
): 'STCG' | 'LTCG' {
  const acqDate = new Date(acquisitionDate);
  const endDate = sellDate ? new Date(sellDate) : new Date();
  const diffMs = endDate.getTime() - acqDate.getTime();
  const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));

  return diffDays >= 365 ? 'LTCG' : 'STCG';
}

/**
 * Get regime color class
 */
export function getRegimeColor(regime: string): string {
  const colors: Record<string, string> = {
    bull: 'text-green-600 bg-green-100',
    bear: 'text-red-600 bg-red-100',
    sideways: 'text-yellow-600 bg-yellow-100',
    high_volatility: 'text-orange-600 bg-orange-100',
    low_volatility: 'text-blue-600 bg-blue-100',
  };
  return colors[regime] || 'text-gray-600 bg-gray-100';
}

/**
 * Get regime label
 */
export function getRegimeLabel(regime: string): string {
  const labels: Record<string, string> = {
    bull: 'Bull Market',
    bear: 'Bear Market',
    sideways: 'Sideways',
    high_volatility: 'High Volatility',
    low_volatility: 'Low Volatility',
  };
  return labels[regime] || regime;
}

/**
 * Debounce function
 */
export function debounce<T extends (...args: any[]) => any>(
  func: T,
  wait: number
): (...args: Parameters<T>) => void {
  let timeoutId: ReturnType<typeof setTimeout>;

  return (...args: Parameters<T>) => {
    clearTimeout(timeoutId);
    timeoutId = setTimeout(() => func(...args), wait);
  };
}

/**
 * Sleep for specified milliseconds
 */
export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}
