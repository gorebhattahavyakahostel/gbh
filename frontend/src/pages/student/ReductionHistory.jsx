import React, { useEffect, useState } from 'react';
import { FileText, XCircle, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';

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
                  <th className="py-3 px-3">Date Range</th>
                  <th className="py-3 px-3">Days</th>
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
                      {r.from_date} &rarr; {r.to_date}
                    </td>
                    <td className="py-3 px-3 font-bold text-slate-700 dark:text-slate-300">
                      {r.total_days}
                    </td>
                    <td className="py-3 px-3 text-slate-600 dark:text-slate-300 max-w-[180px] truncate">
                      {r.reason}
                    </td>
                    <td className="py-3 px-3">
                      <StatusBadge status={r.status} />
                    </td>
                    <td className="py-3 px-3 text-xs text-slate-500 dark:text-slate-400 italic">
                      {r.remarks || '—'}
                    </td>
                    <td className="py-3 px-3 text-right">
                      {r.status === 'pending' && (
                        <button
                          onClick={() => handleCancel(r.id)}
                          className="px-3 py-1 bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/60 text-rose-600 dark:text-rose-400 text-xs font-semibold rounded-lg transition-colors"
                        >
                          Cancel
                        </button>
                      )}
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
