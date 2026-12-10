import type { AlertEvent } from "@/types";
import { getAccessToken } from "./api";

/** Opens the alert WebSocket and reconnects with a fixed backoff. */
export function connectAlerts(onEvent: (event: AlertEvent) => void): () => void {
  const base = process.env.NEXT_PUBLIC_WS_URL ?? "ws://localhost:8000";
  let socket: WebSocket | null = null;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let closed = false;

  const open = () => {
    const token = getAccessToken();
    if (!token) return;
    socket = new WebSocket(`${base}/api/v1/ws/alerts?token=${encodeURIComponent(token)}`);
    socket.onmessage = (message: MessageEvent<string>) => {
      try {
        onEvent(JSON.parse(message.data) as AlertEvent);
      } catch {
        // ignore malformed frames
      }
    };
    socket.onclose = () => {
      if (!closed) timer = setTimeout(open, 3000);
    };
    socket.onerror = () => socket?.close();
  };

  open();
  return () => {
    closed = true;
    if (timer) clearTimeout(timer);
    socket?.close();
  };
}
