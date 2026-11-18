'use client';
import { useState, useCallback, useRef, useEffect } from 'react';
import { useWebSocket } from '@/hooks/use-websocket';
import { LiveEventCard } from '@/components/live-event-card';
import { LiveEvent } from '@/lib/types';
import { Wifi, WifiOff, Tv2 } from 'lucide-react';
import { useLanguage } from '@/lib/i18n';

type EventWithId = LiveEvent & { _id: string };

export default function LivePage() {
  const { t } = useLanguage();
  const [events, setEvents] = useState<EventWithId[]>([]);
  const idCounter = useRef(0);
  const audioCtxRef = useRef<AudioContext | null>(null);

  // Release the audio device when leaving the live monitor page.
  useEffect(() => {
    return () => {
      const ctx = audioCtxRef.current;
      audioCtxRef.current = null;
      if (ctx && ctx.state !== 'closed') {
        void ctx.close().catch(() => undefined);
      }
    };
  }, []);

  const playCue = useCallback((event: LiveEvent) => {
    if (typeof window === 'undefined') return;
    try {
      const AudioCtx = window.AudioContext
        || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!AudioCtx) return;

      let ctx = audioCtxRef.current;
      if (!ctx || ctx.state === 'closed') {
        ctx = new AudioCtx();
        audioCtxRef.current = ctx;
      }
      if (ctx.state === 'suspended') {
        void ctx.resume().catch(() => undefined);
      }

      const osc = ctx.createOscillator();
      const gain = ctx.createGain();
      osc.connect(gain);
      gain.connect(ctx.destination);
      if (event.event_type === 'FACE_VERIFIED') {
        osc.frequency.value = 880;
        gain.gain.setValueAtTime(0.1, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.3);
      } else if (event.type === 'manual_open_alert') {
        osc.frequency.value = 440;
        gain.gain.setValueAtTime(0.2, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.8);
      } else {
        osc.frequency.value = 220;
        gain.gain.setValueAtTime(0.15, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.5);
      }
      osc.start(ctx.currentTime);
      osc.stop(ctx.currentTime + 1);
      osc.onended = () => {
        try {
          osc.disconnect();
          gain.disconnect();
        } catch {}
      };
    } catch {
      // Audio is a nice-to-have; never let it break the live feed.
    }
  }, []);

  const handleMessage = useCallback((data: unknown) => {
    const event = data as LiveEvent;
    if (event.type === 'ping') return;
    // Only turnstile/access events belong on the live monitor; occupancy and
    // hardware-sync broadcasts would otherwise render as unknown cards.
    if (event.type !== 'access_event' && event.type !== 'manual_open_alert') return;
    const id = String(++idCounter.current);
    setEvents((prev) => [{ ...event, _id: id }, ...prev.slice(0, 9)]);
    playCue(event);
  }, [playCue]);

  const { connected } = useWebSocket(handleMessage);

  return (
    <div className="min-h-screen bg-background flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-border bg-card">
        <div className="flex items-center gap-3">
          <Tv2 className="text-primary" size={24} />
          <h1 className="text-xl font-bold">{t('live.title')}</h1>
        </div>
        <div className="flex items-center gap-2">
          {connected ? (
            <><Wifi className="text-green-400" size={18} /><span className="text-green-400 text-sm font-medium">{t('live.connected')}</span></>
          ) : (
            <><WifiOff className="text-red-400" size={18} /><span className="text-red-400 text-sm font-medium">{t('live.reconnecting')}</span></>
          )}
        </div>
      </div>

      {/* Event Feed */}
      <div className="flex-1 flex flex-col items-center justify-start gap-4 p-6 overflow-y-auto">
        {events.length === 0 && (
          <div className="flex-1 flex flex-col items-center justify-center gap-4 text-center">
            <Tv2 size={64} className="text-muted-foreground opacity-30" />
            <p className="text-muted-foreground">{t('live.waiting')}</p>
            <p className="text-xs text-muted-foreground">{t('live.subtext')}</p>
          </div>
        )}
        {events.map((event) => (
          <LiveEventCard
            key={event._id}
            event={event}
            onDismiss={() => setEvents((prev) => prev.filter((e) => e._id !== event._id))}
          />
        ))}
      </div>
    </div>
  );
}
