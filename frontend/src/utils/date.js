/**
 * Formats a date string (YYYY-MM-DD or ISO timestamp) into Indian standard format: DD/MM/YYYY.
 * Example: '2026-11-22' -> '22/11/2026'
 */
export function formatDate(dateStr) {
  if (!dateStr) return '—';
  if (typeof dateStr === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(dateStr)) {
    const [y, m, d] = dateStr.split('-');
    return `${d}/${m}/${y}`;
  }
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return String(dateStr);
    const day = String(d.getDate()).padStart(2, '0');
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const year = d.getFullYear();
    return `${day}/${month}/${year}`;
  } catch (e) {
    return String(dateStr);
  }
}

/**
 * Formats a date-time string into Indian standard format: DD/MM/YYYY, hh:mm A.
 * Example: '2026-11-30T07:14:22Z' -> '30/11/2026, 12:44 pm'
 */
export function formatDateTime(dateTimeStr) {
  if (!dateTimeStr) return '—';
  try {
    const d = new Date(dateTimeStr);
    if (isNaN(d.getTime())) return String(dateTimeStr);
    return d.toLocaleString('en-IN', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: true
    });
  } catch (e) {
    return String(dateTimeStr);
  }
}

/**
 * Formats a date range into Indian standard format: DD/MM/YYYY → DD/MM/YYYY.
 */
export function formatDateRange(fromStr, toStr) {
  if (!fromStr && !toStr) return '—';
  return `${formatDate(fromStr)} → ${formatDate(toStr)}`;
}

// ---------------------------------------------------------------------------
// Date arithmetic helpers. The API exchanges dates as 'YYYY-MM-DD' and billing periods
// as 'YYYY-MM' strings, so build them from local date parts (toISOString() shifts to UTC).

const pad2 = (n) => String(n).padStart(2, '0');
const PERIOD_RE = /^\d{4}-\d{2}$/;

/** Today's date in the browser's timezone as 'YYYY-MM-DD'. */
export function todayISO(now = new Date()) {
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
}

/** The current month in the browser's timezone as 'YYYY-MM'. */
export function currentMonthISO(now = new Date()) {
  return todayISO(now).slice(0, 7);
}

/** Default date for a form inside a billing period: today when it falls in the period, else the period's first day. */
export function defaultDateInPeriod(period, now = new Date()) {
  const today = todayISO(now);
  if (!PERIOD_RE.test(period || '') || today.startsWith(period)) return today;
  return `${period}-01`;
}

/**
 * Month-end report window = the last `windowDays` days of the billing period.
 * Returns { start, end, days, status } with status 'open' | 'upcoming' | 'closed'.
 */
export function getReportWindow(period, windowDays = 3, now = new Date()) {
  const month = PERIOD_RE.test(period || '') ? period : currentMonthISO(now);
  const [year, mon] = month.split('-').map(Number);
  const lastDay = new Date(year, mon, 0).getDate();
  const days = Math.max(1, Math.min(Number(windowDays) || 3, lastDay));
  const start = new Date(year, mon - 1, lastDay - days + 1);
  const end = new Date(year, mon - 1, lastDay);
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const status = today < start ? 'upcoming' : today > end ? 'closed' : 'open';
  return { start, end, days, status };
}
