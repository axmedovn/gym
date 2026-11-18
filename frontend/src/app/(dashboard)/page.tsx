'use client';
import React, { useEffect, useState, useCallback, useRef, useMemo } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { useWebSocket } from '@/hooks/use-websocket';
import { Member, AccessLog, LiveEvent } from '@/lib/types';
import { LiveOccupancy } from '@/components/live-occupancy';
import { toTashkentDate, tashkentDayKey, todayTashkent } from '@/lib/utils';
import {
  Users, CheckCircle, Activity, WifiOff, Zap, UserX,
  TrendingUp, Clock, ShieldCheck, ShieldAlert, RefreshCw,
  ArrowRight, Calendar, ChevronLeft, ChevronRight
} from 'lucide-react';
import {
  BarChart, Bar, Cell, PieChart, Pie,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from 'recharts';

/* ─── Types ─────────────────────────────────────────────── */
interface Stats {
  total: number; active: number; frozen: number; expired: number;
  todayIn: number; todayManual: number; todayTotal: number;
}
interface ExpiringMember { id: string; full_name: string; phone: string; daysLeft: number; }
interface MonthBucket { month: string; checkIns: number; newMembers: number; }
interface DayBucket   { day: string; date: string; checkIns: number; }
interface HourBucket  { hour: string; entries: number; }
interface ActivityMonthly { year: number; month: number; checkIns: number; newMembers: number; }
interface DashboardActivity {
  monthly: ActivityMonthly[];
  daily: { year: number; month: number; counts: number[] };
  hourly: { date: string; counts: number[] };
}
type LiveEvt = LiveEvent & { _id: string };

/* ─── Helpers ────────────────────────────────────────────── */
/** YYYY-MM-DD for a wall-clock Date built from Tashkent date parts. */
function wallClockDayKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

function isToday(ts: string) {
  return tashkentDayKey(ts) === todayTashkent();
}

/** Turnstile events only; subscription/member/tariff logs are not feed rows. */
function isAccessEvent(eventType: string): boolean {
  return eventType === 'FACE_VERIFIED'
    || eventType === 'MANUAL_BUTTON'
    || eventType === 'DENIED_EXPIRED'
    || eventType === 'DENIED_UNKNOWN'
    || eventType === 'AUTO_CHECKOUT'
    || eventType === 'MANUAL_CHECKOUT';
}

/** Zero-filled day buckets for a month, used until the aggregate arrives. */
function emptyDayBuckets(year: number, month: number): DayBucket[] {
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  return Array.from({ length: daysInMonth }, (_, i) => ({
    day: `${i + 1}`,
    date: `${year}-${String(month + 1).padStart(2, '0')}-${String(i + 1).padStart(2, '0')}`,
    checkIns: 0,
  }));
}

const EVENT_META: Record<string, { label: string; icon: React.ElementType; cls: string }> = {
  FACE_VERIFIED:  { label: 'Kirish',          icon: ShieldCheck, cls: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/50' },
  MANUAL_BUTTON:  { label: "Qo'lda",          icon: Zap,         cls: 'text-amber-600 bg-amber-50 dark:bg-amber-950/50' },
  DENIED_EXPIRED: { label: 'Muddati tugagan',  icon: ShieldAlert, cls: 'text-red-600 bg-red-50 dark:bg-red-950/50' },
  DENIED_UNKNOWN: { label: "Noma'lum yuz",    icon: UserX,       cls: 'text-slate-500 bg-slate-100 dark:bg-slate-800/50' },
  AUTO_CHECKOUT:   { label: 'Avtomatik chiqish', icon: ArrowRight, cls: 'text-blue-600 bg-blue-50 dark:bg-blue-950/50' },
  MANUAL_CHECKOUT: { label: "Qo'lda chiqish",  icon: ArrowRight, cls: 'text-blue-600 bg-blue-50 dark:bg-blue-950/50' },
};

/* ─── Animated Counter ───────────────────────────────────── */
function AnimatedNumber({ value }: { value: number }) {
  const [display, setDisplay] = useState(0);
  const prev = useRef(0);
  const raf  = useRef<number>(0);
  useEffect(() => {
    const from = prev.current, diff = value - from;
    if (!diff) return;
    const t0 = performance.now();
    const step = (now: number) => {
      const p = Math.min((now - t0) / 500, 1);
      setDisplay(Math.round(from + diff * (1 - Math.pow(1 - p, 3))));
      if (p < 1) raf.current = requestAnimationFrame(step);
      else prev.current = value;
    };
    raf.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(raf.current);
  }, [value]);
  return <>{display}</>;
}

const Sk = ({ className = '' }: { className?: string }) => (
  <div className={`skeleton rounded-lg ${className}`} />
);

/* ─── Nav buttons for chart period switching ─────────────── */
function PeriodNav({ label, onPrev, onNext, disableNext }: {
  label: string; onPrev: () => void; onNext: () => void; disableNext: boolean;
}) {
  return (
    <div className="flex items-center gap-1">
      <button onClick={onPrev} className="p-1 rounded-md hover:bg-muted transition-colors text-muted-foreground hover:text-foreground">
        <ChevronLeft size={15} />
      </button>
      <span className="text-xs font-semibold text-foreground min-w-[80px] text-center">{label}</span>
      <button onClick={onNext} disabled={disableNext} className="p-1 rounded-md hover:bg-muted transition-colors text-muted-foreground hover:text-foreground disabled:opacity-30 disabled:cursor-not-allowed">
        <ChevronRight size={15} />
      </button>
    </div>
  );
}

/* ─── Dashboard ──────────────────────────────────────────── */
export default function DashboardPage() {
  const [mounted,   setMounted]   = useState(false);
  const [stats,     setStats]     = useState<Stats>({ total:0, active:0, frozen:0, expired:0, todayIn:0, todayManual:0, todayTotal:0 });
  const [expiring,  setExpiring]  = useState<ExpiringMember[]>([]);
  const [liveEvts,  setLiveEvts]  = useState<LiveEvt[]>([]);
  const [activity,  setActivity]  = useState<DashboardActivity | null>(null);
  const [loading,   setLoading]   = useState(true);
  const [updated,   setUpdated]   = useState(new Date());
  const [spinning,  setSpinning]  = useState(false);

  // Calendar/date navigation always follows Tashkent local time.
  const nowTashkent = useMemo(() => toTashkentDate(new Date()), []);
  const [dayMonth, setDayMonth] = useState(() => toTashkentDate(new Date()).getMonth());
  const [dayYear,  setDayYear]  = useState(() => toTashkentDate(new Date()).getFullYear());

  // Hourly chart: selected date offset (0 = today, -1 = yesterday, ...)
  const [hourOffset, setHourOffset] = useState(0);

  const idRef = useRef(0);

  useEffect(() => { setMounted(true); }, []);

  const load = useCallback(async (quiet = false) => {
    if (!quiet) setLoading(true); else setSpinning(true);
    try {
      const [mRes, lRes, sRes, stRes] = await Promise.all([
        api.get<Member[]>('/members'),
        // Only the live feed needs raw logs; charts come from server aggregates.
        // Fetch extra rows so non-access audit logs do not crowd out the feed.
        api.get<AccessLog[]>('/logs?limit=100'),
        api.get<{id:string;member_id:string;end_date:string;is_active:boolean}[]>('/subscriptions').catch(() => ({ data: [] })),
        api.get<{ stats: Stats }>('/dashboard/stats'),
      ]);
      const mems = mRes.data, lg = lRes.data, subs = sRes.data;

      // Today's counters must come from the server: a 40-row feed cannot count
      // every entry of a busy day.
      setStats(stRes.data.stats);

      // Initialize feed from most recent turnstile logs (newest first).
      const recent = lg
        .filter(log => isAccessEvent(log.event_type))
        .sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime())
        .slice(0, 40);
      setLiveEvts(prev => {
        // Keep any new WS events (negative _id won't clash), replace DB-sourced ones
        const wsOnly = prev.filter(e => e._id.startsWith('ws-'));
        const fromDb: LiveEvt[] = recent.map(log => ({
          _id: `db-${log.id}`,
          type: 'access_event' as const,
          event_type: log.event_type,
          direction: log.direction,
          timestamp: log.timestamp,
          snapshot_url: log.snapshot_url,
          member: log.member_id ? { id: log.member_id, full_name: log.member_name ?? 'Noma\'lum', photo_url: null, status: '', end_date: null, remaining_visits: null } : null,
          admin_name: log.admin_name,
        }));
        return [...wsOnly, ...fromDb].slice(0, 40);
      });

      const expList: ExpiringMember[] = [];
      const todayKey = todayTashkent();
      const todayMs = Date.parse(`${todayKey}T00:00:00Z`);
      subs.filter(s => s.is_active).forEach(s => {
        // end_date is a date-only value; compare calendar days without
        // passing it through the browser's local timezone.
        const endMs = Date.parse(`${s.end_date}T00:00:00Z`);
        const daysLeft = Math.round((endMs - todayMs) / 86400000);
        if (Number.isFinite(daysLeft) && daysLeft >= 0 && daysLeft <= 7) {
          const m = mems.find(x => x.id === s.member_id);
          if (m) expList.push({ id: m.id, full_name: m.full_name, phone: m.phone, daysLeft });
        }
      });
      setExpiring(expList.sort((a, b) => a.daysLeft - b.daysLeft));
      setUpdated(new Date());
    } catch (e) { console.error(e); }
    finally { setLoading(false); setSpinning(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const handleWs = useCallback((data: unknown) => {
    const ev = data as LiveEvent;
    if (ev.type === 'ping') return;
    // Occupancy/hardware/subscription messages are not access events and must
    // not appear as anonymous rows in the live feed.
    if (ev.type !== 'access_event' && ev.type !== 'manual_open_alert') return;
    setLiveEvts(p => [{ ...ev, _id: `ws-${++idRef.current}` }, ...p.slice(0, 39)]);
    if (ev.event_type === 'FACE_VERIFIED') {
      // Exits also arrive as FACE_VERIFIED; only IN increases today's visits.
      if (ev.direction === 'IN') {
        setStats(s => ({ ...s, todayIn: s.todayIn + 1, todayTotal: s.todayTotal + 1 }));
      }
    }
    if (ev.event_type === 'MANUAL_BUTTON') setStats(s => ({ ...s, todayManual: s.todayManual + 1, todayTotal: s.todayTotal + 1 }));
  }, []);
  const { connected } = useWebSocket(handleWs);

  // Hour chart target date (Tashkent wall clock).
  const hourTargetDate = useMemo(() => {
    const d = toTashkentDate(new Date());
    d.setDate(d.getDate() + hourOffset);
    return d;
  }, [hourOffset]);
  const hourTargetKey = useMemo(() => wallClockDayKey(hourTargetDate), [hourTargetDate]);

  // Chart aggregates are computed server-side over exact date ranges, so a
  // busy gym never loses older months to a fixed log-fetch limit.
  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({
      year: String(dayYear),
      month: String(dayMonth + 1),
      day: hourTargetKey,
    });
    api.get<DashboardActivity>(`/dashboard/activity?${params}`)
      .then(res => { if (!cancelled) setActivity(res.data); })
      .catch(() => { /* keep previous chart data on a transient failure */ });
    return () => { cancelled = true; };
    // `updated` refreshes charts after the manual "Yangilash" button.
  }, [dayYear, dayMonth, hourTargetKey, updated]);

  // Monthly chart (last 12 months).
  const monthData = useMemo<MonthBucket[]>(() => (
    (activity?.monthly ?? []).map(item => {
      const label = new Date(item.year, item.month - 1, 1)
        .toLocaleString('uz-UZ', { month: 'short', year: '2-digit' });
      return { month: label, checkIns: item.checkIns, newMembers: item.newMembers };
    })
  ), [activity]);

  // Daily chart for the selected month.
  const dayData = useMemo<DayBucket[]>(() => {
    if (!activity || activity.daily.year !== dayYear || activity.daily.month !== dayMonth + 1) {
      return emptyDayBuckets(dayYear, dayMonth);
    }
    return emptyDayBuckets(dayYear, dayMonth).map((bucket, i) => ({
      ...bucket,
      checkIns: activity.daily.counts[i] ?? 0,
    }));
  }, [activity, dayYear, dayMonth]);

  // Hourly chart for the selected day (6:00-22:00 for readability).
  const hourData = useMemo<HourBucket[]>(() => {
    const counts = activity && activity.hourly.date === hourTargetKey
      ? activity.hourly.counts
      : [];
    return Array.from({ length: 24 }, (_, h) => ({
      hour: `${h}`,
      entries: counts[h] ?? 0,
    })).filter(b => {
      const h = Number(b.hour);
      return h >= 6 && h <= 22;
    });
  }, [activity, hourTargetKey]);

  // Navigation helpers
  const dayMonthLabel = useMemo(() => new Date(dayYear, dayMonth, 1).toLocaleString('uz-UZ', { month: 'long', year: 'numeric' }), [dayYear, dayMonth]);
  const isCurrentMonth = dayMonth === nowTashkent.getMonth() && dayYear === nowTashkent.getFullYear();

  const prevDayMonth = () => {
    if (dayMonth === 0) { setDayMonth(11); setDayYear(y => y - 1); }
    else setDayMonth(m => m - 1);
  };
  const nextDayMonth = () => {
    if (isCurrentMonth) return;
    if (dayMonth === 11) { setDayMonth(0); setDayYear(y => y + 1); }
    else setDayMonth(m => m + 1);
  };

  const hourDateLabel = useMemo(() => {
    if (hourOffset === 0) return 'Bugun';
    if (hourOffset === -1) return 'Kecha';
    return hourTargetDate.toLocaleDateString('uz-UZ', { day: 'numeric', month: 'short' });
  }, [hourOffset, hourTargetDate]);

  const peakHour = hourData.reduce<HourBucket | null>((a, b) => (!a || b.entries > a.entries) ? b : a, null);

  const pieData = [
    { name: 'Faol',        value: stats.active,  fill: '#22c55e' },
    { name: 'Muzlatilgan', value: stats.frozen,  fill: '#3b82f6' },
    { name: 'Tugagan',     value: stats.expired, fill: '#f43f5e' },
  ].filter(d => d.value > 0);

  const activeRate = stats.total > 0 ? Math.round((stats.active / stats.total) * 100) : 0;

  if (!mounted) return null;

  return (
    <div className="space-y-5 pb-12 max-w-7xl mx-auto">

      {/* ── Header ──────────────────────────────────────────── */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-sm text-muted-foreground mt-0.5" suppressHydrationWarning>
            {toTashkentDate(updated).toLocaleDateString('uz-UZ', { weekday: 'long', day: 'numeric', month: 'long' })}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <div className={`flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border
            ${connected
              ? 'border-emerald-200 text-emerald-700 bg-emerald-50 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-400'
              : 'border-border text-muted-foreground bg-muted/50'}`}>
            {connected
              ? <><span className="relative flex h-1.5 w-1.5"><span className="animate-ping absolute h-full w-full rounded-full bg-emerald-500 opacity-75"/><span className="relative h-1.5 w-1.5 rounded-full bg-emerald-500"/></span>Jonli</>
              : <><WifiOff size={11}/> Oflayn</>}
          </div>
          <span className="hidden sm:flex items-center gap-1.5 text-xs text-muted-foreground px-3 py-1.5 rounded-lg border border-border bg-muted/30" suppressHydrationWarning>
            <Clock size={11}/> {toTashkentDate(updated).toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' })}
          </span>
          <button onClick={() => load(true)} disabled={spinning}
            className="flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg border border-border bg-background hover:bg-muted/50 transition-colors disabled:opacity-50">
            <RefreshCw size={11} className={spinning ? 'animate-spin' : ''}/> Yangilash
          </button>
        </div>
      </div>

      {/* ── KPI Cards ───────────────────────────────────────── */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: 'Jami mijozlar',     val: stats.total,      icon: Users,        note: `${stats.active} faol`, accent: '#3b82f6', iconBg: 'bg-blue-50 dark:bg-blue-950/40',     iconColor: 'text-blue-600 dark:text-blue-400' },
          { label: 'Faol mijozlar',     val: stats.active,     icon: CheckCircle,  note: `${activeRate}% faollik`, accent: '#22c55e', iconBg: 'bg-emerald-50 dark:bg-emerald-950/40', iconColor: 'text-emerald-600 dark:text-emerald-400' },
          { label: 'Kunlik tashriflar', val: stats.todayTotal, icon: TrendingUp,   note: 'Bugun jami kirish',   accent: '#8b5cf6', iconBg: 'bg-violet-50 dark:bg-violet-950/40',  iconColor: 'text-violet-600 dark:text-violet-400' },
          { label: 'Yuz tanish',        val: stats.todayIn,    icon: Activity,     note: 'Bugun avtomatik',     accent: '#f59e0b', iconBg: 'bg-amber-50 dark:bg-amber-950/40',    iconColor: 'text-amber-600 dark:text-amber-400' },
        ].map((k, i) => (
          <div key={i} className="rounded-xl border border-border bg-card p-5 relative overflow-hidden">
            <div className="absolute inset-x-0 top-0 h-0.5 rounded-t-xl" style={{ background: k.accent }} />
            <div className="flex items-center justify-between mb-4">
              <p className="text-sm font-medium text-muted-foreground">{k.label}</p>
              <div className={`rounded-lg p-2 ${k.iconBg}`}>
                <k.icon size={16} className={k.iconColor} />
              </div>
            </div>
            <p className="text-3xl font-bold tracking-tight">
              {loading ? <Sk className="h-8 w-16" /> : <AnimatedNumber value={k.val} />}
            </p>
            <p className="mt-1.5 text-xs text-muted-foreground">{k.note}</p>
          </div>
        ))}
      </div>

      {/* ── Live Gym Occupancy (Zaldagi Faol Odamlar) ───────────── */}
      <LiveOccupancy />

      {/* ── Monthly Overview ─────────────────────────────────── */}
      <div className="rounded-xl border border-border bg-card p-5">
        <div className="flex items-center justify-between mb-5">
          <div>
            <h2 className="font-semibold text-base">Oylik Ko'rinish</h2>
            <p className="text-xs text-muted-foreground mt-0.5">Oxirgi 1 yil — tashriflar va yangi mijozlar</p>
          </div>
          <div className="flex items-center gap-4 text-xs text-muted-foreground">
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-violet-500 inline-block"/>Tashriflar</span>
            <span className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-sm bg-emerald-500 inline-block"/>Yangi mijozlar</span>
          </div>
        </div>
        {loading ? <Sk className="h-48 w-full" /> : (
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={monthData} margin={{ top: 4, right: 4, left: -24, bottom: 0 }} barCategoryGap="20%">
                <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                <XAxis dataKey="month" axisLine={false} tickLine={false}
                  tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} dy={8} />
                <YAxis axisLine={false} tickLine={false} allowDecimals={false}
                  tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} />
                <Tooltip contentStyle={{ backgroundColor: 'hsl(var(--card))', border: '1px solid hsl(var(--border))', borderRadius: '10px', fontSize: 13 }}
                  cursor={{ fill: 'hsl(var(--muted))' }} />
                <Bar dataKey="checkIns"  name="Tashriflar"     fill="#8b5cf6" radius={[3, 3, 0, 0]} maxBarSize={22} />
                <Bar dataKey="newMembers" name="Yangi mijozlar" fill="#22c55e" radius={[3, 3, 0, 0]} maxBarSize={22} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </div>


      {/* ── Daily + Hourly ───────────────────────────────────── */}
      <div className="grid gap-5 lg:grid-cols-2">

        {/* Daily chart with month navigation */}
        <div className="rounded-xl border border-border bg-card p-5">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="font-semibold text-base">Kunlik Tashriflar</h2>
              <p className="text-xs text-muted-foreground mt-0.5 capitalize">{dayMonthLabel}</p>
            </div>
            <PeriodNav
              label={new Date(dayYear, dayMonth, 1).toLocaleString('uz-UZ', { month: 'short', year: '2-digit' })}
              onPrev={prevDayMonth}
              onNext={nextDayMonth}
              disableNext={isCurrentMonth}
            />
          </div>
          {loading ? <Sk className="h-48 w-full" /> : (
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={dayData} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                  <XAxis dataKey="day" axisLine={false} tickLine={false}
                    tick={{ fontSize: 10, fill: 'hsl(var(--muted-foreground))' }} dy={6}
                    interval={2} />
                  <YAxis axisLine={false} tickLine={false} allowDecimals={false}
                    tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} />
                  <Tooltip contentStyle={{ backgroundColor: 'hsl(var(--card))', border: '1px solid hsl(var(--border))', borderRadius: '10px', fontSize: 13 }}
                    cursor={{ fill: 'hsl(var(--muted))' }}
                    labelFormatter={(l) => `${dayYear}-${String(dayMonth+1).padStart(2,'0')}-${String(l).padStart(2,'0')}`}
                  />
                  <Bar dataKey="checkIns" name="Tashriflar" radius={[4, 4, 0, 0]} maxBarSize={32}>
                    {dayData.map((d, i) => {
                      const isCurrentDay = isCurrentMonth && (i + 1) === nowTashkent.getDate();
                      return <Cell key={i} fill={isCurrentDay ? '#3b82f6' : '#3b82f640'} />;
                    })}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Hourly chart with date navigation */}
        <div className="rounded-xl border border-border bg-card p-5">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h2 className="font-semibold text-base">Soatlik Tashriflar</h2>
              <p className="text-xs text-muted-foreground mt-0.5">
                {hourTargetDate.toLocaleDateString('uz-UZ', { day: 'numeric', month: 'long' })}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {peakHour && peakHour.entries > 0 && (
                <span className="text-[11px] text-muted-foreground border border-border rounded-md px-2 py-1">
                  Peak: <strong>{peakHour.hour}:00</strong>
                </span>
              )}
              <PeriodNav
                label={hourDateLabel}
                onPrev={() => setHourOffset(o => o - 1)}
                onNext={() => setHourOffset(o => Math.min(o + 1, 0))}
                disableNext={hourOffset >= 0}
              />
            </div>
          </div>
          {loading ? <Sk className="h-48 w-full" /> : (
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={hourData} margin={{ top: 4, right: 4, left: -24, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="hsl(var(--border))" />
                  <XAxis dataKey="hour" axisLine={false} tickLine={false}
                    tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} dy={8} />
                  <YAxis axisLine={false} tickLine={false} allowDecimals={false}
                    tick={{ fontSize: 11, fill: 'hsl(var(--muted-foreground))' }} />
                  <Tooltip contentStyle={{ backgroundColor: 'hsl(var(--card))', border: '1px solid hsl(var(--border))', borderRadius: '10px', fontSize: 12 }}
                    cursor={{ fill: 'hsl(var(--muted))' }}
                    labelFormatter={(l) => `${l}:00 – ${l}:59`}
                  />
                  <Bar dataKey="entries" name="Tashrif" radius={[4, 4, 0, 0]} maxBarSize={36}>
                    {hourData.map((h, i) => (
                      <Cell key={i}
                        fill={peakHour && h.entries === peakHour.entries && h.entries > 0 ? '#22c55e' : '#22c55e30'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* ── Pie + Expiring ───────────────────────────────────── */}
      <div className="grid gap-5 lg:grid-cols-2">

        {/* Pie */}
        <div className="rounded-xl border border-border bg-card p-5">
          <div className="mb-4">
            <h2 className="font-semibold text-base">Holat Taqsimoti</h2>
            <p className="text-xs text-muted-foreground mt-0.5">Jami {stats.total} mijoz</p>
          </div>
          {loading ? <Sk className="h-48 w-full" /> : stats.total === 0 ? (
            <div className="h-48 flex items-center justify-center text-sm text-muted-foreground">Ma'lumot yo'q</div>
          ) : (
            <div className="flex items-center gap-6">
              <div className="h-44 w-44 shrink-0">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie data={pieData} cx="50%" cy="50%" innerRadius={48} outerRadius={68}
                      paddingAngle={3} dataKey="value" strokeWidth={0}>
                      {pieData.map((e, i) => <Cell key={i} fill={e.fill} />)}
                    </Pie>
                    <Tooltip contentStyle={{ backgroundColor: 'hsl(var(--card))', border: '1px solid hsl(var(--border))', borderRadius: '10px', fontSize: 13 }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="flex-1 space-y-3">
                {pieData.map((d, i) => (
                  <div key={i}>
                    <div className="flex items-center justify-between text-sm mb-1.5">
                      <span className="flex items-center gap-2 font-medium">
                        <span className="h-2.5 w-2.5 rounded-full" style={{ background: d.fill }} />
                        {d.name}
                      </span>
                      <span className="font-bold">{d.value}</span>
                    </div>
                    <div className="h-1.5 w-full rounded-full bg-muted overflow-hidden">
                      <div className="h-full rounded-full transition-all duration-700"
                        style={{ width: `${stats.total > 0 ? Math.round((d.value / stats.total) * 100) : 0}%`, background: d.fill }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Expiring */}
        <div className="rounded-xl border border-border bg-card p-5 flex flex-col" style={{ maxHeight: '300px' }}>
          <div className="flex items-center justify-between mb-4 shrink-0">
            <div>
              <h2 className="font-semibold text-base flex items-center gap-2">
                <Calendar size={15} className="text-orange-500" /> 7 Kunda Tugaydiganlar
              </h2>
              <p className="text-xs text-muted-foreground mt-0.5">Obunasi tugash arafasida</p>
            </div>
            {expiring.length > 0 && (
              <span className="text-xs font-semibold px-2.5 py-1 rounded-lg border border-orange-200 bg-orange-50 text-orange-600 dark:border-orange-800 dark:bg-orange-950/40 dark:text-orange-400">
                {expiring.length} kishi
              </span>
            )}
          </div>
          <div className="flex-1 overflow-y-auto space-y-1 -mr-1 pr-1">
            {loading ? (
              Array.from({ length: 3 }).map((_, i) => <Sk key={i} className="h-11 w-full" />)
            ) : expiring.length === 0 ? (
              <div className="flex flex-col items-center justify-center gap-2 text-muted-foreground py-8">
                <CheckCircle size={24} className="opacity-30 text-emerald-500" />
                <p className="text-sm">7 kun xavfsiz — hech kim tugamaydi</p>
              </div>
            ) : expiring.map(e => {
              const today = e.daysLeft === 0, urgent = e.daysLeft <= 2;
              return (
                <Link href={`/members/detail?id=${e.id}`} key={e.id}
                  className="flex items-center gap-3 px-3 py-2 rounded-lg hover:bg-muted/50 transition-colors">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-muted text-sm font-bold text-muted-foreground">
                    {e.full_name.charAt(0).toUpperCase()}
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-sm font-medium truncate">{e.full_name}</p>
                    <p className="text-xs text-muted-foreground">{e.phone}</p>
                  </div>
                  <span className={`shrink-0 text-xs font-semibold px-2 py-1 rounded-lg border
                    ${today  ? 'border-red-200 text-red-600 bg-red-50 dark:border-red-800 dark:bg-red-950/40 dark:text-red-400'
                    : urgent ? 'border-orange-200 text-orange-600 bg-orange-50 dark:border-orange-800 dark:bg-orange-950/40 dark:text-orange-400'
                    :          'border-border text-muted-foreground bg-muted/40'}`}>
                    {today ? 'Bugun' : `${e.daysLeft} kun`}
                  </span>
                </Link>
              );
            })}
          </div>
        </div>
      </div>

      {/* ── Live Feed ─────────────────────────────────────────── */}
      <div className="rounded-xl border border-border bg-card p-5 flex flex-col" style={{ maxHeight: '440px' }}>
        <div className="flex items-center justify-between mb-4 shrink-0">
          <div>
            <h2 className="font-semibold text-base flex items-center gap-2">
              <Activity size={16} className="text-muted-foreground" /> So'nggi Tashriflar
            </h2>
            <p className="text-xs text-muted-foreground mt-0.5">Turniketdan kim, qachon o'tgani</p>
          </div>
          <Link href="/history" className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground transition-colors">
            Barcha loglar <ArrowRight size={11} />
          </Link>
        </div>
        <div className="flex-1 overflow-y-auto space-y-0.5 -mr-1 pr-1">
          {loading ? (
            Array.from({ length: 6 }).map((_, i) => <Sk key={i} className="h-11 w-full" />)
          ) : liveEvts.length === 0 ? (
            <div className="flex flex-col items-center justify-center gap-2 text-muted-foreground py-10">
              <Activity size={28} className="opacity-30" /><p className="text-sm">Hali hech qanday tashrif yo'q</p>
            </div>
          ) : liveEvts.map((ev, idx) => {
            const meta = EVENT_META[ev.event_type ?? ''] ?? EVENT_META['DENIED_UNKNOWN'];
            const Icon = meta.icon;
            const isNew = ev._id.startsWith('ws-');
            const evDate = new Date(ev.timestamp);
            const todayCheck = isToday(ev.timestamp);
            const timeStr = evDate.toLocaleTimeString('uz-UZ', { hour: '2-digit', minute: '2-digit' });
            const dateStr = todayCheck
              ? timeStr
              : evDate.toLocaleDateString('uz-UZ', { day: 'numeric', month: 'short' }) + ', ' + timeStr;
            return (
              <div key={ev._id} className={`flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors ${isNew ? 'bg-primary/5 border border-primary/10' : idx === 0 ? 'bg-muted/50' : 'hover:bg-muted/30'}`}>
                <div className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${meta.cls}`}>
                  <Icon size={13} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-1.5">
                    <p className="text-sm font-medium truncate leading-tight">
                      {ev.member?.full_name || (ev.type === 'manual_open_alert' ? "Qo'lda ochildi" : "Noma'lum")}
                    </p>
                    {isNew && <span className="shrink-0 text-[9px] font-bold bg-primary text-primary-foreground rounded px-1 py-0.5 uppercase tracking-wide">Yangi</span>}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {ev.event_type === 'FACE_VERIFIED'
                      ? (ev.direction === 'OUT' ? 'Chiqish' : 'Kirish')
                      : meta.label}
                  </p>
                </div>
                <span className="text-[11px] text-muted-foreground shrink-0 text-right" suppressHydrationWarning>
                  {dateStr}
                </span>
              </div>
            );
          })}
        </div>
      </div>

    </div>
  );
}
