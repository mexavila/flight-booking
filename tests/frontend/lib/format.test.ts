import { bogotaToday, formatDate, formatTime } from "@/lib/format";

describe("Bogotá date and time formatting", () => {
  it("uses the Bogotá calendar day when UTC is already the next day", () => {
    const now = new Date("2026-12-13T04:30:00Z");

    expect(bogotaToday(now)).toBe("2026-12-12");
    expect(formatDate(now.toISOString())).toMatch(/12.*dic.*2026/i);
    expect(formatTime(now.toISOString())).toContain("23:30");
  });
});
