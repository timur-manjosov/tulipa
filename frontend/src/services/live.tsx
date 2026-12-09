/**
 * Live updates via WebSocket with automatic reconnect (exponential backoff + jitter).
 * Components subscribe to event types; data hooks reload when relevant events arrive.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

export interface LiveEvent {
  type: string;
  data: Record<string, unknown>;
}

type Listener = (event: LiveEvent) => void;

interface LiveState {
  connected: boolean;
  subscribe: (fn: Listener) => () => void;
}

const LiveContext = createContext<LiveState>({ connected: false, subscribe: () => () => undefined });

/** The server sends at least a ping every 25 s; silence for longer means the connection hangs. */
export const STALE_AFTER_MS = 60_000;

export function isStale(lastMessageAt: number, now: number): boolean {
  return now - lastMessageAt > STALE_AFTER_MS;
}

export function nextDelay(attempt: number): number {
  const base = Math.min(30_000, 1000 * 2 ** attempt);
  return base / 2 + Math.random() * (base / 2);
}

export function LiveProvider({ children, enabled }: { children: ReactNode; enabled: boolean }) {
  const [connected, setConnected] = useState(false);
  const listeners = useRef(new Set<Listener>());

  useEffect(() => {
    if (!enabled) return;
    let socket: WebSocket | null = null;
    let attempt = 0;
    let timer: number | undefined;
    let stopped = false;
    let lastMessageAt = 0;

    // "Live verbunden" only while messages actually arrive: an open but silent socket
    // (sleeping laptop, broken proxy) is closed and reconnected.
    const watchdog = window.setInterval(() => {
      if (socket?.readyState === WebSocket.OPEN && isStale(lastMessageAt, Date.now())) {
        setConnected(false);
        socket.close();
      }
    }, 10_000);

    const connect = () => {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${scheme}://${window.location.host}/api/ws`);
      socket.onopen = () => {
        attempt = 0;
        lastMessageAt = Date.now();
      };
      socket.onmessage = (message) => {
        lastMessageAt = Date.now();
        // Connected once the server has really answered (hello/ping/event), not on "open".
        setConnected(true);
        try {
          const event = JSON.parse(String(message.data)) as LiveEvent;
          for (const fn of listeners.current) fn(event);
        } catch {
          // ignore malformed messages
        }
      };
      socket.onclose = () => {
        setConnected(false);
        if (stopped) return;
        timer = window.setTimeout(connect, nextDelay(attempt++));
      };
      socket.onerror = () => socket?.close();
    };
    connect();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
      window.clearInterval(watchdog);
      socket?.close();
    };
  }, [enabled]);

  const subscribe = useCallback((fn: Listener) => {
    listeners.current.add(fn);
    return () => {
      listeners.current.delete(fn);
    };
  }, []);
  const value = useMemo<LiveState>(() => ({ connected, subscribe }), [connected, subscribe]);
  return <LiveContext.Provider value={value}>{children}</LiveContext.Provider>;
}

export function useLive(): LiveState {
  return useContext(LiveContext);
}

export function useLiveEvent(types: string[], fn: Listener): void {
  const { subscribe } = useLive();
  const fnRef = useRef(fn);
  fnRef.current = fn;
  const key = types.join(",");
  useEffect(
    () =>
      subscribe((event) => {
        if (key.split(",").includes(event.type)) fnRef.current(event);
      }),
    [subscribe, key],
  );
}
