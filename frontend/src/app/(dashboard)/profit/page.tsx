'use client';
import React, { useEffect, useState, useMemo, useRef, useCallback } from 'react';
import { api } from '@/lib/api';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts';
import {
  Wallet, TrendingUp, Calendar, BarChart2, Lock, Unlock,
  Search, Trash2, Loader2, User, ArrowUpDown, KeyRound, Check,
  Download, Printer, Receipt, Filter, RefreshCw, Banknote, X,
  ShieldAlert, CheckCircle2, ChevronRight, AlertCircle, FileSpreadsheet,
  Clock, Tag,
} from 'lucide-react';
import { Portal } from '@/components/portal';
import { useWebSocket } from '@/hooks/use-websocket';
import { LiveEvent } from '@/lib/types';
import { todayTashkent } from '@/lib/utils';

/* ─── Interfaces ─────────────────────────────────────────── */
interface Transaction {
  id: string;
  receipt_no: string;
  member_id: string;
  member_name: string;
  member_phone: string;
  tariff_id: string;
  tariff_name: string;
  price: number;
  price_full: number;
  discount_percent: number;
  discount_amount: number;
  payment_method: string;
  start_date: string;
  end_date: string;
  is_active: boolean;
  is_deleted: boolean;
  deleted_at: string | null;
  deleted_by_admin_name: string | null;
  created_by_admin_id: string | null;
  created_by_admin_name: string | null;
  date: string;
  matches_filter?: boolean;
}

interface PaymentMethodStat {
  method: string;
  label: string;
  count: number;
  revenue: number;
  percent: number;
}

interface TariffStat {
  name: string;
  count: number;
  revenue: number;
  percent: number;
}

interface AdminStat {
  admin_name: string;
  count: number;
  revenue: number;
  percent: number;
}

interface ProfitStats {
  summary: {
    total: number;
    today: number;
    yesterday: number;
    week: number;
    month: number;
    period_revenue: number;
    period_count: number;
    cancelled_count: number;
    cancelled_amount: number;
    has_filter: boolean;
  };
  by_payment_method: PaymentMethodStat[];
  by_tariff: TariffStat[];
  by_admin: AdminStat[];
  chart_data: { date: string; revenue: number; count: number }[];
  daily_chart: { date: string; day: string; revenue: number; count: number }[];
  transactions: Transaction[];
}

/* ─── Helpers ────────────────────────────────────────────── */
function formatPrice(n: number) {
  return (n || 0).toLocaleString('uz-UZ') + " so'm";
}

function formatDate(d: string) {
  if (!d) return '—';
  try {
    const dt = new Date(d);
    return dt.toLocaleDateString('uz-UZ', { day: '2-digit', month: 'short', year: 'numeric' });
  } catch {
    return d;
  }
}

function formatDateTime(d: string) {
  if (!d) return '—';
  try {
    const dt = new Date(d);
    return (
      dt.toLocaleDateString('uz-UZ', { day: '2-digit', month: 'short', year: 'numeric' }) +
      ' ' +
      dt.toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' })
    );
  } catch {
    return d;
  }
}

const PM_CONFIG: Record<string, { label: string; icon: string; bg: string; text: string; border: string }> = {
  CASH: { label: 'Naqd pul', icon: '💵', bg: 'bg-emerald-500/10', text: 'text-emerald-700 dark:text-emerald-400', border: 'border-emerald-500/20' },
  CARD: { label: 'Karta', icon: '💳', bg: 'bg-blue-500/10', text: 'text-blue-700 dark:text-blue-400', border: 'border-blue-500/20' },
  CLICK: { label: 'Click', icon: '📱', bg: 'bg-sky-500/10', text: 'text-sky-700 dark:text-sky-400', border: 'border-sky-500/20' },
  PAYME: { label: 'Payme', icon: '📱', bg: 'bg-teal-500/10', text: 'text-teal-700 dark:text-teal-400', border: 'border-teal-500/20' },
  OTHER: { label: 'Boshqa', icon: '📄', bg: 'bg-purple-500/10', text: 'text-purple-700 dark:text-purple-400', border: 'border-purple-500/20' },
};

