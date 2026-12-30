import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { format, parseISO } from 'date-fns';
import { enUS, uz as uzLocale } from 'date-fns/locale';

export type UiLang = 'en' | 'uz';

const TASHKENT_TIME_ZONE = 'Asia/Tashkent';
const DATE_ONLY_RE = /^\d{4}-\d{2}-\d{2}$/;

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function localeFor(lang: UiLang = 'uz'): string {
  return lang === 'en' ? 'en-US' : 'uz-UZ';
}

function dateLocale(lang: UiLang) {
  return lang === 'en' ? enUS : uzLocale;
}

function capitalize(value: string): string {
  return value ? value.charAt(0).toUpperCase() + value.slice(1) : value;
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
export function formatDate(date: string | Date, lang: UiLang = 'uz', fmt?: string) {
  const pattern = fmt ?? (lang === 'en' ? 'MMM d, yyyy' : 'd MMM yyyy');
  const options = { locale: dateLocale(lang) };
  if (typeof date === 'string' && DATE_ONLY_RE.test(date)) {
    return format(parseISO(date), pattern, options);
  }
  return format(toTashkentDate(date), pattern, options);
}

export function formatDateTime(date: string | Date, lang: UiLang = 'uz') {
  const pattern = lang === 'en' ? 'MMM d, yyyy hh:mm a' : 'd MMM yyyy HH:mm';
  const options = { locale: dateLocale(lang) };
  if (typeof date === 'string' && DATE_ONLY_RE.test(date)) {
    return format(parseISO(date), pattern, options);
  }
  return format(toTashkentDate(date), pattern, options);
}

export function formatNumber(value: number | string | null | undefined, lang: UiLang = 'uz') {
  const n = Number(value || 0);
  return (Number.isFinite(n) ? n : 0).toLocaleString(localeFor(lang));
}

export function formatMoney(value: number | string | null | undefined, lang: UiLang = 'uz') {
  const amount = formatNumber(Math.round(Number(value || 0)), lang);
  return lang === 'en' ? `${amount} UZS` : `${amount} so'm`;
}

/** Long or short month name for a `YYYY-MM` key. */
export function formatMonthKey(
  key: string,
  lang: UiLang = 'uz',
  style: 'long' | 'short' = 'long',
) {
  const [y, m] = key.split('-').map(Number);
  if (!y || !m) return key;
  // Use date-fns locales instead of Intl: some Chromium builds ship broken
  // `uz` month data (rendering "M12" instead of "Dekabr").
  const pattern = style === 'long' ? 'LLLL yyyy' : 'MMM yyyy';
  return capitalize(format(new Date(y, m - 1, 1), pattern, { locale: dateLocale(lang) }));
}

/** Long or short month name for a year + zero-based month index. */
export function formatMonthYear(
  year: number,
  monthIndex: number,
  lang: UiLang = 'uz',
  style: 'long' | 'short' = 'long',
) {
  const pattern = style === 'long' ? 'LLLL yyyy' : 'MMM yy';
  return capitalize(format(new Date(year, monthIndex, 1), pattern, { locale: dateLocale(lang) }));
}

/** Format a local calendar Date (no timezone conversion) in the active language. */
export function formatCalendarDate(date: Date, lang: UiLang, pattern?: string) {
  const p = pattern ?? (lang === 'en' ? 'MMMM d' : 'd MMMM');
  return capitalize(format(date, p, { locale: dateLocale(lang) }));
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

export function formatTashkentDate(
  utcIso: string,
  opts?: Intl.DateTimeFormatOptions,
  lang: UiLang = 'uz',
): string {
  if (!utcIso) return '-';
  if (!opts) return formatDate(utcIso, lang);

  const date = toTashkentDate(utcIso);
  const locale = dateLocale(lang);
  const monthName = opts.month === 'long' ? 'MMMM' : opts.month === 'short' ? 'MMM' : null;
  const hasHour = opts.hour != null || opts.minute != null;

  let datePattern = '';
  if (opts.month === '2-digit' && opts.day != null) {
    datePattern = opts.year != null ? 'yyyy-MM-dd' : lang === 'en' ? 'MM/dd' : 'dd.MM';
  } else if (monthName && opts.day != null) {
    datePattern = lang === 'en'
      ? `${monthName} d${opts.year != null ? ', yyyy' : ''}`
      : `d ${monthName}${opts.year != null ? ' yyyy' : ''}`;
  } else if (monthName) {
    datePattern = opts.year != null ? `${monthName} yyyy` : monthName;
  } else if (opts.day != null) {
    datePattern = 'd';
  } else if (opts.year != null) {
    datePattern = 'yyyy';
  }

  const timePattern = hasHour ? (lang === 'en' ? 'hh:mm a' : 'HH:mm') : '';
  let pattern = datePattern;
  if (datePattern && timePattern) {
    pattern = lang === 'en' ? `${datePattern}, ${timePattern}` : `${datePattern} ${timePattern}`;
  } else if (timePattern) {
    pattern = timePattern;
  }
  if (!pattern) return formatDate(utcIso, lang);
  return format(date, pattern, { locale });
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
