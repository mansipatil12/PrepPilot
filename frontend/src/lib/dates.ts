/** Calendar-date helpers on plain `YYYY-MM-DD` strings (no timezones). Weeks start on Monday. */

export function parse(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function iso(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function addDays(isoDate: string, n: number): string {
  const d = parse(isoDate);
  d.setDate(d.getDate() + n);
  return iso(d);
}

export function mondayOf(isoDate: string): string {
  const d = parse(isoDate);
  return addDays(isoDate, -((d.getDay() + 6) % 7));
}

export function monthStart(isoDate: string, delta = 0): string {
  const d = parse(isoDate);
  return iso(new Date(d.getFullYear(), d.getMonth() + delta, 1));
}
