/**
 * Safe month/date formatting for YYYY-MM / YYYY-MM-DD values.
 * Always use UTC so SSR and every client timezone agree (avoids hydration drift).
 */

const MONTH_RE = /^(\d{4})-(\d{2})(?:-(\d{2}))?/;

/** Parse a YYYY-MM or YYYY-MM-01 string as UTC midnight on the 1st. */
export function parseYearMonthUTC(dateStr: string): Date | null {
  const m = dateStr.trim().match(MONTH_RE);
  if (!m) return null;
  const year = Number(m[1]);
  const month = Number(m[2]);
  if (!year || month < 1 || month > 12) return null;
  return new Date(Date.UTC(year, month - 1, 1));
}

/** Chart axis: "Oct 25" style, always UTC. */
export function formatMonthLabelUTC(dateStr: string): string {
  const d = parseYearMonthUTC(dateStr);
  if (!d) return dateStr;
  return d.toLocaleDateString('en-US', {
    month: 'short',
    year: '2-digit',
    timeZone: 'UTC',
  });
}

/** Factor card / source as-of: "Sep 2026" style from YYYY-MM. */
export function formatYearMonthUTC(dateStr: string): string {
  const d = parseYearMonthUTC(dateStr);
  if (!d) return dateStr;
  return d.toLocaleDateString('en-US', {
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  });
}

/** Full timestamp for generated_at / fetched_at ISO strings (ET display). */
export function formatTimestampET(isoString: string): string {
  return new Date(isoString).toLocaleDateString('en-US', {
    month: 'long',
    day: 'numeric',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
    timeZone: 'America/New_York',
  });
}
