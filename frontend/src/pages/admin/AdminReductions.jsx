import React, { useEffect, useState } from 'react';
import { FileText, CheckCircle2, XCircle, AlertCircle, Edit, Clock, Lock, Unlock } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import { formatDate, formatDateRange } from '../../utils/date';

export default function AdminReductions() {
  const [reductions, setReductions] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [period, setPeriod] = useState('2026-11');
  const [loading, setLoading] = useState(true);

  // Reductions Application Lock State
  const [isLocked, setIsLocked] = useState(false);
  const [isTogglingLock, setIsTogglingLock] = useState(false);
  const [lockFeedback, setLockFeedback] = useState(null);

  // Override Modal
  const [activeReq, setActiveReq] = useState(null);
  const [action, setAction] = useState('approved');
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Edit / Modify Modal
  const [editReq, setEditReq] = useState(null);
  const [editFromDate, setEditFromDate] = useState('');
  const [editToDate, setEditToDate] = useState('');
  const [editRemarks, setEditRemarks] = useState('');
  const [editError, setEditError] = useState('');
  const [editSuccess, setEditSuccess] = useState('');
  const [isSubmittingEdit, setIsSubmittingEdit] = useState(false);

  const fetchReductions = async () => {
    try {
      let url = `/reductions?period=${period}`;
      if (statusFilter) url += `&status=${statusFilter}`;
      const res = await api.get(url);
      if (res.data.success) {
        setReductions(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  const fetchLockStatus = async () => {
    try {
      const res = await api.get('/reductions/lock-status');
      if (res.data.success) {
        setIsLocked(Boolean(res.data.data.is_locked));
      }
    } catch (e) {
      // ignore
    }
  };

  useEffect(() => {
    fetchReductions();
    fetchLockStatus();
  }, [period, statusFilter]);

  const handleToggleLock = async () => {
    setIsTogglingLock(true);
    setLockFeedback(null);
    try {
      const res = await api.post('/reductions/toggle-lock');
      if (res.data.success) {
        const newLocked = Boolean(res.data.data.is_locked);
        setIsLocked(newLocked);
        setLockFeedback({
          type: 'success',
          msg: newLocked
            ? 'Reductions Locked: Students can no longer submit reduction applications.'
            : 'Reductions Unlocked: Students can now submit reduction applications.'
        });
        setTimeout(() => setLockFeedback(null), 5000);
      }
    } catch (err) {
      setLockFeedback({
        type: 'error',
        msg: err.response?.data?.error || 'Failed to toggle reduction lock.'
      });
    } finally {
      setIsTogglingLock(false);
    }
  };

  const handleAdminDecision = async (e) => {
    e.preventDefault();
    if (!remarks) {
      setError('Administrative override requires mandatory remarks.');
      return;
    }
    setError('');
    setSuccess('');
    try {
      const res = await api.post(`/reductions/${activeReq.id}/decision`, {
        action,
        remarks: `[ADMIN OVERRIDE] ${remarks}`
      });
      if (res.data.success) {
        setSuccess(`Reduction request updated to ${action}.`);
        fetchReductions();
        setTimeout(() => setActiveReq(null), 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update decision.');
    }
  };

  const calculateDays = (from, to) => {
    if (!from || !to) return 0;
    const diff = (new Date(to) - new Date(from)) / (1000 * 60 * 60 * 24);
    return diff > 0 ? Math.max(0, Math.round(diff) - 1) : 0;
  };

  const handleAdminModify = async (e) => {
    e.preventDefault();
    if (!editRemarks.trim()) {
      setEditError('Mandatory remarks / justification required for proposing modification.');
      return;
    }
    const days = calculateDays(editFromDate, editToDate);
    if (days < 4) {
      setEditError('Minimum reduction duration is 4 continuous in-between days.');
      return;
    }
    setEditError('');
    setEditSuccess('');
    setIsSubmittingEdit(true);
    try {
      const res = await api.put(`/reductions/${editReq.id}/admin-modify`, {
        from_date: editFromDate,
        to_date: editToDate,
        remarks: editRemarks.trim()
      });
      if (res.data.success) {
        setEditSuccess('Modification request dispatched to student for approval.');
        fetchReductions();
        setTimeout(() => {
          setEditReq(null);
          setIsSubmittingEdit(false);
        }, 1500);
      }
    } catch (err) {
      setEditError(err.response?.data?.error || 'Failed to submit modification proposal.');
      setIsSubmittingEdit(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Reductions Governance</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Administrative review, lock control, and audited override authority for mess reduction applications
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {/* Lock / Unlock Toggle Button */}
          <button
            type="button"
            onClick={handleToggleLock}
            disabled={isTogglingLock}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-all border shadow-xs cursor-pointer ${
              isLocked
                ? 'bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300 border-rose-300 dark:border-rose-800 hover:bg-rose-100 dark:hover:bg-rose-900/40'
                : 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800 hover:bg-emerald-100 dark:hover:bg-emerald-900/40'
            }`}
            title={isLocked ? 'Applications are LOCKED: Click to Unlock' : 'Applications are OPEN: Click to Lock'}
          >
            {isLocked ? (
              <>
                <Lock className="w-3.5 h-3.5 text-rose-600 dark:text-rose-400" />
                <span>Locked (Click to Unlock)</span>
              </>
            ) : (
              <>
                <Unlock className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                <span>Open (Click to Lock)</span>
              </>
            )}
          </button>

          <input
            type="text"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            placeholder="YYYY-MM"
            className="w-24 px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-1.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
      </div>

      {lockFeedback && (
        <div
          className={`p-3.5 rounded-2xl text-xs font-semibold flex items-center justify-between ${
            lockFeedback.type === 'success'
              ? 'bg-emerald-50 dark:bg-emerald-950/50 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800'
              : 'bg-rose-50 dark:bg-rose-950/50 text-rose-700 dark:text-rose-300 border border-rose-200 dark:border-rose-800'
          }`}
        >
          <span>{lockFeedback.msg}</span>
          <button onClick={() => setLockFeedback(null)} className="text-xs opacity-70 hover:opacity-100">
            &times;
          </button>
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                <th className="py-3 px-4">Student</th>
                <th className="py-3 px-4">Room</th>
                <th className="py-3 px-4">Dates (DD/MM/YYYY)</th>
                <th className="py-3 px-4">In-Between Days</th>
                <th className="py-3 px-4">Reason</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4">Decision Remarks</th>
                <th className="py-3 px-4 text-right">Admin Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
              {reductions.map((r) => (
                <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                  <td className="py-3 px-4">
                    <p className="font-bold text-slate-900 dark:text-white">{r.student_name}</p>
                    <p className="text-[11px] text-slate-400">{r.student_id}</p>
                  </td>
                  <td className="py-3 px-4 font-medium">Room {r.hostel_room_number}</td>
                  <td className="py-3 px-4 font-semibold text-slate-900 dark:text-white">
                    {formatDateRange(r.from_date, r.to_date)}
                  </td>
                  <td className="py-3 px-4 font-bold">{r.total_days}</td>
                  <td className="py-3 px-4 text-slate-500 max-w-[140px] truncate">{r.reason}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={r.status} />
                    {r.modification_status === 'pending_student_approval' && (
                      <span className="block mt-1 text-[10px] text-amber-600 dark:text-amber-400 font-medium">
                        Student Approval Pending
                      </span>
                    )}
                    {r.modification_status === 'rejected_by_student' && (
                      <span className="block mt-1 text-[10px] text-rose-500 font-medium">
                        Declined by Student
                      </span>
                    )}
                  </td>
                  <td className="py-3 px-4 text-slate-500 italic max-w-[150px] truncate">
                    {r.remarks || '—'}
                  </td>
                  <td className="py-3 px-4 text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      <button
                        onClick={() => {
                          setEditReq(r);
                          setEditFromDate(r.from_date || '');
                          setEditToDate(r.to_date || '');
                          setEditRemarks('');
                          setEditError('');
                          setEditSuccess('');
                        }}
                        className="px-2.5 py-1 text-[11px] bg-amber-50 hover:bg-amber-100 dark:bg-amber-950/60 text-amber-700 dark:text-amber-400 font-semibold rounded-lg flex items-center gap-1 transition-colors"
                        title="Propose modification for student approval"
                      >
                        <Edit size={11} /> Edit
                      </button>
                      <button
                        onClick={() => {
                          setActiveReq(r);
                          setAction('approved');
                          setRemarks('');
                          setError('');
                          setSuccess('');
                        }}
                        className="px-2.5 py-1 text-[11px] bg-blue-50 hover:bg-blue-100 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 font-semibold rounded-lg transition-colors"
                      >
                        Override
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Admin Override Modal */}
      {activeReq && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Admin Override: {activeReq.student_name}
            </h3>
            <p className="text-xs text-slate-500">
              Per Section 10, Admin overrides require mandatory administrative remarks and are logged in the security audit trail.
            </p>

            {error && <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">{error}</div>}
            {success && <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">{success}</div>}

            <form onSubmit={handleAdminDecision} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Override Action</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setAction('approved')}
                    className={`py-2 rounded-xl font-bold border ${action === 'approved' ? 'bg-emerald-500 text-white' : 'bg-slate-100 text-slate-700'}`}
                  >
                    Force Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => setAction('rejected')}
                    className={`py-2 rounded-xl font-bold border ${action === 'rejected' ? 'bg-rose-500 text-white' : 'bg-slate-100 text-slate-700'}`}
                  >
                    Force Reject
                  </button>
                </div>
              </div>
              <div>
                <label className="block text-slate-500 font-semibold mb-1">
                  Mandatory Administrative Remarks
                </label>
                <input
                  type="text"
                  required
                  value={remarks}
                  onChange={(e) => setRemarks(e.target.value)}
                  placeholder="e.g. Approved per medical exemption letter submitted to Warden"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setActiveReq(null)}
                  className="px-4 py-2 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 bg-blue-600 text-white font-semibold rounded-xl"
                >
                  Execute Override
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Admin Propose Modification Modal (Sent to Student for Approval) */}
      {editReq && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Edit className="w-4 h-4 text-amber-500" />
                Modify Reduction: {editReq.student_name}
              </h3>
              <p className="text-xs text-slate-500 mt-1">
                Propose modified dates for this student. The modification will be dispatched to the student's notification dashboard and Brevo email, and will only take effect once the student approves.
              </p>
            </div>

            {editError && <div className="p-3 bg-rose-50 dark:bg-rose-950/40 text-rose-600 dark:text-rose-400 text-xs rounded-xl">{editError}</div>}
            {editSuccess && <div className="p-3 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 text-xs rounded-xl">{editSuccess}</div>}

            <form onSubmit={handleAdminModify} className="space-y-3 text-xs">
              <div className="p-3 bg-slate-50 dark:bg-slate-800/50 rounded-xl space-y-1">
                <div className="text-[11px] text-slate-500 font-semibold uppercase tracking-wider">Current Request</div>
                <div className="text-slate-700 dark:text-slate-300 font-medium">
                  {formatDateRange(editReq.from_date, editReq.to_date)} ({editReq.total_days} in-between days)
                </div>
                <div className="text-[11px] text-slate-400 italic">"{editReq.reason}"</div>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
                    New From Date
                  </label>
                  <input
                    type="date"
                    required
                    value={editFromDate}
                    onChange={(e) => setEditFromDate(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
                    New To Date
                  </label>
                  <input
                    type="date"
                    required
                    value={editToDate}
                    onChange={(e) => setEditToDate(e.target.value)}
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white"
                  />
                </div>
              </div>

              <div className="flex justify-between items-center text-[11px] px-1 text-slate-500">
                <span>Proposed In-Between Duration:</span>
                <span className="font-bold text-slate-800 dark:text-slate-200">
                  {calculateDays(editFromDate, editToDate)} days (Min 4)
                </span>
              </div>

              <div>
                <label className="block text-slate-600 dark:text-slate-400 font-semibold mb-1">
                  Reason for Modification (Visible to Student) *
                </label>
                <textarea
                  required
                  rows={2}
                  value={editRemarks}
                  onChange={(e) => setEditRemarks(e.target.value)}
                  placeholder="e.g. Adjusted start date per hostel gate pass record. Please review and approve."
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white resize-none"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditReq(null)}
                  disabled={isSubmittingEdit}
                  className="px-4 py-2 text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isSubmittingEdit}
                  className="px-4 py-2 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 text-white font-semibold rounded-xl"
                >
                  {isSubmittingEdit ? 'Sending...' : 'Send to Student for Approval'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
