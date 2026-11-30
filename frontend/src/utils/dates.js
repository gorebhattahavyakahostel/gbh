// Date helpers. The API exchanges dates as 'YYYY-MM-DD' and billing periods as 'YYYY-MM'
// strings, so build them from local date parts (toISOString() would shift to UTC).

const pad = (n) => String(n).padStart(2, '0');
const PERIOD_RE = /^\d{4}-\d{2}$/;

/** Today's date in the browser's timezone as 'YYYY-MM-DD'. */
export function todayISO(now = new Date()) {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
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

export function formatDay(date) {
  return date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
}
