import React, { useEffect, useState } from 'react';
import { CheckCircle2, XCircle, Clock, AlertCircle, Lock } from 'lucide-react';
import api from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import StatusBadge from '../../components/common/StatusBadge';

export default function ReductionManagement() {
  const { user } = useAuth();
  const [reductions, setReductions] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [isLocked, setIsLocked] = useState(false);

  // Decision Modal
  const [activeReq, setActiveReq] = useState(null);
  const [decisionAction, setDecisionAction] = useState('approved');
  const [decisionRemarks, setDecisionRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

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

  const fetchReductions = async () => {
    try {
      const url = statusFilter ? `/reductions?status=${statusFilter}` : '/reductions';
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

  useEffect(() => {
    fetchLockStatus();
    fetchReductions();
  }, [statusFilter]);

  const handleDecision = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.post(`/reductions/${activeReq.id}/decision`, {
        action: decisionAction,
        remarks: decisionRemarks
      });
      if (res.data.success) {
        setSuccess(`Reduction marked as ${decisionAction}.`);
        fetchReductions();
        setTimeout(() => setActiveReq(null), 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update decision.');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Reduction Management</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Review and decide student absence reductions for current billing period
          </p>
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs text-slate-700 dark:text-slate-300 self-start sm:self-auto"
        >
          <option value="">All Statuses</option>
          <option value="pending">Pending Only</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {isLocked && (
        <div className="p-3.5 bg-amber-50 dark:bg-amber-950/60 border border-amber-200 dark:border-amber-800 rounded-2xl flex items-center gap-2.5 text-xs text-amber-800 dark:text-amber-300">
          <Lock className="w-4 h-4 shrink-0 text-amber-600" />
          <span>
            <strong>Portal Locked by Administration (Read-Only Mode):</strong> Student reductions cannot be approved or rejected by the mess representative while the portal is locked.
          </span>
        </div>
      )}

      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                <th className="py-3 px-4">Student</th>
                <th className="py-3 px-4">Room</th>
                <th className="py-3 px-4">Date Range</th>
                <th className="py-3 px-4">Days</th>
                <th className="py-3 px-4">Reason</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Action</th>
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
                  <td className="py-3 px-4 font-semibold text-slate-700 dark:text-slate-300">
                    {r.from_date} &rarr; {r.to_date}
                  </td>
                  <td className="py-3 px-4 font-bold">{r.total_days}</td>
                  <td className="py-3 px-4 text-slate-500 max-w-[150px] truncate">{r.reason}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={r.status} />
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => {
                        setActiveReq(r);
                        setDecisionAction('approved');
                        setDecisionRemarks('');
                        setError('');
                        setSuccess('');
                      }}
                      className="px-3 py-1 bg-blue-50 hover:bg-blue-100 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 font-semibold rounded-lg"
                    >
                      Review
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Decision Modal */}
      {activeReq && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 max-w-md w-full border border-slate-200 dark:border-slate-800 shadow-xl space-y-4">
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Review Reduction: {activeReq.student_name}
            </h3>
            <div className="p-3 bg-slate-50 dark:bg-slate-800/60 rounded-xl text-xs space-y-1">
              <p><strong>Period:</strong> {activeReq.from_date} to {activeReq.to_date} ({activeReq.total_days} days)</p>
              <p><strong>Reason:</strong> {activeReq.reason}</p>
            </div>

            {error && (
              <div className="p-3 bg-rose-50 text-rose-600 text-xs rounded-xl">
                {error}
              </div>
            )}
            {success && (
              <div className="p-3 bg-emerald-50 text-emerald-600 text-xs rounded-xl">
                {success}
              </div>
            )}

            {isLocked && user?.role === 'mess_representative' && (
              <div className="p-3 bg-amber-50 dark:bg-amber-950 border border-amber-200 dark:border-amber-800 rounded-xl text-amber-800 dark:text-amber-300 text-xs flex items-center gap-2">
                <Lock className="w-4 h-4 shrink-0 text-amber-600" />
                <span>Portal is locked by administration. Reductions cannot be approved or rejected (Read-Only Mode).</span>
              </div>
            )}

            <form onSubmit={handleDecision} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-500 font-semibold mb-1">Decision</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    disabled={isLocked && user?.role === 'mess_representative'}
                    onClick={() => setDecisionAction('approved')}
                    className={`py-2 rounded-xl font-bold border disabled:opacity-50 ${decisionAction === 'approved' ? 'bg-emerald-500 text-white border-emerald-500' : 'bg-slate-100 text-slate-700'}`}
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    disabled={isLocked && user?.role === 'mess_representative'}
                    onClick={() => setDecisionAction('rejected')}
                    className={`py-2 rounded-xl font-bold border disabled:opacity-50 ${decisionAction === 'rejected' ? 'bg-rose-500 text-white border-rose-500' : 'bg-slate-100 text-slate-700'}`}
                  >
                    Reject
                  </button>
                </div>
              </div>

              <div>
                <label className="block text-slate-500 font-semibold mb-1">Decision Remarks</label>
                <input
                  type="text"
                  disabled={isLocked && user?.role === 'mess_representative'}
                  value={decisionRemarks}
                  onChange={(e) => setDecisionRemarks(e.target.value)}
                  placeholder="e.g. Sanctioned by mess committee"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl disabled:opacity-50"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setActiveReq(null)}
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
                >
                  Close
                </button>
                <button
                  type="submit"
                  disabled={isLocked && user?.role === 'mess_representative'}
                  className="px-4 py-2 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white font-semibold rounded-xl"
                >
                  Submit Decision
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
