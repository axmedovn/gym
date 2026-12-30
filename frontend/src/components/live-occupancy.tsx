'use client';
import { useState, useEffect, useCallback } from 'react';
import { OccupancyData, OccupancyMember } from '@/lib/types';
import { api, API_BASE_URL } from '@/lib/api';
import { formatTashkentDate } from '@/lib/utils';
import { useLanguage } from '@/lib/i18n';
import { Users, LogOut, Clock, ShieldCheck, Flame, RefreshCw } from 'lucide-react';

interface LiveOccupancyProps {
  onOccupancyChange?: (count: number) => void;
}

export function LiveOccupancy({ onOccupancyChange }: LiveOccupancyProps) {
  const { t, lang } = useLanguage();
  const [data, setData] = useState<OccupancyData>({
    current_count: 0,
    capacity_limit: 100,
    members: [],
  });
  const [loading, setLoading] = useState(true);
  const [checkingOutId, setCheckingOutId] = useState<string | null>(null);

  const fetchOccupancy = useCallback(async () => {
    try {
      const res = await api.get<OccupancyData>('/hardware/occupancy');
      setData(res.data);
      if (onOccupancyChange) {
        onOccupancyChange(res.data.current_count);
      }
    } catch (e) {
      console.error('Failed to load occupancy data:', e);
    } finally {
      setLoading(false);
    }
  }, [onOccupancyChange]);

  useEffect(() => {
    fetchOccupancy();
    // Auto re-fetch every 30s as a fallback
    const interval = setInterval(fetchOccupancy, 30000);
    return () => clearInterval(interval);
  }, [fetchOccupancy]);

  const handleCheckout = async (member: OccupancyMember) => {
    if (!confirm(t('occupancy.checkoutConfirm', { name: member.full_name }))) return;
    setCheckingOutId(member.id);
    try {
      await api.post(`/hardware/occupancy/${member.id}/checkout`, {});
      setData((prev) => ({
        ...prev,
        current_count: Math.max(0, prev.current_count - 1),
        members: prev.members.filter((m) => m.id !== member.id),
      }));
    } catch (e) {
      alert(t('occupancy.checkoutError'));
    } finally {
      setCheckingOutId(null);
    }
  };

  const percentage = Math.min(100, Math.round((data.current_count / (data.capacity_limit || 100)) * 100));
  const statusColor = percentage >= 80 ? 'text-red-400 bg-red-500/10 border-red-500/30' :
    percentage >= 50 ? 'text-amber-400 bg-amber-500/10 border-amber-500/30' :
    'text-emerald-400 bg-emerald-500/10 border-emerald-500/30';

  const progressBg = percentage >= 80 ? 'bg-red-500' :
    percentage >= 50 ? 'bg-amber-500' :
    'bg-emerald-500';

  return (
    <div className="bg-card border border-border rounded-xl p-5 shadow-sm space-y-4">
      {/* Top Header & Headcount */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-primary/10 text-primary">
            <Users size={20} />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h3 className="font-semibold text-foreground">{t('occupancy.title')}</h3>
              <span className="flex h-2 w-2 relative">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
              </span>
            </div>
            <p className="text-xs text-muted-foreground">{t('occupancy.subtitle')}</p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className={`px-3 py-1.5 rounded-lg border font-mono font-bold text-sm flex items-center gap-1.5 ${statusColor}`}>
            <Flame size={15} />
            <span>{t('occupancy.people', { count: data.current_count, limit: data.capacity_limit })}</span>
            <span className="text-xs font-normal opacity-80">({percentage}%)</span>
          </div>
          <button
            onClick={fetchOccupancy}
            disabled={loading}
            className="p-1.5 text-muted-foreground hover:text-foreground rounded-lg hover:bg-accent transition"
            title={t('general.refresh')}
          >
            <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          </button>
        </div>
      </div>

      {/* Progress Bar */}
      <div className="w-full bg-secondary rounded-full h-2 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${progressBg}`}
          style={{ width: `${percentage}%` }}
        />
      </div>

      {/* Member List Table / Cards */}
      {data.members.length === 0 ? (
        <div className="text-center py-6 border border-dashed border-border rounded-lg">
          <Users size={32} className="mx-auto text-muted-foreground/40 mb-2" />
          <p className="text-sm text-muted-foreground">{t('occupancy.empty')}</p>
        </div>
      ) : (
        <div className="space-y-2 max-h-[280px] overflow-y-auto pr-1">
          {data.members.map((member) => (
            <div
              key={member.id}
              className="flex items-center justify-between p-2.5 rounded-lg bg-secondary/40 hover:bg-secondary/70 border border-border/50 transition gap-3"
            >
              <div className="flex items-center gap-3 min-w-0">
                {member.photo_url ? (
                  /* eslint-disable-next-line @next/next/no-img-element */
                  <img
                    src={`${API_BASE_URL}${member.photo_url}`}
                    alt={member.full_name}
                    className="w-10 h-10 rounded-full object-cover border border-border shrink-0"
                  />
                ) : (
                  <div className="w-10 h-10 rounded-full bg-primary/20 text-primary font-bold flex items-center justify-center shrink-0 text-sm">
                    {member.full_name.slice(0, 2).toUpperCase()}
                  </div>
                )}
                <div className="min-w-0">
                  <p className="font-medium text-sm text-foreground truncate">{member.full_name}</p>
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <span className="truncate">{member.tariff_name}</span>
                    <span>•</span>
                    <span className="font-mono">{member.phone}</span>
                  </div>
                </div>
              </div>

              <div className="flex items-center gap-3 shrink-0">
                <div className="text-right">
                  <div className="flex items-center gap-1 text-xs text-emerald-400 font-medium">
                    <Clock size={12} />
                    <span>{t('occupancy.minutes', { count: member.duration_minutes })}</span>
                  </div>
                  {member.last_entry_at && (
                    <span className="text-[10px] text-muted-foreground">
                      {t('occupancy.enteredAt')} {formatTashkentDate(member.last_entry_at, { hour: '2-digit', minute: '2-digit' }, lang)}
                    </span>
                  )}
                </div>

                <button
                  onClick={() => handleCheckout(member)}
                  disabled={checkingOutId === member.id}
                  className="px-2.5 py-1 text-xs font-medium text-red-400 hover:text-red-300 bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 rounded-md transition flex items-center gap-1"
                  title={t('occupancy.checkoutTitle')}
                >
                  <LogOut size={12} />
                  <span>{checkingOutId === member.id ? '...' : t('occupancy.checkout')}</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
