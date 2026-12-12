/** Minimal WebSocket client with exponential-backoff reconnect and heartbeat. */

export interface RealtimeEvent {
  type: string;
  flight_id: string;
  seq: number;
  ts?: string;
  payload: Record<string, unknown>;
}

export type ConnectionStatus = "connecting" | "connected" | "reconnecting";

export interface WsClientOptions {
  url: string;
  onEvent: (event: RealtimeEvent) => void;
  onStatus?: (status: ConnectionStatus) => void;
  pingIntervalMs?: number;
}

const MAX_BACKOFF_MS = 8000;

export class WsClient {
  private ws: WebSocket | null = null;
  private backoff = 500;
  private pingTimer: ReturnType<typeof setInterval> | null = null;
  private reconnectTimer: ReturnType<typeof setTimeout> | null = null;
  private closed = false;

  constructor(private readonly options: WsClientOptions) { }

  connect(): void {
    this.closed = false;
    this.options.onStatus?.("connecting");
    const ws = new WebSocket(this.options.url);
    this.ws = ws;

    ws.onopen = () => {
      this.backoff = 500;
      this.options.onStatus?.("connected");
      this.startHeartbeat();
    };
    ws.onmessage = (event: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(event.data) as RealtimeEvent;
        if (parsed.type === "pong") return;
        this.options.onEvent(parsed);
      } catch {
        /* ignore malformed frame */
      }
    };
    ws.onclose = () => {
      this.stopHeartbeat();
      if (this.closed) return;
      this.options.onStatus?.("reconnecting");
      this.scheduleReconnect();
    };
    ws.onerror = () => ws.close();
  }

  private scheduleReconnect(): void {
    if (this.reconnectTimer) return;
    this.reconnectTimer = setTimeout(() => {
      this.reconnectTimer = null;
      this.backoff = Math.min(this.backoff * 2, MAX_BACKOFF_MS);
      this.connect();
    }, this.backoff);
  }

  private startHeartbeat(): void {
    const interval = this.options.pingIntervalMs ?? 20000;
    this.pingTimer = setInterval(() => {
      if (this.ws?.readyState === WebSocket.OPEN) this.ws.send(JSON.stringify({ type: "ping" }));
    }, interval);
  }

  private stopHeartbeat(): void {
    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  close(): void {
    this.closed = true;
    this.stopHeartbeat();
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    this.ws?.close();
    this.ws = null;
  }
}

export function wsFlightsUrl(): string {
  const base = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000";
  return `${base}/ws/flights`;
}

export function flightSeatWsUrl(flightId: string): string {
  const base = import.meta.env.VITE_WS_URL ?? "ws://localhost:8000";
  const session = sessionStorage.getItem("fb_session_id") ?? "anonymous";
  return `${base}/ws/flights/${flightId}?session_id=${encodeURIComponent(session)}`;
}
