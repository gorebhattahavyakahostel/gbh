import React, { useEffect, useState } from 'react';
import { FileText, XCircle, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import { formatDate, formatDateRange } from '../../utils/date';

export default function ReductionHistory() {
  const [reductions, setReductions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [actionError, setActionError] = useState('');
  const [actionSuccess, setActionSuccess] = useState('');

  const fetchReductions = async () => {
    try {
      const res = await api.get('/reductions/my');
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
    fetchReductions();
  }, []);

  const handleCancel = async (requestId) => {
    if (!window.confirm('Are you sure you want to cancel this pending reduction request?')) {
      return;
    }
    setActionError('');
    setActionSuccess('');
    try {
      const res = await api.post(`/reductions/${requestId}/cancel`);
      if (res.data.success) {
        setActionSuccess('Reduction request cancelled.');
        fetchReductions();
      }
    } catch (err) {
      setActionError(err.response?.data?.error || 'Failed to cancel reduction.');
    }
  };

  const handleModificationResponse = async (requestId, action) => {
    setActionError('');
    setActionSuccess('');
    try {
      const res = await api.post(`/reductions/${requestId}/modification-response`, {
        action,
        remarks: action === 'approve' ? 'Approved by student' : 'Declined by student'
      });
      if (res.data.success) {
        setActionSuccess(action === 'approve' ? 'Proposed modification approved! Schedule updated.' : 'Modification declined.');
        fetchReductions();
      }
    } catch (err) {
      setActionError(err.response?.data?.error || `Failed to ${action} modification.`);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white mb-2">My Reduction History</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mb-6">
          Track all submitted reduction applications and approval statuses
        </p>

        {actionError && (
          <div className="mb-4 p-3 bg-rose-50 text-rose-600 text-sm rounded-xl">
            {actionError}
          </div>
        )}
        {actionSuccess && (
          <div className="mb-4 p-3 bg-emerald-50 text-emerald-600 text-sm rounded-xl">
            {actionSuccess}
          </div>
        )}

        {reductions.length === 0 ? (
          <div className="text-center py-12 text-slate-500">
            <FileText className="w-10 h-10 mx-auto text-slate-300 mb-2" />
            <p className="text-sm">No reductions requested yet.</p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-xs font-semibold text-slate-400 uppercase tracking-wider">
                  <th className="py-3 px-3">Date Range (DD/MM/YYYY)</th>
                  <th className="py-3 px-3">In-Between Days</th>
                  <th className="py-3 px-3">Reason</th>
                  <th className="py-3 px-3">Status</th>
                  <th className="py-3 px-3">Approver Remarks</th>
                  <th className="py-3 px-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60 text-sm">
                {reductions.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-3 font-semibold text-slate-900 dark:text-white">
                      {formatDateRange(r.from_date, r.to_date)}
                    </td>
                    <td className="py-3 px-3 font-bold text-slate-700 dark:text-slate-300">
                      {r.total_days}
                    </td>
                    <td className="py-3 px-3 text-slate-600 dark:text-slate-300 max-w-[180px] truncate">
                      {r.reason}
                    </td>
                    <td className="py-3 px-3">
                      <StatusBadge status={r.status} />
                      {r.modification_status === 'pending_student_approval' && (
                        <div className="mt-1">
                          <span className="inline-block px-2 py-0.5 rounded-md text-[10px] font-bold bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-300 border border-amber-300 dark:border-amber-800">
                            Modification Pending
                          </span>
                          {r.proposed_modification && (
                            <div className="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">
                              Proposed: {formatDateRange(r.proposed_modification.from_date, r.proposed_modification.to_date)} ({r.proposed_modification.total_days}d)
                            </div>
                          )}
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-3 text-xs text-slate-500 dark:text-slate-400 italic">
                      {r.remarks || '—'}
                      {r.proposed_modification?.remarks && (
                        <div className="text-amber-600 dark:text-amber-400 mt-1 font-sans not-italic text-[11px]">
                          Admin note: "{r.proposed_modification.remarks}"
                        </div>
                      )}
                    </td>
                    <td className="py-3 px-3 text-right">
                      {r.modification_status === 'pending_student_approval' ? (
                        <div className="flex items-center justify-end gap-1.5">
                          <button
                            onClick={() => handleModificationResponse(r.id, 'approve')}
                            className="px-2.5 py-1 bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold rounded-lg shadow-xs transition-colors"
                          >
                            Approve
                          </button>
                          <button
                            onClick={() => handleModificationResponse(r.id, 'reject')}
                            className="px-2.5 py-1 bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/60 text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-800 text-xs font-semibold rounded-lg transition-colors"
                          >
                            Reject
                          </button>
                        </div>
                      ) : r.status === 'pending' ? (
                        <button
                          onClick={() => handleCancel(r.id)}
                          className="px-3 py-1 bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/60 text-rose-600 dark:text-rose-400 text-xs font-semibold rounded-lg transition-colors"
                        >
                          Cancel
                        </button>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
