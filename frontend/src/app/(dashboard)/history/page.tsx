'use client';
import { useCallback, useEffect, useMemo, useState } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { useLanguage, paymentKey, localizeApiError, type DictionaryKey } from '@/lib/i18n';
import {
  formatMoney, formatNumber, formatMonthKey, formatDate, formatTashkentDate,
} from '@/lib/utils';
import {
  BookOpen, CalendarDays, Loader2, RefreshCw, Search, Wallet, Users,
  UserCheck, Snowflake, Receipt, TrendingUp, Phone, UserPlus, Clock,
  Banknote, CreditCard, Smartphone, AlertCircle,
} from 'lucide-react';

/* ─── API types ─────────────────────────────────────────── */
interface HistoryMonth {
  month: string;
  revenue: number;
  payments_count: number;
  new_members: number;
  active_subscriptions: number;
  expiring_subscriptions: number;
}

interface HistoryPayment {
  id: string;
  receipt_no: string;
  member_id: string;
  member_name: string;
  member_phone: string;
  tariff_id: string;
  tariff_name: string;
  paid_amount: number;
  discount_percent: number;
  payment_method: string;
  payment_method_label: string;
  start_date: string;
  end_date: string;
  created_at: string;
  is_current: boolean;
  admin_name: string;
}

interface HistoryNewMember {
  id: string;
  full_name: string;
  phone: string;
  status: string;
  created_at: string;
  tariff_name: string | null;
}

interface HistoryBreakdown {
  name?: string;
  method?: string;
  label?: string;
  count: number;
  revenue: number;
}

interface HistoryResponse {
  start_month: string;
  current_month: string;
  selected_month: string;
  summary: {
    total_members: number;
    active_members_now: number;
    frozen_members_now: number;
    expired_members_now: number;
    blocked_members_now: number;
    total_revenue: number;
    total_payments: number;
  };
  months: HistoryMonth[];
  selected: Omit<HistoryMonth, 'new_members'> & {
    payments: HistoryPayment[];
    new_members: HistoryNewMember[];
    by_tariff: HistoryBreakdown[];
    by_payment_method: HistoryBreakdown[];
  };
}

/* ─── Helpers ───────────────────────────────────────────── */
function formatDay(iso: string, lang: 'en' | 'uz') {
  if (!iso) return '—';
  return formatTashkentDate(iso, { day: 'numeric', month: 'short', year: 'numeric' }, lang);
}

function formatDateTimeShort(iso: string, lang: 'en' | 'uz') {
  if (!iso) return '—';
  return formatTashkentDate(iso, {
    day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit',
  }, lang);
}

function formatTimeOnly(iso: string, lang: 'en' | 'uz') {
  if (!iso) return '—';
  return formatTashkentDate(iso, { hour: '2-digit', minute: '2-digit' }, lang);
}

function formatDateOnly(value: string, lang: 'en' | 'uz') {
  if (!value) return '-';
  return formatDate(value, lang);
}

