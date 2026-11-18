import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { format, parseISO } from 'date-fns';

const TASHKENT_TIME_ZONE = 'Asia/Tashkent';
const DATE_ONLY_RE = /^\d{4}-\d{2}-\d{2}$/;

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Wall-clock Date in Tashkent, safe to pass to date-fns `format`. */
export function toTashkentDate(value: string | Date): Date {
  const date = value instanceof Date ? value : new Date(value);
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: TASHKENT_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).formatToParts(date);

  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value || 0);
  return new Date(
    get('year'),
    get('month') - 1,
    get('day'),
    get('hour'),
    get('minute'),
    get('second'),
  );
}

/**
 * Format a date or timestamp for display.
 * Date-only values (`YYYY-MM-DD`) are calendar dates and must not be shifted
 * through a timezone. API timestamps are UTC and are shown in Tashkent time.
 */
export function formatDate(date: string | Date, fmt = 'MMM d, yyyy') {
  if (typeof date === 'string' && DATE_ONLY_RE.test(date)) {
    return format(parseISO(date), fmt);
  }
  return format(toTashkentDate(date), fmt);
}

export function formatDateTime(date: string | Date) {
  if (typeof date === 'string' && DATE_ONLY_RE.test(date)) {
    return format(parseISO(date), 'MMM d, yyyy');
  }
  return format(toTashkentDate(date), 'MMM d, yyyy HH:mm');
}

/** Today's calendar date in Tashkent as YYYY-MM-DD (for <input type="date">). */
export function todayTashkent(): string {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: TASHKENT_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).formatToParts(new Date());
  const get = (type: string) => parts.find((p) => p.type === type)?.value || '';
  return `${get('year')}-${get('month')}-${get('day')}`;
}

export function getStatusColor(status: string) {
  switch (status) {
    case 'ACTIVE': return 'text-green-400 bg-green-400/10';
    case 'FROZEN': return 'text-blue-400 bg-blue-400/10';
    case 'EXPIRED': return 'text-red-400 bg-red-400/10';
    case 'BLOCKED': return 'text-orange-400 bg-orange-400/10';
    default: return 'text-gray-400 bg-gray-400/10';
  }
}

export function getEventTypeColor(eventType: string) {
  switch (eventType) {
    case 'FACE_VERIFIED': return 'text-green-400 bg-green-400/10';
    case 'MANUAL_BUTTON': return 'text-amber-400 bg-amber-400/10';
    case 'DENIED_EXPIRED': return 'text-red-400 bg-red-400/10';
    case 'DENIED_UNKNOWN': return 'text-orange-400 bg-orange-400/10';
    default: return 'text-gray-400 bg-gray-400/10';
  }
}

export function formatTashkentDate(utcIso: string, opts?: Intl.DateTimeFormatOptions): string {
  return new Date(utcIso).toLocaleString('uz-UZ', {
    timeZone: TASHKENT_TIME_ZONE,
    ...opts,
  });
}

export function tashkentDayKey(value: string | Date): string {
  return new Intl.DateTimeFormat('en-CA', {
    timeZone: TASHKENT_TIME_ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date(value));
}

export function isTodayTashkent(utcIso: string): boolean {
  return tashkentDayKey(utcIso) === tashkentDayKey(new Date());
}
