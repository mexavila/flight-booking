import { useEffect, useRef, useState } from "react";
import { WsClient, type ConnectionStatus, type RealtimeEvent } from "@/lib/ws";

export interface UseWebSocketResult {
  status: ConnectionStatus;
}

/**
 * One WebSocket for the component lifetime. Reconnects with backoff (handled by WsClient)
 * and invokes `onEvent` for every non-control frame. Always cleans up on unmount
 * (guards against StrictMode double-mount).
 */
export function useWebSocket(url: string, onEvent: (event: RealtimeEvent) => void): UseWebSocketResult {
  const [status, setStatus] = useState<ConnectionStatus>("connecting");
  const handlerRef = useRef(onEvent);
  handlerRef.current = onEvent;

  useEffect(() => {
    const client = new WsClient({
      url,
      onEvent: (event) => handlerRef.current(event),
      onStatus: setStatus,
    });
    client.connect();
    return () => client.close();
  }, [url]);

  return { status };
}