function getInitials(name: string) {
  const parts = (name || '').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return '?';
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

const STATUS_STYLES: Record<string, { labelKey: DictionaryKey; cls: string }> = {
  ACTIVE: { labelKey: 'general.active', cls: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20' },
  FROZEN: { labelKey: 'general.frozen', cls: 'bg-sky-500/10 text-sky-700 dark:text-sky-400 border-sky-500/20' },
  EXPIRED: { labelKey: 'general.expired', cls: 'bg-red-500/10 text-red-700 dark:text-red-400 border-red-500/20' },
  BLOCKED: { labelKey: 'general.blocked', cls: 'bg-orange-500/10 text-orange-700 dark:text-orange-400 border-orange-500/20' },
};

const PAYMENT_STYLES: Record<string, { cls: string; icon: React.ReactNode }> = {
  CASH: { cls: 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20', icon: <Banknote size={13} /> },
  CARD: { cls: 'bg-blue-500/10 text-blue-700 dark:text-blue-400 border-blue-500/20', icon: <CreditCard size={13} /> },
  CLICK: { cls: 'bg-sky-500/10 text-sky-700 dark:text-sky-400 border-sky-500/20', icon: <Smartphone size={13} /> },
  PAYME: { cls: 'bg-teal-500/10 text-teal-700 dark:text-teal-400 border-teal-500/20', icon: <Smartphone size={13} /> },
  OTHER: { cls: 'bg-purple-500/10 text-purple-700 dark:text-purple-400 border-purple-500/20', icon: <Receipt size={13} /> },
};

export default function HistoryPage() {
  const { t, lang } = useLanguage();
  const [data, setData] = useState<HistoryResponse | null>(null);
  const [selectedMonth, setSelectedMonth] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [methodFilter, setMethodFilter] = useState('ALL');
  const [visibleCount, setVisibleCount] = useState(30);

  const loadHistory = useCallback(async (month: string | null, soft = false) => {
    if (soft) setRefreshing(true);
    else setLoading(true);
    setError('');
    try {
      const url = month ? `/history?month=${encodeURIComponent(month)}` : '/history';
      const res = await api.get<HistoryResponse>(url);
      setData(res.data);
      setSelectedMonth(res.data.selected_month);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } }; message?: string };
      setError(localizeApiError(e.response?.data?.detail, lang, t('history.loadError')));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [t]);

  useEffect(() => {
    loadHistory(null);
  }, [loadHistory]);

  const selectMonth = (month: string) => {
    if (month === selectedMonth && data) return;
    setSearch('');
    setMethodFilter('ALL');
    setVisibleCount(30);
    loadHistory(month, true);
  };

  const filteredPayments = useMemo(() => {
    if (!data) return [];
    const q = search.trim().toLowerCase();
    return data.selected.payments.filter((p) => {
      if (methodFilter !== 'ALL' && p.payment_method !== methodFilter) return false;
      if (!q) return true;
      return [
        p.member_name,
        p.member_phone,
        p.receipt_no,
        p.tariff_name,
        p.admin_name,
        p.payment_method_label,
        t(paymentKey(p.payment_method)),
      ].some((v) => (v || '').toLowerCase().includes(q));
    });
  }, [data, search, methodFilter, t]);

  useEffect(() => {
    setVisibleCount(30);
  }, [search, methodFilter, selectedMonth]);

  if (loading && !data) {
    return (
      <div className="space-y-6 max-w-7xl mx-auto pb-12">
        <div className="flex items-center gap-1 p-1 bg-muted rounded-xl w-fit">
          <span className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-card text-foreground shadow-sm">
            <CalendarDays size={15} /> {t('history.tabMonthly')}
          </span>
          <Link href="/history/journal" className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">
            <BookOpen size={15} /> {t('history.tabJournal')}
          </Link>
        </div>
        <div className="py-28 flex flex-col items-center gap-3 text-muted-foreground">
          <Loader2 size={32} className="animate-spin text-primary" />
          <p className="text-sm">{t('history.loading')}</p>
        </div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="space-y-6 max-w-7xl mx-auto pb-12">
        <div className="bg-destructive/10 border border-destructive/20 rounded-xl p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-destructive text-sm font-medium">
            <AlertCircle size={18} /> {error || t('history.notFound')}
          </div>
          <button
            onClick={() => loadHistory(selectedMonth)}
            className="px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors w-fit"
          >
            {t('general.retry')}
          </button>
        </div>
      </div>
    );
  }

  const { summary, months, selected } = data;
  const maxMonthRevenue = Math.max(...months.map((m) => Number(m.revenue || 0)), 1);
  const selectedRevenue = Number(selected.revenue || 0);
  const avgCheck = selected.payments_count > 0 ? selectedRevenue / selected.payments_count : 0;
  const shownPayments = filteredPayments.slice(0, visibleCount);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12 animate-in fade-in duration-300">
      {/* TABS */}
      <div className="flex items-center gap-1 p-1 bg-muted rounded-xl w-fit">
        <span className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium bg-card text-foreground shadow-sm">
          <CalendarDays size={15} /> {t('history.tabMonthly')}
        </span>
        <Link href="/history/journal" className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-foreground transition-colors">
          <BookOpen size={15} /> {t('history.tabJournal')}
        </Link>
      </div>

      {/* HEADER */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground">{t('history.title')}</h1>
          <p className="text-muted-foreground text-sm mt-1">
            {t('history.subtitle')}
          </p>
        </div>
        <button
          onClick={() => loadHistory(selectedMonth, true)}
          disabled={refreshing}
          className="flex items-center justify-center gap-2 px-4 py-2 rounded-lg bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 transition-colors disabled:opacity-60 w-fit"
        >
          <RefreshCw size={16} className={refreshing ? 'animate-spin' : ''} /> {t('general.refresh')}
        </button>
      </div>

      {error && (
        <div className="bg-destructive/10 border border-destructive/20 rounded-xl px-4 py-3 text-sm text-destructive flex items-center gap-2">
          <AlertCircle size={16} /> {error}
        </div>
      )}

      {/* SUMMARY CARDS */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
        <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs sm:text-sm text-muted-foreground">{t('history.totalMembers')}</p>
            <span className="w-8 h-8 rounded-lg bg-primary/10 text-primary flex items-center justify-center shrink-0">
              <Users size={17} />
            </span>
          </div>
          <p className="text-2xl sm:text-3xl font-bold mt-2">{formatNumber(summary.total_members, lang)}</p>
          <p className="text-xs text-muted-foreground mt-1">
            {t('history.totalMembersSub', {
              expired: formatNumber(summary.expired_members_now, lang),
              blocked: formatNumber(summary.blocked_members_now, lang),
            })}
          </p>
        </div>
        <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs sm:text-sm text-muted-foreground">{t('history.activeNow')}</p>
            <span className="w-8 h-8 rounded-lg bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 flex items-center justify-center shrink-0">
              <UserCheck size={17} />
            </span>
          </div>
          <p className="text-2xl sm:text-3xl font-bold mt-2 text-emerald-600 dark:text-emerald-400">{formatNumber(summary.active_members_now, lang)}</p>
          <p className="text-xs text-muted-foreground mt-1">{t('history.activeNowSub')}</p>
        </div>
        <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs sm:text-sm text-muted-foreground">{t('history.frozenNow')}</p>
            <span className="w-8 h-8 rounded-lg bg-sky-500/10 text-sky-600 dark:text-sky-400 flex items-center justify-center shrink-0">
              <Snowflake size={17} />
            </span>
          </div>
          <p className="text-2xl sm:text-3xl font-bold mt-2 text-sky-600 dark:text-sky-400">{formatNumber(summary.frozen_members_now, lang)}</p>
          <p className="text-xs text-muted-foreground mt-1">{t('history.frozenNowSub')}</p>
        </div>
        <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
          <div className="flex items-center justify-between gap-2">
            <p className="text-xs sm:text-sm text-muted-foreground">{t('history.totalRevenue')}</p>
            <span className="w-8 h-8 rounded-lg bg-amber-500/10 text-amber-600 dark:text-amber-400 flex items-center justify-center shrink-0">
              <Wallet size={17} />
            </span>
          </div>
          <p className="text-lg sm:text-2xl font-bold mt-2">{formatMoney(summary.total_revenue, lang)}</p>
          <p className="text-xs text-muted-foreground mt-1">
            {t('history.totalRevenueSub', {
              payments: formatNumber(summary.total_payments, lang),
              months: formatNumber(months.length, lang),
            })}
          </p>
        </div>
      </div>

      {/* MONTHLY REVENUE SELECTOR */}
      <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 mb-4">
          <h2 className="font-semibold flex items-center gap-2">
            <TrendingUp size={17} className="text-primary" /> {t('history.monthlyRevenue')}
          </h2>
          <span className="text-xs text-muted-foreground">
            {t('history.monthlyRevenueSub')}
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {months.map((m) => {
            const active = m.month === selected.month;
            const pct = Math.max(4, Math.min(100, Math.round((Number(m.revenue || 0) / maxMonthRevenue) * 100)));
            return (
              <button
                key={m.month}
                type="button"
                onClick={() => selectMonth(m.month)}
                className={`text-left rounded-xl border p-4 transition-all ${
                  active
                    ? 'border-primary bg-primary/5 ring-1 ring-primary/30'
                    : 'border-border bg-background hover:bg-muted/40'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-sm font-semibold ${active ? 'text-primary' : 'text-foreground'}`}>
                    {formatMonthKey(m.month, lang)}
                  </span>
                  {active && (
                    <span className="text-[10px] uppercase tracking-wide px-2 py-0.5 rounded-full bg-primary text-primary-foreground font-semibold">
                      {t('history.selected')}
                    </span>
                  )}
                </div>
                <p className="mt-2 text-lg font-bold">{formatMoney(m.revenue, lang)}</p>
                <div className="mt-2 h-1.5 rounded-full bg-muted overflow-hidden">
                  <div className="h-full rounded-full bg-primary transition-all" style={{ width: `${pct}%` }} />
                </div>
                <div className="mt-2.5 flex flex-wrap gap-x-3 gap-y-1 text-xs text-muted-foreground">
                  <span>{t('history.paymentsCount', { count: m.payments_count })}</span>
                  <span>{t('history.newMembersCount', { count: m.new_members })}</span>
                  <span>{t('history.subsCount', { count: m.active_subscriptions })}</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* SELECTED MONTH */}
      <div className="space-y-4">
        <div>
          <h2 className="text-lg font-bold tracking-tight">{formatMonthKey(selected.month, lang)}</h2>
          <p className="text-sm text-muted-foreground">{t('history.selectedSub')}</p>
        </div>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 sm:gap-4">
          <div className="bg-card border border-border rounded-2xl p-4">
            <p className="text-xs text-muted-foreground">{t('history.monthRevenue')}</p>
            <p className="text-lg sm:text-xl font-bold mt-1">{formatMoney(selected.revenue, lang)}</p>
          </div>
          <div className="bg-card border border-border rounded-2xl p-4">
            <p className="text-xs text-muted-foreground">{t('history.payments')}</p>
            <p className="text-lg sm:text-xl font-bold mt-1">{t('general.count', { count: formatNumber(selected.payments_count, lang) })}</p>
          </div>
          <div className="bg-card border border-border rounded-2xl p-4">
            <p className="text-xs text-muted-foreground">{t('history.newMembers')}</p>
            <p className="text-lg sm:text-xl font-bold mt-1 text-emerald-600 dark:text-emerald-400">+{formatNumber(selected.new_members.length, lang)}</p>
          </div>
          <div className="bg-card border border-border rounded-2xl p-4">
            <p className="text-xs text-muted-foreground">{t('history.avgCheck')}</p>
            <p className="text-lg sm:text-xl font-bold mt-1">{formatMoney(avgCheck, lang)}</p>
          </div>
        </div>
      </div>

      {/* BREAKDOWNS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
          <h3 className="font-semibold text-sm mb-4 flex items-center gap-2">
            <Receipt size={16} className="text-primary" /> {t('history.byTariff')}
          </h3>
          {selected.by_tariff.length === 0 ? (
            <p className="text-sm text-muted-foreground py-4">{t('history.noPaymentsMonth')}</p>
          ) : (
            <div className="space-y-3">
              {selected.by_tariff.map((tr) => {
                const pct = selectedRevenue > 0 ? Math.round((Number(tr.revenue || 0) / selectedRevenue) * 100) : 0;
                return (
                  <div key={tr.name}>
                    <div className="flex items-center justify-between gap-2 text-sm">
                      <span className="font-medium">{tr.name}</span>
                      <span className="text-muted-foreground text-xs">{t('general.count', { count: formatNumber(tr.count, lang) })} · {formatMoney(tr.revenue, lang)}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 rounded-full bg-muted overflow-hidden">
                      <div className="h-full rounded-full bg-primary" style={{ width: `${Math.max(2, pct)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
        <div className="bg-card border border-border rounded-2xl p-4 sm:p-5">
          <h3 className="font-semibold text-sm mb-4 flex items-center gap-2">
            <Wallet size={16} className="text-primary" /> {t('history.byPaymentMethod')}
          </h3>
          {selected.by_payment_method.length === 0 ? (
            <p className="text-sm text-muted-foreground py-4">{t('history.noPaymentsMonth')}</p>
          ) : (
            <div className="space-y-3">
              {selected.by_payment_method.map((pm) => {
                const pct = selectedRevenue > 0 ? Math.round((Number(pm.revenue || 0) / selectedRevenue) * 100) : 0;
                const style = PAYMENT_STYLES[pm.method || 'OTHER'] || PAYMENT_STYLES.OTHER;
                return (
                  <div key={pm.method}>
                    <div className="flex items-center justify-between gap-2 text-sm">
                      <span className={`inline-flex items-center gap-1.5 font-medium`}>
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-xs ${style.cls}`}>
                          {style.icon} {t(paymentKey(pm.method))}
                        </span>
                      </span>
                      <span className="text-muted-foreground text-xs">{t('general.count', { count: formatNumber(pm.count, lang) })} · {formatMoney(pm.revenue, lang)}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 rounded-full bg-muted overflow-hidden">
                      <div className="h-full rounded-full bg-primary" style={{ width: `${Math.max(2, pct)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* PAYMENTS */}
      <div className="bg-card border border-border rounded-2xl overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-border flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Receipt size={18} className="text-primary" />
            <h2 className="font-semibold">{t('history.monthPayments', { month: formatMonthKey(selected.month, lang) })}</h2>
            <span className="text-xs px-2 py-0.5 rounded-full bg-muted text-muted-foreground font-medium">
              {t('general.count', { count: formatNumber(filteredPayments.length, lang) })}
            </span>
          </div>
          <div className="flex flex-col sm:flex-row gap-2">
            <select
              value={methodFilter}
              onChange={(e) => setMethodFilter(e.target.value)}
              className="bg-background border border-border rounded-lg px-3 py-2 text-sm outline-none focus:border-primary transition-colors"
              aria-label={t('history.filterMethod')}
            >
              <option value="ALL">{t('history.allMethods')}</option>
              <option value="CASH">{t('payment.cash')}</option>
              <option value="CARD">{t('payment.card')}</option>
              <option value="CLICK">{t('payment.click')}</option>
              <option value="PAYME">{t('payment.payme')}</option>
              <option value="OTHER">{t('payment.other')}</option>
            </select>
            <div className="flex items-center gap-2 bg-background border border-border rounded-lg px-3 py-2 focus-within:border-primary transition-colors sm:w-64">
              <Search size={15} className="text-muted-foreground shrink-0" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder={t('history.searchPlaceholder')}
                className="bg-transparent outline-none w-full text-sm"
              />
            </div>
          </div>
        </div>

        {filteredPayments.length === 0 ? (
          <div className="py-16 flex flex-col items-center gap-2 text-muted-foreground">
            <Search size={36} className="opacity-20" />
            <p className="font-medium text-foreground">{t('history.noPaymentsFound')}</p>
            <p className="text-sm">{t('history.noPaymentsFoundSub')}</p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left min-w-[860px]">
                <thead className="text-xs text-muted-foreground bg-muted/50 uppercase border-b border-border">
                  <tr>
                    <th className="px-4 py-3 font-medium">{t('history.col.date')}</th>
                    <th className="px-4 py-3 font-medium">{t('history.col.member')}</th>
                    <th className="px-4 py-3 font-medium">{t('history.col.tariff')}</th>
                    <th className="px-4 py-3 font-medium text-right">{t('history.col.amount')}</th>
                    <th className="px-4 py-3 font-medium">{t('history.col.method')}</th>
                    <th className="px-4 py-3 font-medium">{t('history.col.period')}</th>
                    <th className="px-4 py-3 font-medium">{t('history.col.status')}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {shownPayments.map((p) => {
                    const pmStyle = PAYMENT_STYLES[p.payment_method] || PAYMENT_STYLES.OTHER;
                    return (
                      <tr key={p.id} className="hover:bg-muted/30 transition-colors">
                        <td className="px-4 py-3 whitespace-nowrap">
                          <div className="font-medium">{formatDay(p.created_at, lang)}</div>
                          <div className="text-xs text-muted-foreground">{formatTimeOnly(p.created_at, lang)} · {p.receipt_no}</div>
                        </td>
                        <td className="px-4 py-3">
                          <Link href={`/members/detail?id=${p.member_id}`} className="font-medium hover:text-primary transition-colors">
                            {p.member_name}
                          </Link>
                          <div className="text-xs text-muted-foreground flex items-center gap-1">
                            <Phone size={11} /> {p.member_phone}
                          </div>
                        </td>
                        <td className="px-4 py-3">
                          <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-muted text-xs font-medium whitespace-nowrap">
                            {p.tariff_name}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-right whitespace-nowrap">
                          <div className="font-semibold">{formatMoney(p.paid_amount, lang)}</div>
                          {Number(p.discount_percent) > 0 && (
                            <div className="text-xs text-amber-600 dark:text-amber-400">
                              {t('history.discount', { percent: Number(p.discount_percent) })}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md border text-xs font-medium ${pmStyle.cls}`}>
                            {pmStyle.icon} {t(paymentKey(p.payment_method))}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-xs text-muted-foreground whitespace-nowrap">
                          {formatDateOnly(p.start_date, lang)} — {formatDateOnly(p.end_date, lang)}
                        </td>
                        <td className="px-4 py-3 whitespace-nowrap">
                          <span className={`inline-flex items-center px-2 py-0.5 rounded-full border text-xs font-medium ${
                            p.is_current
                              ? 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-400 border-emerald-500/20'
                              : 'bg-muted text-muted-foreground border-border'
                          }`}>
                            {p.is_current ? t('history.statusCurrent') : t('history.statusExpired')}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            {visibleCount < filteredPayments.length && (
              <div className="p-4 border-t border-border flex justify-center">
                <button
                  onClick={() => setVisibleCount((v) => v + 30)}
                  className="px-6 py-2 bg-muted hover:bg-muted/80 text-foreground rounded-lg text-sm font-medium transition-colors"
                >
                  {t('history.showMore', { count: filteredPayments.length - visibleCount })}
                </button>
              </div>
            )}
          </>
        )}
      </div>

      {/* NEW MEMBERS */}
      <div className="bg-card border border-border rounded-2xl overflow-hidden">
        <div className="p-4 sm:p-5 border-b border-border flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <UserPlus size={18} className="text-primary" />
            <h2 className="font-semibold">{t('history.newMembersTitle', { month: formatMonthKey(selected.month, lang) })}</h2>
          </div>
          <span className="text-xs px-2 py-0.5 rounded-full bg-muted text-muted-foreground font-medium">
            {t('general.count', { count: formatNumber(selected.new_members.length, lang) })}
          </span>
        </div>
        {selected.new_members.length === 0 ? (
          <div className="py-12 text-center text-sm text-muted-foreground">
            {t('history.noNewMembers')}
          </div>
        ) : (
          <div className="divide-y divide-border max-h-[520px] overflow-y-auto">
            {selected.new_members.map((m) => {
              const st = STATUS_STYLES[m.status];
              return (
                <Link
                  key={m.id}
                  href={`/members/detail?id=${m.id}`}
                  className="flex items-center gap-3 px-4 sm:px-5 py-3 hover:bg-muted/30 transition-colors"
                >
                  <div className="w-9 h-9 rounded-full bg-primary/10 text-primary flex items-center justify-center text-xs font-bold shrink-0">
                    {getInitials(m.full_name)}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-sm truncate">{m.full_name}</p>
                    <p className="text-xs text-muted-foreground flex items-center gap-1.5 flex-wrap">
                      <span className="inline-flex items-center gap-1"><Phone size={11} /> {m.phone}</span>
                      <span className="inline-flex items-center gap-1"><Clock size={11} /> {formatDateTimeShort(m.created_at, lang)}</span>
                    </p>
                  </div>
                  <div className="flex flex-col items-end gap-1 shrink-0">
                    {m.tariff_name && (
                      <span className="inline-flex items-center px-2 py-0.5 rounded-md bg-muted text-xs font-medium whitespace-nowrap">
                        {m.tariff_name}
                      </span>
                    )}
                    <span className={`inline-flex items-center px-2 py-0.5 rounded-full border text-[11px] font-medium ${st?.cls ?? 'bg-muted text-muted-foreground border-border'}`}>
                      {st ? t(st.labelKey) : m.status}
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>

      <p className="text-center text-xs text-muted-foreground">
        {t('history.footer')}
      </p>
    </div>
  );
}
