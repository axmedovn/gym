'use client';
import { useEffect } from 'react';
import { AlertTriangle, CheckCircle, XCircle, User } from 'lucide-react';
import { LiveEvent } from '@/lib/types';
import { API_BASE_URL } from '@/lib/api';
import { formatDate, formatDateTime } from '@/lib/utils';
import { useLanguage } from '@/lib/i18n';

interface LiveEventCardProps {
  event: LiveEvent;
  onDismiss: () => void;
}

export function LiveEventCard({ event, onDismiss }: LiveEventCardProps) {
  const { t, lang } = useLanguage();
  const isManual = event.type === 'manual_open_alert';
  const isSuccess = event.event_type === 'FACE_VERIFIED';
  const isDenied = event.event_type?.includes('DENIED');

  useEffect(() => {
    const timer = setTimeout(onDismiss, isManual ? 15000 : 8000);
    return () => clearTimeout(timer);
  }, [onDismiss, isManual]);

  const borderClass = isManual
    ? 'border-amber-500 glow-amber'
    : isSuccess
    ? 'border-green-500 glow-green'
    : 'border-red-500 glow-red';

  const iconEl = isManual ? (
    <AlertTriangle className="text-amber-400" size={48} />
  ) : isSuccess ? (
    <CheckCircle className="text-green-400" size={48} />
  ) : (
    <XCircle className="text-red-400" size={48} />
  );

  const title = isManual
    ? t('card.manual')
    : isSuccess
    ? (event.direction === 'OUT' ? t('card.exit') : t('card.granted'))
    : isDenied
    ? t('card.denied')
    : t('card.unknown');

  const bgClass = isManual
    ? 'bg-amber-950/60'
    : isSuccess
    ? 'bg-green-950/60'
    : 'bg-red-950/60';

  return (
    <div
      className={`animate-slide-in-right border-2 ${borderClass} ${bgClass} rounded-xl p-6 w-full max-w-md backdrop-blur-sm`}
    >
      <div className="flex items-start gap-4">
        {/* Snapshot / Avatar */}
        <div className="flex-shrink-0 w-20 h-20 rounded-lg overflow-hidden bg-secondary flex items-center justify-center">
          {event.snapshot_url ? (
            <img
              src={`${API_BASE_URL}${event.snapshot_url}`}
              alt={t('journal.col.snapshot')}
              className="w-full h-full object-cover"
            />
          ) : event.member?.photo_url ? (
            <img
              src={`${API_BASE_URL}${event.member.photo_url}`}
              alt={event.member.full_name}
              className="w-full h-full object-cover"
            />
          ) : (
            <User size={32} className="text-muted-foreground" />
          )}
        </div>

        {/* Info */}
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">{iconEl}<span className="font-bold text-lg">{title}</span></div>

          {event.member && (
            <div className="space-y-0.5">
              <p className="text-xl font-semibold truncate">{event.member.full_name}</p>
              {event.member.end_date && (
                <p className="text-sm text-muted-foreground">
                  {t('card.expires')} {formatDate(event.member.end_date, lang)}
                </p>
              )}
              {event.member.remaining_visits !== null && event.member.remaining_visits !== undefined && (
                <p className="text-sm text-muted-foreground">
                  {t('card.visitsLeft')} {event.member.remaining_visits}
                </p>
              )}
            </div>
          )}

          {isManual && (
            <div className="mt-2">
              <p className="text-amber-300 text-sm font-medium">{t('card.logged')}</p>
              {event.admin_name && (
                <p className="text-sm text-muted-foreground">{t('card.admin')} {event.admin_name}</p>
              )}
            </div>
          )}

          <p className="text-xs text-muted-foreground mt-2">
            {event.timestamp ? formatDateTime(event.timestamp, lang) : ''}
          </p>
        </div>

        <button
          onClick={onDismiss}
          className="text-muted-foreground hover:text-foreground text-xs ml-2 shrink-0"
        >
          ✕
        </button>
      </div>
    </div>
  );
}
