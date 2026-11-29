import React, { useState } from 'react';
import { FileText, Download, AlertCircle, CheckCircle2 } from 'lucide-react';
import api from '../../api/client';

export default function MessReports() {
  const [downloading, setDownloading] = useState('');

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
      alert('Failed to generate report. Only authorized active mess room or Admin may generate reports.');
    } finally {
      setDownloading('');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Monthly Reports & PDF Exports</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Official ReportLab generated documents with institutional headers and verified totals
        </p>
      </div>

      {/* 3-Day Report Window Banner */}
      <div className="p-4 bg-gradient-to-r from-blue-500/10 via-indigo-500/10 to-emerald-500/10 border border-blue-200 dark:border-blue-800 rounded-2xl flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600 text-white flex items-center justify-center font-bold">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h4 className="text-xs font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <span>Official 3-Day Report & Receipt Window Open</span>
              <span className="px-2 py-0.5 bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 rounded-full text-[10px]">Active Today (Nov 29)</span>
            </h4>
            <p className="text-[11px] text-slate-600 dark:text-slate-300 mt-0.5">
              Today is November 29 (under the 3-day report window: Nov 28 – Nov 30). Generating official PDF statements and vouchers is fully enabled.
            </p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Expenses PDF Card */}
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-blue-50 dark:bg-blue-950 text-blue-600 flex items-center justify-center">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900 dark:text-white">
              Monthly Expense Report
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Includes comprehensive expense ledger, category-wise breakdown, supporting bill references, and grand total.
            </p>
          </div>
          <button
            onClick={() => downloadPdf('/reports/expenses.pdf', 'GBH_Monthly_Expenses.pdf')}
            disabled={downloading === 'GBH_Monthly_Expenses.pdf'}
            className="mt-6 w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl text-xs shadow-md transition-colors disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span>{downloading === 'GBH_Monthly_Expenses.pdf' ? 'Generating PDF...' : 'Download Expenses PDF'}</span>
          </button>
        </div>

        {/* Reductions PDF Card */}
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-emerald-50 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900 dark:text-white">
              Mess Reductions Report
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Complete record of sanctioned and rejected student absence reductions with dates and reasons.
            </p>
          </div>
          <button
            onClick={() => downloadPdf('/reports/reductions.pdf', 'GBH_Monthly_Reductions.pdf')}
            disabled={downloading === 'GBH_Monthly_Reductions.pdf'}
            className="mt-6 w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl text-xs shadow-md transition-colors disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span>{downloading === 'GBH_Monthly_Reductions.pdf' ? 'Generating PDF...' : 'Download Reductions PDF'}</span>
          </button>
        </div>

        {/* Student Roster PDF Card */}
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs flex flex-col justify-between">
          <div className="space-y-3">
            <div className="w-12 h-12 rounded-2xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 flex items-center justify-center">
              <FileText className="w-6 h-6" />
            </div>
            <h3 className="font-bold text-base text-slate-900 dark:text-white">
              Hostel Student Roster
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Official list of all registered student residents with hostel room assignments and contact data.
            </p>
          </div>
          <button
            onClick={() => downloadPdf('/reports/students.pdf', 'GBH_Student_Roster.pdf')}
            disabled={downloading === 'GBH_Student_Roster.pdf'}
            className="mt-6 w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl text-xs shadow-md transition-colors disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span>{downloading === 'GBH_Student_Roster.pdf' ? 'Generating PDF...' : 'Download Student List PDF'}</span>
          </button>
        </div>
      </div>
    </div>
  );
}
