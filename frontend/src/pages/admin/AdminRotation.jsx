import React, { useEffect, useState } from 'react';
import {
  ArrowLeftRight, CheckCircle2, XCircle, AlertCircle, ShieldCheck, Zap,
  Calendar, ArrowUp, ArrowDown, Trash2, Plus, RefreshCw, Save, Lock, Building2
} from 'lucide-react';
import api from '../../api/client';
import { formatDate, formatDateTime, formatMonthYear } from '../../utils/dateFormat';

export default function AdminRotation() {
  const [statusData, setStatusData] = useState(null);
  const [allRooms, setAllRooms] = useState([]);
  const [loading, setLoading] = useState(true);
  const [remarks, setRemarks] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  // Manual Mess Room Assignment Modal + Explicit Confirmation Step
  const [showAssignModal, setShowAssignModal] = useState(false);
  const [targetRoom, setTargetRoom] = useState('');
  const [directRemarks, setDirectRemarks] = useState('');
  const [confirmStep, setConfirmStep] = useState(false);
  const [isAssignSubmitting, setIsAssignSubmitting] = useState(false);

  // Rotation Sequence Config State
  const [sequence, setSequence] = useState([]);
  const [autoEnabled, setAutoEnabled] = useState(true);
  const [wrapAround, setWrapAround] = useState(true);
  const [addRoomChoice, setAddRoomChoice] = useState('');
  const [savingSeq, setSavingSeq] = useState(false);
  const [triggeringAuto, setTriggeringAuto] = useState(false);

  const fetchStatus = async () => {
    try {
      const [statusRes, roomsRes] = await Promise.all([
        api.get('/rotations/current-status'),
        api.get('/rooms'),
      ]);
      if (statusRes.data.success) {
        const d = statusRes.data.data;
        setStatusData(d);
        setSequence(d.rotation_sequence || []);
        setAutoEnabled(d.auto_rotation_enabled !== false);
        setWrapAround(d.rotation_wrap_around !== false);
      }
      if (roomsRes.data.success) {
        setAllRooms(roomsRes.data.data || []);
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
        remarks: adminRemarks,
      });
      if (res.data.success) {
        if (decision === 'approved') {
          setSuccess(res.data.message || `Handover approved! Room ${res.data.data.active_room} is now active.`);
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

  const handleManualAssign = async () => {
    if (!targetRoom) return;
    setIsAssignSubmitting(true);
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/rotations/manual-assign', {
        new_room_number: Number(targetRoom),
        remarks: directRemarks.trim() || 'Manual mess room assignment by Admin',
      });
      if (res.data.success) {
        const d = res.data.data;
        setSuccess(
          res.data.message ||
            `Room ${d.active_room} assigned immediately! New Session ${d.new_session?.session_id} started at ₹0. Next scheduled room: ${d.next_scheduled_room ? `Room ${d.next_scheduled_room}` : 'Not configured'}.`
        );
        setShowAssignModal(false);
        setConfirmStep(false);
        setTargetRoom('');
        setDirectRemarks('');
        await fetchStatus();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to assign mess room.');
      setConfirmStep(false);
    } finally {
      setIsAssignSubmitting(false);
    }
  };

  const moveSeqItem = (idx, dir) => {
    const target = idx + dir;
    if (target < 0 || target >= sequence.length) return;
    const copy = [...sequence];
    [copy[idx], copy[target]] = [copy[target], copy[idx]];
    setSequence(copy);
  };

  const removeSeqItem = (rn) => {
    setSequence((prev) => prev.filter((x) => x !== rn));
  };

  const addSeqItem = () => {
    if (!addRoomChoice) return;
    const rn = Number(addRoomChoice);
    if (!sequence.includes(rn)) {
      setSequence((prev) => [...prev, rn]);
    }
    setAddRoomChoice('');
  };

  const handleSaveSequence = async () => {
    setSavingSeq(true);
    setError('');
    setSuccess('');
    try {
      const res = await api.put('/rotations/sequence', {
        rotation_sequence: sequence,
        auto_rotation_enabled: autoEnabled,
        rotation_wrap_around: wrapAround,
      });
      if (res.data.success) {
        setSuccess('Automatic monthly rotation schedule updated successfully.');
        await fetchStatus();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Failed to update rotation schedule.');
    } finally {
      setSavingSeq(false);
    }
  };

  const handleTriggerAutoRotation = async () => {
    setTriggeringAuto(true);
    setError('');
    setSuccess('');
    try {
      const res = await api.post('/rotations/trigger-auto-rotation', {});
      if (res.data.success) {
        const rotated = res.data.data?.rotated;
        setSuccess(
          rotated
            ? 'Pending monthly calendar rotation processed and new mess room session activated!'
            : 'Monthly schedule is already up to date with the current calendar month.'
        );
        await fetchStatus();
      }
    } catch (err) {
      setError(err.response?.data?.error || 'Automatic monthly rotation check failed.');
    } finally {
      setTriggeringAuto(false);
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
  const activeSess = statusData?.active_session;
  const calendarCards = statusData?.sessions_calendar || [];
  const availableRoomNumbers = allRooms.map((r) => r.room_number);
  const roomsNotInSeq = availableRoomNumbers.filter((r) => !sequence.includes(r));

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900 dark:text-white">Mess Room Rotation & Manual Assignment</h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Automatic monthly calendar rotation with immediate manual override, unique expense sessions, and permanent history locking
          </p>
        </div>

        <button
          type="button"
          onClick={() => {
            setError('');
            setSuccess('');
            setTargetRoom('');
            setDirectRemarks('');
            setConfirmStep(false);
            setShowAssignModal(true);
          }}
          className="flex items-center gap-2 px-4 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl text-xs font-semibold shadow-md transition-all self-start sm:self-auto cursor-pointer"
        >
          <Zap className="w-4 h-4 text-amber-300" />
          <span>Assign Mess Room</span>
        </button>
      </div>

      {/* Alert if No Next Room Configured */}
      {statusData?.rotation_alert && (
        <div className="p-4 bg-amber-50 dark:bg-amber-950/50 border border-amber-300 dark:border-amber-800 rounded-2xl text-xs text-amber-800 dark:text-amber-200 flex items-start justify-between gap-3">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <p className="font-bold">Action Required: Automatic Rotation Alert</p>
              <p className="mt-0.5">{statusData.rotation_alert.message}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={handleTriggerAutoRotation}
            disabled={triggeringAuto}
            className="px-3 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-semibold rounded-lg text-[11px] shrink-0 cursor-pointer"
          >
            {triggeringAuto ? 'Retrying...' : 'Retry Rotation'}
          </button>
        </div>
      )}

      {error && (
        <div className="p-3.5 bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-800 text-rose-600 dark:text-rose-400 text-xs rounded-2xl flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {success && (
        <div className="p-3.5 bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs rounded-2xl flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{success}</span>
        </div>
      )}

      {/* 3-Card Monthly Schedule Timeline (Completed / Active / Upcoming) */}
      {calendarCards.length > 0 && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {calendarCards.map((card, i) => (
            <div
              key={`${card.stage}-${i}`}
              className={`rounded-3xl p-5 border shadow-xs space-y-2 ${
                card.stage === 'active'
                  ? 'bg-emerald-50/60 dark:bg-emerald-950/30 border-emerald-300 dark:border-emerald-800'
                  : card.stage === 'upcoming'
                  ? 'bg-blue-50/50 dark:bg-blue-950/20 border-blue-200 dark:border-blue-800/70'
                  : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
                  <Calendar className="w-3.5 h-3.5" />
                  <span>{card.month_label}</span>
                </span>
                <span
                  className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                    card.stage === 'active'
                      ? 'bg-emerald-600 text-white'
                      : card.stage === 'upcoming'
                      ? 'bg-blue-600 text-white'
                      : 'bg-slate-200 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                  }`}
                >
                  {card.stage}
                </span>
              </div>

              <div className="pt-1">
                <h3 className="text-2xl font-black text-slate-900 dark:text-white">
                  {card.room_number ? `Room ${card.room_number}` : 'Unassigned'}
                </h3>
                <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{card.subtitle}</p>
              </div>

              {card.session_id && (
                <p className="text-[10px] font-mono text-slate-400 pt-1 truncate">
                  Session: {card.session_id}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Active Session Overview */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs grid grid-cols-1 md:grid-cols-4 gap-4 text-xs">
        <div>
          <span className="text-slate-400 font-semibold uppercase">Current Active Room</span>
          <h3 className="text-2xl font-black text-slate-900 dark:text-white mt-1">
            Room {statusData?.current_active_room}
          </h3>
          <p className="text-emerald-600 mt-1">Period {formatMonthYear(statusData?.active_billing_period)}</p>
        </div>
        <div>
          <span className="text-slate-400 font-semibold uppercase">Active Session ID</span>
          <p className="text-sm font-mono font-bold text-blue-600 dark:text-blue-400 mt-2 break-all">
            {activeSess?.session_id || '—'}
          </p>
          <p className="text-slate-500 mt-1 capitalize">
            Type: {activeSess?.assignment_type || 'automatic'}
          </p>
        </div>
        <div>
          <span className="text-slate-400 font-semibold uppercase">Session Expenses</span>
          <h3 className="text-2xl font-black text-slate-900 dark:text-white mt-1">
            ₹ {activeSess?.formatted_total_amount || '0.00'}
          </h3>
          <p className="text-slate-500 mt-1">{activeSess?.expense_count || 0} entries in active session</p>
        </div>
        <div>
          <span className="text-slate-400 font-semibold uppercase">Next in Rotation Sequence</span>
          <h3 className="text-2xl font-black text-indigo-600 dark:text-indigo-400 mt-1">
            {statusData?.next_scheduled_room ? `Room ${statusData.next_scheduled_room}` : 'Not Set'}
          </h3>
          <p className="text-slate-500 mt-1">
            {autoEnabled ? 'Automatic at month start (IST)' : 'Auto-rotation paused'}
          </p>
        </div>
      </div>

      {/* Rotation Sequence Configuration */}
      <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <ArrowLeftRight className="w-4 h-4 text-blue-600" />
              <span>Automatic Monthly Rotation Sequence</span>
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Configured rotation order used automatically on the 1st of each calendar month (Asia/Kolkata). Manual room assignments advance the pointer automatically from the newly assigned room.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleTriggerAutoRotation}
              disabled={triggeringAuto}
              className="px-3 py-2 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 text-slate-700 dark:text-slate-300 rounded-xl text-xs font-semibold flex items-center gap-1.5 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${triggeringAuto ? 'animate-spin' : ''}`} />
              <span>Check Month Rollover</span>
            </button>
            <button
              type="button"
              onClick={handleSaveSequence}
              disabled={savingSeq}
              className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-xl text-xs font-semibold flex items-center gap-1.5 shadow-xs cursor-pointer disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{savingSeq ? 'Saving...' : 'Save Schedule'}</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-xs">
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={autoEnabled}
              onChange={(e) => setAutoEnabled(e.target.checked)}
              className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            <span className="font-semibold text-slate-700 dark:text-slate-300">Enable Automatic Monthly Rotation</span>
          </label>
          <label className="inline-flex items-center gap-2 cursor-pointer">
            <input
              type="checkbox"
              checked={wrapAround}
              onChange={(e) => setWrapAround(e.target.checked)}
              className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
            />
            <span className="font-semibold text-slate-700 dark:text-slate-300">Wrap around after last room</span>
          </label>
        </div>

        {/* Sequence Pills */}
        <div className="flex flex-wrap gap-2">
          {sequence.length === 0 ? (
            <p className="text-xs text-amber-600 font-medium">
              Rotation sequence is empty. Add rooms below or automatic month-start rotation will notify Admin instead of assigning an arbitrary room.
            </p>
          ) : (
            sequence.map((rn, idx) => {
              const isCurrent = Number(rn) === Number(statusData?.current_active_room);
              const isNext = Number(rn) === Number(statusData?.next_scheduled_room);
              return (
                <div
                  key={rn}
                  className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border text-xs font-semibold ${
                    isCurrent
                      ? 'bg-emerald-50 dark:bg-emerald-950/60 border-emerald-400 text-emerald-800 dark:text-emerald-200'
                      : isNext
                      ? 'bg-blue-50 dark:bg-blue-950/60 border-blue-400 text-blue-800 dark:text-blue-200'
                      : 'bg-slate-50 dark:bg-slate-800 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-300'
                  }`}
                >
                  <span className="text-[10px] text-slate-400">#{idx + 1}</span>
                  <span>Room {rn}</span>
                  {isCurrent && <span className="text-[9px] px-1.5 py-0.2 bg-emerald-600 text-white rounded">ACTIVE</span>}
                  {isNext && <span className="text-[9px] px-1.5 py-0.2 bg-blue-600 text-white rounded">NEXT</span>}
                  <button
                    type="button"
                    onClick={() => moveSeqItem(idx, -1)}
                    disabled={idx === 0}
                    className="p-0.5 text-slate-400 hover:text-slate-700 disabled:opacity-30 cursor-pointer"
                    title="Move earlier"
                  >
                    <ArrowUp className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => moveSeqItem(idx, 1)}
                    disabled={idx === sequence.length - 1}
                    className="p-0.5 text-slate-400 hover:text-slate-700 disabled:opacity-30 cursor-pointer"
                    title="Move later"
                  >
                    <ArrowDown className="w-3 h-3" />
                  </button>
                  <button
                    type="button"
                    onClick={() => removeSeqItem(rn)}
                    className="p-0.5 text-slate-400 hover:text-rose-600 cursor-pointer"
                    title="Remove from sequence"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              );
            })
          )}
        </div>

        {roomsNotInSeq.length > 0 && (
          <div className="flex items-center gap-2 pt-1 text-xs">
            <select
              value={addRoomChoice}
              onChange={(e) => setAddRoomChoice(e.target.value)}
              className="px-3 py-1.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl"
            >
              <option value="">-- Add Room to Sequence --</option>
              {roomsNotInSeq.map((r) => (
                <option key={r} value={r}>Room {r}</option>
              ))}
            </select>
            <button
              type="button"
              onClick={addSeqItem}
              disabled={!addRoomChoice}
              className="px-3 py-1.5 bg-slate-800 hover:bg-slate-900 text-white rounded-xl font-semibold flex items-center gap-1 disabled:opacity-40 cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add</span>
            </button>
          </div>
        )}
      </div>

      {/* Review Submitted Handover */}
      {latestHandover && latestHandover.status === 'submitted' && (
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
              <span className="text-slate-400">Session Expenses</span>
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

          <div className="flex flex-col sm:flex-row gap-3 pt-2">
            <button
              onClick={() => handleDecision(latestHandover.id, 'approved')}
              className="flex-1 py-3 bg-emerald-600 hover:bg-emerald-700 text-white font-bold text-xs rounded-xl shadow-md transition-all flex items-center justify-center gap-2 cursor-pointer"
            >
              <CheckCircle2 className="w-4 h-4" />
              <span>Approve Handover & Activate Room {latestHandover.upcoming_room}</span>
            </button>
            <button
              onClick={() => handleDecision(latestHandover.id, 'rejected')}
              className="px-5 py-3 bg-rose-600 hover:bg-rose-700 text-white font-bold text-xs rounded-xl transition-all flex items-center justify-center gap-2 cursor-pointer"
            >
              <XCircle className="w-4 h-4" />
              <span>Reject Handover</span>
            </button>
          </div>
        </div>
      )}

      {/* Sessions & Assignment History */}
      {statusData?.sessions && statusData.sessions.length > 0 && (
        <div className="bg-white dark:bg-slate-900 rounded-3xl p-6 border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <Building2 className="w-4 h-4 text-blue-600" />
            <span>Mess Session Log (Active & Historical)</span>
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-slate-400 uppercase tracking-wider font-semibold bg-slate-50/50 dark:bg-slate-800/30">
                  <th className="py-2.5 px-3">Session ID</th>
                  <th className="py-2.5 px-3">Month / Year</th>
                  <th className="py-2.5 px-3">Room</th>
                  <th className="py-2.5 px-3">Assignment</th>
                  <th className="py-2.5 px-3">Assigned By</th>
                  <th className="py-2.5 px-3">Started</th>
                  <th className="py-2.5 px-3">Ended</th>
                  <th className="py-2.5 px-3">Expenses</th>
                  <th className="py-2.5 px-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                {statusData.sessions.map((s) => (
                  <tr key={s.session_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-3 font-mono text-[11px] text-slate-600 dark:text-slate-300">{s.session_id}</td>
                    <td className="py-2.5 px-3 font-semibold text-slate-900 dark:text-white">{s.month_label || formatMonthYear(s.billing_period)}</td>
                    <td className="py-2.5 px-3 font-bold text-slate-900 dark:text-white">Room {s.room_number}</td>
                    <td className="py-2.5 px-3 capitalize">{s.assignment_type}</td>
                    <td className="py-2.5 px-3 text-slate-500">{s.assigned_by}</td>
                    <td className="py-2.5 px-3 text-slate-500">{formatDateTime(s.started_at)}</td>
                    <td className="py-2.5 px-3 text-slate-500">{s.ended_at ? formatDateTime(s.ended_at) : '—'}</td>
                    <td className="py-2.5 px-3 font-bold text-emerald-600">
                      ₹ {s.formatted_total_amount || '0.00'}
                    </td>
                    <td className="py-2.5 px-3">
                      {s.status === 'active' ? (
                        <span className="inline-block px-2 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">
                          ACTIVE
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-300">
                          <Lock className="w-2.5 h-2.5" /> CLOSED
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Manual Mess Room Assignment Modal with Confirmation Step */}
      {showAssignModal && (
        <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full p-6 shadow-2xl space-y-4">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <div className="flex items-center gap-2.5">
                <div className="w-9 h-9 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 flex items-center justify-center font-bold">
                  <Zap className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white">Assign Mess Room (Manual Override)</h3>
                  <p className="text-[11px] text-slate-500">Immediate activation with isolated ₹0 session & rotation pointer update</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => {
                  setShowAssignModal(false);
                  setConfirmStep(false);
                }}
                className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 p-1 text-lg font-bold cursor-pointer"
              >
                &times;
              </button>
            </div>

            {!confirmStep ? (
              <div className="space-y-4 text-xs">
                <div className="p-3 bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 rounded-2xl text-amber-800 dark:text-amber-200">
                  <strong>Important:</strong> Assigning a room immediately closes Room {statusData?.current_active_room}'s active session, locks its expenses permanently in read-only history, activates the selected room with a brand-new ₹0 session, and updates the automatic rotation pointer.
                </div>

                <div>
                  <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Select Available Mess Room *
                  </label>
                  <select
                    required
                    value={targetRoom}
                    onChange={(e) => setTargetRoom(e.target.value)}
                    className="w-full px-3 py-2.5 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white font-medium focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                  >
                    <option value="">-- Choose Mess Room --</option>
                    {allRooms
                      .filter((r) => Number(r.room_number) !== Number(statusData?.current_active_room))
                      .map((r) => (
                        <option key={r.room_number} value={r.room_number}>
                          Room {r.room_number} (Floor {r.floor})
                        </option>
                      ))}
                  </select>
                </div>

                <div>
                  <label className="block font-semibold text-slate-700 dark:text-slate-300 mb-1">
                    Assignment Remarks / Reason *
                  </label>
                  <textarea
                    required
                    rows={3}
                    value={directRemarks}
                    onChange={(e) => setDirectRemarks(e.target.value)}
                    placeholder="e.g. Emergency mess room transition or mid-month admin reassignment"
                    className="w-full px-3 py-2 bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-900 dark:text-white focus:ring-2 focus:ring-indigo-500 focus:outline-none"
                  />
                </div>

                <div className="flex items-center justify-end gap-2.5 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowAssignModal(false)}
                    className="px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 font-medium cursor-pointer"
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={!targetRoom || !directRemarks.trim()}
                    onClick={() => setConfirmStep(true)}
                    className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-xl font-bold shadow-md transition-all disabled:opacity-50 cursor-pointer"
                  >
                    Continue to Confirm
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-4 text-xs">
                <div className="p-4 bg-indigo-50 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 rounded-2xl space-y-2">
                  <p className="font-bold text-indigo-900 dark:text-indigo-200 text-sm">
                    Confirm Manual Mess Room Activation
                  </p>
                  <ul className="space-y-1 text-slate-700 dark:text-slate-300 list-disc pl-4">
                    <li>
                      Current Room <strong>Room {statusData?.current_active_room}</strong> session will be <strong>closed permanently (read-only)</strong>.
                    </li>
                    <li>
                      New Room <strong>Room {targetRoom}</strong> will become active <strong>immediately</strong> with a fresh <strong>₹0.00</strong> session.
                    </li>
                    <li>
                      Previous records will remain preserved in <strong>Expense History</strong>.
                    </li>
                    <li>
                      Remarks: <em>"{directRemarks}"</em>
                    </li>
                  </ul>
                </div>

                <div className="flex items-center justify-end gap-2.5 pt-2">
                  <button
                    type="button"
                    disabled={isAssignSubmitting}
                    onClick={() => setConfirmStep(false)}
                    className="px-4 py-2 border border-slate-200 dark:border-slate-700 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800 font-medium cursor-pointer"
                  >
                    Back
                  </button>
                  <button
                    type="button"
                    disabled={isAssignSubmitting}
                    onClick={handleManualAssign}
                    className="px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-xl font-bold shadow-md transition-all disabled:opacity-50 cursor-pointer"
                  >
                    {isAssignSubmitting ? 'Activating Room...' : `Confirm & Activate Room ${targetRoom}`}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
