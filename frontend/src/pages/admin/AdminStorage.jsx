import React, { useState, useEffect } from 'react';
import { 
  Database, FileSpreadsheet, FileText, Download, Trash2, AlertTriangle, 
  ShieldAlert, Clock, CheckCircle2, AlertCircle, RefreshCw, Loader2, KeyRound, X, Check
} from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { formatDateTime } from '../../utils/dateFormat';

export default function AdminStorage() {
  const { user } = useAuth();
  const isMasterAdmin = user?.email?.toLowerCase() === 'admin@gbh.local';

  const [stats, setStats] = useState(null);
  const [purgeInfo, setPurgeInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [downloadingExcel, setDownloadingExcel] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  // Purge Modal State
  const [purgeModalOpen, setPurgeModalOpen] = useState(false);
  const [purgeStep, setPurgeStep] = useState(1); // 1: Send OTP, 2: Enter OTP & confirm
  const [otpSessionId, setOtpSessionId] = useState('');
  const [otpSentTo, setOtpSentTo] = useState('');
  const [otpCode, setOtpCode] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [confirmPhrase, setConfirmPhrase] = useState('');
  const [submittingPurge, setSubmittingPurge] = useState(false);
  const [cancellingPurge, setCancellingPurge] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  const fetchStats = async () => {
    try {
      const res = await api.get('/admin/storage/stats');
      if (res.data.success) {
        setStats(res.data.data?.counts || null);
        setPurgeInfo(res.data.data?.purge_info || null);
      }
    } catch (err) {
      console.error('Failed to load storage statistics', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
  }, []);

  const handleDownloadExcel = async () => {
    setDownloadingExcel(true);
    setError('');
    try {
      const res = await api.get('/admin/storage/export.xlsx', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      const timestamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
      link.setAttribute('download', `GBH_Complete_Database_${timestamp}.xlsx`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      setSuccessMsg('Complete database Excel workbook (.xlsx) successfully downloaded.');
      setTimeout(() => setSuccessMsg(''), 6000);
    } catch (err) {
      setError('Failed to download Excel database export.');
    } finally {
      setDownloadingExcel(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true);
    setError('');
    try {
      const res = await api.get('/admin/storage/export.pdf', { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      const timestamp = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
      link.setAttribute('download', `GBH_Complete_Archive_${timestamp}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
      setSuccessMsg('Complete master database archive PDF (.pdf) successfully downloaded.');
      setTimeout(() => setSuccessMsg(''), 6000);
    } catch (err) {
      setError('Failed to download PDF database export.');
    } finally {
      setDownloadingPdf(false);
    }
  };

  const handleOpenPurgeModal = () => {
    setPurgeStep(isMasterAdmin ? 2 : 1);
    setOtpSessionId('');
    setOtpSentTo('');
    setOtpCode('');
    setLoginPassword('');
    setConfirmPhrase('');
    setError('');
    setPurgeModalOpen(true);
  };

  const handleRequestPurgeOtp = async () => {
    setSubmittingPurge(true);
    setError('');
    try {
      const res = await api.post('/admin/storage/purge-otp');
      if (res.data.success) {
        setOtpSessionId(res.data.data?.session_id);
        setOtpSentTo(res.data.data?.sent_to || 'your verified email');
        setPurgeStep(2);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to dispatch purge verification OTP.');
    } finally {
      setSubmittingPurge(false);
    }
  };

  const handleConfirmSchedulePurge = async (e) => {
    e.preventDefault();
    if (confirmPhrase.trim().toUpperCase() !== 'PERMANENT DELETE') {
      setError('You must type "PERMANENT DELETE" exactly to confirm.');
      return;
    }
    if (isMasterAdmin) {
      if (!loginPassword) {
        setError('Please enter your Master Administrator login password.');
        return;
      }
    } else if (!otpCode || otpCode.trim().length !== 6) {
      setError('Please enter the 6-digit OTP sent to your verified email.');
      return;
    }

    setSubmittingPurge(true);
    setError('');
    try {
      const payload = isMasterAdmin
        ? { password: loginPassword }
        : { session_id: otpSessionId, otp: otpCode.trim() };
      const res = await api.post('/admin/storage/schedule-purge', payload);
      if (res.data.success) {
        setSuccessMsg(res.data.message || 'System purge scheduled. All data will be permanently wiped in 3 days.');
        setPurgeModalOpen(false);
        await fetchStats();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to schedule permanent purge.');
    } finally {
      setSubmittingPurge(false);
    }
  };

  const handleCancelPurge = async () => {
    if (!window.confirm('Are you sure you want to cancel the scheduled 3-day permanent purge? All portal records will remain preserved.')) {
      return;
    }
    setCancellingPurge(true);
    setError('');
    try {
      const res = await api.post('/admin/storage/cancel-purge');
      if (res.data.success) {
        setSuccessMsg(res.data.message || 'Scheduled purge successfully aborted.');
        await fetchStats();
        setTimeout(() => setSuccessMsg(''), 6000);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to cancel scheduled purge.');
    } finally {
      setCancellingPurge(false);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-xl bg-blue-50 dark:bg-blue-950 flex items-center justify-center text-blue-600 dark:text-blue-400">
              <Database className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-900 dark:text-white">Data Storage & Management</h1>
              <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                Download complete institutional database archives (Excel/PDF) and configure scheduled data retention policies.
              </p>
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={() => { setLoading(true); fetchStats(); }}
          className="inline-flex items-center gap-1.5 px-3 py-2 bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-200 font-medium text-xs rounded-xl transition-colors cursor-pointer self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh Records</span>
        </button>
      </div>

      {/* Global Alerts */}
      {successMsg && (
        <div className="p-4 bg-emerald-50 dark:bg-emerald-950/70 border border-emerald-200 dark:border-emerald-800 rounded-xl flex items-center gap-3 text-emerald-800 dark:text-emerald-300 text-sm shadow-xs animate-in fade-in">
          <CheckCircle2 className="w-5 h-5 shrink-0 text-emerald-600" />
          <span>{successMsg}</span>
        </div>
      )}

      {error && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/70 border border-rose-200 dark:border-rose-800 rounded-xl flex items-center gap-3 text-rose-800 dark:text-rose-300 text-sm shadow-xs animate-in fade-in">
          <AlertCircle className="w-5 h-5 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      {/* Database Statistics Overview */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-medium text-slate-400">Total Users</p>
          <p className="text-xl font-bold text-slate-900 dark:text-white mt-1">{stats?.users ?? '—'}</p>
          <p className="text-[10px] text-slate-400">All portal roles</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-medium text-slate-400">Students</p>
          <p className="text-xl font-bold text-blue-600 dark:text-blue-400 mt-1">{stats?.students ?? '—'}</p>
          <p className="text-[10px] text-slate-400">Registered residents</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-medium text-slate-400">Mess Rooms</p>
          <p className="text-xl font-bold text-slate-900 dark:text-white mt-1">{stats?.rooms ?? '—'}</p>
          <p className="text-[10px] text-slate-400">Configured units</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-medium text-slate-400">Monthly Expenses</p>
          <p className="text-xl font-bold text-emerald-600 dark:text-emerald-400 mt-1">{stats?.expenses ?? '—'}</p>
          <p className="text-[10px] text-slate-400">Procurement records</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-medium text-slate-400">Reductions</p>
          <p className="text-xl font-bold text-purple-600 dark:text-purple-400 mt-1">{stats?.reductions ?? '—'}</p>
          <p className="text-[10px] text-slate-400">Absence applications</p>
        </div>
        <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs">
          <p className="text-[11px] font-medium text-slate-400">Audit Logs</p>
          <p className="text-xl font-bold text-amber-600 dark:text-amber-400 mt-1">{stats?.audit_logs ?? '—'}</p>
          <p className="text-[10px] text-slate-400">Security event trail</p>
        </div>
      </div>

      {/* Complete Database Export Section */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs p-6 md:p-8 space-y-6">
        <div>
          <div className="flex items-center gap-2">
            <span className="p-2 rounded-xl bg-blue-50 dark:bg-blue-950 text-blue-600 dark:text-blue-400">
              <Download className="w-5 h-5" />
            </span>
            <h2 className="text-base font-bold text-slate-900 dark:text-white">Complete Institutional Database Export</h2>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-3xl">
            Download a 100% comprehensive backup of every table and collection in the hostel management database.
            Includes user profiles, student roster, 19 mess rooms, all monthly expenses, attendance reductions, handover records, security audit logs, and system settings.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
          {/* Excel Export Card */}
          <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-emerald-100 dark:bg-emerald-950/70 text-emerald-700 dark:text-emerald-300 flex items-center justify-center">
                  <FileSpreadsheet className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">Export as Multi-Sheet Excel (.xlsx)</h3>
                  <p className="text-[11px] text-slate-500">Structured spreadsheets with dedicated tabs for each database table</p>
                </div>
              </div>
              <ul className="text-[11px] text-slate-600 dark:text-slate-300 mt-3.5 space-y-1 list-disc pl-5">
                <li>Users & Privileges Roster</li>
                <li>Full Students Registry (Room, Rent, Status)</li>
                <li>19 Mess Rooms Configuration</li>
                <li>Itemized Monthly Expenses & Procurement Details</li>
                <li>Reduction Applications & Audit Trail Logs</li>
              </ul>
            </div>

            <button
              type="button"
              onClick={handleDownloadExcel}
              disabled={downloadingExcel}
              className="w-full py-2.5 px-4 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-xs rounded-xl transition-colors shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {downloadingExcel ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileSpreadsheet className="w-4 h-4" />}
              <span>{downloadingExcel ? 'Generating Excel Workbook...' : 'Download Complete Excel Workbook'}</span>
            </button>
          </div>

          {/* PDF Export Card */}
          <div className="p-5 rounded-2xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-rose-100 dark:bg-rose-950/70 text-rose-700 dark:text-rose-300 flex items-center justify-center">
                  <FileText className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">Export as Master PDF Archive (.pdf)</h3>
                  <p className="text-[11px] text-slate-500">Executive light-themed document with Gore Bhatta Havyaka Hostel branding</p>
                </div>
              </div>
              <ul className="text-[11px] text-slate-600 dark:text-slate-300 mt-3.5 space-y-1 list-disc pl-5">
                <li>Executive Database Overview & Counts Card</li>
                <li>Official Users & Administrator Roster</li>
                <li>Student Enrollment & Room Allocations</li>
                <li>Institutional Procurement Statement</li>
                <li>Dual Administrator Verification Signatures</li>
              </ul>
            </div>

            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloadingPdf}
              className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs rounded-xl transition-colors shadow-xs flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {downloadingPdf ? <Loader2 className="w-4 h-4 animate-spin" /> : <FileText className="w-4 h-4" />}
              <span>{downloadingPdf ? 'Generating PDF Document...' : 'Download Master PDF Archive'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Danger Zone: Scheduled System Wipe */}
      <div className="bg-white dark:bg-slate-900 rounded-2xl border border-rose-200 dark:border-rose-900/60 shadow-xs p-6 md:p-8 space-y-5">
        <div className="flex items-center gap-2.5 text-rose-600 dark:text-rose-400">
          <ShieldAlert className="w-5 h-5" />
          <h2 className="text-base font-bold text-slate-900 dark:text-white">Danger Zone: Permanent System Purge</h2>
        </div>

        {purgeInfo?.scheduled ? (
          <div className="p-5 bg-rose-50 dark:bg-rose-950/80 border-2 border-rose-500 rounded-2xl space-y-4 animate-pulse">
            <div className="flex items-start gap-3">
              <Clock className="w-6 h-6 text-rose-600 dark:text-rose-400 shrink-0 mt-0.5" />
              <div>
                <h3 className="text-sm font-bold text-rose-900 dark:text-rose-200">
                  CRITICAL: SYSTEM PURGE SCHEDULED
                </h3>
                <p className="text-xs text-rose-700 dark:text-rose-300 mt-1">
                  A complete permanent system wipe was scheduled by <strong>{purgeInfo.requested_by}</strong>.
                  All students, reductions, expenses, audit logs, and non-permanent accounts will be permanently destroyed on:
                </p>
                <p className="text-sm font-mono font-bold text-rose-950 dark:text-white mt-1">
                  {formatDateTime(purgeInfo.purge_at)} ({purgeInfo.remaining_hours} hours remaining)
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2 border-t border-rose-200 dark:border-rose-800">
              <span className="text-[11px] text-rose-700 dark:text-rose-300">
                You can abort this scheduled wipe anytime before the 3-day countdown expires.
              </span>
              <button
                type="button"
                onClick={handleCancelPurge}
                disabled={cancellingPurge}
                className="px-4 py-2 bg-rose-700 hover:bg-rose-800 text-white font-bold text-xs rounded-xl shadow-xs transition-colors cursor-pointer disabled:opacity-50 flex items-center gap-2"
              >
                {cancellingPurge && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                <span>Abort / Cancel Scheduled Wipe</span>
              </button>
            </div>
          </div>
        ) : (
          <div className="p-5 bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">Permanent System Data Wipe (3-Day Scheduled Purge)</h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-2xl">
                Wipes all students, reductions, expenses, audit logs, and non-permanent user accounts.
                Requires Administrator OTP verification. Once confirmed, a 3-day grace countdown begins before permanent destruction occurs in the database.
                The primary system administrator account is protected.
              </p>
            </div>

            <button
              type="button"
              onClick={handleOpenPurgeModal}
              className="px-4 py-2.5 bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs rounded-xl transition-colors shadow-xs flex items-center gap-2 cursor-pointer shrink-0"
            >
              <Trash2 className="w-4 h-4" />
              <span>Initiate 3-Day System Wipe</span>
            </button>
          </div>
        )}
      </div>

      {/* Purge Authorization Modal */}
      {purgeModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-900/60 backdrop-blur-xs animate-in fade-in">
          <div className="w-full max-w-lg bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl shadow-2xl p-6 md:p-8 space-y-5">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-center gap-2.5 text-rose-600">
                <AlertTriangle className="w-6 h-6" />
                <h3 className="text-base font-bold text-slate-900 dark:text-white">Authorize System Data Purge</h3>
              </div>
              <button
                type="button"
                onClick={() => setPurgeModalOpen(false)}
                className="text-slate-400 hover:text-slate-600 text-lg cursor-pointer"
              >
                &times;
              </button>
            </div>

            {error && (
              <div className="p-3 bg-rose-50 dark:bg-rose-950 border border-rose-200 dark:border-rose-800 rounded-xl text-xs text-rose-600 dark:text-rose-400 flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            {!isMasterAdmin && purgeStep === 1 ? (
              <div className="space-y-4">
                <div className="p-4 bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 rounded-2xl text-xs text-rose-800 dark:text-rose-300 space-y-2">
                  <p className="font-bold text-sm">Strict Security Warning:</p>
                  <p>
                    You are requesting to permanently delete all data in the Gore Bhatta Havyaka Hostel portal.
                    This operation will wipe all student records, absence reductions, monthly grocery/procurement bills, and audit trails.
                  </p>
                  <p className="font-semibold">
                    A security authorization code (OTP) must be dispatched to your verified administrator email before this schedule can be created.
                  </p>
                </div>

                <div className="flex items-center justify-end gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => setPurgeModalOpen(false)}
                    className="px-4 py-2 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    onClick={handleRequestPurgeOtp}
                    disabled={submittingPurge}
                    className="px-5 py-2.5 bg-rose-600 hover:bg-rose-700 text-white font-semibold text-xs rounded-xl transition-colors shadow-xs flex items-center gap-2 cursor-pointer disabled:opacity-50"
                  >
                    {submittingPurge && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>Dispatch Authorization OTP &rarr;</span>
                  </button>
                </div>
              </div>
            ) : (
              <form onSubmit={handleConfirmSchedulePurge} className="space-y-4 text-xs">
                {isMasterAdmin ? (
                  <>
                    <div className="p-3 bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 rounded-xl text-amber-800 dark:text-amber-300">
                      <p>Master Administrator authorization: enter your portal login password to schedule the purge (no OTP required).</p>
                    </div>

                    <div>
                      <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                        Master Administrator Login Password <span className="text-rose-500">*</span>
                      </label>
                      <input
                        type="password"
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        required
                        autoComplete="current-password"
                        placeholder="Enter your login password"
                        className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-rose-500"
                      />
                    </div>
                  </>
                ) : (
                  <>
                    <div className="p-3 bg-blue-50 dark:bg-blue-950 border border-blue-200 dark:border-blue-800 rounded-xl text-blue-800 dark:text-blue-300">
                      <p>A 6-digit authorization OTP has been dispatched to: <strong>{otpSentTo}</strong></p>
                    </div>

                    <div>
                      <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                        Enter 6-Digit Administrator OTP <span className="text-rose-500">*</span>
                      </label>
                      <input
                        type="text"
                        maxLength={6}
                        value={otpCode}
                        onChange={(e) => setOtpCode(e.target.value)}
                        required
                        placeholder="Enter 6-digit code"
                        className="w-full px-4 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl font-mono text-center text-lg tracking-widest text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-rose-500"
                      />
                    </div>
                  </>
                )}

                <div>
                  <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
                    Type <code className="text-rose-600 font-bold">PERMANENT DELETE</code> to confirm <span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={confirmPhrase}
                    onChange={(e) => setConfirmPhrase(e.target.value)}
                    required
                    placeholder="PERMANENT DELETE"
                    className="w-full px-3.5 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-rose-500"
                  />
                </div>

                <div className="p-3 bg-slate-100 dark:bg-slate-800/80 rounded-xl text-[11px] text-slate-500 space-y-1">
                  <p>&bull; The database will enter a 3-day grace countdown period.</p>
                  <p>&bull; You can cancel or abort the wipe at any time during the 3 days.</p>
                  <p>&bull; After 3 days, all records will be permanently erased from the database.</p>
                </div>

                <div className="flex items-center justify-end gap-3 pt-2 border-t border-slate-100 dark:border-slate-800">
                  <button
                    type="button"
                    onClick={() => setPurgeModalOpen(false)}
                    className="px-4 py-2 text-xs font-semibold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={submittingPurge || confirmPhrase !== 'PERMANENT DELETE'}
                    className="px-5 py-2.5 bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs rounded-xl transition-colors shadow-xs flex items-center gap-2 cursor-pointer disabled:opacity-40"
                  >
                    {submittingPurge && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                    <span>Confirm & Schedule 3-Day Purge</span>
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
