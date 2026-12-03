import React, { useEffect, useState } from 'react';
import { FileText, Download } from 'lucide-react';
import api from '../../api/client';
import ReportWindowNotice from '../../components/common/ReportWindowNotice';
import MonthlyArchivesSection from '../../components/MonthlyArchivesSection';
import { currentMonthISO } from '../../utils/date';

export default function AdminReports() {
  const [downloading, setDownloading] = useState('');
  // Defaults to the active billing period (this used to be hard-coded to '2026-11')
  const [period, setPeriod] = useState(currentMonthISO());
  const [activePeriod, setActivePeriod] = useState('');
  const [windowDays, setWindowDays] = useState(3);

  useEffect(() => {
    api.get('/rotations/current-status')
      .then((res) => {
        const active = res.data?.data?.active_billing_period;
        if (active) {
          setActivePeriod(active);
          setPeriod(active);
        }
      })
      .catch(() => {});
    api.get('/admin/settings')
      .then((res) => {
        const days = res.data?.data?.report_window_days_before_end;
        if (days) setWindowDays(days);
      })
      .catch(() => {});
  }, []);

  const downloadPdf = async (endpoint, filename) => {
    setDownloading(filename);
    try {
      const res = await api.get(endpoint, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      alert('Failed to generate report.');
    } finally {
      setDownloading('');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Institutional PDF Reports</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Official ReportLab PDF generation with institutional headers, page numbers, and exact totals
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-400">Report Month:</span>
          <input
            type="text"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="w-24 px-3 py-1 bg-white dark:bg-slate-900 border rounded-xl text-xs"
          />
        </div>
      </div>

      {/* Month-end report window (computed from today's date; it used to say "Nov 29" forever) */}
      <ReportWindowNotice period={activePeriod} windowDays={windowDays} />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-blue-50 dark:bg-blue-950 text-blue-600 flex items-center justify-center">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900 dark:text-white">Student Roster PDF</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Complete institutional roster of registered students, room allocations, contact data, and monthly rents.
            </p>
          </div>
          <button
            onClick={() => downloadPdf('/reports/students.pdf', 'GBH_Student_Roster.pdf')}
            disabled={downloading === 'GBH_Student_Roster.pdf'}
            className="mt-6 w-full flex items-center justify-center gap-2 py-2.5 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-xs shadow-md"
          >
            <Download className="w-4 h-4" />
            <span>Download Student Roster</span>
          </button>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-emerald-50 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900 dark:text-white">Reductions Report PDF</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Absence reductions report for period {period} with student identities, dates, days, and approval status.
            </p>
          </div>
          <button
            onClick={() => downloadPdf(`/reports/reductions.pdf?period=${period}`, `GBH_Reductions_${period}.pdf`)}
            disabled={downloading === `GBH_Reductions_${period}.pdf`}
            className="mt-6 w-full flex items-center justify-center gap-2 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl text-xs shadow-md"
          >
            <Download className="w-4 h-4" />
            <span>Download Reductions PDF</span>
          </button>
        </div>

        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 flex items-center justify-center">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900 dark:text-white">Monthly Expenses PDF</h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Authoritative financial ledger for period {period} with itemized receipts, category summaries, and grand totals.
            </p>
          </div>
          <button
            onClick={() => downloadPdf(`/reports/expenses.pdf?period=${period}`, `GBH_Expenses_${period}.pdf`)}
            disabled={downloading === `GBH_Expenses_${period}.pdf`}
            className="mt-6 w-full flex items-center justify-center gap-2 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl text-xs shadow-md"
          >
            <Download className="w-4 h-4" />
            <span>Download Expenses PDF</span>
          </button>
        </div>
      </div>

      {/* Automated Monthly Reports & Google Drive Archives */}
      <MonthlyArchivesSection />
    </div>
  );
}
