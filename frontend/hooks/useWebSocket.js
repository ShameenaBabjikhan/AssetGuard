"use client";

import { useEffect, useRef, useState } from "react";

const WS_BASE_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export function useWebSocket(onEvent) {
  const [connected, setConnected] = useState(false);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  useEffect(() => {
    let ws = null;
    let reconnectTimer = null;
    let unmounted = false;

    const connect = () => {
      if (unmounted) return;
      try {
        ws = new WebSocket(`${WS_BASE_URL}/ws/updates`);
        ws.onopen = () => setConnected(true);
        ws.onclose = () => {
          setConnected(false);
          if (!unmounted) {
            reconnectTimer = setTimeout(connect, 4000);
          }
        };
        ws.onerror = () => {
          setConnected(false);
        };
        ws.onmessage = (evt) => {
          try {
            const parsed = JSON.parse(evt.data);
            if (onEventRef.current) onEventRef.current(parsed);
          } catch {
            // ignore non-JSON frames
          }
        };
      } catch {
        setConnected(false);
      }
    };

    connect();

    return () => {
      unmounted = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (ws) ws.close();
    };
  }, []);

  return { connected };
}
