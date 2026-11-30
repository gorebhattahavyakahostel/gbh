import React, { useEffect, useState } from 'react';
import { ArrowLeftRight, CheckCircle2, Clock, AlertCircle, Send, ShieldAlert } from 'lucide-react';
import api from '../../api/client';
import StatusBadge from '../../components/common/StatusBadge';
import { formatMonthYear } from '../../utils/dateFormat';

export default function MessRotation() {
  const [statusData, setStatusData] = useState(null);
  const [rooms, setRooms] = useState([]);
  const [upcomingRoom, setUpcomingRoom] = useState('');
  const [proposeRemarks, setProposeRemarks] = useState('');
  const [outstandingIssues, setOutstandingIssues] = useState('');
  const [handoverRemarks, setHandoverRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [loading, setLoading] = useState(true);

  const fetchStatus = async () => {
    try {
      const res = await api.get('/rotations/current-status');
      if (res.data.success) {
        setStatusData(res.data.data);
      }
      const roomsRes = await api.get('/rooms');
      if (roomsRes.data.success) {
        setRooms(roomsRes.data.data);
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

  const handlePropose = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/rotations/propose', {
        upcoming_room: parseInt(upcomingRoom, 10),
        remarks: proposeRemarks
      });
      if (res.data.success) {
        setSuccess(`Room ${upcomingRoom} proposed successfully. Note: Room remains inactive until Admin approval.`);
        fetchStatus();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to propose upcoming room.');
    }
  };

  const handleSubmitHandover = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/rotations/handover', {
        outstanding_issues: outstandingIssues,
        handover_remarks: handoverRemarks
      });
      if (res.data.success) {
        setSuccess('Handover report submitted to Admin for review.');
        fetchStatus();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to submit handover.');
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[400px]">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  // The API returns the active room's *current* cycle only. Drive the steps from its status:
  // a rejected or superseded proposal must allow proposing again (the page used to dead-end).
  const latestRotation = statusData?.latest_rotation;
  const latestHandover = statusData?.latest_handover;
  const rotationStatus = latestRotation?.status;
  const canPropose = !latestRotation || !['proposed', 'handover_submitted'].includes(rotationStatus);
  const awaitingHandover = rotationStatus === 'proposed';
  const awaitingApproval = rotationStatus === 'handover_submitted';
  const rejectionRemarks = rotationStatus === 'rejected'
    ? (latestHandover?.admin_remarks || latestRotation?.remarks || 'No remarks provided.')
    : '';

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mess Room Rotation & Handover</h1>
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Monthly rotation workflow &bull; Proposing a room does NOT activate it until Admin approval
        </p>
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

      {/* Current Workflow Status */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
        <h3 className="text-base font-bold text-slate-900 dark:text-white">Current Rotation Lifecycle</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
          <div className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-2xl">
            <span className="text-slate-400 font-semibold uppercase">Active Room</span>
            <p className="text-lg font-bold text-slate-900 dark:text-white mt-1">
              Room {statusData?.current_active_room}
            </p>
            <p className="text-emerald-600 mt-1">Operating Period {formatMonthYear(statusData?.active_billing_period)}</p>
          </div>
          <div className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-2xl">
            <span className="text-slate-400 font-semibold uppercase">Proposed Upcoming Room</span>
            <p className="text-lg font-bold text-slate-900 dark:text-white mt-1">
              {latestRotation ? `Room ${latestRotation.upcoming_room}` : 'Not Proposed'}
            </p>
            <p className="text-amber-600 mt-1">
              Status: {latestRotation ? latestRotation.status.toUpperCase() : 'None'}
            </p>
          </div>
          <div className="p-4 bg-slate-50 dark:bg-slate-800/60 rounded-2xl">
            <span className="text-slate-400 font-semibold uppercase">Handover Status</span>
            <p className="text-lg font-bold text-slate-900 dark:text-white mt-1">
              {latestHandover ? latestHandover.status.toUpperCase() : 'Not Submitted'}
            </p>
            <p className="text-slate-500 mt-1">
              {latestHandover ? `Reviewed by: ${latestHandover.reviewed_by || 'Awaiting Admin'}` : 'Pending Submission'}
            </p>
          </div>
        </div>
      </div>

      {rejectionRemarks && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 rounded-2xl text-xs text-rose-700 dark:text-rose-300 flex items-start gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            <strong>The Warden rejected the previous handover.</strong> Remarks: {rejectionRemarks} Please address the remarks and propose the upcoming room again.
          </span>
        </div>
      )}

      {/* Step 1: Propose Upcoming Room */}
      {canPropose && (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">
            Step 1: Propose Upcoming Mess Room
          </h3>
          <p className="text-xs text-slate-500">
            Select the mess room designated to manage the mess for the upcoming billing month.
          </p>

          <form onSubmit={handlePropose} className="space-y-3 text-xs">
            <div>
              <label className="block text-slate-500 font-semibold mb-1">Upcoming Mess Room</label>
              <select
                required
                value={upcomingRoom}
                onChange={(e) => setUpcomingRoom(e.target.value)}
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
              >
                <option value="">Select Room (102 - 307)</option>
                {rooms
                  .filter((r) => r.room_number !== statusData?.current_active_room)
                  .map((r) => (
                    <option key={r.room_number} value={r.room_number}>
                      Room {r.room_number} (Floor {r.floor})
                    </option>
                  ))}
              </select>
            </div>
            <div>
              <label className="block text-slate-500 font-semibold mb-1">Proposal Remarks</label>
              <input
                type="text"
                value={proposeRemarks}
                onChange={(e) => setProposeRemarks(e.target.value)}
                placeholder="e.g. Regular monthly roster rotation"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
              />
            </div>
            <button
              type="submit"
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white font-semibold rounded-xl"
            >
              Propose Upcoming Room
            </button>
          </form>
        </div>
      )}

      {/* Step 2: Handover Form Submission */}
      {awaitingHandover && (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">
            Step 2: Submit Handover Report to Admin
          </h3>
          <p className="text-xs text-slate-500">
            Room <strong>{latestRotation.upcoming_room}</strong> has been proposed. Fill the operational handover details below to submit for Warden review.
          </p>

          <form onSubmit={handleSubmitHandover} className="space-y-3 text-xs">
            <div>
              <label className="block text-slate-500 font-semibold mb-1">Outstanding Issues or Equipment Status</label>
              <textarea
                required
                rows={2}
                value={outstandingIssues}
                onChange={(e) => setOutstandingIssues(e.target.value)}
                placeholder="e.g. Gas cylinders refilled; Kitchen utensils sanitized and inventoried"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
              />
            </div>
            <div>
              <label className="block text-slate-500 font-semibold mb-1">Handover Remarks</label>
              <textarea
                required
                rows={2}
                value={handoverRemarks}
                onChange={(e) => setHandoverRemarks(e.target.value)}
                placeholder="e.g. All monthly expense receipts uploaded and reconciled"
                className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border rounded-xl"
              />
            </div>
            <button
              type="submit"
              className="px-5 py-2.5 bg-emerald-600 hover:bg-emerald-700 text-white font-semibold rounded-xl shadow-md"
            >
              Submit Handover to Admin
            </button>
          </form>
        </div>
      )}

      {/* Step 3: Awaiting Approval Info */}
      {awaitingApproval && (
        <div className="p-6 bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 rounded-3xl text-amber-800 dark:text-amber-300 space-y-2">
          <div className="flex items-center gap-2 font-bold text-sm">
            <Clock className="w-5 h-5 text-amber-600" />
            <span>Handover Submitted &bull; Awaiting Admin Approval</span>
          </div>
          <p className="text-xs">
            The handover report for Room {statusData?.current_active_room} to Room {latestRotation?.upcoming_room} is currently under administrative review by the Warden.
            Once approved, Room {latestRotation?.upcoming_room} will atomically become the active mess room and operational access for this room will conclude.
          </p>
        </div>
      )}
    </div>
  );
}
