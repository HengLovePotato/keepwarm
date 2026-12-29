// Formatting helpers. Relative day words ("Today", "Overdue 3 days") are computed against the
// workspace's "today" from the server, never the browser's clock.

export function formatMoney(cents: number, currency: string, compact = false): string {
  const large = compact && Math.abs(cents) >= 1_000_000_00;
  const digits = large ? 1 : compact || cents % 100 === 0 ? 0 : 2;
  return new Intl.NumberFormat("en", {
    style: "currency",
    currency,
    minimumFractionDigits: digits === 2 ? 2 : 0,
    maximumFractionDigits: digits,
    notation: large ? "compact" : "standard",
  }).format(cents / 100);
}

/** Parse "1,250.50" style input into cents; null when it isn't a non-negative amount. */
export function parseMoney(input: string): number | null {
  const cleaned = input.replace(/[,\s]/g, "");
  if (cleaned === "") return 0;
  if (!/^\d+(\.\d{0,2})?$/.test(cleaned)) return null;
  const [whole = "0", frac = ""] = cleaned.split(".");
  return Number(whole) * 100 + Number(frac.padEnd(2, "0"));
}

export function centsToInput(cents: number): string {
  return cents % 100 === 0 ? String(cents / 100) : (cents / 100).toFixed(2);
}

function toUtcDays(day: string): number {
  const [y, m, d] = day.split("-").map(Number);
  return Date.UTC(y ?? 1970, (m ?? 1) - 1, d ?? 1) / 86_400_000;
}

export function daysBetween(from: string, to: string): number {
  return Math.round(toUtcDays(to) - toUtcDays(from));
}

export function addDays(day: string, days: number): string {
  const date = new Date((toUtcDays(day) + days) * 86_400_000);
  return date.toISOString().slice(0, 10);
}

export function formatDay(day: string, opts: Intl.DateTimeFormatOptions = {}): string {
  return new Intl.DateTimeFormat("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    timeZone: "UTC",
    ...opts,
  }).format(new Date(toUtcDays(day) * 86_400_000));
}

/** "Today", "Tomorrow", "Yesterday", "in 5 days", "3 days ago" or a date further out. */
export function relativeDay(day: string, today: string): string {
  const diff = daysBetween(today, day);
  if (diff === 0) return "Today";
  if (diff === 1) return "Tomorrow";
  if (diff === -1) return "Yesterday";
  if (diff > 1 && diff <= 6) return `in ${diff} days`;
  if (diff < -1 && diff >= -13) return `${-diff} days ago`;
  return formatDay(day, { year: diff > 300 || diff < -300 ? "numeric" : undefined });
}

export function formatDateTime(iso: string, timeZone: string): string {
  return new Intl.DateTimeFormat("en-GB", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    timeZone,
  }).format(new Date(iso));
}

export function percent(rate: number | null): string {
  return rate === null ? "–" : `${Math.round(rate * 100)}%`;
}

export function monthLabel(key: string): string {
  const [y, m] = key.split("-").map(Number);
  return new Intl.DateTimeFormat("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(Date.UTC(y ?? 1970, (m ?? 1) - 1, 1)));
}

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  const first = parts[0]?.[0] ?? "";
  const last = parts.length > 1 ? (parts[parts.length - 1]?.[0] ?? "") : "";
  return (first + last).toUpperCase();
}

export const LOST_REASONS: { value: string; label: string }[] = [
  { value: "price", label: "Price" },
  { value: "timing", label: "Timing" },
  { value: "competitor", label: "Went with a competitor" },
  { value: "no_decision", label: "No decision" },
  { value: "no_fit", label: "Not a fit" },
  { value: "other", label: "Other" },
];

export const SOURCES: { value: string; label: string }[] = [
  { value: "manual", label: "Added by hand" },
  { value: "web_form", label: "Web form" },
  { value: "referral", label: "Referral" },
  { value: "outbound", label: "Outbound" },
  { value: "event", label: "Event" },
  { value: "other", label: "Other" },
];

export function labelFor(list: { value: string; label: string }[], value: string | null): string {
  return list.find((item) => item.value === value)?.label ?? value ?? "";
}
