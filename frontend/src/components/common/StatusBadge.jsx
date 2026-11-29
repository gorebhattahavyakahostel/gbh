import React from 'react';

export default function StatusBadge({ status }) {
  const s = (status || '').toLowerCase();
  let colorStyles = 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300 border-slate-200 dark:border-slate-700';

  if (s === 'approved' || s === 'active' || s === 'sent') {
    colorStyles = 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800';
  } else if (s === 'pending' || s === 'proposed' || s === 'pending_activation' || s === 'submitted') {
    colorStyles = 'bg-amber-50 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300 border-amber-200 dark:border-amber-800';
  } else if (s === 'rejected' || s === 'inactive' || s === 'failed') {
    colorStyles = 'bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300 border-rose-200 dark:border-rose-800';
  } else if (s === 'cancelled') {
    colorStyles = 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400 border-slate-300 dark:border-slate-700';
  }

  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold uppercase tracking-wider border ${colorStyles}`}>
      {status || 'Unknown'}
    </span>
  );
}
