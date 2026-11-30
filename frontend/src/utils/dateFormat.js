/**
 * dateFormat.js — GBH Date Formatting Utilities
 * All dates display in dd/mm/yyyy format (en-IN locale).
 * Month-year only periods display as mm/yyyy.
 */

/**
 * Format a date value as dd/mm/yyyy.
 * @param {string|Date|null} val
 * @returns {string}
 */
export function formatDate(val) {
  if (!val) return '—';
  const d = new Date(val);
  if (isNaN(d.getTime())) return String(val);
  return d.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

/**
 * Format a billing period (e.g. "2026-11") as mm/yyyy.
 * Falls back to mm/yyyy from a full date if not in yyyy-mm pattern.
 * @param {string|null} val
 * @returns {string}
 */
export function formatMonthYear(val) {
  if (!val) return '—';
  const s = String(val);
  if (/^\d{4}-\d{2}$/.test(s)) {
    const [year, month] = s.split('-');
    return `${month}/${year}`;
  }
  const d = new Date(s);
  if (isNaN(d.getTime())) return s;
  return `${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`;
}

/**
 * Format a datetime value as dd/mm/yyyy, hh:mm AM/PM.
 * @param {string|Date|null} val
 * @returns {string}
 */
export function formatDateTime(val) {
  if (!val) return '—';
  const d = new Date(val);
  if (isNaN(d.getTime())) return String(val);
  return d.toLocaleString('en-IN', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: true,
  });
}
