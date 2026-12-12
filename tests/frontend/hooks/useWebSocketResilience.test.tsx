import { renderHook, act, waitFor } from "@testing-library/react";
import { installMockWebSocket, MockWebSocket } from "../test-utils";
import { useWebSocket } from "@/lib/useWebSocket";

describe("useWebSocket resilience", () => {
  beforeEach(() => {
    installMockWebSocket();
    vi.useRealTimers();
  });

  it("reports reconnecting when the socket closes unexpectedly", async () => {
    const { result } = renderHook(() => useWebSocket("ws://test/ws", () => undefined));
    await waitFor(() => expect(result.current.status).toBe("connected"));
    act(() => {
      MockWebSocket.instances[0].onclose?.();
    });
    await waitFor(() => expect(result.current.status).toBe("reconnecting"));
  });

  it("opens a new socket after a close (backoff reconnect)", async () => {
    renderHook(() => useWebSocket("ws://test/ws", () => undefined));
    await waitFor(() => expect(MockWebSocket.instances).toHaveLength(1));
    act(() => {
      MockWebSocket.instances[0].onclose?.();
    });
    // Backoff starts at 500 ms.
    await waitFor(() => expect(MockWebSocket.instances.length).toBeGreaterThanOrEqual(2), {
      timeout: 2000,
    });
  });
});
