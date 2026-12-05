import React, { useEffect, useMemo, useState } from 'react';
import {
  Archive,
  CheckCircle2,
  XCircle,
  Eye,
  Download,
  RefreshCw,
  RotateCcw,
  ExternalLink,
  Clock,
  AlertTriangle,
  FileText,
  FolderArchive,
  Loader2,
  X,
  PlusCircle,
} from 'lucide-react';
import api from '../api/client';
import StatusBadge from './common/StatusBadge';
import { formatDateTime, formatMonthYear } from '../utils/dateFormat';

function formatCountdown(deadlineIso) {
  if (!deadlineIso) return null;
  const diffMs = new Date(deadlineIso).getTime() - Date.now();
  if (Number.isNaN(diffMs)) return null;
  if (diffMs <= 0) return 'Deadline elapsed (awaiting auto-upload)';
  const totalHours = Math.floor(diffMs / (1000 * 60 * 60));
  const days = Math.floor(totalHours / 24);
  const hours = totalHours % 24;
  return days > 0 ? `${days}d ${hours}h remaining` : `${hours}h remaining`;
}

export default function MonthlyArchivesSection({ compact = false }) {
  const [reports, setReports] = useState([]);
  const [recentUploaded, setRecentUploaded] = useState([]);
  const [years, setYears] = useState([]);
  const [driveConfig, setDriveConfig] = useState(null);
  const [previousPeriod, setPreviousPeriod] = useState('');
  const [yearFilter, setYearFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [loading, setLoading] = useState(true);
  const [busyPeriod, setBusyPeriod] = useState('');
  const [feedback, setFeedback] = useState(null);

  // Preview Modal
  const [previewState, setPreviewState] = useState(null); // { period, title, url }

  // Approve Confirmation Modal
  const [approveModal, setApproveModal] = useState(null); // report doc
  const [approveRemarks, setApproveRemarks] = useState('');

  // Reject Modal
  const [rejectModal, setRejectModal] = useState(null); // report doc
  const [rejectReason, setRejectReason] = useState('');

  // Generate Modal
  const [showGenerateModal, setShowGenerateModal] = useState(false);
  const [generatePeriod, setGeneratePeriod] = useState('');

  const fetchArchives = async () => {
    try {
      const params = new URLSearchParams();
      if (yearFilter !== 'all') params.set('year', yearFilter);
      if (statusFilter !== 'ALL') params.set('status', statusFilter);
      const res = await api.get(`/monthly-archives?${params.toString()}`);
      if (res.data.success) {
        const d = res.data.data;
        const list = d.reports || [];
        setReports(list);
        setRecentUploaded(
          d.recent_uploaded || list.filter((r) => r.status === 'ARCHIVED').slice(0, 3)
        );
        setYears(d.years || []);
        setDriveConfig(d.drive_config || null);
        setPreviousPeriod(d.previous_calendar_period || '');
        if (!generatePeriod && d.previous_calendar_period) {
          setGeneratePeriod(d.previous_calendar_period);
        }
      }
    } catch (err) {
      setFeedback({
        type: 'error',
        msg: err.response?.data?.error || 'Failed to load monthly reports and archives.',
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchArchives();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [yearFilter, statusFilter]);

  useEffect(() => {
    return () => {
      if (previewState?.url) {
        window.URL.revokeObjectURL(previewState.url);
      }
    };
  }, [previewState]);

  const showToast = (type, msg) => {
    setFeedback({ type, msg });
    setTimeout(() => setFeedback(null), 7000);
  };

  const handlePreview = async (rep, docType = 'report') => {
    setBusyPeriod(rep.period);
    try {
      const res = await api.get(`/monthly-archives/${rep.period}/preview?doc=${docType}`, { responseType: 'blob' });
      const blob = new Blob([res.data], { type: 'application/pdf' });
      const url = window.URL.createObjectURL(blob);
      if (previewState?.url) window.URL.revokeObjectURL(previewState.url);
      const label = docType === 'expenses'
        ? (rep.expenses_filename || `GBH_Monthly_Expenses_${rep.period}.pdf`)
        : (rep.filename || `GBH_Report_${rep.period}.pdf`);
      setPreviewState({
        period: rep.period,
        title: `${rep.month_label} (${label})`,
        url,
      });
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Failed to load PDF preview.');
    } finally {
      setBusyPeriod('');
    }
  };

  const handleDownload = async (rep, docType = 'report') => {
    setBusyPeriod(rep.period);
    try {
      const res = await api.get(`/monthly-archives/${rep.period}/download?doc=${docType}`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data], { type: 'application/pdf' }));
      const a = document.createElement('a');
      a.href = url;
      const downloadName = docType === 'expenses'
        ? (rep.expenses_filename || `GBH_Monthly_Expenses_${rep.period}.pdf`)
        : (rep.filename || `GBH_Report_${rep.period}.pdf`);
      a.setAttribute('download', downloadName);
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Failed to download monthly archive PDF.');
    } finally {
      setBusyPeriod('');
    }
  };

  const handleApproveSubmit = async (e) => {
    e.preventDefault();
    if (!approveModal) return;
    const p = approveModal.period;
    setBusyPeriod(p);
    try {
      const res = await api.post(`/monthly-archives/${p}/approve`, { remarks: approveRemarks });
      setApproveModal(null);
      setApproveRemarks('');
      showToast(res.data?.data?.status === 'ARCHIVED' ? 'success' : 'warning', res.data.message);
      await fetchArchives();
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Approval action failed.');
    } finally {
      setBusyPeriod('');
    }
  };

  const handleRejectSubmit = async (e) => {
    e.preventDefault();
    if (!rejectModal || !rejectReason.trim()) return;
    const p = rejectModal.period;
    setBusyPeriod(p);
    try {
      const res = await api.post(`/monthly-archives/${p}/reject`, { reason: rejectReason.trim() });
      setRejectModal(null);
      setRejectReason('');
      showToast('success', res.data.message || 'Report rejected.');
      await fetchArchives();
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Rejection failed.');
    } finally {
      setBusyPeriod('');
    }
  };

  const handleRegenerate = async (rep) => {
    if (!window.confirm(`Regenerate the monthly PDF draft for ${rep.month_label}? This resets its 5-day approval window.`)) {
      return;
    }
    setBusyPeriod(rep.period);
    try {
      const res = await api.post('/monthly-archives/generate', {
        period: rep.period,
        regenerate: true,
      });
      showToast('success', res.data.message || 'Monthly report draft regenerated.');
      await fetchArchives();
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Failed to regenerate draft.');
    } finally {
      setBusyPeriod('');
    }
  };

  const handleGenerateManual = async (e) => {
    e.preventDefault();
    if (!generatePeriod.trim()) return;
    setBusyPeriod(generatePeriod.trim());
    try {
      const res = await api.post('/monthly-archives/generate', {
        period: generatePeriod.trim(),
        regenerate: false,
      });
      setShowGenerateModal(false);
      showToast('success', res.data.message || 'Monthly report generated.');
      await fetchArchives();
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Failed to generate monthly report.');
    } finally {
      setBusyPeriod('');
    }
  };

  const handleRetryUpload = async (rep) => {
    setBusyPeriod(rep.period);
    try {
      const res = await api.post(`/monthly-archives/${rep.period}/retry-upload`);
      showToast('success', res.data.message || 'Drive upload succeeded.');
      await fetchArchives();
    } catch (err) {
      showToast('error', err.response?.data?.error || 'Google Drive upload retry failed.');
      await fetchArchives();
    } finally {
      setBusyPeriod('');
    }
  };

  const actionableReports = useMemo(
    () => reports.filter((r) => ['PENDING_APPROVAL', 'FAILED', 'REJECTED'].includes(r.status)),
    [reports]
  );

  return (
    <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-5">
      {/* Header */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="w-10 h-10 rounded-2xl bg-blue-100 dark:bg-blue-950 text-blue-700 dark:text-blue-400 flex items-center justify-center shrink-0">
            <FolderArchive className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-base md:text-lg font-bold text-slate-900 dark:text-white">
              Monthly Reports &amp; Archives
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Automated 2-PDF generation when a month closes to history, manual approval or 5th-of-month auto-upload to Google Drive
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {driveConfig && (
            <span
              className={`px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                driveConfig.enabled && driveConfig.credentials_configured
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800'
                  : 'bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800'
              }`}
              title={`Root Folder: ${driveConfig.root_folder_name} (${driveConfig.auth_mode})`}
            >
              Drive: {driveConfig.enabled && driveConfig.credentials_configured ? 'Connected' : driveConfig.enabled ? 'Credentials Missing' : 'Disabled / Standby'}
            </span>
          )}
          <button
            type="button"
            onClick={() => {
              setGeneratePeriod(previousPeriod || generatePeriod);
              setShowGenerateModal(true);
            }}
            className="px-3.5 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-xl flex items-center gap-1.5 shadow-xs cursor-pointer"
          >
            <PlusCircle className="w-3.5 h-3.5" />
            <span>Generate Month Draft</span>
          </button>
          <button
            type="button"
            onClick={fetchArchives}
            className="px-3 py-2 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-xs rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Feedback */}
      {feedback && (
        <div
          className={`p-3.5 rounded-2xl border text-xs font-medium flex items-center justify-between gap-2 ${
            feedback.type === 'success'
              ? 'bg-emerald-50 dark:bg-emerald-950/50 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300'
              : feedback.type === 'warning'
              ? 'bg-amber-50 dark:bg-amber-950/50 border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-300'
              : 'bg-rose-50 dark:bg-rose-950/50 border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300'
          }`}
        >
          <span>{feedback.msg}</span>
          <button type="button" onClick={() => setFeedback(null)} className="cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Actionable / Pending Review Cards */}
      {actionableReports.length > 0 && (
        <div className="space-y-3">
          {actionableReports.map((rep) => {
            const isBusy = busyPeriod === rep.period;
            const countdown = formatCountdown(rep.approval_deadline_at);
            return (
              <div
                key={rep.period}
                className={`p-4 rounded-2xl border flex flex-col xl:flex-row xl:items-center justify-between gap-4 ${
                  rep.status === 'PENDING_APPROVAL'
                    ? 'bg-amber-50/60 dark:bg-amber-950/25 border-amber-200 dark:border-amber-800/70'
                    : rep.status === 'FAILED'
                    ? 'bg-rose-50/60 dark:bg-rose-950/25 border-rose-200 dark:border-rose-800/70'
                    : 'bg-slate-50 dark:bg-slate-800/40 border-slate-200 dark:border-slate-700'
                }`}
              >
                <div className="space-y-1.5 text-xs">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-bold text-sm text-slate-900 dark:text-white">
                      {rep.month_label} ({formatMonthYear(rep.period)})
                    </span>
                    <StatusBadge status={rep.status} />
                    {rep.status === 'PENDING_APPROVAL' && countdown && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-white dark:bg-slate-900 border border-amber-300 dark:border-amber-700 text-[11px] font-semibold text-amber-700 dark:text-amber-300">
                        <Clock className="w-3 h-3" />
                        <span>{countdown}</span>
                      </span>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-600 dark:text-slate-300">
                    <span>
                      <strong>Generated:</strong> {rep.generated_at_ist || formatDateTime(rep.generated_at)}
                    </span>
                    <span>
                      <strong>Approval Deadline:</strong> {rep.approval_deadline_at_ist || formatDateTime(rep.approval_deadline_at)}
                    </span>
                    {rep.report_summary && (
                      <span>
                        <strong>Expenses:</strong> ₹ {rep.report_summary.formatted_total_expenses} ({rep.report_summary.expense_count} items, {rep.report_summary.student_count} students)
                      </span>
                    )}
                  </div>

                  {rep.status === 'REJECTED' && (
                    <p className="text-[11px] text-rose-700 dark:text-rose-300 font-medium">
                      Rejected by {rep.rejected_by}: “{rep.rejection_reason}” (Auto-upload disabled)
                    </p>
                  )}
                  {rep.last_error && (
                    <p className="text-[11px] text-rose-700 dark:text-rose-300 font-medium flex items-center gap-1">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                      <span>Upload Error: {rep.last_error}</span>
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handlePreview(rep, 'report')}
                    className="px-3 py-1.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-xs rounded-xl flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    <span>Preview Archive PDF</span>
                  </button>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDownload(rep, 'report')}
                    className="px-3 py-1.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-xs rounded-xl flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Download Archive</span>
                  </button>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handlePreview(rep, 'expenses')}
                    className="px-3 py-1.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-xs rounded-xl flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    <span>Preview Expenses PDF</span>
                  </button>
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDownload(rep, 'expenses')}
                    className="px-3 py-1.5 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-xs rounded-xl flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <Download className="w-3.5 h-3.5" />
                    <span>Download Expenses</span>
                  </button>

                  {(rep.status === 'PENDING_APPROVAL' || rep.status === 'FAILED') && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => {
                        setApproveRemarks('');
                        setApproveModal(rep);
                      }}
                      className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl flex items-center gap-1 shadow-xs cursor-pointer disabled:opacity-50"
                    >
                      {isBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                      <span>APPROVE &amp; UPLOAD NOW</span>
                    </button>
                  )}

                  {rep.status === 'PENDING_APPROVAL' && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => {
                        setRejectReason('');
                        setRejectModal(rep);
                      }}
                      className="px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs rounded-xl flex items-center gap-1 shadow-xs cursor-pointer disabled:opacity-50"
                    >
                      <XCircle className="w-3.5 h-3.5" />
                      <span>REJECT WITH REASON</span>
                    </button>
                  )}

                  {rep.status === 'FAILED' && (
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleRetryUpload(rep)}
                      className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs rounded-xl flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      <span>Retry Upload</span>
                    </button>
                  )}

                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleRegenerate(rep)}
                    className="px-3 py-1.5 bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-200 dark:border-indigo-800 hover:bg-indigo-100 text-indigo-700 dark:text-indigo-300 font-semibold text-xs rounded-xl flex items-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                    <span>Regenerate Draft</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Last 3 Months Uploaded PDF History */}
      <div className="space-y-2.5 pt-1">
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs font-bold text-slate-700 dark:text-slate-200 flex items-center gap-1.5">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400" />
            <span>Last 3 Months Uploaded PDF History</span>
          </span>
          <span className="text-[11px] text-slate-400">
            {recentUploaded.length > 0 ? `${recentUploaded.length} most recent archived months` : 'No uploads yet'}
          </span>
        </div>

        {recentUploaded.length === 0 ? (
          <div className="p-4 rounded-2xl border border-dashed border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400">
            No uploaded PDF archives in Google Drive yet. Once approved or auto-uploaded on the 5th of the month, the last 3 uploaded months appear here.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {recentUploaded.slice(0, 3).map((rep) => {
              const isBusy = busyPeriod === rep.period;
              return (
                <div
                  key={`recent-${rep.period}`}
                  className="p-4 rounded-2xl border border-emerald-200 dark:border-emerald-800/70 bg-emerald-50/40 dark:bg-emerald-950/20 space-y-2.5 text-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-bold text-slate-900 dark:text-white">{rep.month_label}</p>
                      <p className="text-[11px] text-slate-500 dark:text-slate-400 font-mono">
                        {formatMonthYear(rep.period)}
                      </p>
                    </div>
                    <StatusBadge status={rep.status} />
                  </div>

                  <div className="text-[11px] text-slate-600 dark:text-slate-300 space-y-0.5">
                    <p>
                      <strong>Uploaded:</strong> {rep.archived_at_ist || formatDateTime(rep.archived_at)}
                    </p>
                    <p className="truncate" title={rep.drive_folder_path}>
                      <strong>Folder:</strong> <span className="font-mono">{rep.drive_folder_path}</span>
                    </p>
                    {rep.report_summary && (
                      <p>
                        <strong>Expenses:</strong> ₹ {rep.report_summary.formatted_total_expenses} ({rep.report_summary.expense_count} items)
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
                    {rep.drive_web_view_link && (
                      <a
                        href={rep.drive_web_view_link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:underline font-semibold"
                      >
                        <span>Drive: Archive PDF</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                    {rep.expenses_drive_web_view_link && (
                      <a
                        href={rep.expenses_drive_web_view_link}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:underline font-semibold"
                      >
                        <span>Drive: Expenses PDF</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>

                  <div className="flex flex-wrap gap-1.5 pt-1">
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handlePreview(rep, 'report')}
                      className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-[11px] flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    >
                      <Eye className="w-3 h-3" />
                      <span>Preview</span>
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDownload(rep, 'report')}
                      className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-[11px] flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    >
                      <Download className="w-3 h-3" />
                      <span>Archive PDF</span>
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDownload(rep, 'expenses')}
                      className="px-2.5 py-1 rounded-lg bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-semibold text-[11px] flex items-center gap-1 cursor-pointer disabled:opacity-50"
                    >
                      <Download className="w-3 h-3" />
                      <span>Expenses PDF</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <span className="text-xs font-semibold text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
          <Archive className="w-4 h-4 text-slate-400" />
          <span>Archive Ledger ({reports.length} months)</span>
        </span>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select
            value={yearFilter}
            onChange={(e) => setYearFilter(e.target.value)}
            className="px-3 py-1.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-700 dark:text-slate-200"
          >
            <option value="all">All Years</option>
            {years.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-1.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-700 dark:text-slate-200"
          >
            <option value="ALL">All Statuses</option>
            <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
            <option value="ARCHIVED">ARCHIVED</option>
            <option value="REJECTED">REJECTED</option>
            <option value="FAILED">FAILED</option>
            <option value="APPROVED">APPROVED</option>
          </select>
        </div>
      </div>

      {/* Reports Table */}
      {loading ? (
        <div className="py-10 flex items-center justify-center">
          <Loader2 className="w-6 h-6 animate-spin text-blue-600" />
        </div>
      ) : reports.length === 0 ? (
        <div className="p-8 text-center rounded-2xl border border-dashed border-slate-200 dark:border-slate-800 text-xs text-slate-500">
          No monthly archive reports found yet. Automated generation triggers on the 1st of each month at 6:00 AM IST, or click <strong>Generate Month Draft</strong> to create one now.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold">
                <th className="py-3 px-3">Reporting Month</th>
                <th className="py-3 px-3">Generated &amp; Deadline (IST)</th>
                <th className="py-3 px-3">Status</th>
                <th className="py-3 px-3">Approval / Rejection Info</th>
                <th className="py-3 px-3">Google Drive Status</th>
                <th className="py-3 px-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
              {(compact ? reports.slice(0, 6) : reports).map((rep) => {
                const isBusy = busyPeriod === rep.period;
                return (
                  <tr key={rep.period} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                    <td className="py-3 px-3">
                      <p className="font-bold text-slate-900 dark:text-white">{rep.month_label}</p>
                      <p className="text-[11px] text-slate-400 font-mono">
                        {formatMonthYear(rep.period)} &bull; {rep.filename}
                      </p>
                    </td>
                    <td className="py-3 px-3 text-[11px] text-slate-600 dark:text-slate-300 space-y-0.5">
                      <p><strong>Gen:</strong> {rep.generated_at_ist || formatDateTime(rep.generated_at)}</p>
                      <p><strong>Due:</strong> {rep.approval_deadline_at_ist || formatDateTime(rep.approval_deadline_at)}</p>
                    </td>
                    <td className="py-3 px-3">
                      <StatusBadge status={rep.status} />
                    </td>
                    <td className="py-3 px-3 text-[11px] text-slate-600 dark:text-slate-300 max-w-[220px]">
                      {rep.status === 'REJECTED' ? (
                        <div>
                          <p className="font-semibold text-rose-600 dark:text-rose-400">Rejected by {rep.rejected_by}</p>
                          <p className="truncate" title={rep.rejection_reason}>{rep.rejection_reason}</p>
                        </div>
                      ) : rep.approved_by ? (
                        <div>
                          <p className="font-semibold text-emerald-700 dark:text-emerald-400">
                            {rep.approval_mode === 'auto_timeout' ? 'Auto-released (5-day window)' : `Approved by ${rep.approved_by}`}
                          </p>
                          <p className="text-slate-400">{rep.approved_at_ist || formatDateTime(rep.approved_at)}</p>
                        </div>
                      ) : (
                        <span className="text-slate-400">Awaiting review</span>
                      )}
                    </td>
                    <td className="py-3 px-3 text-[11px]">
                      {rep.status === 'ARCHIVED' ? (
                        <div className="space-y-0.5">
                          <span className="inline-flex items-center gap-1 font-semibold text-emerald-700 dark:text-emerald-400">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>Verified &amp; Archived</span>
                          </span>
                          <p className="text-slate-400 font-mono">{rep.drive_folder_path}</p>
                          <div className="flex flex-wrap gap-2">
                            {rep.drive_web_view_link && (
                              <a
                                href={rep.drive_web_view_link}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:underline font-semibold"
                              >
                                <span>Archive PDF</span>
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                            {rep.expenses_drive_web_view_link && (
                              <a
                                href={rep.expenses_drive_web_view_link}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:underline font-semibold"
                              >
                                <span>Expenses PDF</span>
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                          </div>
                        </div>
                      ) : rep.status === 'FAILED' ? (
                        <div className="text-rose-600 dark:text-rose-400 max-w-[210px]">
                          <p className="font-semibold">Failed (Retries: {rep.retry_count || 0})</p>
                          <p className="truncate" title={rep.last_error}>{rep.last_error}</p>
                        </div>
                      ) : (
                        <span className="text-slate-400 capitalize">{rep.drive_upload_status || 'pending'}</span>
                      )}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <div className="inline-flex flex-wrap justify-end gap-1.5">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handlePreview(rep, 'report')}
                          title="Preview Complete Archive PDF"
                          className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleDownload(rep, 'report')}
                          title="Download Complete Archive PDF"
                          className="p-1.5 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 cursor-pointer"
                        >
                          <Download className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleDownload(rep, 'expenses')}
                          title="Download Monthly Expenses PDF"
                          className="px-2 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 text-[11px] font-semibold cursor-pointer"
                        >
                          Exp PDF
                        </button>
                        {rep.status === 'FAILED' && (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleRetryUpload(rep)}
                            title="Retry Google Drive Upload"
                            className="px-2 py-1 rounded-lg bg-amber-600 hover:bg-amber-700 text-white font-semibold cursor-pointer"
                          >
                            Retry
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Preview PDF Modal */}
      {previewState && (
        <div className="fixed inset-0 z-50 bg-slate-900/70 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-2xl w-full max-w-5xl h-[85vh] flex flex-col overflow-hidden">
            <div className="px-5 py-3.5 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900 dark:text-white">
                <FileText className="w-4 h-4 text-blue-600" />
                <span>{previewState.title}</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  window.URL.revokeObjectURL(previewState.url);
                  setPreviewState(null);
                }}
                className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 cursor-pointer"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            <iframe
              src={previewState.url}
              title={previewState.title}
              className="w-full flex-1 bg-slate-100 dark:bg-slate-950"
            />
          </div>
        </div>
      )}

      {/* Approve Confirmation Modal */}
      {approveModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <form
            onSubmit={handleApproveSubmit}
            className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full p-6 border border-slate-200 dark:border-slate-800 shadow-2xl space-y-4 text-xs"
          >
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Approve &amp; Upload: {approveModal.month_label}
            </h3>
            <p className="text-slate-600 dark:text-slate-300">
              This will mark <strong>{approveModal.filename}</strong> as approved and upload it immediately to{' '}
              <code>{driveConfig?.root_folder_name || 'GBH_INSTITUTIONAL_ARCHIVE'}/{approveModal.year}/{approveModal.month_name}</code>.
            </p>
            <div>
              <label className="block font-semibold text-slate-500 mb-1">Optional Administrative Remarks</label>
              <input
                type="text"
                value={approveRemarks}
                onChange={(e) => setApproveRemarks(e.target.value)}
                placeholder="Verified monthly accounts and reductions"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setApproveModal(null)}
                className="px-4 py-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busyPeriod === approveModal.period}
                className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                {busyPeriod === approveModal.period && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>Approve &amp; Upload Now</span>
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Reject Modal */}
      {rejectModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <form
            onSubmit={handleRejectSubmit}
            className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full p-6 border border-slate-200 dark:border-slate-800 shadow-2xl space-y-4 text-xs"
          >
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Reject Monthly Report: {rejectModal.month_label}
            </h3>
            <p className="text-slate-600 dark:text-slate-300">
              Rejecting halts automatic Google Drive upload after the 5-day deadline. You must regenerate the draft after correcting underlying records.
            </p>
            <div>
              <label className="block font-semibold text-slate-500 mb-1">Rejection Reason (Mandatory) *</label>
              <textarea
                rows={3}
                required
                value={rejectReason}
                onChange={(e) => setRejectReason(e.target.value)}
                placeholder="e.g. Pending electricity voucher entry needs correction before archiving"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setRejectModal(null)}
                className="px-4 py-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!rejectReason.trim() || busyPeriod === rejectModal.period}
                className="px-4 py-2 bg-rose-600 hover:bg-rose-700 text-white font-semibold rounded-xl cursor-pointer disabled:opacity-50"
              >
                Confirm Rejection
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Generate Draft Modal */}
      {showGenerateModal && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <form
            onSubmit={handleGenerateManual}
            className="bg-white dark:bg-slate-900 rounded-3xl max-w-md w-full p-6 border border-slate-200 dark:border-slate-800 shadow-2xl space-y-4 text-xs"
          >
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Generate Monthly Institutional Report Draft
            </h3>
            <p className="text-slate-600 dark:text-slate-300">
              Select the reporting month (<code>YYYY-MM</code>). This creates a <code>PENDING_APPROVAL</code> draft with a 5-day Admin review window and notifies administrators.
            </p>
            <div>
              <label className="block font-semibold text-slate-500 mb-1">Reporting Month (YYYY-MM)</label>
              <input
                type="month"
                required
                value={generatePeriod}
                onChange={(e) => setGeneratePeriod(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowGenerateModal(false)}
                className="px-4 py-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl font-semibold cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={!generatePeriod || Boolean(busyPeriod)}
                className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl cursor-pointer disabled:opacity-50"
              >
                Generate Draft
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
