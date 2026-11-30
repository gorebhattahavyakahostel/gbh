import React, { useEffect, useState } from 'react';
import { FileText, CheckCircle2, XCircle, AlertCircle } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import { currentMonthISO } from '../../utils/dates';

export default function AdminReductions() {
  const [reductions, setReductions] = useState([]);
  const [statusFilter, setStatusFilter] = useState('');
  const [period, setPeriod] = useState(currentMonthISO());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Start on the active billing period (this used to be hard-coded to '2026-11')
    api.get('/rotations/current-status')
      .then((res) => {
        const active = res.data?.data?.active_billing_period;
        if (active) setPeriod(active);
      })
      .catch(() => {});
  }, []);

  // Override Modal
  const [activeReq, setActiveReq] = useState(null);
  const [action, setAction] = useState('approved');
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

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

  useEffect(() => {
    fetchReductions();
  }, [period, statusFilter]);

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

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Reductions Governance</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Administrative review and audited override authority for mess reduction applications
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            type="text"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            placeholder="YYYY-MM"
            className="w-24 px-3 py-1.5 bg-white dark:bg-slate-900 border rounded-xl text-xs"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-1.5 bg-white dark:bg-slate-900 border rounded-xl text-xs"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
      </div>

      <div className="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                <th className="py-3 px-4">Student</th>
                <th className="py-3 px-4">Room</th>
                <th className="py-3 px-4">Dates</th>
                <th className="py-3 px-4">Days</th>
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
                  <td className="py-3 px-4 font-semibold">{r.from_date} &rarr; {r.to_date}</td>
                  <td className="py-3 px-4 font-bold">{r.total_days}</td>
                  <td className="py-3 px-4 text-slate-500 max-w-[140px] truncate">{r.reason}</td>
                  <td className="py-3 px-4">
                    <StatusBadge status={r.status} />
                  </td>
                  <td className="py-3 px-4 text-slate-500 italic max-w-[150px] truncate">
                    {r.remarks || '—'}
                  </td>
                  <td className="py-3 px-4 text-right">
                    <button
                      onClick={() => {
                        setActiveReq(r);
                        setAction('approved');
                        setRemarks('');
                        setError('');
                        setSuccess('');
                      }}
                      className="px-2.5 py-1 text-[11px] bg-blue-50 hover:bg-blue-100 dark:bg-blue-950/60 text-blue-600 dark:text-blue-400 font-semibold rounded-lg"
                    >
                      Override
                    </button>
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
                  className="px-4 py-2 text-slate-600 hover:bg-slate-100 rounded-xl"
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
    </div>
  );
}
