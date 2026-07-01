"use client";

import { useCallback, useEffect, useRef, useState } from "react";

export interface MlopsStreamUpdate {
  status: string;
  message?: string;
  progress?: string;
  endpoint_url?: string;
  public_ip?: string;
  expires_at?: string;
  score?: string;
  detail?: string;
  [key: string]: string | undefined;
}

const WS_BASE_URL =
  process.env.NEXT_PUBLIC_BACKEND_WS_URL || "ws://localhost:8000";

// while the latest status is one of these the work is still running.
const INFLIGHT = new Set(["pending", "grading", "provisioning"]);

const PATHS = {
  vm: "/mlops/vm/stream",
  verdict: "/mlops/verdict/stream",
} as const;

export function useMlopsStream(kind: keyof typeof PATHS) {
  const [data, setData] = useState<MlopsStreamUpdate | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const wsRef = useRef<WebSocket | null>(null);
  const isTerminalRef = useRef(false);

  const disconnect = useCallback(() => {
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
    isTerminalRef.current = false;
    setIsStreaming(false);
  }, []);

  // close the socket on unmount.
  useEffect(() => () => disconnect(), [disconnect]);

  const connect = useCallback(
    (resourceId: string, accessToken: string) => {
      if (wsRef.current) wsRef.current.close();
      isTerminalRef.current = false;
      setData(null);
      setError(null);
      setIsStreaming(true);

      const url = `${WS_BASE_URL}${PATHS[kind]}/${resourceId}?token=${encodeURIComponent(accessToken)}`;
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onmessage = (event) => {
        try {
          const message = JSON.parse(event.data);
          if (message.type === "heartbeat") return;
          const payload = message.data as MlopsStreamUpdate;
          setData(payload);
          if (!INFLIGHT.has(payload.status)) {
            isTerminalRef.current = true;
            setIsStreaming(false);
            ws.close();
            wsRef.current = null;
          }
        } catch {
          /* ignore malformed frames */
        }
      };

      ws.onerror = () => {
        setError("Connection to the stream failed");
        setIsStreaming(false);
        wsRef.current = null;
      };

      ws.onclose = () => {
        if (!isTerminalRef.current) setIsStreaming(false);
        wsRef.current = null;
      };
    },
    [kind],
  );

  return { data, isStreaming, error, connect, disconnect };
}
