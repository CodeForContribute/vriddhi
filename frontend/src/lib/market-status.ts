/**
 * Utility functions for Indian stock market status
 * NSE/BSE trading hours: 9:15 AM - 3:30 PM IST, Monday-Friday
 */

// Indian public holidays (2024-2025) - markets are closed
const MARKET_HOLIDAYS_2024 = [
  '2024-01-26', // Republic Day
  '2024-03-08', // Maha Shivaratri
  '2024-03-25', // Holi
  '2024-03-29', // Good Friday
  '2024-04-11', // Id-Ul-Fitr
  '2024-04-14', // Dr. Ambedkar Jayanti
  '2024-04-17', // Ram Navami
  '2024-04-21', // Mahavir Jayanti
  '2024-05-01', // Maharashtra Day
  '2024-05-23', // Buddha Purnima
  '2024-06-17', // Eid ul-Adha
  '2024-07-17', // Muharram
  '2024-08-15', // Independence Day
  '2024-10-02', // Gandhi Jayanti
  '2024-11-01', // Diwali Laxmi Pujan
  '2024-11-15', // Guru Nanak Jayanti
  '2024-12-25', // Christmas
];

const MARKET_HOLIDAYS_2025 = [
  '2025-01-26', // Republic Day
  '2025-02-26', // Maha Shivaratri
  '2025-03-14', // Holi
  '2025-03-31', // Id-Ul-Fitr
  '2025-04-10', // Ram Navami
  '2025-04-14', // Dr. Ambedkar Jayanti
  '2025-04-18', // Good Friday
  '2025-05-01', // Maharashtra Day
  '2025-06-07', // Eid ul-Adha
  '2025-08-15', // Independence Day
  '2025-08-27', // Janmashtami
  '2025-10-02', // Gandhi Jayanti
  '2025-10-21', // Diwali Laxmi Pujan
  '2025-11-05', // Guru Nanak Jayanti
  '2025-12-25', // Christmas
];

const ALL_HOLIDAYS = [...MARKET_HOLIDAYS_2024, ...MARKET_HOLIDAYS_2025];

export interface MarketStatus {
  isOpen: boolean;
  status: 'open' | 'closed' | 'pre-market' | 'post-market';
  message: string;
  nextEvent: string;
}

/**
 * Get current time in IST
 */
function getISTTime(): Date {
  const now = new Date();
  // Convert to IST (UTC+5:30)
  const istOffset = 5.5 * 60 * 60 * 1000;
  const utc = now.getTime() + (now.getTimezoneOffset() * 60 * 1000);
  return new Date(utc + istOffset);
}

/**
 * Format date as YYYY-MM-DD for holiday comparison
 */
function formatDateKey(date: Date): string {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
}

/**
 * Check if a given date is a market holiday
 */
function isHoliday(date: Date): boolean {
  const dateKey = formatDateKey(date);
  return ALL_HOLIDAYS.includes(dateKey);
}

/**
 * Check if a given date is a weekend (Saturday or Sunday)
 */
function isWeekend(date: Date): boolean {
  const day = date.getDay();
  return day === 0 || day === 6; // Sunday = 0, Saturday = 6
}

/**
 * Get the current Indian stock market status
 */
export function getMarketStatus(): MarketStatus {
  const istNow = getISTTime();
  const hours = istNow.getHours();
  const minutes = istNow.getMinutes();
  const timeInMinutes = hours * 60 + minutes;

  // Market timings in minutes from midnight
  const preMarketStart = 9 * 60; // 9:00 AM
  const marketOpen = 9 * 60 + 15; // 9:15 AM
  const marketClose = 15 * 60 + 30; // 3:30 PM
  const postMarketEnd = 16 * 60; // 4:00 PM

  // Check if it's a weekend
  if (isWeekend(istNow)) {
    return {
      isOpen: false,
      status: 'closed',
      message: 'Market closed for the weekend',
      nextEvent: 'Opens Monday 9:15 AM IST',
    };
  }

  // Check if it's a holiday
  if (isHoliday(istNow)) {
    return {
      isOpen: false,
      status: 'closed',
      message: 'Market closed for holiday',
      nextEvent: 'Check NSE calendar for next trading day',
    };
  }

  // Pre-market session (9:00 AM - 9:15 AM)
  if (timeInMinutes >= preMarketStart && timeInMinutes < marketOpen) {
    return {
      isOpen: false,
      status: 'pre-market',
      message: 'Pre-market session',
      nextEvent: `Opens at 9:15 AM IST`,
    };
  }

  // Regular trading hours (9:15 AM - 3:30 PM)
  if (timeInMinutes >= marketOpen && timeInMinutes < marketClose) {
    const closeHour = 15;
    const closeMinute = 30;
    const hoursRemaining = closeHour - hours;
    const minutesRemaining = closeMinute - minutes;

    return {
      isOpen: true,
      status: 'open',
      message: 'Market is open',
      nextEvent: `Closes at 3:30 PM IST`,
    };
  }

  // Post-market session (3:30 PM - 4:00 PM)
  if (timeInMinutes >= marketClose && timeInMinutes < postMarketEnd) {
    return {
      isOpen: false,
      status: 'post-market',
      message: 'Post-market session',
      nextEvent: 'Opens tomorrow 9:15 AM IST',
    };
  }

  // Before market hours
  if (timeInMinutes < preMarketStart) {
    return {
      isOpen: false,
      status: 'closed',
      message: 'Market closed',
      nextEvent: 'Opens today at 9:15 AM IST',
    };
  }

  // After market hours
  return {
    isOpen: false,
    status: 'closed',
    message: 'Market closed for the day',
    nextEvent: 'Opens tomorrow 9:15 AM IST',
  };
}

/**
 * Get formatted IST time string
 */
export function getISTTimeString(): string {
  const istNow = getISTTime();
  return istNow.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
    timeZone: 'Asia/Kolkata',
  }) + ' IST';
}
