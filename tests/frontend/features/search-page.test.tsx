import { screen, waitFor } from "@testing-library/react";
import { ConnectionProvider } from "@/lib/connection";
import { SearchPage } from "@/features/flights/SearchPage";
import { installMockWebSocket, renderWithProviders } from "../test-utils";

describe("SearchPage initial load", () => {
  beforeEach(() => {
    installMockWebSocket();
  });

  it("fetches only the default-filtered flights on entry, never the whole catalog", async () => {
    const urls: string[] = [];
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    (globalThis as any).fetch = vi.fn().mockImplementation((input: string) => {
      urls.push(String(input));
      return Promise.resolve({ ok: true, status: 200, json: async () => [] });
    });

    renderWithProviders(
      <ConnectionProvider>
        <SearchPage />
      </ConnectionProvider>,
    );

    await screen.findByText(/no hay vuelos/i);

    await waitFor(() => expect(urls.length).toBeGreaterThan(0));
    const searchUrls = urls.filter((u) => u.includes("/api/flights"));
    expect(searchUrls).toHaveLength(1);
    expect(searchUrls[0]).toContain("origin=BOG");
    expect(searchUrls[0]).toMatch(/date=\d{4}-\d{2}-\d{2}/);
  });
});
