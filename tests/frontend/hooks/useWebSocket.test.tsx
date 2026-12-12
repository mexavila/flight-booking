import { renderHook, act, waitFor } from "@testing-library/react";
import { installMockWebSocket, MockWebSocket } from "../test-utils";
import { useWebSocket } from "@/lib/useWebSocket";
import type { RealtimeEvent } from "@/lib/ws";

describe("useWebSocket", () => {
  beforeEach(() => installMockWebSocket());

  it("reports connected and forwards events", async () => {
    const events: RealtimeEvent[] = [];
    const { result } = renderHook(() => useWebSocket("ws://test/ws", (e) => events.push(e)));

    await waitFor(() => expect(result.current.status).toBe("connected"));
    act(() => {
      MockWebSocket.instances[0].emit({ type: "flight.updated", flight_id: "", seq: 1, payload: {} });
    });
    expect(events).toHaveLength(1);
    expect(events[0].type).toBe("flight.updated");
  });

  it("ignores pong frames", async () => {
    const events: RealtimeEvent[] = [];
    renderHook(() => useWebSocket("ws://test/ws", (e) => events.push(e)));
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    act(() => {
      MockWebSocket.instances[0].emit({ type: "pong" });
    });
    expect(events).toHaveLength(0);
  });

  it("opens exactly one socket per mount", async () => {
    renderHook(() => useWebSocket("ws://test/ws", () => undefined));
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
  });
});
