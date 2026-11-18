'use client';
import { useEffect, useRef, useCallback, useState } from 'react';

function resolveWsBase(): string {
  const configured = process.env.NEXT_PUBLIC_WS_URL;
  if (configured && !/^wss?:\/\/(localhost|127\.0\.0\.1)(:|\/)/i.test(configured)) {
    return configured;
  }
  if (typeof window === 'undefined') {
    return 'ws://localhost:8000/api/v1/ws/live-monitor';
  }
  // HTTPS (production behind Caddy): use the same origin and let the reverse
  // proxy forward /api/v1/ws to the backend.  This also upgrades to wss://.
  if (window.location.protocol === 'https:') {
    return `wss://${window.location.host}/api/v1/ws/live-monitor`;
  }
  // Local dev / LAN over HTTP: Next.js does not proxy WebSocket, so port 8000
  // is used directly.  A phone on the LAN also reaches the backend this way.
  return `ws://${window.location.hostname}:8000/api/v1/ws/live-monitor`;
}

/**
 * Build the authenticated WebSocket URL.  Browsers cannot attach an
 * Authorization header to a WebSocket handshake, so the JWT travels in the
 * `token` query parameter.  Returns null when there is no session.
 */
function buildWsUrl(): string | null {
  if (typeof window === 'undefined') return null;
  const token = localStorage.getItem('gym_token');
  if (!token) return null;
  try {
    const url = new URL(resolveWsBase());
    url.searchParams.set('token', token);
    return url.toString();
  } catch {
    return null;
  }
}

function handleAuthFailure() {
  if (typeof window === 'undefined') return;
  localStorage.removeItem('gym_token');
  localStorage.removeItem('gym_admin');
  if (window.location.pathname !== '/login') {
    window.location.href = '/login';
  }
}

export function useWebSocket(onMessage: (data: unknown) => void) {
  const ws = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<NodeJS.Timeout | null>(null);
  const authFailedRef = useRef(false);
  const [connected, setConnected] = useState(false);
  const mountedRef = useRef(true);
  // Keep onMessage in a ref so connect() doesn't need it as a dependency.
  // This prevents infinite reconnect loops when parent re-renders.
  const onMessageRef = useRef(onMessage);
  useEffect(() => { onMessageRef.current = onMessage; });

  const connect = useCallback(() => {
    if (!mountedRef.current || authFailedRef.current) return;

    const url = buildWsUrl();
    if (!url) return;

    if (reconnectTimer.current) {
      clearTimeout(reconnectTimer.current);
      reconnectTimer.current = null;
    }

    try {
      ws.current = new WebSocket(url);
      ws.current.onopen = () => {
        setConnected(true);
        console.log('[WS] Connected');
      };
      ws.current.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          if (data?.type === 'ping') return;
          if (data?.type === 'auth_error') {
            // Invalid/expired token: stop reconnecting and force a re-login.
            authFailedRef.current = true;
            setConnected(false);
            handleAuthFailure();
            return;
          }
          onMessageRef.current(data);
        } catch {}
      };
      ws.current.onclose = (event) => {
        setConnected(false);
        if (event.code === 1008) {
          authFailedRef.current = true;
          handleAuthFailure();
          return;
        }
        if (mountedRef.current && !authFailedRef.current) {
          reconnectTimer.current = setTimeout(connect, 3000);
        }
      };
      ws.current.onerror = () => {
        ws.current?.close();
      };
    } catch {
      if (mountedRef.current) {
        reconnectTimer.current = setTimeout(connect, 3000);
      }
    }
  }, []); // Empty deps — connect never changes, uses refs internally

  useEffect(() => {
    mountedRef.current = true;
    authFailedRef.current = false;
    connect();
    return () => {
      mountedRef.current = false;
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current);
      ws.current?.close();
    };
  }, [connect]);

  return { connected };
}
