import { describe, expect, it } from "vitest";

import {
  addDays,
  centsToInput,
  daysBetween,
  formatMoney,
  initials,
  monthLabel,
  parseMoney,
  percent,
  relativeDay,
} from "./format";

// Intl puts a no-break space between a currency code and the number.
const plain = (text: string) => text.replace(/\u00a0/g, " ");

describe("money", () => {
  it("formats whole and fractional amounts in the workspace currency", () => {
    expect(plain(formatMoney(840_000, "MYR"))).toBe("MYR 8,400");
    expect(formatMoney(1050, "USD")).toBe("$10.50");
    expect(plain(formatMoney(245_200_000, "MYR", true))).toBe("MYR 2.5M");
  });

  it("parses typed amounts into cents and rejects nonsense", () => {
    expect(parseMoney("1,250.5")).toBe(125_050);
    expect(parseMoney(" 300 ")).toBe(30_000);
    expect(parseMoney("")).toBe(0);
    expect(parseMoney("12.345")).toBeNull();
    expect(parseMoney("-5")).toBeNull();
    expect(parseMoney("abc")).toBeNull();
  });

  it("round-trips cents back into an input value", () => {
    expect(centsToInput(125_050)).toBe("1250.50");
    expect(centsToInput(30_000)).toBe("300");
  });
});

describe("days", () => {
  it("counts calendar days across months and years", () => {
    expect(daysBetween("2026-12-30", "2027-01-02")).toBe(3);
    expect(addDays("2026-12-30", 3)).toBe("2027-01-02");
    expect(addDays("2027-03-01", -1)).toBe("2027-02-28");
  });

  it("describes due dates relative to the workspace's today", () => {
    const today = "2026-12-30";
    expect(relativeDay("2026-12-30", today)).toBe("Today");
    expect(relativeDay("2026-12-31", today)).toBe("Tomorrow");
    expect(relativeDay("2026-12-29", today)).toBe("Yesterday");
    expect(relativeDay("2027-01-03", today)).toBe("in 4 days");
    expect(relativeDay("2026-12-25", today)).toBe("5 days ago");
    expect(relativeDay("2027-02-14", today)).toBe("Sun 14 Feb");
  });

  it("labels months with the year", () => {
    expect(monthLabel("2027-01")).toBe("Jan 2027");
  });
});

describe("small helpers", () => {
  it("makes initials and percentages", () => {
    expect(initials("Mei Ling Wong")).toBe("MW");
    expect(initials("Cher")).toBe("C");
    expect(percent(0.6667)).toBe("67%");
    expect(percent(null)).toBe("–");
  });
});