/* ══════════════════════════════════════════════════════════
   PIN MODAL WITH TOUCH NUMPAD & KEYBOARD SUPPORT
══════════════════════════════════════════════════════════ */
function PinModal({ onSuccess }: { onSuccess: () => void }) {
  const [pin, setPin] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [isShaking, setIsShaking] = useState(false);

  const handleDigit = (digit: string) => {
    if (pin.length < 8) {
      setPin((prev) => prev + digit);
      setError('');
    }
  };

  const handleDelete = () => {
    setPin((prev) => prev.slice(0, -1));
    setError('');
  };

  const handleClear = () => {
    setPin('');
    setError('');
  };

  const submitPin = useCallback(async (pinValue: string) => {
    if (!pinValue) return;
    setLoading(true);
    setError('');
    try {
      await api.post('/auth/verify-profit-pin', { pin: pinValue });
      // Store in sessionStorage so page reload within same tab doesn't lock
      sessionStorage.setItem('gym_profit_unlocked', '1');
      onSuccess();
    } catch {
      setError("Noto'g'ri PIN kod");
      setIsShaking(true);
      setTimeout(() => setIsShaking(false), 500);
      setPin('');
    } finally {
      setLoading(false);
    }
  }, [onSuccess]);

  // Handle physical keyboard
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key >= '0' && e.key <= '9') {
        handleDigit(e.key);
      } else if (e.key === 'Backspace') {
        handleDelete();
      } else if (e.key === 'Enter') {
        if (pin.length > 0) submitPin(pin);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [pin, submitPin]);

  return (
    <div className="min-h-[75vh] flex items-center justify-center p-4">
      <div
        className={`bg-card border border-border rounded-3xl shadow-2xl p-8 w-full max-w-sm text-center space-y-6 transition-transform ${
          isShaking ? 'animate-shake' : ''
        }`}
      >
        <div className="w-16 h-16 bg-primary/10 rounded-2xl flex items-center justify-center mx-auto text-primary">
          <Lock size={32} />
        </div>

        <div>
          <h2 className="text-xl font-bold tracking-tight">Moliyaviy hisobot</h2>
          <p className="text-sm text-muted-foreground mt-1">Kirish uchun PIN kodni tering</p>
        </div>

        {/* PIN Dots Indicator */}
        <div className="flex items-center justify-center gap-3 py-2">
          {[0, 1, 2, 3].map((idx) => {
            const isFilled = pin.length > idx;
            return (
              <div
                key={idx}
                className={`w-4 h-4 rounded-full transition-all duration-200 ${
                  isFilled
                    ? 'bg-primary scale-110 shadow-sm shadow-primary/50'
                    : 'bg-muted border border-border'
                }`}
              />
            );
          })}
        </div>

        {error && (
          <div className="flex items-center justify-center gap-1.5 text-xs text-destructive bg-destructive/10 py-2 px-3 rounded-xl font-medium animate-in fade-in">
            <AlertCircle size={14} />
            {error}
          </div>
        )}

        {/* Numpad */}
        <div className="grid grid-cols-3 gap-2.5 max-w-[240px] mx-auto">
          {['1', '2', '3', '4', '5', '6', '7', '8', '9'].map((num) => (
            <button
              key={num}
              type="button"
              onClick={() => handleDigit(num)}
              disabled={loading}
              className="h-12 rounded-2xl bg-muted/60 hover:bg-accent font-semibold text-lg text-foreground transition-all active:scale-95 disabled:opacity-50"
            >
              {num}
            </button>
          ))}
          <button
            type="button"
            onClick={handleClear}
            disabled={loading || pin.length === 0}
            className="h-12 rounded-2xl bg-muted/30 hover:bg-muted text-xs text-muted-foreground font-medium transition-all active:scale-95 disabled:opacity-30"
          >
            Tozalash
          </button>
          <button
            type="button"
            onClick={() => handleDigit('0')}
            disabled={loading}
            className="h-12 rounded-2xl bg-muted/60 hover:bg-accent font-semibold text-lg text-foreground transition-all active:scale-95 disabled:opacity-50"
          >
            0
          </button>
          <button
            type="button"
            onClick={handleDelete}
            disabled={loading || pin.length === 0}
            className="h-12 rounded-2xl bg-muted/30 hover:bg-muted text-muted-foreground transition-all active:scale-95 flex items-center justify-center disabled:opacity-30"
          >
            ⌫
          </button>
        </div>

        <button
          type="button"
          onClick={() => submitPin(pin)}
          disabled={loading || pin.length === 0}
          className="w-full py-3 bg-primary text-primary-foreground font-semibold rounded-2xl hover:bg-primary/90 transition-all shadow-md shadow-primary/20 disabled:opacity-50 flex items-center justify-center gap-2"
        >
          {loading ? (
            <>
              <Loader2 size={18} className="animate-spin" /> Tekshirilmoqda...
            </>
          ) : (
            <>
              <Unlock size={18} /> Kirish
            </>
          )}
        </button>
      </div>
    </div>
  );
}

