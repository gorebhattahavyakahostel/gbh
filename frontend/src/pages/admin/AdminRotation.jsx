import React, { useEffect, useState } from 'react';
import { ArrowLeftRight, CheckCircle2, XCircle, AlertCircle, ShieldCheck, Zap } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import { formatDate, formatMonthYear } from '../../utils/dateFormat';

const ALL_19_ROOMS = [102, 103, 104, 105, 106, 107, 202, 203, 204, 205, 206, 207, 301, 302, 303, 304, 305, 306, 307];

export default function AdminRotation() {
  const [statusData, setStatusData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Admin Direct Room Handover
  const [showDirectModal, setShowDirectModal] = useState(false);
  const [targetRoom, setTargetRoom] = useState('');
  const [directRemarks, setDirectRemarks] = useState('');
  const [isDirectSubmitting, setIsDirectSubmitting] = useState(false);

  const fetchStatus = async () => {
    try {
      const res = await api.get('/rotations/current-status');
      if (res.data.success) {
        setStatusData(res.data.data);
      }
    } catch (e) {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
  }, []);

  const handleDecision = async (handoverId, decision) => {
    const adminRemarks = remarks || window.prompt(`Enter mandatory administrative remarks for ${decision}:`);
    if (!adminRemarks) return;

    setError('');
    setSuccess('');
    try {
      const res = await api.post(`/rotations/handover/${handoverId}/decision`, {
        decision,
        remarks: adminRemarks
      });
      if (res.data.success) {
        if (decision === 'approved') {
          setSuccess(`Handover approved! Room ${res.data.data.active_room} is now atomically active. Room ${res.data.data.deactivated_room} access revoked.`);
        } else {
          setSuccess('Handover rejected.');
        }
        setRemarks('');
        fetchStatus();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to process handover decision.');
    }
  };

  const handleDirectRotation = async (e) => {
    e.preventDefault();
    if (!targetRoom) return;
    setIsDirectSubmitting(true);
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/rotations/admin-direct-rotation', {
        new_room_number: Number(targetRoom),
        remarks: directRemarks || 'Direct administrative rotation executed by Warden'
      });
      if (res.data.success) {
        setSuccess(`Immediate Handover Successful! Room ${res.data.data.active_room} is now active. Room ${res.data.data.deactivated_room} access revoked.`);
        fetchStatus();
        setTimeout(() => {
          setShowDirectModal(false);
          setTargetRoom('');
          setDirectRemarks('');
        }, 1500);
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to execute direct rotation.');
    } finally {
      setIsDirectSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  const latestHandover = statusData?.latest_handover;
  const latestRotation = statusData?.latest_rotation;

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mess Rotation & Handover Review</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Warden approval governance &bull; Approval atomically activates the upcoming room and revokes previous room access
          </p>
        </div>

        <button
          onClick={() => {
            setError('');
            setSuccess('');
            setTargetRoom('');
            setDirectRemarks('');
            setShowDirectModal(true);
          }}
          className="flex items-center gap-2 px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold shadow-md transition-all self-start sm:self-auto"
        >
          <Zap className="w-4 h-4 text-amber-300" />
          <span>Direct Handover at Any Time</span>
        </button>
      </div>

      {error && (
        <div className="p-3.5 bg-rose-50 text-rose-600 text-xs rounded-2xl flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {success && (
        <div className="p-3.5 bg-emerald-50 text-emerald-600 text-xs rounded-2xl flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* Active Room Status Card */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
        <div>
          <span className="text-slate-400 font-semibold uppercase">Current Active Room</span>
          <h3 className="text-2xl font-black text-slate-900 dark:text-white mt-1">
            Room {statusData?.current_active_room}
          </h3>
          <p className="text-emerald-600 mt-1">Authorized for Period {formatMonthYear(statusData?.active_billing_period)}</p>
        </div>
        <div>
          <span className="text-slate-400 font-semibold uppercase">Proposed Rotation</span>
          <h3 className="text-2xl font-black text-slate-900 dark:text-white mt-1">
            {latestRotation ? `Room ${latestRotation.upcoming_room}` : 'None'}
          </h3>
          <p className="text-slate-500 mt-1">Status: {latestRotation ? latestRotation.status.toUpperCase() : 'None'}</p>
        </div>
        <div>
          <span className="text-slate-400 font-semibold uppercase">Handover Status</span>
          <h3 className="text-2xl font-black text-slate-900 dark:text-white mt-1">
            {latestHandover ? latestHandover.status.toUpperCase() : 'No Submission'}
          </h3>
          <p className="text-slate-500 mt-1">{latestHandover ? `By: ${latestHandover.submitted_by}` : '—'}</p>
        </div>
      </div>

      {/* Review Submitted Handover */}
      {latestHandover && latestHandover.status === 'submitted' ? (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-amber-300 dark:border-amber-900 shadow-lg space-y-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="w-6 h-6 text-amber-500" />
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Pending Handover: Room {latestHandover.previous_active_room} &rarr; Room {latestHandover.upcoming_room}
            </h3>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl">
              <span className="text-slate-400">Student Residents</span>
              <p className="text-base font-bold text-slate-900 dark:text-white mt-1">{latestHandover.student_count}</p>
            </div>
            <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl">
              <span className="text-slate-400">Approved Reduction Days</span>
              <p className="text-base font-bold text-slate-900 dark:text-white mt-1">
                {latestHandover.reduction_summary?.approved_days} days
              </p>
            </div>
            <div className="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl">
              <span className="text-slate-400">Total Monthly Expenses</span>
              <p className="text-base font-bold text-emerald-600 mt-1">
                ₹ {Number(latestHandover.expense_summary?.total_amount).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
              </p>
            </div>
          </div>

          <div className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-xl text-xs space-y-2">
            <p><strong>Outstanding Issues / Inventory:</strong> {latestHandover.outstanding_issues}</p>
            <p><strong>Handover Remarks:</strong> {latestHandover.handover_remarks}</p>
          </div>

          <div>
            <label className="block text-slate-500 text-xs font-semibold mb-1">
              Warden Administrative Review Remarks (Mandatory)
            </label>
            <input
              type="text"
              value={remarks}
              onChange={(e) => setRemarks(e.target.value)}
              placeholder="e.g. Accounts verified and kitchen equipment audited. Approved for next month."
              className="w-full px-3 py-2 text-xs bg-slate-50 dark:bg-slate-800 border rounded-xl"
            />
          </div>

          <div className="flex gap-3 pt-2">
            <button
              onClick={() => handleDecision(latestHandover.id, 'approved')}
              className="flex-1 py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-xl shadow-md transition-all flex items-center justify-center gap-2"
            >
              <CheckCircle2 className="w-4 h-4" />
              <span>Approve Handover & Atomically Activate Room {latestHandover.upcoming_room}</span>
            </button>
            <button
              onClick={() => handleDecision(latestHandover.id, 'rejected')}
              className="px-5 py-3 bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs rounded-xl transition-all flex items-center justify-center gap-2"
            >
              <XCircle className="w-4 h-4" />
              <span>Reject Handover</span>
            </button>
          </div>
        </div>
      ) : (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-8 border border-slate-200 dark:border-slate-800 text-center text-slate-500 text-xs">
          No pending handover submissions currently awaiting administrative approval.
        </div>
      )}

      {/* Historical Mess Handover Records */}
      {statusData?.history && statusData.history.length > 0 && (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Historical Handover & Rotation Archive
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                  <th className="py-2.5 px-3">Date</th>
                  <th className="py-2.5 px-3">Rotation</th>
                  <th className="py-2.5 px-3">Period</th>
                  <th className="py-2.5 px-3">Students</th>
                  <th className="py-2.5 px-3">Total Expenses</th>
                  <th className="py-2.5 px-3">Status</th>
                  <th className="py-2.5 px-3">Remarks</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                {statusData.history.map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-3 text-slate-500">
                      {formatDate(h.submitted_at || h.created_at)}
                    </td>
                    <td className="py-2.5 px-3 font-bold text-slate-900 dark:text-white">
                      Room {h.previous_active_room} &rarr; Room {h.upcoming_room}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-600 dark:text-slate-300">
                      {formatMonthYear(h.billing_period)}
                    </td>
                    <td className="py-2.5 px-3">{h.student_count} residents</td>
                    <td className="py-2.5 px-3 font-bold text-emerald-600">
                      ₹ {Number(h.expense_summary?.total_amount || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className={`inline-block px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                        h.status === 'approved'
                          ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                          : h.status === 'rejected'
                          ? 'bg-rose-50 text-rose-700 border border-rose-200'
                          : 'bg-amber-50 text-amber-700 border border-amber-200'
                      }`}>
                        {h.status.toUpperCase()}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-500 max-w-[200px] truncate" title={h.admin_remarks || h.handover_remarks}>
                      {h.admin_remarks || h.handover_remarks || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
      {/* Admin Direct Handover Modal */}
      {showDirectModal && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 flex items-center justify-center font-bold">
                  <Zap className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">Direct Handover at Any Time</h3>
                  <p className="text-[11px] text-slate-500">Warden emergency or administrative override</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setShowDirectModal(false)}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 p-1 text-lg font-bold"
              >
                &times;
              </button>
            </div>

            <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-2xl text-xs text-amber-800 dark:text-amber-200">
              <strong>Notice:</strong> Immediate handover deactivates the current active room (Room {statusData?.current_active_room}) and its mess representative immediately. The target room representative will be granted operational access, and previous room expenses will be archived to history while resetting active operational balances.
            </div>

            <form onSubmit={handleDirectRotation} className="space-y-4 text-xs">
              <div>
                <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Select New Active Room (Target Handover) *
                </label>
                <select
                  required
                  value={targetRoom}
                  onChange={(e) => setTargetRoom(e.target.value)}
                  className="w-full px-3 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white font-medium focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                >
                  <option value="">-- Choose Target Room (19 Valid Rooms) --</option>
                  {ALL_19_ROOMS.filter(r => r !== statusData?.current_active_room).map(r => (
                    <option key={r} value={r}>
                      Room {r} (Floor {String(r)[0]})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Administrative Remarks / Justification *
                </label>
                <textarea
                  required
                  rows={3}
                  value={directRemarks}
                  onChange={(e) => setDirectRemarks(e.target.value)}
                  placeholder="e.g. Scheduled month-end room handover or administrative re-assignment"
                  className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                />
              </div>

              <div className="flex items-center justify-end gap-2.5 pt-2">
                <button
                  type="button"
                  onClick={() => setShowDirectModal(false)}
                  className="px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isDirectSubmitting || !targetRoom}
                  className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-bold shadow-md transition-all disabled:opacity-50"
                >
                  {isDirectSubmitting ? 'Executing Handover...' : 'Execute Immediate Handover'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
