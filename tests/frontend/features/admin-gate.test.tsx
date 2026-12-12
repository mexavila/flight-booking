import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { installMockWebSocket, renderWithProviders } from "../test-utils";
import { AdminGate } from "@/features/admin/AdminGate";
import { clearAdminToken, getAdminToken } from "@/lib/adminApi";

function mockFetch(status: number, body: unknown) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  (globalThis as any).fetch = vi.fn().mockResolvedValue({
    ok: status < 400,
    status,
    json: async () => body,
  });
}

describe("AdminGate", () => {
  beforeEach(() => {
    installMockWebSocket();
    clearAdminToken();
  });

  it("shows the token form and stores the token on success", async () => {
    mockFetch(200, []);
    renderWithProviders(
      <AdminGate>
        <p>contenido protegido</p>
      </AdminGate>,
    );
    expect(screen.getByRole("heading", { name: /panel de administración/i })).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText(/token/i), "admin-dev-token");
    await userEvent.click(screen.getByRole("button", { name: /entrar/i }));
    await waitFor(() => expect(screen.getByText("contenido protegido")).toBeInTheDocument());
    expect(getAdminToken()).toBe("admin-dev-token");
    expect(sessionStorage.getItem("fb_admin_token")).toBe("admin-dev-token");
  });

  it("shows a Spanish message on 401 and clears the token", async () => {
    mockFetch(401, { code: "ADMIN_UNAUTHORIZED", message: "nope" });
    renderWithProviders(
      <AdminGate>
        <p>contenido protegido</p>
      </AdminGate>,
    );
    await userEvent.type(screen.getByLabelText(/token/i), "wrong");
    await userEvent.click(screen.getByRole("button", { name: /entrar/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/token de administración inválido/i);
    expect(getAdminToken()).toBeNull();
  });

  it("explains when the admin area is disabled (404)", async () => {
    mockFetch(404, { code: "ADMIN_DISABLED", message: "off" });
    renderWithProviders(
      <AdminGate>
        <p>contenido protegido</p>
      </AdminGate>,
    );
    await userEvent.type(screen.getByLabelText(/token/i), "any");
    await userEvent.click(screen.getByRole("button", { name: /entrar/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/deshabilitado/i);
  });

  it("does not accept an empty token", async () => {
    renderWithProviders(
      <AdminGate>
        <p>contenido protegido</p>
      </AdminGate>,
    );
    await userEvent.click(screen.getByRole("button", { name: /entrar/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/escribe el token/i);
  });

  it("logs out with the clear button", async () => {
    mockFetch(200, []);
    renderWithProviders(
      <AdminGate>
        <p>contenido protegido</p>
      </AdminGate>,
    );
    await userEvent.type(screen.getByLabelText(/token/i), "admin-dev-token");
    await userEvent.click(screen.getByRole("button", { name: /entrar/i }));
    await screen.findByText("contenido protegido");
    await userEvent.click(screen.getByRole("button", { name: /salir/i }));
    expect(getAdminToken()).toBeNull();
    expect(screen.getByLabelText(/token/i)).toBeInTheDocument();
  });
});
