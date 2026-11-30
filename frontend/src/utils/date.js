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
