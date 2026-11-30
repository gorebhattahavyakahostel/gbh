import React from 'react';
import { FileText } from 'lucide-react';
import { getReportWindow, formatDate } from '../../utils/date';

const BADGES = {
  open: { label: 'Open Today', className: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300' },
  upcoming: { label: 'Upcoming', className: 'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300' },
  closed: { label: 'Closed', className: 'bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-300' },
};

/**
 * Month-end report window banner, computed from the real date and the billing period
 * (it used to be hard-coded to "Today is November 29").
 */
export default function ReportWindowNotice({ period, windowDays }) {
  const { start, end, days, status } = getReportWindow(period, windowDays);
  const badge = BADGES[status];
  const range = `${formatDate(start)} – ${formatDate(end)}`;

  let detail;
  if (status === 'open') {
    detail = `Today is inside the ${days}-day month-end report window (${range}).`;
  } else if (status === 'upcoming') {
    detail = `The ${days}-day month-end report window for ${period || 'this month'} runs ${range}.`;
  } else {
    detail = `The ${days}-day month-end report window for ${period || 'this month'} ended on ${formatDate(end)}.`;
  }

  return (
    <div className="p-4 bg-gradient-to-r from-blue-500/10 via-indigo-500/10 to-emerald-500/10 border border-blue-200 dark:border-blue-800 rounded-2xl flex items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center font-bold shrink-0">
          <FileText className="w-5 h-5" />
        </div>
        <div>
          <h4 className="text-xs font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <span>Month-End Report & Receipt Window</span>
            <span className={`px-2 py-0.5 rounded-full text-[10px] ${badge.className}`}>{badge.label}</span>
          </h4>
          <p className="text-[11px] text-slate-600 dark:text-slate-300 mt-0.5">
            {detail} Official PDF statements and vouchers can be generated at any time.
          </p>
        </div>
      </div>
    </div>
  );
}