/* ══════════════════════════════════════════════════════════
   CHANGE PIN MODAL
══════════════════════════════════════════════════════════ */
function ChangePinModal({ onClose }: { onClose: () => void }) {
  const [newPin, setNewPin] = useState('');
  const [confirm, setConfirm] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [done, setDone] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (newPin !== confirm) {
      setError('PIN kodlar mos kelmadi');
      return;
    }
    if (newPin.length < 3) {
      setError("PIN kamida 3 ta belgidan iborat bo'lishi kerak");
      return;
    }
    setLoading(true);
    setError('');
    try {
      await api.post('/auth/set-profit-pin', { pin: newPin });
      setDone(true);
    } catch (err: unknown) {
      const e2 = err as { response?: { data?: { detail?: string } } };
      setError(e2.response?.data?.detail || 'Xatolik yuz berdi');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Portal>
      <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-card border border-border rounded-3xl shadow-2xl w-full max-w-sm p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <KeyRound size={20} className="text-primary" />
              <h2 className="font-bold text-base">Moliya PIN kodini o&apos;zgartirish</h2>
            </div>
            <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-accent text-muted-foreground">
              <X size={18} />
            </button>
          </div>

          {done ? (
            <div className="text-center py-6 space-y-4">
              <div className="w-14 h-14 bg-emerald-500/10 rounded-full flex items-center justify-center mx-auto text-emerald-600">
                <Check size={28} />
              </div>
              <p className="font-semibold text-foreground">PIN muvaffaqiyatli o&apos;zgartirildi!</p>
              <button onClick={onClose} className="w-full py-2.5 bg-primary text-primary-foreground font-medium rounded-xl">
                Yopish
              </button>
            </div>
          ) : (
            <form onSubmit={submit} className="space-y-4">
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground font-medium">Yangi PIN kod</label>
                <input
                  type="password"
                  inputMode="numeric"
                  value={newPin}
                  onChange={(e) => setNewPin(e.target.value)}
                  placeholder="Yangi PIN"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-background border border-input text-sm outline-none focus:ring-2 focus:ring-primary/50"
                  required
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs text-muted-foreground font-medium">Yangi PIN kodni tasdiqlang</label>
                <input
                  type="password"
                  inputMode="numeric"
                  value={confirm}
                  onChange={(e) => setConfirm(e.target.value)}
                  placeholder="Qaytadan tering"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-background border border-input text-sm outline-none focus:ring-2 focus:ring-primary/50"
                  required
                />
              </div>

              {error && (
                <div className="text-xs text-destructive bg-destructive/10 px-3 py-2 rounded-xl">{error}</div>
              )}

              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={onClose}
                  className="flex-1 py-2.5 rounded-xl border border-border text-sm font-medium hover:bg-accent"
                >
                  Bekor qilish
                </button>
                <button
                  type="submit"
                  disabled={loading}
                  className="flex-1 py-2.5 rounded-xl bg-primary text-primary-foreground text-sm font-medium hover:bg-primary/90 disabled:opacity-60 flex items-center justify-center"
                >
                  {loading ? <Loader2 size={16} className="animate-spin" /> : 'Saqlash'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </Portal>
  );
}

/* ══════════════════════════════════════════════════════════
   PRINTABLE RECEIPT MODAL (KVITANSIYA / CHEK)
══════════════════════════════════════════════════════════ */
function ReceiptModal({ tx, onClose }: { tx: Transaction; onClose: () => void }) {
  const pmInfo = PM_CONFIG[tx.payment_method] || PM_CONFIG.OTHER;

  const handlePrint = () => {
    window.print();
  };

  return (
    <Portal>
      <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
        <div className="bg-card border border-border rounded-3xl shadow-2xl w-full max-w-sm overflow-hidden flex flex-col max-h-[92vh]">
          {/* Top action header */}
          <div className="flex items-center justify-between px-5 py-3.5 border-b border-border bg-muted/40">
            <span className="text-xs font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
              <Receipt size={14} className="text-primary" /> To&apos;lov Kvitansiyasi
            </span>
            <div className="flex items-center gap-1">
              <button
                onClick={handlePrint}
                className="p-1.5 rounded-lg hover:bg-primary/10 text-primary transition-colors"
                title="Chop etish"
              >
                <Printer size={18} />
              </button>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg hover:bg-accent text-muted-foreground transition-colors"
              >
                <X size={18} />
              </button>
            </div>
          </div>

          {/* Printable Receipt Paper */}
          <div id="printable-receipt" className="p-6 overflow-y-auto space-y-4 text-xs font-mono bg-white text-zinc-900 select-all">
            {/* Logo / Header */}
            <div className="text-center border-b border-dashed border-zinc-300 pb-4 space-y-1">
              <h1 className="text-base font-black tracking-widest uppercase">GYMSYSTEM FITNESS</h1>
              <p className="text-[10px] text-zinc-500">Avtomatlashtirilgan To&apos;lov Kvitansiyasi</p>
              <p className="text-[11px] font-bold text-zinc-700">{tx.receipt_no}</p>
            </div>

            {/* Info Grid */}
            <div className="space-y-1.5 py-1 border-b border-dashed border-zinc-300 pb-3 text-[11px]">
              <div className="flex justify-between">
                <span className="text-zinc-500">Sana va vaqt:</span>
                <span className="font-semibold">{formatDateTime(tx.date)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-zinc-500">Mijoz:</span>
                <span className="font-semibold text-right">{tx.member_name}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-zinc-500">Telefon:</span>
                <span>{tx.member_phone}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-zinc-500">Kassir / Admin:</span>
                <span>{tx.created_by_admin_name || 'Tizim'}</span>
              </div>
            </div>

            {/* Tariff & Calculation */}
            <div className="space-y-2 py-1 border-b border-dashed border-zinc-300 pb-3">
              <div className="flex justify-between font-bold text-xs">
                <span>Tarif: {tx.tariff_name}</span>
              </div>
              <div className="flex justify-between text-[11px]">
                <span className="text-zinc-500">Muddati:</span>
                <span>{tx.start_date} — {tx.end_date}</span>
              </div>
              <div className="flex justify-between text-[11px]">
                <span className="text-zinc-500">To&apos;lov usuli:</span>
                <span className="font-semibold">{pmInfo.icon} {pmInfo.label}</span>
              </div>
              {tx.discount_percent > 0 && (
                <>
                  <div className="flex justify-between text-[11px] text-zinc-500">
                    <span>Asl narxi:</span>
                    <span className="line-through">{formatPrice(tx.price_full)}</span>
                  </div>
                  <div className="flex justify-between text-[11px] text-emerald-600 font-semibold">
                    <span>Chegirma ({tx.discount_percent}%):</span>
                    <span>-{formatPrice(tx.discount_amount)}</span>
                  </div>
                </>
              )}
            </div>

            {/* Total */}
            <div className="pt-1 flex justify-between items-center text-sm font-black border-b-2 border-zinc-900 pb-3">
              <span>JAMI TO&apos;LANDI:</span>
              <span className="text-base">{formatPrice(tx.price)}</span>
            </div>

            {/* Footer */}
            <div className="text-center text-[10px] text-zinc-400 space-y-1 pt-2">
              <p>Xaridingiz uchun rahmat!</p>
              <p>Salomatlik va kuch-quvvat tilaymiz.</p>
            </div>
          </div>

          {/* Bottom Actions */}
          <div className="p-4 border-t border-border bg-muted/20 flex gap-2">
            <button
              onClick={handlePrint}
              className="flex-1 py-2.5 bg-primary text-primary-foreground font-semibold rounded-xl text-xs hover:bg-primary/90 flex items-center justify-center gap-2 shadow-sm"
            >
              <Printer size={15} /> Chop etish
            </button>
            <button
              onClick={onClose}
              className="px-4 py-2.5 border border-border text-foreground font-medium rounded-xl text-xs hover:bg-accent"
            >
              Yopish
            </button>
          </div>
        </div>
      </div>
    </Portal>
  );
}

/* ══════════════════════════════════════════════════════════
   MAIN PROFIT DASHBOARD
══════════════════════════════════════════════════════════ */
export default function ProfitPage() {
  const [unlocked, setUnlocked] = useState<boolean>(false);
  const [isOwner, setIsOwner] = useState(false);
  const [stats, setStats] = useState<ProfitStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState('');

  // Modals
  const [showChangePinModal, setShowChangePinModal] = useState(false);
  const [selectedReceipt, setSelectedReceipt] = useState<Transaction | null>(null);
  const [subToDelete, setSubToDelete] = useState<Transaction | null>(null);
  const [deleting, setDeleting] = useState(false);

  // Filters
  const [activePreset, setActivePreset] = useState<string>('all');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [filterPaymentMethod, setFilterPaymentMethod] = useState('');
  const [filterTariff, setFilterTariff] = useState('');
  const [filterAdmin, setFilterAdmin] = useState('');
  const [filterStatus, setFilterStatus] = useState<'all' | 'active' | 'cancelled'>('all');
  const [search, setSearch] = useState('');
  const [sortAsc, setSortAsc] = useState(false);
  const [visibleCount, setVisibleCount] = useState(50);

  // Active chart tab: 'monthly' | 'daily' | 'payment_method' | 'admins'
  const [chartTab, setChartTab] = useState<'monthly' | 'daily' | 'payment_method' | 'admins'>('monthly');

  // Check session storage on mount
  useEffect(() => {
    const isUnlocked = sessionStorage.getItem('gym_profit_unlocked') === '1';
    setUnlocked(isUnlocked);
    api.get('/auth/me')
      .then((res) => setIsOwner(res.data?.role === 'OWNER'))
      .catch(() => {});
  }, []);

  // Fetch stats from backend
  const fetchStats = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = new URLSearchParams();
      if (dateFrom) params.append('date_from', dateFrom);
      if (dateTo) params.append('date_to', dateTo);
      if (filterTariff) params.append('tariff_id', filterTariff);
      if (filterAdmin) params.append('admin_id', filterAdmin);
      if (filterPaymentMethod) params.append('payment_method', filterPaymentMethod);
      params.append('include_deleted', 'true');

      const res = await api.get<ProfitStats>(`/profit/?${params.toString()}`);
      setStats(res.data);
    } catch {
      setError("Ma'lumotlarni yuklashda xatolik yuz berdi");
    } finally {
      setLoading(false);
    }
  }, [dateFrom, dateTo, filterTariff, filterAdmin, filterPaymentMethod]);

  // Real-Time WebSocket Listener (auto-refresh on new sales/changes)
  const [liveNotice, setLiveNotice] = useState<string | null>(null);

  const handleWs = useCallback((data: unknown) => {
    const ev = data as LiveEvent;
    if (ev.type === 'subscription_created') {
      const amount = Number(ev.paid_amount || 0).toLocaleString();
      setLiveNotice(`Yangi to'lov: ${amount} so'm (${ev.tariff_name || 'Obuna'})`);
      setTimeout(() => setLiveNotice(null), 6000);
      fetchStats();
    } else if (ev.type === 'subscription_cancelled' || ev.type === 'visits_added') {
      fetchStats();
    }
  }, [fetchStats]);

  const { connected } = useWebSocket(handleWs);

  useEffect(() => {
    if (unlocked) fetchStats();
  }, [unlocked, fetchStats]);

  // Lock session
  const handleLock = () => {
    sessionStorage.removeItem('gym_profit_unlocked');
    setUnlocked(false);
  };

  // Date Preset handler — always based on the Tashkent business date, not the
  // browser's local timezone.
  const applyPreset = (preset: string) => {
    setActivePreset(preset);
    const todayStr = todayTashkent();
    const [ty, tm, td] = todayStr.split('-').map(Number);
    const base = new Date(Date.UTC(ty, tm - 1, td));
    const addDays = (date: Date, days: number) => {
      const next = new Date(date.getTime());
      next.setUTCDate(next.getUTCDate() + days);
      return next.toISOString().slice(0, 10);
    };

    if (preset === 'all') {
      setDateFrom('');
      setDateTo('');
    } else if (preset === 'today') {
      setDateFrom(todayStr);
      setDateTo(todayStr);
    } else if (preset === 'yesterday') {
      const yStr = addDays(base, -1);
      setDateFrom(yStr);
      setDateTo(yStr);
    } else if (preset === 'week') {
      // Monday is the first day of the business week.
      const weekday = base.getUTCDay();
      const mondayOffset = weekday === 0 ? -6 : 1 - weekday;
      setDateFrom(addDays(base, mondayOffset));
      setDateTo(todayStr);
    } else if (preset === 'month') {
      const firstDay = `${ty}-${String(tm).padStart(2, '0')}-01`;
      setDateFrom(firstDay);
      setDateTo(todayStr);
    } else if (preset === 'last_month') {
      const prevMonthStart = new Date(Date.UTC(ty, tm - 2, 1));
      const lastMonthYear = prevMonthStart.getUTCFullYear();
      const lastMonthNum = String(prevMonthStart.getUTCMonth() + 1).padStart(2, '0');
      const lastDayOfPrevMonth = new Date(Date.UTC(ty, tm - 1, 0)).getUTCDate();
      setDateFrom(`${lastMonthYear}-${lastMonthNum}-01`);
      setDateTo(`${lastMonthYear}-${lastMonthNum}-${String(lastDayOfPrevMonth).padStart(2, '0')}`);
    }
  };

  // Excel Export Handler
  const handleExportExcel = async () => {
    setExporting(true);
    try {
      const params = new URLSearchParams();
      if (dateFrom) params.append('date_from', dateFrom);
      if (dateTo) params.append('date_to', dateTo);
      if (filterTariff) params.append('tariff_id', filterTariff);
      if (filterAdmin) params.append('admin_id', filterAdmin);
      if (filterPaymentMethod) params.append('payment_method', filterPaymentMethod);
      params.append('include_deleted', 'true');

      const res = await api.get(`/profit/export/excel?${params.toString()}`, {
        responseType: 'blob',
      });

      const blob = new Blob([res.data], {
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `Moliyaviy_Hisobot_${todayTashkent()}.xlsx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch {
      alert("Excel faylni yuklashda xatolik yuz berdi");
    } finally {
      setExporting(false);
    }
  };

  // Handle Cancel Subscription
  const handleConfirmCancel = async () => {
    if (!subToDelete) return;
    setDeleting(true);
    try {
      await api.delete(`/subscriptions/${subToDelete.id}`);
      setSubToDelete(null);
      await fetchStats();
    } catch {
      alert("Obunani bekor qilishda xatolik");
    } finally {
      setDeleting(false);
    }
  };

  // Filtered transactions for table
  const allTxs = stats?.transactions || [];

  const adminList = useMemo(() => {
    const set = new Set<string>();
    allTxs.forEach((t) => {
      if (t.created_by_admin_name) set.add(t.created_by_admin_name);
    });
    return Array.from(set);
  }, [allTxs]);

  const tariffList = useMemo(() => {
    const map = new Map<string, string>();
    allTxs.forEach((t) => {
      if (t.tariff_id && t.tariff_name) map.set(t.tariff_id, t.tariff_name);
    });
    return Array.from(map.entries());
  }, [allTxs]);

  const filteredTransactions = useMemo(() => {
    return allTxs.filter((tx) => {
      // Status filter
      if (filterStatus === 'active' && tx.is_deleted) return false;
      if (filterStatus === 'cancelled' && !tx.is_deleted) return false;

      // Search (by name or phone)
      if (search) {
        const q = search.toLowerCase();
        const nameMatch = tx.member_name.toLowerCase().includes(q);
        const phoneMatch = tx.member_phone.toLowerCase().includes(q);
        const receiptMatch = tx.receipt_no.toLowerCase().includes(q);
        if (!nameMatch && !phoneMatch && !receiptMatch) return false;
      }
      return tx.matches_filter !== false;
    });
  }, [allTxs, filterStatus, search]);

  const sortedTransactions = useMemo(() => {
    const list = [...filteredTransactions];
    return sortAsc ? list.reverse() : list;
  }, [filteredTransactions, sortAsc]);

  const displayedTotalSum = useMemo(() => {
    return sortedTransactions.reduce((acc, tx) => (tx.is_deleted ? acc : acc + tx.price), 0);
  }, [sortedTransactions]);

  if (!unlocked) {
    return <PinModal onSuccess={() => setUnlocked(true)} />;
  }

  const s = stats?.summary || {
    total: 0,
    today: 0,
    yesterday: 0,
    week: 0,
    month: 0,
    period_revenue: 0,
    period_count: 0,
    cancelled_count: 0,
    cancelled_amount: 0,
    has_filter: false,
  };

  const hasAnyFilter = Boolean(dateFrom || dateTo || filterPaymentMethod || filterTariff || filterAdmin || filterStatus !== 'all' || search);

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-16 animate-in fade-in duration-300">
      {/* ── Top Header Bar ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-card border border-border rounded-3xl p-6 shadow-sm">
        <div className="space-y-1">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-2xl bg-primary/10 flex items-center justify-center text-primary">
              <Wallet size={22} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight">Moliyaviy hisobot va Kassa</h1>
              <p className="text-xs text-muted-foreground">Klub daromadlari, to&apos;lovlar jurnali va kassa taqsimoti</p>
            </div>
          </div>
        </div>

        {/* Action buttons */}
        <div className="flex items-center gap-2 flex-wrap">
          <div className={`flex items-center gap-1.5 px-3 py-2 rounded-xl border text-xs font-medium transition-all ${
            connected
              ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
              : 'border-border text-muted-foreground bg-muted/40'
          }`}>
            <span className="flex h-2 w-2 relative">
              <span className={`animate-ping absolute inline-flex h-full w-full rounded-full ${connected ? 'bg-emerald-400 opacity-75' : 'bg-muted-foreground opacity-30'}`}></span>
              <span className={`relative inline-flex rounded-full h-2 w-2 ${connected ? 'bg-emerald-500' : 'bg-muted-foreground'}`}></span>
            </span>
            <span>{connected ? 'Jonli Kassa' : 'Oflayn'}</span>
          </div>

          <button
            onClick={fetchStats}
            disabled={loading}
            className="p-2.5 rounded-xl border border-border hover:bg-accent text-muted-foreground hover:text-foreground transition-colors"
            title="Yangilash"
          >
            <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          </button>

          <button
            onClick={handleExportExcel}
            disabled={exporting || loading}
            className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-600/10 hover:bg-emerald-600/20 text-emerald-700 dark:text-emerald-400 font-medium text-xs border border-emerald-500/20 transition-all shadow-sm"
          >
            {exporting ? <Loader2 size={15} className="animate-spin" /> : <FileSpreadsheet size={15} />}
            Excelga yuklash
          </button>

          {isOwner && (
            <button
              onClick={() => setShowChangePinModal(true)}
              className="flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl border border-border hover:bg-accent text-xs font-medium text-muted-foreground hover:text-foreground transition-colors"
              title="PIN kodni o'zgartirish"
            >
              <KeyRound size={14} /> PIN
            </button>
          )}

          <button
            onClick={handleLock}
            className="flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-muted hover:bg-destructive/10 hover:text-destructive text-xs font-medium transition-colors"
            title="Moliya bo'limini qulflash"
          >
            <Lock size={14} /> Qulflash
          </button>
        </div>
      </div>

      {/* ── Real-Time Sales Notification Banner ── */}
      {liveNotice && (
        <div className="flex items-center justify-between p-4 bg-emerald-500/10 border border-emerald-500/30 rounded-2xl text-emerald-600 dark:text-emerald-400 text-sm font-medium animate-in fade-in slide-in-from-top-2 shadow-sm">
          <div className="flex items-center gap-3">
            <div className="p-1.5 rounded-lg bg-emerald-500/20 text-emerald-600 dark:text-emerald-400">
              <CheckCircle2 size={18} />
            </div>
            <span>{liveNotice}</span>
          </div>
          <button
            onClick={() => setLiveNotice(null)}
            className="p-1 text-muted-foreground hover:text-foreground rounded-lg transition"
          >
            <X size={16} />
          </button>
        </div>
      )}

      {/* ── KPI Summary Cards ── */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3.5">
        {/* Card 1: Jami Sof Daromad */}
        <div className="bg-card border border-border rounded-2xl p-4 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground font-medium">Jami daromad</span>
            <div className="w-8 h-8 rounded-xl bg-primary/10 flex items-center justify-center text-primary">
              <Wallet size={16} />
            </div>
          </div>
          <div className="mt-2">
            <p className="text-lg font-bold text-foreground truncate">{formatPrice(s.total)}</p>
            <span className="text-[11px] text-muted-foreground">Barcha vaqtlar bo&apos;yicha</span>
          </div>
        </div>

        {/* Card 2: Tanlangan davr / Bu oy */}
        <div className="bg-card border border-border rounded-2xl p-4 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground font-medium">
              {s.has_filter ? 'Tanlangan davr' : 'Bu oylik tushum'}
            </span>
            <div className="w-8 h-8 rounded-xl bg-purple-500/10 flex items-center justify-center text-purple-600">
              <Calendar size={16} />
            </div>
          </div>
          <div className="mt-2">
            <p className="text-lg font-bold text-purple-600 truncate">
              {formatPrice(s.has_filter ? s.period_revenue : s.month)}
            </p>
            <span className="text-[11px] text-muted-foreground">
              {s.has_filter ? `${s.period_count} ta to'lov` : 'Joriy oy davomida'}
            </span>
          </div>
        </div>

        {/* Card 3: Bugungi kassa */}
        <div className="bg-card border border-border rounded-2xl p-4 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-xs text-muted-foreground font-medium">Bugungi kassa</span>
            <div className="w-8 h-8 rounded-xl bg-emerald-500/10 flex items-center justify-center text-emerald-600">
              <TrendingUp size={16} />
            </div>
          </div>
          <div className="mt-2">
            <p className="text-lg font-bold text-emerald-600 truncate">{formatPrice(s.today)}</p>
            <span className="text-[11px] text-muted-foreground">
              Kecha: {formatPrice(s.yesterday)}
            </span>
          </div>
        </div>

        {/* Card 4: Kassa taqsimoti mini pills */}
        <div className="bg-card border border-border rounded-2xl p-4 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between mb-1">
            <span className="text-xs text-muted-foreground font-medium">Kassa turlari</span>
            <Banknote size={16} className="text-muted-foreground" />
          </div>
          <div className="space-y-1 text-xs">
            {stats?.by_payment_method?.slice(0, 3).map((pm) => (
              <div key={pm.method} className="flex justify-between items-center">
                <span className="text-muted-foreground text-[11px]">{pm.label}:</span>
                <span className="font-semibold text-[11px]">{formatPrice(pm.revenue)}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* ── Filters & Time Period Toolbar ── */}
      <div className="bg-card border border-border rounded-3xl p-5 shadow-sm space-y-4">
        {/* Row 1: Quick Presets */}
        <div className="flex items-center gap-2 overflow-x-auto pb-1">
          <span className="text-xs font-semibold text-muted-foreground shrink-0 mr-1 flex items-center gap-1">
            <Clock size={13} /> Davr:
          </span>
          {[
            { id: 'all', label: 'Barchasi' },
            { id: 'today', label: 'Bugun' },
            { id: 'yesterday', label: 'Kecha' },
            { id: 'week', label: 'Bu hafta' },
            { id: 'month', label: 'Bu oy' },
            { id: 'last_month', label: "O'tgan oy" },
          ].map((preset) => (
            <button
              key={preset.id}
              onClick={() => applyPreset(preset.id)}
              className={`px-3 py-1.5 rounded-xl text-xs font-medium shrink-0 transition-all ${
                activePreset === preset.id && !dateFrom && !dateTo && preset.id === 'all'
                  ? 'bg-primary text-primary-foreground shadow-sm'
                  : activePreset === preset.id
                  ? 'bg-primary text-primary-foreground shadow-sm'
                  : 'bg-muted/70 hover:bg-muted text-muted-foreground hover:text-foreground'
              }`}
            >
              {preset.label}
            </button>
          ))}

          {hasAnyFilter && (
            <button
              onClick={() => {
                applyPreset('all');
                setFilterPaymentMethod('');
                setFilterTariff('');
                setFilterAdmin('');
                setFilterStatus('all');
                setSearch('');
              }}
              className="ml-auto text-xs text-destructive hover:underline shrink-0 flex items-center gap-1"
            >
              <X size={13} /> Filtrlarni tozalash
            </button>
          )}
        </div>

        {/* Row 2: Detailed Filters */}
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-2.5 pt-1">
          {/* Search */}
          <div className="relative lg:col-span-2">
            <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-muted-foreground" />
            <input
              type="text"
              placeholder="Mijoz ismi, telefon, chek #..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-8 pr-3 py-2 text-xs bg-background border border-input rounded-xl outline-none focus:ring-2 focus:ring-primary/50"
            />
          </div>

          {/* Payment Method filter */}
          <select
            value={filterPaymentMethod}
            onChange={(e) => {
              setFilterPaymentMethod(e.target.value);
              setActivePreset('custom');
            }}
            className="w-full px-3 py-2 text-xs bg-background border border-input rounded-xl outline-none focus:ring-2 focus:ring-primary/50"
          >
            <option value="">Barcha to&apos;lov turlari</option>
            <option value="CASH">💵 Naqd pul</option>
            <option value="CARD">💳 Karta / Terminal</option>
            <option value="CLICK">📱 Click</option>
            <option value="PAYME">📱 Payme</option>
            <option value="OTHER">📄 Boshqa</option>
          </select>

          {/* Tariff filter */}
          <select
            value={filterTariff}
            onChange={(e) => {
              setFilterTariff(e.target.value);
              setActivePreset('custom');
            }}
            className="w-full px-3 py-2 text-xs bg-background border border-input rounded-xl outline-none focus:ring-2 focus:ring-primary/50"
          >
            <option value="">Barcha tariflar</option>
            {tariffList.map(([tId, tName]) => (
              <option key={tId} value={tId}>
                {tName}
              </option>
            ))}
          </select>

          {/* Date from */}
          <div className="relative">
            <input
              type="date"
              value={dateFrom}
              onChange={(e) => {
                setDateFrom(e.target.value);
                setActivePreset('custom');
              }}
              className="w-full px-2.5 py-2 text-xs bg-background border border-input rounded-xl outline-none focus:ring-2 focus:ring-primary/50"
              title="Boshlanish sanasi"
            />
          </div>

          {/* Date to */}
          <div className="relative">
            <input
              type="date"
              value={dateTo}
              onChange={(e) => {
                setDateTo(e.target.value);
                setActivePreset('custom');
              }}
              className="w-full px-2.5 py-2 text-xs bg-background border border-input rounded-xl outline-none focus:ring-2 focus:ring-primary/50"
              title="Tugash sanasi"
            />
          </div>
        </div>
      </div>

      {/* ── Visual Analytics & Charts Section ── */}
      <div className="bg-card border border-border rounded-3xl p-6 shadow-sm space-y-5">
        {/* Tabs for Charts */}
        <div className="flex items-center justify-between border-b border-border pb-3 flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <BarChart2 size={18} className="text-primary" />
            <h2 className="font-bold text-sm">Vizual tahlil va Ko&apos;rsatkichlar</h2>
          </div>
          <div className="flex items-center gap-1 bg-muted p-1 rounded-xl text-xs">
            <button
              onClick={() => setChartTab('monthly')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                chartTab === 'monthly' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              12 oylik dinamika
            </button>
            <button
              onClick={() => setChartTab('daily')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                chartTab === 'daily' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              Kunlik dinamika
            </button>
            <button
              onClick={() => setChartTab('payment_method')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                chartTab === 'payment_method' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              To&apos;lov kanallari
            </button>
            <button
              onClick={() => setChartTab('admins')}
              className={`px-3 py-1.5 rounded-lg font-medium transition-colors ${
                chartTab === 'admins' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
              }`}
            >
              Kassirlar ulushi
            </button>
          </div>
        </div>

        {/* Tab 1: Monthly Bar Chart */}
        {chartTab === 'monthly' && (
          <div>
            <p className="text-xs text-muted-foreground mb-3">Oxirgi 12 oy davomidagi oylik umumiy tushum dinamikasi</p>
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={stats?.chart_data || []} barCategoryGap="25%">
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis
                  dataKey="date"
                  tick={{ fontSize: 10 }}
                  tickFormatter={(d) => {
                    const [y, m] = d.split('-');
                    return new Date(+y, +m - 1).toLocaleString('uz-UZ', { month: 'short', year: '2-digit' });
                  }}
                />
                <YAxis
                  tick={{ fontSize: 10 }}
                  tickFormatter={(v) =>
                    v >= 1000000 ? `${(v / 1000000).toFixed(1)}M` : v >= 1000 ? `${Math.round(v / 1000)}k` : String(v)
                  }
                />
                <Tooltip
                  formatter={(v: number) => [formatPrice(v), 'Daromad']}
                  labelFormatter={(d) => {
                    const [y, m] = d.split('-');
                    return new Date(+y, +m - 1).toLocaleString('uz-UZ', { month: 'long', year: 'numeric' });
                  }}
                  contentStyle={{ backgroundColor: 'hsl(var(--card))', borderColor: 'hsl(var(--border))', borderRadius: '1rem', fontSize: '12px' }}
                />
                <Bar dataKey="revenue" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} maxBarSize={45} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Tab 2: Daily Bar Chart */}
        {chartTab === 'daily' && (
          <div>
            <p className="text-xs text-muted-foreground mb-3">Joriy oyning kunlar kesimida tushumlar ko&apos;rsatkichi</p>
            <ResponsiveContainer width="100%" height={230}>
              <BarChart data={stats?.daily_chart || []} barCategoryGap="15%">
                <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" vertical={false} />
                <XAxis dataKey="day" tick={{ fontSize: 10 }} />
                <YAxis
                  tick={{ fontSize: 10 }}
                  tickFormatter={(v) =>
                    v >= 1000000 ? `${(v / 1000000).toFixed(1)}M` : v >= 1000 ? `${Math.round(v / 1000)}k` : String(v)
                  }
                />
                <Tooltip
                  formatter={(v: number) => [formatPrice(v), 'Daromad']}
                  labelFormatter={(d) => `${d}-kun`}
                  contentStyle={{ backgroundColor: 'hsl(var(--card))', borderColor: 'hsl(var(--border))', borderRadius: '1rem', fontSize: '12px' }}
                />
                <Bar dataKey="revenue" fill="#8b5cf6" radius={[4, 4, 0, 0]} maxBarSize={25} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Tab 3: Payment Method & Tariff distribution */}
        {chartTab === 'payment_method' && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 pt-2">
            {/* By Payment Method */}
            <div className="space-y-3.5 bg-muted/20 p-4 rounded-2xl border border-border">
              <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                <Banknote size={15} /> To&apos;lov usullari ulushi
              </h3>
              <div className="space-y-3">
                {stats?.by_payment_method?.map((pm) => (
                  <div key={pm.method} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-semibold">{pm.label}</span>
                      <span className="text-muted-foreground">{pm.count} ta ({pm.percent}%)</span>
                    </div>
                    <div className="h-2.5 bg-muted rounded-full overflow-hidden">
                      <div
                        className="h-full bg-primary rounded-full transition-all duration-500"
                        style={{ width: `${pm.percent}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-right text-muted-foreground font-mono">{formatPrice(pm.revenue)}</p>
                  </div>
                ))}
              </div>
            </div>

            {/* By Tariff */}
            <div className="space-y-3.5 bg-muted/20 p-4 rounded-2xl border border-border">
              <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground flex items-center gap-1.5">
                <Tag size={15} /> Tariflar bo&apos;yicha daromad
              </h3>
              <div className="space-y-3">
                {stats?.by_tariff?.map((t) => (
                  <div key={t.name} className="space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="font-semibold">{t.name}</span>
                      <span className="text-muted-foreground">{t.count} ta ({t.percent}%)</span>
                    </div>
                    <div className="h-2.5 bg-muted rounded-full overflow-hidden">
                      <div
                        className="h-full bg-purple-500 rounded-full transition-all duration-500"
                        style={{ width: `${t.percent}%` }}
                      />
                    </div>
                    <p className="text-[11px] text-right text-muted-foreground font-mono">{formatPrice(t.revenue)}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {/* Tab 4: Cashiers Performance */}
        {chartTab === 'admins' && (
          <div className="space-y-3 pt-2">
            <p className="text-xs text-muted-foreground">Qaysi kassir / administrator qancha to&apos;lov qabul qilgan</p>
            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
              {stats?.by_admin?.map((adm) => (
                <div key={adm.admin_name} className="bg-muted/30 border border-border p-4 rounded-2xl space-y-2">
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-full bg-primary/10 flex items-center justify-center font-bold text-xs text-primary">
                      {adm.admin_name.charAt(0)}
                    </div>
                    <div>
                      <p className="font-semibold text-xs">{adm.admin_name}</p>
                      <p className="text-[10px] text-muted-foreground">{adm.count} ta tranzaksiya</p>
                    </div>
                  </div>
                  <div className="pt-1">
                    <p className="text-sm font-bold text-foreground">{formatPrice(adm.revenue)}</p>
                    <div className="w-full h-1.5 bg-muted rounded-full overflow-hidden mt-1.5">
                      <div className="h-full bg-emerald-500 rounded-full" style={{ width: `${adm.percent}%` }} />
                    </div>
                    <p className="text-[10px] text-muted-foreground text-right mt-1">{adm.percent}% jami ulush</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* ── Transactions Table ── */}
      <div className="bg-card border border-border rounded-3xl shadow-sm overflow-hidden">
        {/* Table Header Bar */}
        <div className="p-5 border-b border-border flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-2">
            <Wallet size={18} className="text-primary" />
            <h2 className="font-bold text-sm">To&apos;lovlar jurnali</h2>
            <span className="text-xs bg-primary/10 text-primary font-bold px-2 py-0.5 rounded-full">
              {sortedTransactions.length} ta
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="text-xs text-muted-foreground">Ko&apos;rsatilgan summa:</span>
            <span className="text-base font-extrabold text-primary">{formatPrice(displayedTotalSum)}</span>
          </div>
        </div>

        {/* Empty state */}
        {sortedTransactions.length === 0 ? (
          <div className="text-center py-16 text-muted-foreground flex flex-col items-center gap-3">
            <div className="w-14 h-14 rounded-2xl bg-muted/60 flex items-center justify-center">
              <Wallet size={28} className="opacity-30" />
            </div>
            <p className="text-sm font-medium">To&apos;lovlar topilmadi</p>
            <p className="text-xs text-muted-foreground">Kiritilgan filtrlar bo&apos;yicha hech qanday to&apos;lov mavjud emas</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead>
                <tr className="bg-muted/40 text-muted-foreground uppercase tracking-wider text-[11px] border-b border-border">
                  <th className="px-4 py-3 font-semibold"># / Chek ID</th>
                  <th className="px-4 py-3 font-semibold">Mijoz</th>
                  <th className="px-4 py-3 font-semibold">Tarif</th>
                  <th className="px-4 py-3 font-semibold">To&apos;lov summasi</th>
                  <th className="px-4 py-3 font-semibold">To&apos;lov usuli</th>
                  <th className="px-4 py-3 font-semibold">Kassir</th>
                  <th
                    className="px-4 py-3 font-semibold cursor-pointer select-none hover:text-foreground transition-colors"
                    onClick={() => setSortAsc(!sortAsc)}
                  >
                    <span className="flex items-center gap-1">
                      Sana <ArrowUpDown size={12} />
                    </span>
                  </th>
                  <th className="px-4 py-3 font-semibold">Holat</th>
                  <th className="px-4 py-3 font-semibold text-center">Amallar</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {sortedTransactions.slice(0, visibleCount).map((tx, idx) => {
                  const pm = PM_CONFIG[tx.payment_method] || PM_CONFIG.OTHER;
                  return (
                    <tr
                      key={tx.id}
                      className={`hover:bg-muted/30 transition-colors ${
                        tx.is_deleted ? 'bg-destructive/5 opacity-75' : ''
                      }`}
                    >
                      {/* 1. # & Receipt No */}
                      <td className="px-4 py-3.5">
                        <span className="text-muted-foreground font-mono">{idx + 1}.</span>{' '}
                        <span className="font-mono font-semibold text-foreground ml-1">{tx.receipt_no}</span>
                      </td>

                      {/* 2. Member */}
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-2">
                          <div className="w-7 h-7 rounded-full bg-primary/10 flex items-center justify-center text-xs font-bold text-primary shrink-0">
                            {tx.member_name.charAt(0).toUpperCase()}
                          </div>
                          <div>
                            <p className="font-semibold text-foreground">{tx.member_name}</p>
                            <p className="text-[10px] text-muted-foreground font-mono">{tx.member_phone}</p>
                          </div>
                        </div>
                      </td>

                      {/* 3. Tariff */}
                      <td className="px-4 py-3.5">
                        <span className="px-2.5 py-1 rounded-lg bg-muted text-foreground font-medium text-[11px]">
                          {tx.tariff_name}
                        </span>
                      </td>

                      {/* 4. Price & Discount */}
                      <td className="px-4 py-3.5">
                        <div className="font-bold text-sm text-foreground">{formatPrice(tx.price)}</div>
                        {tx.discount_percent > 0 && (
                          <div className="flex items-center gap-1.5 text-[10px]">
                            <span className="text-muted-foreground line-through">{formatPrice(tx.price_full)}</span>
                            <span className="text-emerald-600 font-semibold bg-emerald-500/10 px-1 rounded">
                              -{tx.discount_percent}%
                            </span>
                          </div>
                        )}
                      </td>

                      {/* 5. Payment Method */}
                      <td className="px-4 py-3.5">
                        <span
                          className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-xl text-[11px] font-semibold border ${pm.bg} ${pm.text} ${pm.border}`}
                        >
                          <span>{pm.icon}</span> {pm.label}
                        </span>
                      </td>

                      {/* 6. Cashier / Admin */}
                      <td className="px-4 py-3.5 text-muted-foreground">
                        <div className="flex items-center gap-1.5">
                          <User size={13} className="text-muted-foreground/70" />
                          <span>{tx.created_by_admin_name || 'Tizim'}</span>
                        </div>
                      </td>

                      {/* 7. Date & Time */}
                      <td className="px-4 py-3.5 text-muted-foreground whitespace-nowrap">
                        {formatDateTime(tx.date)}
                      </td>

                      {/* 8. Status */}
                      <td className="px-4 py-3.5">
                        {tx.is_deleted ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-destructive/10 text-destructive">
                            <X size={11} /> Bekor qilingan
                          </span>
                        ) : tx.is_active ? (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-500/15 text-emerald-600 dark:text-emerald-400">
                            <CheckCircle2 size={11} /> Faol
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium bg-muted text-muted-foreground">
                            Eski
                          </span>
                        )}
                      </td>

                      {/* 9. Actions */}
                      <td className="px-4 py-3.5 text-center">
                        <div className="flex items-center justify-center gap-1">
                          <button
                            onClick={() => setSelectedReceipt(tx)}
                            className="p-1.5 rounded-lg hover:bg-primary/10 text-primary transition-colors"
                            title="Kvitansiya / Chekni ko'rish va chop etish"
                          >
                            <Receipt size={15} />
                          </button>

                          {!tx.is_deleted && (
                            <button
                              onClick={() => setSubToDelete(tx)}
                              className="p-1.5 rounded-lg hover:bg-destructive/10 text-destructive transition-colors"
                              title="Obunani bekor qilish"
                            >
                              <Trash2 size={15} />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Load more */}
        {sortedTransactions.length > visibleCount && (
          <div className="p-4 text-center border-t border-border">
            <button
              onClick={() => setVisibleCount((v) => v + 50)}
              className="px-5 py-2 text-xs font-semibold bg-primary/10 text-primary rounded-xl hover:bg-primary/20 transition-colors"
            >
              Yana ko&apos;rsatish ({sortedTransactions.length - visibleCount} ta qoldi)
            </button>
          </div>
        )}
      </div>

      {/* ── Modals ── */}
      {showChangePinModal && <ChangePinModal onClose={() => setShowChangePinModal(false)} />}

      {selectedReceipt && (
        <ReceiptModal tx={selectedReceipt} onClose={() => setSelectedReceipt(null)} />
      )}

      {/* Delete / Cancel Confirmation Modal */}
      {subToDelete && (
        <Portal>
          <div className="fixed inset-0 z-[9999] flex items-center justify-center bg-black/60 backdrop-blur-sm p-4">
            <div className="bg-card border border-border rounded-3xl shadow-2xl w-full max-w-sm p-6 space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-destructive/10 text-destructive flex items-center justify-center mx-auto">
                <ShieldAlert size={26} />
              </div>

              <div className="text-center space-y-1">
                <h3 className="font-bold text-base">To&apos;lovni bekor qilmoqchimisiz?</h3>
                <p className="text-xs text-muted-foreground">
                  Mijoz: <span className="font-semibold text-foreground">{subToDelete.member_name}</span>
                  <br />
                  Tarif: <span className="font-semibold text-foreground">{subToDelete.tariff_name}</span> (
                  {formatPrice(subToDelete.price)})
                </p>
                <p className="text-[11px] text-destructive pt-2">
                  ⚠️ Bu amal obunani to&apos;xtatadi va mijozning turniketdan o&apos;tishini cheklaydi.
                </p>
              </div>

              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setSubToDelete(null)}
                  disabled={deleting}
                  className="flex-1 py-2.5 rounded-xl border border-border text-xs font-semibold hover:bg-accent"
                >
                  Bekor qilish
                </button>
                <button
                  type="button"
                  onClick={handleConfirmCancel}
                  disabled={deleting}
                  className="flex-1 py-2.5 rounded-xl bg-destructive text-destructive-foreground text-xs font-semibold hover:bg-destructive/90 flex items-center justify-center gap-1.5"
                >
                  {deleting ? <Loader2 size={14} className="animate-spin" /> : 'Ha, bekor qilinsin'}
                </button>
              </div>
            </div>
          </div>
        </Portal>
      )}
    </div>
  );
}
